from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.responses import RedirectResponse
from typing import List, Optional
from bson import ObjectId
import logging
from datetime import datetime, timedelta

from database import get_database
from models import (
    XConnection, XAuthRequest, XProfile, SocialConnectionStatus,
    SchedulePostRequest, SchedulePostResponse
)
from dependencies import get_current_user
from x_service import XService
from x_scheduler import x_scheduler
from config import settings
from sql_database import get_async_session
from sqlalchemy import select
import orm_models

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth/x", tags=["X Authentication"])
x_service = XService()

@router.get("/connect")
async def connect_x_account(current_user = Depends(get_current_user)):
    """Generate X OAuth URL for user to connect their account."""
    try:
        user_id = current_user.id
        auth_url, state_data, code_verifier = x_service.generate_auth_url(user_id)
        
        # For now, we'll use a simpler approach without storing state in database
        # The state parameter is embedded in the URL and will be validated by X
        return {"auth_url": auth_url, "state": state_data}
    except Exception as e:
        logger.error(f"Error generating X auth URL: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate X authorization URL"
        )

@router.get("/callback")
async def x_oauth_callback(
    code: str,
    state: str,
    request: Request
):
    """Handle X OAuth callback and exchange code for tokens."""
    try:
        # Extract user_id and code_verifier from state parameter (format: "user_id:state:code_verifier")
        if ":" in state and state.count(":") >= 2:
            parts = state.split(":")
            user_id = parts[0]
            code_verifier = parts[2]  # The code verifier is the third part
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid state parameter format"
            )
        
        # Exchange code for tokens
        token_response = await x_service.exchange_code_for_token(code, code_verifier)
        
        access_token = token_response["access_token"]
        refresh_token = token_response.get("refresh_token")
        expires_in = token_response.get("expires_in", 7200)  # Default 2 hours
        
        # Get user profile
        try:
            profile_data = await x_service.get_user_profile(access_token)
            logger.info(f"Successfully fetched X profile data: {profile_data}")
        except Exception as e:
            logger.error(f"Failed to fetch X profile data: {str(e)}")
            # Create minimal profile data if profile fetch fails
            profile_data = {
                "id": "unknown",
                "name": "X User",
                "username": "xuser"
            }
        
        # Calculate token expiry
        token_expires_at = x_service.calculate_token_expiry(expires_in)
        
        if settings.use_sql:
            Session = get_async_session()
            async with Session() as session:
                result = await session.execute(
                    select(orm_models.XConnectionORM).where(
                        orm_models.XConnectionORM.user_id == user_id,
                        orm_models.XConnectionORM.is_active == True,
                    )
                )
                row = result.scalar_one_or_none()
                if row:
                    row.access_token = access_token
                    row.refresh_token = refresh_token
                    row.token_expires_at = token_expires_at
                    row.profile_data = profile_data
                    row.is_active = True
                    await session.commit()
                    await session.refresh(row)
                    connection_id = str(row.id)
                else:
                    new_row = orm_models.XConnectionORM(
                        user_id=user_id,
                        x_user_id=profile_data.get("id"),
                        access_token=access_token,
                        refresh_token=refresh_token,
                        token_expires_at=token_expires_at,
                        profile_data=profile_data,
                        is_active=True,
                    )
                    session.add(new_row)
                    await session.commit()
                    await session.refresh(new_row)
                    connection_id = str(new_row.id)
        else:
            # MongoDB path
            db = get_database()
            existing_connection = await db.x_connections.find_one({
                "user_id": user_id,
                "is_active": True
            })
            if existing_connection:
                await db.x_connections.update_one(
                    {"_id": existing_connection["_id"]},
                    {
                        "$set": {
                            "access_token": access_token,
                            "refresh_token": refresh_token,
                            "token_expires_at": token_expires_at,
                            "profile_data": profile_data,
                            "updated_at": datetime.utcnow()
                        }
                    }
                )
                connection_id = str(existing_connection["_id"])
            else:
                connection_doc = {
                    "user_id": user_id,
                    "x_user_id": profile_data.get("id"),
                    "access_token": access_token,
                    "refresh_token": refresh_token,
                    "token_expires_at": token_expires_at,
                    "profile_data": profile_data,
                    "is_active": True,
                    "created_at": datetime.utcnow(),
                    "updated_at": datetime.utcnow()
                }
                result = await db.x_connections.insert_one(connection_doc)
                connection_id = str(result.inserted_id)
        
        # Redirect to frontend with success
        frontend_url = settings.frontend_url
        logger.info(f"X OAuth callback successful, redirecting to: {frontend_url}/dashboard?x_connected=true")
        return RedirectResponse(url=f"{frontend_url}/dashboard?x_connected=true")
        
    except Exception as e:
        logger.error(f"Error in X OAuth callback: {str(e)}")
        frontend_url = settings.frontend_url
        return RedirectResponse(url=f"{frontend_url}/dashboard?x_error=true&error_message={str(e)}")

