from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.responses import RedirectResponse
from typing import List, Optional
from bson import ObjectId
import logging
from datetime import datetime, timedelta

from database import get_database
from models import (
    FacebookConnection, FacebookAuthRequest, FacebookProfile, SocialConnectionStatus,
    SchedulePostRequest, SchedulePostResponse
)
from dependencies import get_current_user
from facebook_service import FacebookService
from facebook_scheduler import facebook_scheduler
from config import settings

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth/facebook", tags=["Facebook Authentication"])
facebook_service = FacebookService()

@router.get("/connect")
async def connect_facebook_account(current_user = Depends(get_current_user)):
    """Generate Facebook OAuth URL for user to connect their account."""
    try:
        user_id = current_user.id
        auth_url, state_data = facebook_service.generate_auth_url(user_id)
        
        return {"auth_url": auth_url, "state": state_data}
    except Exception as e:
        logger.error(f"Error generating Facebook auth URL: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate Facebook authorization URL"
        )

@router.get("/callback")
async def facebook_oauth_callback(
    code: str,
    state: str,
    request: Request
):
    """Handle Facebook OAuth callback and exchange code for tokens."""
    try:
        logger.info(f"[Facebook OAuth] Callback hit. state={state!r}")
        # Extract user_id from state parameter (format: "user_id:state")
        if ":" in state:
            user_id = state.split(":")[0]
            logger.info(f"[Facebook OAuth] Parsed user_id from state: {user_id}")
        else:
            logger.error("[Facebook OAuth] Invalid state parameter format")
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid state parameter format"
            )
        
        # Exchange code for tokens
        logger.info("[Facebook OAuth] Exchanging code for access token...")
        token_response = await facebook_service.exchange_code_for_token(code)
        logger.info(f"[Facebook OAuth] Token response: keys={list(token_response.keys())}")
        
        access_token = token_response["access_token"]
        expires_in = token_response.get("expires_in", 0)  # Facebook tokens may not have expiry
        
        # Get user profile
        logger.info("[Facebook OAuth] Fetching user profile...")
        profile_data = await facebook_service.get_user_profile(access_token)
        logger.info(f"[Facebook OAuth] Profile data received: id={profile_data.get('id')} name={profile_data.get('name')}")
        
        # Calculate token expiry
        token_expires_at = facebook_service.calculate_token_expiry(expires_in)
        logger.info(f"[Facebook OAuth] Calculated token_expires_at={token_expires_at}")
        
        # Persist connection
        from crud import FacebookCRUD
        logger.info("[Facebook OAuth] Upserting facebook_connections document...")
        existing_connection = await FacebookCRUD.get_user_connection(user_id)
        
        if existing_connection:
            await FacebookCRUD.update_connection_token(
                existing_connection.id,
                access_token,
                token_expires_at
            )
            connection_id = existing_connection.id
            logger.info(f"[Facebook OAuth] Updated existing connection id={connection_id}")
        else:
            facebook_connection = await FacebookCRUD.create_connection(
                user_id=user_id,
                facebook_user_id=profile_data.get("id"),
                access_token=access_token,
                token_expires_at=token_expires_at,
                profile_data=profile_data
            )
            connection_id = facebook_connection.id
            logger.info(f"[Facebook OAuth] Created new connection id={connection_id} for user_id={user_id}")
        
        # Redirect to frontend with success
        frontend_url = settings.frontend_url
        logger.info("[Facebook OAuth] Redirecting to frontend with success flag")
        return RedirectResponse(url=f"{frontend_url}/dashboard?facebook_connected=true")
        
    except Exception as e:
        logger.error(f"[Facebook OAuth] Error in callback: {str(e)}", exc_info=True)
        frontend_url = settings.frontend_url
        return RedirectResponse(url=f"{frontend_url}/dashboard?facebook_error=true&error_message={str(e)}")

@router.get("/connections")
async def get_facebook_connections(current_user = Depends(get_current_user)):
    """Get user's Facebook connections."""
    try:
        from crud import FacebookCRUD
        user_id = current_user.id
        
        connection = await FacebookCRUD.get_user_connection(user_id)
        connections = [connection] if connection else []
        
        return connections
    except Exception as e:
        logger.error(f"Error getting Facebook connections: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get Facebook connections"
        )

