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

class XService:
    def __init__(self):
        if not settings.x_client_id or not settings.x_client_secret:
            logger.warning("X OAuth credentials not configured")
            
        self.client_id = settings.x_client_id
        self.client_secret = settings.x_client_secret
        self.redirect_uri = settings.x_redirect_uri
        
        # X OAuth endpoints
        self.auth_url = "https://twitter.com/i/oauth2/authorize"
        self.token_url = "https://api.twitter.com/2/oauth2/token"
        self.api_base_url = "https://api.twitter.com/2"
        
        # Required scopes for posting content and getting user info
        self.scopes = ["tweet.read", "tweet.write", "users.read", "offline.access"]
        
        logger.info("X service initialized")
    
    def generate_auth_url(self, user_id: str) -> tuple[str, str, str]:
        """Generate X authorization URL with state parameter and code verifier."""
        if not self.client_id:
            raise ValueError("X client ID not configured")
        
        # Generate a random state parameter for CSRF protection
        state = secrets.token_urlsafe(32)
        
        # Generate code verifier for PKCE
        code_verifier = secrets.token_urlsafe(32)
        
        # Store the user_id and code_verifier in the state (you might want to encrypt this in production)
        state_data = f"{user_id}:{state}:{code_verifier}"
        
        params = {
            "response_type": "code",
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "state": state_data,
            "scope": " ".join(self.scopes),
            "code_challenge_method": "S256",
            "code_challenge": self._generate_code_challenge(code_verifier)
        }
        
        auth_url = f"{self.auth_url}?{urllib.parse.urlencode(params)}"
        logger.info(f"Generated X auth URL for user {user_id}")
        
        return auth_url, state_data, code_verifier
    
    def _generate_code_challenge(self, code_verifier: str) -> str:
        """Generate PKCE code challenge from code verifier."""
        import hashlib
        import base64
        
        # Create code challenge using SHA256
        code_challenge = hashlib.sha256(code_verifier.encode()).digest()
        code_challenge = base64.urlsafe_b64encode(code_challenge).decode().rstrip('=')
        
        return code_challenge
    
    async def exchange_code_for_token(self, code: str, code_verifier: str) -> Dict[str, Any]:
        """Exchange authorization code for access token."""
        if not self.client_id or not self.client_secret:
            raise ValueError("X OAuth credentials not configured")
        
        token_data = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": self.redirect_uri,
            "code_verifier": code_verifier
        }
        
        # Create Basic authentication header with client credentials
        import base64
        credentials = f"{self.client_id}:{self.client_secret}"
        encoded_credentials = base64.b64encode(credentials.encode()).decode()
        
        headers = {
            "Authorization": f"Basic {encoded_credentials}",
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
                    logger.info("Successfully exchanged X code for token")
                    return token_response
                else:
                    error_text = await response.text()
                    logger.error(f"X token exchange failed: {response.status} - {error_text}")
                    raise Exception(f"X token exchange failed: {response.status} - {error_text}")
    
    async def refresh_token(self, refresh_token: str) -> Dict[str, Any]:
        """Refresh X access token using refresh token."""
        if not self.client_id or not self.client_secret:
            raise ValueError("X OAuth credentials not configured")
        
        token_data = {
            "grant_type": "refresh_token",
            "refresh_token": refresh_token
        }
        
        # Create Basic authentication header with client credentials
        import base64
        credentials = f"{self.client_id}:{self.client_secret}"
        encoded_credentials = base64.b64encode(credentials.encode()).decode()
        
        headers = {
            "Authorization": f"Basic {encoded_credentials}",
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
                    logger.info("Successfully refreshed X token")
                    return token_response
                else:
                    error_text = await response.text()
                    logger.error(f"X token refresh failed: {response.status} - {error_text}")
                    raise Exception(f"X token refresh failed: {response.status} - {error_text}")
    
    async def get_user_profile(self, access_token: str) -> Dict[str, Any]:
        """Get X user profile information."""
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }
        
        # X API v2 requires specific fields to be requested
        params = {
            "user.fields": "id,name,username,profile_image_url"
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{self.api_base_url}/users/me",
                headers=headers,
                params=params,
                timeout=aiohttp.ClientTimeout(total=30)
            ) as response:
                if response.status == 200:
                    profile_data = await response.json()
                    logger.info("Successfully retrieved X user profile")
                    
                    # Extract the user data and ensure profile_image_url is included
                    user_data = profile_data.get("data", {})
                    
                    # Get profile image URL
                    profile_image_url = user_data.get("profile_image_url")
                    
                    # If no profile_image_url, use X's default profile image
                    if not profile_image_url:
                        # X provides a default profile image if none is set
                        profile_image_url = "https://abs.twimg.com/sticky/default_profile_images/default_profile_normal.png"
                    
                    # Ensure profile_image_url is properly formatted
                    if profile_image_url and not profile_image_url.startswith("http"):
                        # If it's a relative URL, make it absolute
                        profile_image_url = f"https://pbs.twimg.com{profile_image_url}"
                    
                    # Handle X profile image URL format - convert to original size for best quality
                    if profile_image_url and "pbs.twimg.com" in profile_image_url:
                        # Convert to "original" size for best display quality
                        # According to X API docs: normal=48x48, bigger=73x73, mini=24x24, original=original size
                        if "_normal" in profile_image_url:
                            profile_image_url = profile_image_url.replace("_normal", "")
                        elif "_mini" in profile_image_url:
                            profile_image_url = profile_image_url.replace("_mini", "")
                        elif "_bigger" in profile_image_url:
                            profile_image_url = profile_image_url.replace("_bigger", "")
                        # If it's already original (no suffix), keep it as is
                        
                        # Ensure HTTPS
                        if profile_image_url.startswith("http://"):
                            profile_image_url = profile_image_url.replace("http://", "https://")
                    
                    # Update the user_data with the processed profile image URL
                    user_data["profile_image_url"] = profile_image_url
                    
                    logger.info(f"X profile data: {user_data}")
                    logger.info(f"X profile image URL processed: {profile_image_url}")
                    return user_data
                else:
                    error_text = await response.text()
                    logger.error(f"X profile fetch failed: {response.status} - {error_text}")
                    raise Exception(f"X profile fetch failed: {response.status} - {error_text}")
    
    async def post_content(self, access_token: str, content_text: str, image_url: str = None, hashtags: Optional[list] = None) -> Dict[str, Any]:
        """Post content to X (Twitter).

        If hashtags are provided, they will be appended to the tweet text while
        respecting the 280 character limit. Hashtags are normalized to ensure
        they begin with '#', deduplicated, and joined with spaces.
        """
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }

        # Build final tweet text with hashtags (if any) before enforcing 280-char limit
        base_text = (content_text or "").strip()

        normalized_hashtags: list[str] = []
        if hashtags and isinstance(hashtags, (list, tuple)):
            seen = set()
            for tag in hashtags:
                if not isinstance(tag, str):
                    continue
                t = tag.strip()
                if not t:
                    continue
                if not t.startswith('#'):
                    t = f"#{t.lstrip('#')}"
                # Collapse internal spaces
                t = t.replace(' ', '')
                if t not in seen:
                    seen.add(t)
                    normalized_hashtags.append(t)

        hashtags_str = " ".join(normalized_hashtags).strip()
        if hashtags_str:
            combined_text = f"{base_text} {hashtags_str}" if base_text else hashtags_str
        else:
            combined_text = base_text

        # Truncate combined text to X's 280 character limit
        max_length = 280
        if len(combined_text) > max_length:
            truncated_text = combined_text[:max_length-3]
            last_space = truncated_text.rfind(' ')
            if last_space > max_length * 0.8:
                truncated_text = truncated_text[:last_space]
            truncated_text += "..."
            logger.info(f"Tweet text truncated from {len(combined_text)} to {len(truncated_text)} characters")
            combined_text = truncated_text
        
        # If image is provided, upload it first
        media_ids = []
        if image_url:
            try:
                media_id = await self._upload_image_to_x(access_token, image_url)
                media_ids.append(media_id)
                logger.info(f"Successfully uploaded image to X: {media_id}")
            except Exception as e:
                logger.error(f"Failed to upload image to X: {e}. Posting text only.")
                # Continue without image - X will still post the text
        
        # Prepare tweet data
        tweet_data = {
            "text": combined_text
        }
        
        # Add media if available
        if media_ids:
            tweet_data["media"] = {
                "media_ids": media_ids
            }
        
        logger.info(f"Posting to X with data: {tweet_data}")
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{self.api_base_url}/tweets",
                headers=headers,
                json=tweet_data,
                timeout=aiohttp.ClientTimeout(total=30)
            ) as response:
                response_text = await response.text()
                logger.info(f"X API response status: {response.status}")
                logger.info(f"X API response body: {response_text}")
                
                if response.status == 201:
                    try:
                        post_response = json.loads(response_text)
                        logger.info("Successfully posted content to X")
                        return post_response
                    except json.JSONDecodeError:
                        logger.info("Post successful but couldn't parse response as JSON")
                        return {"id": "unknown", "message": "Posted successfully"}
                elif response.status == 403:
                    # Handle permission errors
                    error_detail = "X API permission denied. This usually means:"
                    error_detail += " 1. Your X app doesn't have write permissions"
                    error_detail += " 2. The content format is not allowed"
                    error_detail += " 3. Your account needs additional verification"
                    logger.error(f"X API permission error: {error_detail}")
                    raise Exception(f"X API permission error: {error_detail}")
                else:
                    logger.error(f"X post failed: {response.status} - {response_text}")
                    raise Exception(f"X post failed: {response.status} - {response_text}")
    
    async def _upload_image_to_x(self, access_token: str, image_url: str) -> str:
        """Upload image to X using X API v1.1 media upload (more reliable)."""
        logger.info(f"Starting X image upload process for: {image_url}")
        
        async with aiohttp.ClientSession() as session:
            # Read image data first to get size and type
            if image_url.startswith(('http://', 'https://')):
                # Download image from URL
                async with session.get(image_url) as img_response:
                    if img_response.status != 200:
                        raise Exception(f"Failed to download image from URL: {image_url}")
                    image_data = await img_response.read()
                    content_type = img_response.headers.get('content-type', 'image/jpeg')
            else:
                # Handle local file paths
                if image_url.startswith('/uploads/'):
                    backend_dir = os.path.dirname(__file__)
                    image_path = os.path.join(backend_dir, image_url.lstrip('/'))
                    logger.info(f"Converted image path: {image_path}")
                else:
                    image_path = image_url
                
                if not os.path.exists(image_path):
                    raise Exception(f"Image file not found: {image_path}")
                
                with open(image_path, 'rb') as f:
                    image_data = f.read()
                
                # Determine content type based on file extension
                ext = os.path.splitext(image_path)[1].lower()
                content_type_map = {
                    '.jpg': 'image/jpeg',
                    '.jpeg': 'image/jpeg',
                    '.png': 'image/png',
                    '.gif': 'image/gif',
                    '.webp': 'image/webp'
                }
                content_type = content_type_map.get(ext, 'image/jpeg')
            
            # Check file size (X API limit is 5MB for images)
            if len(image_data) > 5 * 1024 * 1024:  # 5MB
                raise Exception(f"Image file too large: {len(image_data)} bytes. X API limit is 5MB.")
            
            logger.info(f"Uploading image to X API v1.1, size: {len(image_data)} bytes, type: {content_type}")
            
            # Use X API v1.1 media upload endpoint (more reliable)
            # Create multipart form data for the image
            form_data = aiohttp.FormData()
            form_data.add_field("media", image_data, filename="image.png", content_type=content_type)
            
            async with session.post(
                "https://upload.twitter.com/1.1/media/upload.json",
                headers={"Authorization": f"Bearer {access_token}"},
                data=form_data,
                timeout=aiohttp.ClientTimeout(total=60)
            ) as response:
                response_text = await response.text()
                logger.info(f"X media upload response status: {response.status}")
                logger.info(f"X media upload response body: {response_text}")
                
                if response.status == 200:
                    try:
                        upload_response = json.loads(response_text)
                        media_id = upload_response.get("media_id_string")
                        if not media_id:
                            logger.error(f"No media_id_string in response: {upload_response}")
                            raise Exception("No media ID returned from X")
                        logger.info(f"Successfully uploaded image to X. Media ID: {media_id}")
                        return media_id
                    except json.JSONDecodeError:
                        logger.error(f"Failed to parse media upload response: {response_text}")
                        raise Exception("Failed to parse media upload response")
                elif response.status == 403:
                    error_detail = "X API media upload permission denied. This usually means:"
                    error_detail += " 1. Your X app doesn't have media upload permissions"
                    error_detail += " 2. The image format is not supported"
                    error_detail += " 3. The image size is too large (max 5MB)"
                    logger.error(f"X media upload permission error: {error_detail}")
                    raise Exception(f"X media upload permission error: {error_detail}")
                else:
                    logger.error(f"X media upload failed: {response.status} - {response_text}")
                    raise Exception(f"X media upload failed: {response.status} - {response_text}")
    
    async def validate_token(self, access_token: str) -> bool:
        """Validate if X access token is still valid."""
        try:
            headers = {
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json"
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    f"{self.api_base_url}/users/me",
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(total=10)
                ) as response:
                    return response.status == 200
        except Exception as e:
            logger.warning(f"X token validation failed: {e}")
            return False
    
    def calculate_token_expiry(self, expires_in: int) -> datetime:
        """Calculate token expiry datetime."""
        return datetime.utcnow() + timedelta(seconds=expires_in)
