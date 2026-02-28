import aiohttp
import urllib.parse
from typing import Optional, Dict, Any
from datetime import datetime, timedelta
from config import settings
import json
import logging
import secrets
import os

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class LinkedInService:
    def __init__(self):
        if not settings.linkedin_client_id or not settings.linkedin_client_secret:
            logger.warning("LinkedIn OAuth credentials not configured")
            
        self.client_id = settings.linkedin_client_id
        self.client_secret = settings.linkedin_client_secret
        self.redirect_uri = settings.linkedin_redirect_uri
        
        # LinkedIn OAuth endpoints
        self.auth_url = "https://www.linkedin.com/oauth/v2/authorization"
        self.token_url = "https://www.linkedin.com/oauth/v2/accessToken"
        self.api_base_url = "https://api.linkedin.com/rest"
        
        # Required scopes for posting content and getting user info
        self.scopes = ["w_member_social", "openid", "profile", "email"]
        

    
    def generate_auth_url(self, user_id: str) -> tuple[str, str]:
        """Generate LinkedIn authorization URL with state parameter."""
        if not self.client_id:
            raise ValueError("LinkedIn client ID not configured")
        
        # Generate a random state parameter for CSRF protection
        state = secrets.token_urlsafe(32)
        
        # Store the user_id in the state (you might want to encrypt this in production)
        state_data = f"{user_id}:{state}"
        
        params = {
            "response_type": "code",
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "state": state_data,
            "scope": " ".join(self.scopes)
        }
        
        auth_url = f"{self.auth_url}?{urllib.parse.urlencode(params)}"
        
        return auth_url, state_data
    
    async def exchange_code_for_token(self, code: str) -> Dict[str, Any]:
        """Exchange authorization code for access token."""
        if not self.client_id or not self.client_secret:
            raise ValueError("LinkedIn OAuth credentials not configured")
        
        token_data = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": self.redirect_uri,
            "client_id": self.client_id,
            "client_secret": self.client_secret
        }
        
        headers = {
            "Content-Type": "application/x-www-form-urlencoded"
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                self.token_url,
                data=urllib.parse.urlencode(token_data),
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=30)
            ) as response:
                if response.status == 200:
                    token_response = await response.json()
                    return token_response
                else:
                    error_text = await response.text()
                    logger.error(f"LinkedIn token exchange failed: {response.status} - {error_text}")
                    raise Exception(f"LinkedIn token exchange failed: {response.status} - {error_text}")
    
    async def get_user_profile(self, access_token: str) -> Dict[str, Any]:
        """Get LinkedIn user profile information including profile picture."""
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }
        
        async with aiohttp.ClientSession() as session:
            # Get basic profile info from userinfo endpoint
            async with session.get(
                "https://api.linkedin.com/v2/userinfo",
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=30)
            ) as response:
                if response.status == 200:
                    profile_data = await response.json()
                    
                    # Try to get extra details (headline, profile picture, vanity) from the /me endpoint
                    try:
                        # Use projection to request commonly useful fields
                        me_url = (
                            "https://api.linkedin.com/v2/me"
                            "?projection=(id,localizedFirstName,localizedLastName,firstName,lastName,headline,localizedHeadline,vanityName,profilePicture(displayImage~:playableStreams))"
                        )
                        async with session.get(
                            me_url,
                            headers=headers,
                            timeout=aiohttp.ClientTimeout(total=30)
                        ) as me_response:
                            if me_response.status == 200:
                                me_data = await me_response.json()
                                # Merge useful fields
                                for key in [
                                    'localizedFirstName','localizedLastName','firstName','lastName',
                                    'headline','localizedHeadline','vanityName','profilePicture'
                                ]:
                                    if key in me_data:
                                        profile_data[key] = me_data[key]

                                # Derive profile picture URL if available in displayImage~ structure
                                try:
                                    elements = me_data.get('profilePicture', {}).get('displayImage~', {}).get('elements', [])
                                    if elements:
                                        identifiers = elements[0].get('identifiers', [])
                                        if identifiers:
                                            profile_data['profile_picture_url'] = identifiers[0].get('identifier')
                                except Exception:
                                    pass
                            else:
                                logger.info("Could not access /me endpoint for profile picture, using userinfo only")
                    except Exception as e:
                        pass
                    
                    # If we have the picture URL from userinfo, use it
                    if 'picture' in profile_data:
                        profile_data['profile_picture_url'] = profile_data['picture']
                    
                    return profile_data
                else:
                    error_text = await response.text()
                    logger.error(f"LinkedIn profile fetch failed: {response.status} - {error_text}")
                    raise Exception(f"LinkedIn profile fetch failed: {response.status} - {error_text}")
    
    async def post_content(self, access_token: str, linkedin_user_id: str, content_text: str, hashtags: list = None, image_url: str = None) -> Dict[str, Any]:
        """Post content to LinkedIn."""
        headers = {
            "Authorization": f"Bearer {access_token}",
             "LinkedIn-Version": "202307",
            "Content-Type": "application/json",
            "X-Restli-Protocol-Version": "2.0.0"
        }
        
        # Normalize hashtags: accept list, JSON string, or space-separated string
        try:
            if isinstance(hashtags, str):
                try:
                    parsed = json.loads(hashtags)
                    if isinstance(parsed, list):
                        hashtags = parsed
                    else:
                        hashtags = [token for token in hashtags.split() if token]
                except Exception:
                    hashtags = [token for token in hashtags.split() if token]
            if hashtags is None:
                hashtags = []
            # Ensure each hashtag starts with '#'
            normalized_hashtags = []
            for tag in hashtags:
                if not isinstance(tag, str):
                    continue
                t = tag.strip()
                if not t:
                    continue
                if not t.startswith('#'):
                    t = f"#{t}"
                normalized_hashtags.append(t)
            hashtags = normalized_hashtags
        except Exception:
            hashtags = hashtags or []

        # Try to get the LinkedIn member ID, but if we can't, try posting without it
        if linkedin_user_id == "placeholder":
            try:
                profile_data = await self.get_user_profile(access_token)
                linkedin_user_id = profile_data.get("id")
                if linkedin_user_id:
                    author_urn = f"urn:li:person:{linkedin_user_id}"
                else:
                    raise Exception("No 'id' found in profile response")
            except Exception as e:
                logger.error(f"Failed to get LinkedIn member ID: {e}")
                raise Exception(f"Cannot post to LinkedIn without member ID: {str(e)}")
        else:
            author_urn = f"urn:li:person:{linkedin_user_id}"
        
        # Combine content text with hashtags
        full_content = content_text
        if hashtags:
            hashtag_text = " ".join(hashtags)
            full_content = f"{content_text}\n\n{hashtag_text}"
        
        # If image is provided, upload it first and create post with image
        if image_url:
            try:
                asset_urn = await self._upload_image_to_linkedin(access_token, author_urn, image_url)
                logger.info(f"LinkedIn image upload completed: asset_urn={asset_urn}")
                # Create post with image using the old UGC API structure (as per documentation)
                post_data = {
                    "author": author_urn,
                    "lifecycleState": "PUBLISHED",
                    "specificContent": {
                        "com.linkedin.ugc.ShareContent": {
                            "shareCommentary": {
                                "text": full_content
                            },
                            "shareMediaCategory": "IMAGE",
                            "media": [
                                {
                                    "status": "READY",
                                    "description": {
                                        "text": "Generated content image"
                                    },
                                    "media": asset_urn,
                                    "title": {
                                        "text": "AI Generated Content"
                                    }
                                }
                            ]
                        }
                    },
                    "visibility": {
                        "com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"
                    }
                }
                # Use the UGC endpoint for image posts
                endpoint = f"https://api.linkedin.com/v2/ugcPosts"
            except Exception as e:
                logger.error(f"LinkedIn image upload failed; falling back to text-only. error={e}")
                # Fall back to text-only post with new API
                post_data = {
                    "author": author_urn,
                    "commentary": full_content,
                    "visibility": "PUBLIC",
                    "lifecycleState": "PUBLISHED",
                    "distribution": {
                        "feedDistribution": "MAIN_FEED",
                        "targetEntities": [],
                        "thirdPartyDistributionChannels": []
                    }
                }
                endpoint = f"{self.api_base_url}/posts"
        else:
            # Text-only post using new API
            post_data = {
                "author": author_urn,
                "commentary": full_content,
                "visibility": "PUBLIC",
                "lifecycleState": "PUBLISHED",
                "distribution": {
                    "feedDistribution": "MAIN_FEED",
                    "targetEntities": [],
                    "thirdPartyDistributionChannels": []
                }
            }
            endpoint = f"{self.api_base_url}/posts"
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                endpoint,
                headers=headers,
                json=post_data,
                timeout=aiohttp.ClientTimeout(total=30)
            ) as response:
                response_text = await response.text()
                try:
                    safe_headers = {
                        k.lower(): (v[:120] + "..." if isinstance(v, str) and len(v) > 120 else v)
                        for k, v in response.headers.items()
                        if k.lower() in ["x-restli-id", "location"]
                    }
                    logger.info(f"LinkedIn post response: status={response.status} headers={safe_headers}")
                except Exception:
                    pass
                
                if response.status in [200, 201, 202]:
                    # Success. Try JSON first
                    post_id: Optional[str] = None
                    try:
                        if response_text:
                            post_response = json.loads(response_text)
                            post_id = post_response.get("id")
                            if post_id:
                                return post_response
                    except json.JSONDecodeError:
                        pass

                    # No/invalid JSON body – extract ID from headers/body
                    header_id = (
                        response.headers.get("x-restli-id")
                        or response.headers.get("X-Restli-Id")
                        or response.headers.get("location")
                        or response.headers.get("Location")
                    )

                    if header_id:
                        # Header may contain a full URN or a URL containing a URN
                        post_id = header_id
                        try:
                            # If it's a URL with a URN query/segment, try to extract
                            if "urn:li:" not in post_id and "urn%3Ali%3A" in post_id:
                                from urllib.parse import unquote
                                post_id = unquote(post_id)
                            # Extract first URN-like token if present
                            for token in post_id.replace('\n', ' ').split(','):
                                if "urn:li:" in token:
                                    post_id = token.strip()
                                    break
                        except Exception:
                            pass
                        logger.info(f"LinkedIn post id from headers: id={post_id}")
                        return {"id": post_id, "message": "Posted successfully"}

                    # Last resort: regex search for a URN in headers or body
                    try:
                        import re
                        haystack = " ".join([str(v) for v in response.headers.values()]) + " " + (response_text or "")
                        m = re.search(r"urn:li:(?:share|activity|ugcPost):[0-9]+", haystack)
                        if m:
                            logger.info(f"LinkedIn post id from regex: id={m.group(0)}")
                            return {"id": m.group(0), "message": "Posted successfully"}
                    except Exception:
                        pass

                    # Fallback if we truly cannot find the id
                    return {"id": "unknown", "message": "Posted successfully"}
                else:
                    logger.error(f"LinkedIn post failed: {response.status} - {response_text}")
                    raise Exception(f"LinkedIn post failed: {response.status} - {response_text}")
    
    async def validate_token(self, access_token: str) -> bool:
        """Validate if LinkedIn access token is still valid."""
        try:
            # Test token validity by making a simple API call
            headers = {
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json"
            }
            
            # Try a simple API call that should work with openid scope
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    "https://api.linkedin.com/v2/userinfo",
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(total=10)
                ) as response:
                    # Even if we get 403, the token is valid, we just don't have permissions
                    # Only return False if we get 401 (unauthorized/expired token)
                    return response.status != 401
        except Exception as e:
            logger.warning(f"LinkedIn token validation failed: {e}")
            return True  # Assume valid for now to avoid blocking functionality
    
    def calculate_token_expiry(self, expires_in: int) -> datetime:
        """Calculate token expiry datetime."""
        return datetime.utcnow() + timedelta(seconds=expires_in)
    
    async def _upload_image_to_linkedin(self, access_token: str, author_urn: str, image_url: str) -> str:
        """Upload image to LinkedIn and return asset URN."""
        
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
            "LinkedIn-Version": "202307",
            "X-Restli-Protocol-Version": "2.0.0"
        }
        
        # Step 1: Register the upload
        register_data = {
            "registerUploadRequest": {
                "recipes": [
                    "urn:li:digitalmediaRecipe:feedshare-image"
                ],
                "owner": author_urn,
                "serviceRelationships": [
                    {
                        "relationshipType": "OWNER",
                        "identifier": "urn:li:userGeneratedContent"
                    }
                ]
            }
        }
        
        async with aiohttp.ClientSession() as session:
            # Register upload
            async with session.post(
                "https://api.linkedin.com/v2/assets?action=registerUpload",
                headers=headers,
                json=register_data,
                timeout=aiohttp.ClientTimeout(total=30)
            ) as response:
                if response.status != 200:
                    error_text = await response.text()
                    logger.error(f"Failed to register image upload: {response.status} - {error_text}")
                    raise Exception(f"Failed to register image upload: {response.status} - {error_text}")
                
                register_response = await response.json()
                upload_url = register_response["value"]["uploadMechanism"]["com.linkedin.digitalmedia.uploading.MediaUploadHttpRequest"]["uploadUrl"]
                asset_urn = register_response["value"]["asset"]
            
            # Step 2: Read and upload the image file
            # Handle both local file paths and URLs
            if image_url.startswith(('http://', 'https://')):
                # Download image from URL first
                async with session.get(image_url) as img_response:
                    if img_response.status != 200:
                        raise Exception(f"Failed to download image from URL: {image_url}")
                    image_data = await img_response.read()
            else:
                # Handle relative paths from the backend
                if image_url.startswith('/uploads/'):
                    # Convert to absolute path - uploads folder is in backend directory
                    backend_dir = os.path.dirname(__file__)
                    image_path = os.path.join(backend_dir, image_url.lstrip('/'))
                else:
                    image_path = image_url
                
                if not os.path.exists(image_path):
                    raise Exception(f"Image file not found: {image_path}")
                with open(image_path, 'rb') as f:
                    image_data = f.read()
            
            # Determine mime type for upload
            try:
                import mimetypes
                guessed, _ = mimetypes.guess_type(image_url)
                mime_type = guessed or "application/octet-stream"
            except Exception:
                mime_type = "application/octet-stream"

            # IMPORTANT: The uploadUrl is a pre-signed URL; do NOT send Authorization
            upload_headers = {}
            
            # LinkedIn/S3 expects a PUT to the uploadUrl with the binary
            put_headers = {
                "Content-Type": mime_type,
                "Content-Length": str(len(image_data)),
            }
            async with session.put(
                upload_url,
                headers=put_headers,
                data=image_data,
                timeout=aiohttp.ClientTimeout(total=120)
            ) as put_response:
                if put_response.status not in [200, 201, 202]:
                    # Fallback to POST if PUT is not allowed by this uploadUrl (rare)
                    async with session.post(
                        upload_url,
                        headers=upload_headers,
                        data=image_data,
                        timeout=aiohttp.ClientTimeout(total=120)
                    ) as post_response:
                        if post_response.status not in [200, 201]:
                            error_text = await post_response.text()
                            logger.error(f"Failed to upload image binary (fallback POST): {post_response.status} - {error_text}")
                            raise Exception(f"Failed to upload image binary: {post_response.status} - {error_text}")
                        return asset_urn
                return asset_urn