@router.delete("/connections/{connection_id}")
async def disconnect_facebook_account(
    connection_id: str,
    current_user = Depends(get_current_user)
):
    """Disconnect Facebook account."""
    try:
        from crud import FacebookCRUD
        user_id = current_user.id
        
        # Get the connection to verify ownership
        connection = await FacebookCRUD.get_connection_by_id(connection_id)
        if not connection or connection.user_id != user_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Facebook connection not found"
            )
        
        success = await FacebookCRUD.disconnect_user(user_id)
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Facebook connection not found"
            )
        
        return {"message": "Facebook account disconnected successfully"}
    except Exception as e:
        logger.error(f"Error disconnecting Facebook account: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to disconnect Facebook account"
        )

@router.post("/post/{content_id}")
async def post_to_facebook(
    content_id: str,
    current_user = Depends(get_current_user)
):
    """Post content to Facebook immediately."""
    try:
        from crud import ContentCRUD, FacebookCRUD
        db = get_database()
        user_id = current_user.id
        
        # Get content
        content_doc = await db.content.find_one({
            "_id": ObjectId(content_id),
            "user_id": user_id
        })
        
        if not content_doc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Content not found"
            )
        
        # Get Facebook connection
        facebook_connection = await FacebookCRUD.get_user_connection(user_id)
        if not facebook_connection:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No active Facebook connection found. Please connect your Facebook account first."
            )
        
        # Validate token
        is_valid = await facebook_service.validate_token(facebook_connection.access_token)
        if not is_valid:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Facebook access token is invalid or expired. Please reconnect your account."
            )
        
        # Post to Facebook page
        result = await facebook_service.post_content(
            access_token=facebook_connection.access_token,
            facebook_user_id=facebook_connection.facebook_user_id,
            content_text=content_doc["content_text"],
            hashtags=content_doc.get("hashtags", []),
            image_url=content_doc.get("image_url")
        )
        
        # Extract post ID and construct URL
        post_id = result.get('id', '')
        post_url = facebook_service._construct_facebook_url(post_id)
        
        return {
            "message": "Content posted to Facebook successfully",
            "post_id": post_id,
            "post_url": post_url
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error posting to Facebook: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to post to Facebook: {str(e)}"
        )

@router.post("/schedule/{content_id}")
async def schedule_facebook_post(
    content_id: str,
    schedule_request: SchedulePostRequest,
    current_user = Depends(get_current_user)
):
    """Schedule a Facebook post for later."""
    try:
        from crud import ContentCRUD
        db = get_database()
        user_id = current_user.id
        
        # Get content
        content_doc = await db.content.find_one({
            "_id": ObjectId(content_id),
            "user_id": user_id
        })
        
        if not content_doc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Content not found"
            )
        
        # Schedule the post
        scheduled_post_id = await facebook_scheduler.schedule_post(
            user_id=user_id,
            content_id=content_id,
            scheduled_time=schedule_request.scheduled_time,
            content_text=content_doc["content_text"],
            hashtags=content_doc.get("hashtags", []),
            image_url=content_doc.get("image_url")
        )
        
        return SchedulePostResponse(
            id=scheduled_post_id,
            content_id=content_id,
            scheduled_time=schedule_request.scheduled_time,
            status="pending",
            message="Facebook post scheduled successfully"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error scheduling Facebook post: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to schedule Facebook post: {str(e)}"
        )

@router.delete("/schedule/{scheduled_post_id}")
async def cancel_facebook_scheduled_post(
    scheduled_post_id: str,
    current_user = Depends(get_current_user)
):
    """Cancel a scheduled Facebook post."""
    try:
        user_id = current_user.id
        
        success = await facebook_scheduler.cancel_scheduled_post(scheduled_post_id, user_id)
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Scheduled post not found or cannot be cancelled"
            )
        
        return {"message": "Facebook scheduled post cancelled successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error cancelling Facebook scheduled post: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to cancel Facebook scheduled post: {str(e)}"
        )

@router.put("/schedule/{scheduled_post_id}")
async def reschedule_facebook_post(
    scheduled_post_id: str,
    schedule_request: SchedulePostRequest,
    current_user = Depends(get_current_user)
):
    """Reschedule a Facebook post to a new time."""
    try:
        user_id = current_user.id
        
        success = await facebook_scheduler.reschedule_post(
            scheduled_post_id, 
            user_id, 
            schedule_request.scheduled_time
        )
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Scheduled post not found or cannot be rescheduled"
            )
        
        return {"message": "Facebook post rescheduled successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error rescheduling Facebook post: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to reschedule Facebook post: {str(e)}"
        )
