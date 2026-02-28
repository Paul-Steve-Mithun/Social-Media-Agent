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

class FacebookService:
    def __init__(self):
        if not settings.facebook_client_id or not settings.facebook_client_secret:
            logger.warning("Facebook OAuth credentials not configured")
            
        self.client_id = settings.facebook_client_id
        self.client_secret = settings.facebook_client_secret
        self.redirect_uri = settings.facebook_redirect_uri
        
        # Facebook OAuth endpoints
        self.auth_url = "https://www.facebook.com/v18.0/dialog/oauth"
        self.token_url = "https://graph.facebook.com/v18.0/oauth/access_token"
        self.api_base_url = "https://graph.facebook.com/v18.0"
        
        # Required scopes for posting content and getting user info
        # Note: user_posts permission is deprecated by Facebook
        self.scopes = ["public_profile", "email", "pages_manage_posts", "pages_read_engagement"]
        
    def _to_absolute_url(self, maybe_relative_url: Optional[str]) -> Optional[str]:
        """Convert local uploads path to absolute URL based on backend host.
        Returns the original string if it's already absolute or None is passed.
        """
        if not maybe_relative_url:
            return maybe_relative_url
        if maybe_relative_url.startswith(("http://", "https://")):
            return maybe_relative_url
        # Handle app-served uploads like "/uploads/..."
        if maybe_relative_url.startswith("/uploads/"):
            # For local development, we can't use localhost URLs with Facebook
            # Facebook requires publicly accessible URLs
            # For now, we'll skip the link parameter for local uploads
            logger.warning(f"Skipping local upload URL for Facebook: {maybe_relative_url}")
            return None
        return None

    def generate_auth_url(self, user_id: str) -> tuple[str, str]:
        """Generate Facebook authorization URL with state parameter."""
        if not self.client_id or not self.client_secret:
            raise ValueError("Facebook OAuth credentials not configured. Please set FACEBOOK_CLIENT_ID and FACEBOOK_CLIENT_SECRET environment variables.")
        
        # Generate a random state parameter for CSRF protection
        state = secrets.token_urlsafe(32)
        
        # Store the user_id in the state (you might want to encrypt this in production)
        state_data = f"{user_id}:{state}"
        
        params = {
            "response_type": "code",
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "state": state_data,
            "scope": ",".join(self.scopes)
        }
        
        auth_url = f"{self.auth_url}?{urllib.parse.urlencode(params)}"
        
        return auth_url, state_data
    
    async def exchange_code_for_token(self, code: str) -> Dict[str, Any]:
        """Exchange authorization code for access token."""
        if not self.client_secret:
            raise ValueError("Facebook client secret not configured")
        
        params = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "redirect_uri": self.redirect_uri,
            "code": code
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.get(
                self.token_url,
                params=params,
                timeout=aiohttp.ClientTimeout(total=30)
            ) as response:
                if response.status == 200:
                    token_data = await response.json()
                    return token_data
                else:
                    error_text = await response.text()
                    logger.error(f"Facebook token exchange failed: {response.status} - {error_text}")
                    raise Exception(f"Facebook token exchange failed: {response.status} - {error_text}")
    
    async def get_user_profile(self, access_token: str) -> Dict[str, Any]:
        """Get Facebook user profile information including profile picture."""
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }
        
        # Get user profile info
        profile_params = {
            "fields": "id,name,email,first_name,last_name,picture.type(large)",
            "access_token": access_token
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{self.api_base_url}/me",
                params=profile_params,
                timeout=aiohttp.ClientTimeout(total=30)
            ) as response:
                if response.status == 200:
                    profile_data = await response.json()
                    
                    # Extract profile picture URL if available
                    if 'picture' in profile_data and 'data' in profile_data['picture']:
                        profile_data['profile_picture_url'] = profile_data['picture']['data']['url']
                        # Also set 'picture' field for compatibility
                        profile_data['picture'] = profile_data['picture']['data']['url']
                    
                    # Ensure we have the expected field names for frontend compatibility
                    if 'first_name' in profile_data and 'last_name' in profile_data:
                        profile_data['localizedFirstName'] = profile_data['first_name']
                        profile_data['localizedLastName'] = profile_data['last_name']
                    
                    logger.info(f"Facebook profile data processed: {profile_data}")
                    return profile_data
                else:
                    error_text = await response.text()
                    logger.error(f"Failed to get Facebook profile: {response.status} - {error_text}")
                    raise Exception(f"Failed to get Facebook profile: {response.status} - {error_text}")
    
    async def get_user_pages(self, access_token: str) -> Dict[str, Any]:
        """Get Facebook pages that the user manages."""
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }
        
        # Get user pages
        pages_params = {
            "fields": "id,name,access_token,category,picture.type(large)",
            "access_token": access_token
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{self.api_base_url}/me/accounts",
                params=pages_params,
                timeout=aiohttp.ClientTimeout(total=30)
            ) as response:
                if response.status == 200:
                    pages_data = await response.json()
                    return pages_data
                else:
                    error_text = await response.text()
                    logger.error(f"Failed to get Facebook pages: {response.status} - {error_text}")
                    raise Exception(f"Failed to get Facebook pages: {response.status} - {error_text}")
    

    async def post_to_page(self, page_id: str, page_access_token: str, message: str, image_url: Optional[str] = None) -> Dict[str, Any]:
        """Post content to a Facebook page."""
        post_data = {
            "message": message,
            "access_token": page_access_token
        }
        
        # If we have an image, include it directly in the post
        if image_url:
            try:
                logger.info(f"Processing image for Facebook post: {image_url}")
                
                # Handle local file paths
                if image_url.startswith('/uploads/'):
                    # Convert to absolute path
                    backend_dir = os.path.dirname(__file__)
                    image_path = os.path.join(backend_dir, image_url.lstrip('/'))
                    logger.info(f"Reading local image file: {image_path}")
                    
                    if os.path.exists(image_path):
                        # Read the image file
                        with open(image_path, 'rb') as f:
                            image_data = f.read()
                        
                        # Create a multipart form data for the post
                        form_data = aiohttp.FormData()
                        form_data.add_field('message', message)
                        form_data.add_field('access_token', page_access_token)
                        form_data.add_field('source', image_data, filename=os.path.basename(image_path), content_type='image/jpeg')
                        
                        logger.info(f"Posting to Facebook page {page_id} with image and text")
                        
                        async with aiohttp.ClientSession() as session:
                            async with session.post(
                                f"{self.api_base_url}/{page_id}/photos",
                                data=form_data,
                                timeout=aiohttp.ClientTimeout(total=60)
                            ) as response:
                                if response.status == 200:
                                    result = await response.json()
                                    logger.info(f"Successfully posted image with text to Facebook page: {result}")
                                    return result
                                else:
                                    error_text = await response.text()
                                    logger.error(f"Failed to post image to Facebook: {response.status} - {error_text}")
                                    raise Exception(f"Failed to post image to Facebook: {response.status} - {error_text}")
                    else:
                        raise Exception(f"Image file not found: {image_path}")
                else:
                    # For absolute URLs, use the link approach
                    if image_url.startswith(("http://", "https://")):
                        post_data["link"] = image_url
                        logger.info(f"Added image link to Facebook post: {image_url}")
                    else:
                        raise Exception(f"Unsupported image URL format: {image_url}")
                
            except Exception as e:
                logger.warning(f"Failed to process image, posting text only: {e}")
                # Continue with text-only post if image processing fails
        
        # Post text-only content (or with link if image was a URL)
        logger.info(f"Posting to Facebook page {page_id} with data: {post_data}")
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{self.api_base_url}/{page_id}/feed",
                data=post_data,
                timeout=aiohttp.ClientTimeout(total=30)
            ) as response:
                if response.status == 200:
                    result = await response.json()
                    logger.info(f"Successfully posted to Facebook page: {result}")
                    return result
                else:
                    error_text = await response.text()
                    logger.error(f"Failed to post to Facebook: {response.status} - {error_text}")
                    raise Exception(f"Failed to post to Facebook: {response.status} - {error_text}")
    
    async def post_to_user_profile(self, access_token: str, message: str, image_url: Optional[str] = None) -> Dict[str, Any]:
        """Post content directly to the user's Facebook profile."""
        post_data = {
            "message": message,
            "access_token": access_token
        }
        
        # Only include link if it's an absolute URL. Facebook rejects local paths like /uploads/...
        absolute_image_url = self._to_absolute_url(image_url)
        if absolute_image_url:
            post_data["link"] = absolute_image_url
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{self.api_base_url}/me/feed",
                data=post_data,
                timeout=aiohttp.ClientTimeout(total=30)
            ) as response:
                if response.status == 200:
                    result = await response.json()
                    return result
                else:
                    error_text = await response.text()
                    logger.error(f"Failed to post to Facebook user profile: {response.status} - {error_text}")
                    raise Exception(f"Failed to post to Facebook user profile: {response.status} - {error_text}")

    async def post_content(self, access_token: str, facebook_user_id: str, content_text: str, hashtags: list = None, image_url: str = None) -> Dict[str, Any]:
        """Post content to Facebook pages (Facebook no longer allows posting to user profiles)."""
        try:
            # Prepare the post content
            message = content_text
            if hashtags:
                hashtag_text = " ".join([f"#{tag}" for tag in hashtags])
                message = f"{content_text}\n\n{hashtag_text}"
            
            # Facebook no longer allows posting to user profiles via API
            # We must post to pages that the user manages
            logger.info("Posting to Facebook page")
            
            # Get user's Facebook pages
            pages_data = await self.get_user_pages(access_token)
            
            if not pages_data or 'data' not in pages_data or not pages_data['data']:
                raise Exception("No Facebook pages found. Please ensure you have pages with posting permissions. Facebook no longer allows posting directly to user profiles.")
            
            # For now, post to the first available page
            # In the future, you could add logic to select specific pages
            page = pages_data['data'][0]
            page_id = page['id']
            page_access_token = page['access_token']
            
            # Post to Facebook page (now with image support)
            result = await self.post_to_page(
                page_id=page_id,
                page_access_token=page_access_token,
                message=message,
                image_url=image_url
            )
            
            return result
            
        except Exception as e:
            logger.error(f"Failed to post content to Facebook: {e}")
            raise
    
    async def validate_token(self, access_token: str) -> bool:
        """Validate if the Facebook access token is still valid."""
        try:
            # Try to get user profile with the token
            await self.get_user_profile(access_token)
            return True
        except Exception as e:
            logger.warning(f"Facebook token validation failed: {e}")
            return False
    
    def _construct_facebook_url(self, post_id: str) -> str:
        """Construct Facebook post URL from post ID."""
        if post_id:
            # For user profile posts, the post ID format is typically: {user_id}_{post_id}
            # We can construct the URL to point to the user's profile with the post
            return f"https://www.facebook.com/{post_id}"
        else:
            return "https://www.facebook.com/"
    
    def calculate_token_expiry(self, expires_in: int) -> datetime:
        """Calculate when the access token expires."""
        from models import get_ist_now
        
        # Facebook tokens typically don't expire for user access tokens
        # But we'll set a reasonable expiry time for security
        if expires_in == 0:
            # If no expiry provided, set to 60 days from now
            return get_ist_now() + timedelta(days=60)
        else:
            return get_ist_now() + timedelta(seconds=expires_in)
