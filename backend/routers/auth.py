from fastapi import APIRouter, HTTPException, status, Depends, Request
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.responses import RedirectResponse
from models import UserCreate, User, Token, GoogleAuthRequest, LinkedInAuthRequest, SocialConnectionStatus
from crud import UserCRUD, LinkedInCRUD
from auth import create_access_token, verify_token
from dependencies import get_current_user
from linkedin_service import LinkedInService
import httpx
from config import settings
import json
import logging
from typing import List

router = APIRouter(prefix="/auth", tags=["authentication"])

@router.post("/register", response_model=User)
async def register(user: UserCreate):
    """Register a new user (local service)."""
    try:
        created = await UserCRUD.create_user(user)
        return created
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))
    except NotImplementedError as nie:
        raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail=str(nie))
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Registration failed: {str(e)}")

@router.post("/login", response_model=Token)
async def login(form_data: OAuth2PasswordRequestForm = Depends()):
    """Login with email/password and return JWT."""
    try:
        user = await UserCRUD.authenticate_user(form_data.username, form_data.password)
        if not user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
        token = create_access_token({"sub": user.email, "email": user.email, "id": user.id, "username": user.name})
        return {"access_token": token, "token_type": "bearer"}
    except NotImplementedError as nie:
        raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail=str(nie))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Login failed: {str(e)}")

@router.post("/google", response_model=Token)
async def google_auth(google_request: GoogleAuthRequest):
    """Google OAuth - disabled here (managed by global users service)."""
    raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail="Google auth is managed by the global users service")

@router.get("/me", response_model=User)
async def get_current_user_info(current_user: User = Depends(get_current_user)):
    """Get current user information from JWT only."""
    return current_user

@router.post("/refresh", response_model=Token)
async def refresh_token(current_user: User = Depends(get_current_user)):
    """Refresh access token."""
    access_token = create_access_token(data={"sub": current_user.email})
    return {"access_token": access_token, "token_type": "bearer"}

# LinkedIn OAuth endpoints
@router.get("/linkedin/connect")
async def linkedin_connect(current_user: User = Depends(get_current_user)):
    """Initiate LinkedIn OAuth flow."""
    try:
        linkedin_service = LinkedInService()
        auth_url, state = linkedin_service.generate_auth_url(current_user.id)
        
        return {
            "auth_url": auth_url,
            "state": state,
            "message": "Redirect user to auth_url to complete LinkedIn connection"
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate LinkedIn auth URL: {str(e)}"
        )

@router.get("/linkedin/callback")
async def linkedin_callback(request: Request, code: str = None, state: str = None, error: str = None):
    """Handle LinkedIn OAuth callback."""
    if error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"LinkedIn OAuth error: {error}"
        )
    
    if not code or not state:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing authorization code or state parameter"
        )
    
    try:
        # Extract user_id from state (no DB lookup; trust auth layer)
        state_parts = state.split(":")
        if len(state_parts) != 2:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid state parameter"
            )
        user_id = state_parts[0]
        
        linkedin_service = LinkedInService()
        
        # Exchange code for token
        token_response = await linkedin_service.exchange_code_for_token(code)
        access_token = token_response.get("access_token")
        expires_in = token_response.get("expires_in", 5184000)  # Default 60 days
        
        if not access_token:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to obtain access token from LinkedIn"
            )
        
        # Get user profile from LinkedIn
        try:
            profile_data = await linkedin_service.get_user_profile(access_token)
            linkedin_user_id = profile_data.get("id") or profile_data.get("sub")
            
            if not linkedin_user_id:
                # If we can't get user ID from profile, we'll use a placeholder
                # and fetch it when needed for posting
                linkedin_user_id = "placeholder"
                profile_data = {"message": "Profile access limited with current scope"}
        except Exception as e:
            # If profile fetch fails, we can still proceed with just posting capability
            logger = logging.getLogger(__name__)
            logger.warning(f"Failed to fetch LinkedIn profile: {e}")
            linkedin_user_id = "placeholder"
            profile_data = {"message": "Profile access limited with current scope"}
        
        # Calculate token expiry
        token_expires_at = linkedin_service.calculate_token_expiry(expires_in)
        
        # Save connection to database
        await LinkedInCRUD.create_connection(
            user_id=user_id,
            linkedin_user_id=linkedin_user_id,
            access_token=access_token,
            token_expires_at=token_expires_at,
            profile_data=profile_data
        )
        
        # Redirect to frontend success page
        return RedirectResponse(
            url=f"{settings.frontend_url}/dashboard?linkedin_connected=true",
            status_code=status.HTTP_302_FOUND
        )
        
    except HTTPException:
        raise
    except Exception as e:
        # Redirect to frontend error page
        return RedirectResponse(
            url=f"{settings.frontend_url}/dashboard?linkedin_error=true&error_message={str(e)}",
            status_code=status.HTTP_302_FOUND
        )

@router.delete("/linkedin/disconnect")
async def linkedin_disconnect(current_user: User = Depends(get_current_user)):
    """Disconnect LinkedIn account."""
    try:
        success = await LinkedInCRUD.disconnect_user(current_user.id)
        if success:
            return {"message": "LinkedIn account disconnected successfully"}
        else:
            return {"message": "No LinkedIn connection found to disconnect"}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to disconnect LinkedIn: {str(e)}"
        )

@router.get("/social-connections", response_model=List[SocialConnectionStatus])
async def get_social_connections(current_user: User = Depends(get_current_user)):
    """Get all social media connections for the current user."""
    try:
        logger = logging.getLogger(__name__)
        logger.info(f"Getting social connections for user: {current_user.id}")
        connections = await LinkedInCRUD.get_user_social_connections(current_user.id)
        logger.info(f"Found {len(connections)} social connections")
        return connections
    except Exception as e:
        logger = logging.getLogger(__name__)
        logger.error(f"Failed to get social connections for user {current_user.id}: {str(e)}")
        import traceback
        logger.error(f"Full traceback: {traceback.format_exc()}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get social connections: {str(e)}"
        )