@router.get("/connections")
async def get_x_connections(current_user = Depends(get_current_user)):
    """Get user's X connections."""
    try:
        db = get_database()
        user_id = current_user.id
        
        connections = []
        cursor = db.x_connections.find({
            "user_id": user_id,
            "is_active": True
        })
        
        async for doc in cursor:
            doc["id"] = str(doc["_id"])
            # Log the profile data for debugging
            logger.info(f"X connection profile data: {doc.get('profile_data', {})}")
            connections.append(XConnection(**doc))
        
        return connections
    except Exception as e:
        logger.error(f"Error getting X connections: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get X connections"
        )

@router.get("/debug-profile")
async def debug_x_profile(current_user = Depends(get_current_user)):
    """Debug endpoint to check X profile data."""
    try:
        db = get_database()
        user_id = current_user.id
        
        connection_doc = await db.x_connections.find_one({
            "user_id": user_id,
            "is_active": True
        })
        
        if not connection_doc:
            return {"error": "No active X connection found"}
        
        profile_data = connection_doc.get("profile_data", {})
        logger.info(f"Debug - X profile data: {profile_data}")
        
        return {
            "connection_id": str(connection_doc["_id"]),
            "profile_data": profile_data,
            "profile_image_url": profile_data.get("profile_image_url"),
            "profile_image_url_https": profile_data.get("profile_image_url_https"),
            "name": profile_data.get("name"),
            "username": profile_data.get("username")
        }
    except Exception as e:
        logger.error(f"Error debugging X profile: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to debug X profile: {str(e)}"
        )

@router.post("/refresh-profile")
async def refresh_x_profile(current_user = Depends(get_current_user)):
    """Refresh X profile data from API."""
    try:
        db = get_database()
        user_id = current_user.id
        
        connection_doc = await db.x_connections.find_one({
            "user_id": user_id,
            "is_active": True
        })
        
        if not connection_doc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No active X connection found"
            )
        
        # Get fresh profile data from X API
        access_token = connection_doc["access_token"]
        fresh_profile_data = await x_service.get_user_profile(access_token)
        
        # Update the connection with fresh profile data
        await db.x_connections.update_one(
            {"_id": connection_doc["_id"]},
            {
                "$set": {
                    "profile_data": fresh_profile_data,
                    "updated_at": datetime.utcnow()
                }
            }
        )
        
        logger.info(f"Refreshed X profile data: {fresh_profile_data}")
        
        return {
            "message": "Profile data refreshed successfully",
            "profile_data": fresh_profile_data
        }
    except Exception as e:
        logger.error(f"Error refreshing X profile: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to refresh X profile: {str(e)}"
        )

@router.delete("/connections/{connection_id}")
async def disconnect_x_account(
    connection_id: str,
    current_user = Depends(get_current_user)
):
    """Disconnect X account."""
    try:
        user_id = current_user.id
        logger.info(f"Attempting to disconnect X account for user {user_id} with connection_id {connection_id}")

        if settings.use_sql:
            try:
                cid = int(connection_id)
            except ValueError:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid connection id")
            Session = get_async_session()
            async with Session() as session:
                result = await session.execute(
                    select(orm_models.XConnectionORM).where(
                        orm_models.XConnectionORM.id == cid,
                        orm_models.XConnectionORM.user_id == user_id,
                    )
                )
                row = result.scalar_one_or_none()
                if not row:
                    logger.warning(f"X connection not found for user {user_id} with id {cid}")
                    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="X connection not found")
                row.is_active = False
                await session.commit()
                logger.info(f"Successfully disconnected X account for user {user_id}")
                return {"message": "X account disconnected successfully"}
        else:
            db = get_database()
            # First check if the connection exists
            existing_connection = await db.x_connections.find_one({
                "_id": ObjectId(connection_id),
                "user_id": user_id
            })
            if not existing_connection:
                logger.warning(f"X connection not found for user {user_id} with connection_id {connection_id}")
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="X connection not found"
                )
            result = await db.x_connections.update_one(
                {
                    "_id": ObjectId(connection_id),
                    "user_id": user_id
                },
                {
                    "$set": {
                        "is_active": False,
                        "updated_at": datetime.utcnow()
                    }
                }
            )
            if result.modified_count == 0:
                logger.error(f"Failed to update X connection for user {user_id} with connection_id {connection_id}")
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Failed to disconnect X account"
                )
            logger.info(f"Successfully disconnected X account for user {user_id}")
            return {"message": "X account disconnected successfully"}
    except Exception as e:
        logger.error(f"Error disconnecting X account: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to disconnect X account"
        )

@router.post("/post/{content_id}")
async def post_to_x(
    content_id: str,
    current_user = Depends(get_current_user)
):
    """Post content to X immediately."""
    try:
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
        
        # Get X connection
        x_connection = await db.x_connections.find_one({
            "user_id": user_id,
            "is_active": True
        })
        
        if not x_connection:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No active X connection found"
            )
        
        # Check if token is expired and refresh if needed
        if x_connection["token_expires_at"] <= datetime.utcnow():
            if x_connection.get("refresh_token"):
                try:
                    token_response = await x_service.refresh_token(x_connection["refresh_token"])
                    access_token = token_response["access_token"]
                    refresh_token = token_response.get("refresh_token", x_connection["refresh_token"])
                    expires_in = token_response.get("expires_in", 7200)
                    token_expires_at = x_service.calculate_token_expiry(expires_in)
                    
                    # Update connection with new tokens
                    await db.x_connections.update_one(
                        {"_id": x_connection["_id"]},
                        {
                            "$set": {
                                "access_token": access_token,
                                "refresh_token": refresh_token,
                                "token_expires_at": token_expires_at,
                                "updated_at": datetime.utcnow()
                            }
                        }
                    )
                except Exception as e:
                    logger.error(f"Failed to refresh X token: {str(e)}")
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="X access token expired and refresh failed"
                    )
            else:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="X access token expired"
                )
        else:
            access_token = x_connection["access_token"]
        
        # Post to X
        post_response = await x_service.post_content(
            access_token=access_token,
            content_text=content_doc["content_text"],
            image_url=content_doc.get("image_url")
        )
        
        # Extract post URL
        post_id = post_response.get("data", {}).get("id", "")
        post_url = f"https://twitter.com/i/status/{post_id}" if post_id else "https://twitter.com/"
        
        return {
            "message": "Content posted to X successfully",
            "post_url": post_url,
            "post_id": post_id
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error posting to X: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to post to X"
        )

@router.post("/schedule/{content_id}")
async def schedule_x_post(
    content_id: str,
    schedule_request: SchedulePostRequest,
    current_user = Depends(get_current_user)
):
    """Schedule a post to X."""
    try:
        db = get_database()
        user_id = current_user.id
        
        # Get X connection
        x_connection = await db.x_connections.find_one({
            "user_id": user_id,
            "is_active": True
        })
        
        if not x_connection:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No active X connection found"
            )
        
        # Schedule the post
        scheduled_post = await x_scheduler.schedule_post(
            content_id=content_id,
            user_id=user_id,
            scheduled_time=schedule_request.scheduled_time,
            x_connection_data={
                "access_token": x_connection["access_token"],
                "x_user_id": x_connection["x_user_id"]
            }
        )
        
        return SchedulePostResponse(
            id=scheduled_post.id,
            content_id=scheduled_post.content_id,
            scheduled_time=scheduled_post.scheduled_time,
            status=scheduled_post.status,
            message="Post scheduled successfully"
        )
        
    except Exception as e:
        logger.error(f"Error scheduling X post: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to schedule X post"
        )

@router.get("/scheduled-posts")
async def get_scheduled_x_posts(
    status: Optional[str] = None,
    current_user = Depends(get_current_user)
):
    """Get user's scheduled X posts."""
    try:
        user_id = current_user.id
        
        # Convert status string to enum if provided
        status_enum = None
        if status:
            from models import ScheduleStatus
            try:
                status_enum = ScheduleStatus(status)
            except ValueError:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid status value"
                )
        
        scheduled_posts = await x_scheduler.get_scheduled_posts(
            user_id=user_id,
            status=status_enum
        )
        
        return scheduled_posts
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting scheduled X posts: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get scheduled X posts"
        )

@router.delete("/scheduled-posts/{post_id}")
async def cancel_scheduled_x_post(
    post_id: str,
    current_user = Depends(get_current_user)
):
    """Cancel a scheduled X post."""
    try:
        user_id = current_user.id
        
        success = await x_scheduler.cancel_scheduled_post(post_id, user_id)
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Scheduled post not found or already processed"
            )
        
        return {"message": "Scheduled post cancelled successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error cancelling scheduled X post: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to cancel scheduled post"
        )

@router.get("/suggested-times")
async def get_suggested_x_times(
    timezone: str = "Asia/Kolkata",
    current_user = Depends(get_current_user)
):
    """Get suggested posting times for X."""
    try:
        suggested_times = await x_scheduler.get_next_suggested_times(timezone)
        return {"suggested_times": suggested_times}
    except Exception as e:
        logger.error(f"Error getting suggested X times: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get suggested posting times"
        )
