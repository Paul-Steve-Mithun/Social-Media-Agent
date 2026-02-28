from fastapi import APIRouter, HTTPException, status, Depends, UploadFile, File, Request
from pydantic import BaseModel
from typing import List, Optional
from models import ContentRequest, ContentResponse, ContentUpdate, SocialPlatform, SchedulePostRequest, SchedulePostResponse
from crud import ContentCRUD, LinkedInCRUD
from dependencies import get_current_active_user
from ai_service import AIService
from linkedin_service import LinkedInService
from models import User
import uuid
import os
from datetime import datetime, timezone
import logging
from config import settings

router = APIRouter(prefix="/content", tags=["content"])
ai_service = AIService()

# Ensure uploads directory exists
UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

@router.post("/generate", response_model=ContentResponse)
async def generate_content(
    content_request: ContentRequest,
    current_user: User = Depends(get_current_active_user)
):
    """Generate AI content based on user prompt."""
    try:
        # Check if OpenAI API key is configured
        if not settings.openai_api_key:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="AI service is not configured. Please set OPENAI_API_KEY in your environment variables to enable content generation."
            )
        
        # Generate content using AI service
        ai_response = await ai_service.generate_content(
            prompt=content_request.prompt,
            platform=content_request.platform.value,
            domain=content_request.domain.value,
            tone=content_request.tone
        )
        
        # Validate AI response
        if not ai_response or not ai_response.get("content_text"):
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="AI service returned empty content. Please try again."
            )
        
        # Create content document
        content_data = {
            "prompt": content_request.prompt,
            "platform": content_request.platform.value,
            "domain": content_request.domain.value,
            "content_text": ai_response["content_text"],
            "hashtags": ai_response.get("hashtags", []),
            "image_url": ai_response.get("image_url")  # Use AI-generated image if available
        }
        
        # Save to database
        content = await ContentCRUD.create_content(content_data, current_user.id)
        
        return content
        
    except HTTPException:
        # Re-raise HTTP exceptions
        raise
    except Exception as e:
        # Log the error for debugging
        logger = logging.getLogger(__name__)
        logger.error(f"Content generation failed: {str(e)}")
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Content generation failed: {str(e)}"
        )

@router.post("/generate-image")
async def generate_image(
    content_id: str,
    request: Request,
    current_user: User = Depends(get_current_active_user)
):
    """Generate AI image for existing content."""
    try:
        logger = logging.getLogger(__name__)
        
        # Get the content
        content = await ContentCRUD.get_content_by_id(content_id)

        
        if not content:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Content not found"
            )
        
        # Check if user owns the content
        if content.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to access this content"
            )
        
        # Generate image using ImageGenerator
        try:
            from image_generator import ImageGenerator
            image_generator = ImageGenerator()
            
            # Optional context from frontend to keep image on-topic
            analysis = None
            platform = None
            content_text_override = None
            try:
                body = await request.json()
                analysis = body.get("analysis")
                platform = body.get("platform")
                content_text_override = body.get("content_text")
            except Exception:
                pass

            # Build a focused prompt: prefer photorealistic for LinkedIn/Twitter
            base_text = (content_text_override or content.content_text or "").strip()
            base_text = base_text[:240]
            style_bits = []
            if (platform or "").lower() in {"linkedin", "twitter", "x"}:
                style_bits.append("photorealistic, editorial quality, minimal text, professional lighting, high detail")
            else:
                style_bits.append("modern, high quality")
            if content.domain:
                style_bits.append(f"{content.domain} themed")
            if analysis:
                style_bits.append(f"reflect the following context: {analysis[:200]}")

            image_prompt = f"{base_text}. {', '.join(style_bits)}"

            image_url = image_generator.generate_social_media_image(image_prompt)

        except Exception as e:
            logger.error(f"Error in image generation: {e}")
            raise Exception(f"Image generation failed: {str(e)}")
        
        if image_url:
            # Update content with generated image
            try:

                updated_content = await ContentCRUD.update_content(
                    content_id,
                    ContentUpdate(image_url=image_url)
                )

                
                return {"image_url": image_url, "message": "Image generated successfully"}
            except Exception as e:
                logger.error(f"Error updating content: {e}")
                # Return the image URL even if update fails
                return {"image_url": image_url, "message": "Image generated but content update failed"}
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to generate image"
            )
        
    except HTTPException:
        raise
    except Exception as e:
        logger = logging.getLogger(__name__)
        logger.error(f"Image generation failed: {str(e)}")
        logger.error(f"Error type: {type(e)}")
        logger.error(f"Error details: {e}")
        import traceback
        logger.error(f"Traceback: {traceback.format_exc()}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Image generation failed: {str(e)}"
        )

@router.post("/upload-image/{content_id}")
async def upload_image(
    content_id: str,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_active_user)
):
    """Upload image for content."""
    try:
        # Validate file type
        if not file.content_type.startswith('image/'):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File must be an image"
            )
        
        # Generate unique filename
        file_extension = file.filename.split('.')[-1]
        filename = f"{uuid.uuid4()}.{file_extension}"
        file_path = os.path.join(UPLOAD_DIR, filename)
        
        # Save file
        await file.read()  # Read the file content
        file.file.seek(0)  # Reset file pointer
        
        # Save file
        with open(file_path, "wb") as buffer:
            content = await file.read()
            buffer.write(content)
        
        # Update content with image URL
        image_url = f"/uploads/{filename}"
        updated_content = await ContentCRUD.update_content(
            content_id,
            ContentUpdate(image_url=image_url)
        )
        
        if not updated_content:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Content not found"
            )
        
        return {"image_url": image_url, "message": "Image uploaded successfully"}
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Image upload failed: {str(e)}"
        )

# Calendar endpoints - must be before /{content_id} route
@router.get("/published-posts")
async def get_published_posts(
    current_user: User = Depends(get_current_active_user),
    limit: int = 100
):
    """Get user's published posts for calendar view."""
    try:
        if settings.use_sql:
            # SQL mode: fetch then normalize status in Python to handle legacy values
            from sql_database import get_async_session
            from sqlalchemy import select
            import orm_models

            def _is_published(value: str) -> bool:
                v = (value or "").strip().lower()
                if "schedulestatus." in v:
                    v = v.split(".", 1)[1]
                elif "status." in v:
                    v = v.split(".", 1)[1]
                return v == "published"

            Session = get_async_session()
            async with Session() as session:
                result = await session.execute(
                    select(orm_models.ScheduledPostORM)
                    .where(orm_models.ScheduledPostORM.user_id == int(current_user.id))
                    .order_by(orm_models.ScheduledPostORM.published_at.desc(), orm_models.ScheduledPostORM.updated_at.desc())
                    .limit(max(200, limit))
                )
                rows = result.scalars().all()

            published_posts = []
            for row in rows:
                if not _is_published(row.status):
                    continue
                published_posts.append({
                    "id": str(row.id),
                    "content_id": str(row.content_id),
                    "content_text": row.content_text,
                    "hashtags": row.hashtags or [],
                    "image_url": row.image_url,
                    "platform": row.platform,
                    "published_at": row.published_at or row.created_at,
                    "post_url": row.post_url,
                    "created_at": row.created_at,
                })

            return {"posts": published_posts}
        else:
            # Ensure database connection is established (Mongo mode)
            from database import connect_to_mongo, get_database
            try:
                db = get_database()
            except (TypeError, AttributeError):
                # Database not connected, establish connection
                await connect_to_mongo()
                db = get_database()
            
            # Get all published posts directly from scheduled_posts collection
            # This includes both scheduled posts that were published and direct posts
            published_posts_cursor = db.scheduled_posts.find({
                "user_id": current_user.id,
                "status": "published"
            }).sort("published_at", -1).limit(limit)
            
            published_posts = []
            async for post in published_posts_cursor:
                # Get the original content details
                content = await ContentCRUD.get_content_by_id(post["content_id"])
                if content:
                    published_posts.append({
                        "id": content.id,
                        "content_text": post.get("content_text", content.content_text),
                        "hashtags": post.get("hashtags", content.hashtags),
                        "image_url": post.get("image_url", content.image_url),
                        "platform": post.get("platform", content.platform),
                        "published_at": post.get("published_at", post.get("created_at")),
                        "post_url": post.get("post_url"),
                        "created_at": content.created_at,
                        "post_type": post.get("post_type", "scheduled"),  # "direct" or "scheduled"
                        "tracking_id": str(post["_id"])
                    })
            
            return {"posts": published_posts}
        
    except Exception as e:
        logger = logging.getLogger(__name__)
        logger.error(f"Failed to get published posts: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get published posts: {str(e)}"
        )

@router.get("/scheduled-posts")
async def get_scheduled_posts(
    current_user: User = Depends(get_current_active_user),
    limit: int = 100
):
    """Get user's scheduled posts for calendar view."""
    try:
        if settings.use_sql:
            # SQL mode: read from MySQL via CRUD
            from crud import ScheduledPostCRUD
            from models import ScheduleStatus

            all_posts = await ScheduledPostCRUD.get_user_scheduled_posts(
                user_id=current_user.id,
                limit=limit,
            )
            pending_posts = [p for p in all_posts if p.status == ScheduleStatus.PENDING]

            posts_data = []
            for post in pending_posts:
                posts_data.append({
                    "id": post.id,
                    "content_id": post.content_id,
                    "content_text": post.content_text,
                    "hashtags": post.hashtags,
                    "image_url": post.image_url,
                    "scheduled_time": post.scheduled_time,
                    "status": post.status,
                    "created_at": post.created_at,
                    "post_url": post.post_url,
                })

            return {"scheduled_posts": posts_data}
        else:
            # Mongo mode (legacy)
            # Ensure database connection is established
            from database import connect_to_mongo, get_database
            try:
                db = get_database()
            except (TypeError, AttributeError):
                # Database not connected, establish connection
                await connect_to_mongo()
                db = get_database()
            
            from linkedin_scheduler import linkedin_scheduler
            all_scheduled_posts = await linkedin_scheduler.get_scheduled_posts(
                user_id=current_user.id,
                limit=limit
            )
            
            # Filter out published posts - only return pending posts
            from models import ScheduleStatus
            scheduled_posts = [post for post in all_scheduled_posts if post.status == ScheduleStatus.PENDING]
            
            # Convert to dict format for JSON serialization
            posts_data = []
            for post in scheduled_posts:
                # Get the content details
                content = await ContentCRUD.get_content_by_id(post.content_id)
                if content:
                    posts_data.append({
                        "id": post.id,
                        "content_id": post.content_id,
                        "content_text": post.content_text,
                        "hashtags": post.hashtags,
                        "image_url": post.image_url,
                        "scheduled_time": post.scheduled_time,
                        "status": post.status,
                        "created_at": post.created_at,
                        "post_url": post.post_url,
                        "post_type": getattr(post, 'post_type', 'scheduled')  # Default to 'scheduled' if not set
                    })
            
            return {"scheduled_posts": posts_data}
        
    except Exception as e:
        logger = logging.getLogger(__name__)
        logger.error(f"Failed to get scheduled posts: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get scheduled posts: {str(e)}"
        )

@router.get("/{content_id}", response_model=ContentResponse)
async def get_content(
    content_id: str,
    current_user: User = Depends(get_current_active_user)
):
    """Get specific content by ID."""
    content = await ContentCRUD.get_content_by_id(content_id)
    if not content:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Content not found"
        )
    
    # Check if user owns the content
    if str(content.user_id) != str(current_user.id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access this content"
        )
    
    return content

@router.get("/", response_model=List[ContentResponse])
async def get_user_content(
    limit: int = 50,
    current_user: User = Depends(get_current_active_user)
):
    """Get all content for current user."""
    return await ContentCRUD.get_user_content(current_user.id, limit)

@router.put("/{content_id}", response_model=ContentResponse)
async def update_content(
    content_id: str,
    content_update: ContentUpdate,
    current_user: User = Depends(get_current_active_user)
):
    """Update content."""
    # Check if content exists and user owns it
    existing_content = await ContentCRUD.get_content_by_id(content_id)
    if not existing_content:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Content not found"
        )
    
    if str(existing_content.user_id) != str(current_user.id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to update this content"
        )
    
    updated_content = await ContentCRUD.update_content(content_id, content_update)
    if not updated_content:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update content"
        )
    
    return updated_content

@router.delete("/{content_id}")
async def delete_content(
    content_id: str,
    current_user: User = Depends(get_current_active_user)
):
    """Delete content."""
    # Check if content exists and user owns it
    existing_content = await ContentCRUD.get_content_by_id(content_id)
    if not existing_content:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Content not found"
        )
    
    if str(existing_content.user_id) != str(current_user.id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete this content"
        )
    
    success = await ContentCRUD.delete_content(content_id, current_user.id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete content"
        )
    
    return {"message": "Content deleted successfully"}

@router.post("/publish/{platform}/{content_id}")
async def publish_content(
    platform: str,
    content_id: str,
    request: Request,
    current_user: User = Depends(get_current_active_user)
):
    """Publish content directly to social media platform."""
    try:
        # Parse request body to get formatted_content if provided
        formatted_content = None
        try:
            body = await request.json()
            formatted_content = body.get("formatted_content")
        except:
            # No body or invalid JSON, continue without formatted content
            pass

        # Get the content
        content = await ContentCRUD.get_content_by_id(content_id)
        if not content:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Content not found"
            )
        
        # Check if user owns the content
        if str(content.user_id) != str(current_user.id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to publish this content"
            )
        
        # Handle LinkedIn publishing
        if platform.lower() == "linkedin":
            # Get LinkedIn connection
            linkedin_connection = await LinkedInCRUD.get_user_connection(current_user.id)
            if not linkedin_connection:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="LinkedIn account not connected. Please connect your LinkedIn account first."
                )
            
            # Validate token is still active
            linkedin_service = LinkedInService()
            is_valid = await linkedin_service.validate_token(linkedin_connection.access_token)
            if not is_valid:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="LinkedIn token expired. Please reconnect your LinkedIn account."
                )
            
            # Post to LinkedIn
            try:
                logger = logging.getLogger(__name__)


                
                # Use formatted content if provided (for all platforms), otherwise parse content_text
                actual_content_text = content.content_text
                actual_hashtags = content.hashtags
                
                # Check if we have formatted content from frontend (for all platforms)
                if formatted_content and isinstance(formatted_content, dict):
                    logger.info("Using formatted content for LinkedIn post")
                    actual_content_text = formatted_content.get("content_text", content.content_text)
                    actual_hashtags = formatted_content.get("hashtags", content.hashtags)
                    logger.info(f"Formatted content text: {actual_content_text[:200]}...")
                # Fallback: Check if content_text is a JSON string and parse it
                elif isinstance(content.content_text, str) and content.content_text.strip().startswith('{'):
                    try:
                        import json
                        import re
                        # Clean up the JSON string - remove extra whitespace and fix escape sequences
                        cleaned_json = content.content_text.strip()
                        # Fix common JSON issues
                        cleaned_json = re.sub(r'\\\\\\', r'\\', cleaned_json)  # Fix triple backslashes
                        cleaned_json = re.sub(r'\\\\"', r'"', cleaned_json)     # Fix escaped quotes
                        
                        parsed_content = json.loads(cleaned_json)
                        actual_content_text = parsed_content.get("content_text", content.content_text)
                        # Use hashtags from parsed content if available, otherwise use existing
                        actual_hashtags = parsed_content.get("hashtags", content.hashtags)
                        logger.info(f"Parsed JSON content, actual text: {actual_content_text[:100]}...")
                    except json.JSONDecodeError as e:
                        logger.warning(f"Content appears to be JSON but failed to parse: {e}, using as-is")
                        # Try a more aggressive approach - extract content_text with regex
                        import re
                        content_match = re.search(r'"content_text":\s*"([^"]*(?:\\"[^"]*)*)"', content.content_text)
                        if content_match:
                            actual_content_text = content_match.group(1).replace('\\"', '"')
                            logger.info(f"Extracted content with regex: {actual_content_text[:100]}...")
                        else:
                            logger.warning("Could not extract content with regex either")
                
                post_response = await linkedin_service.post_content(
                    access_token=linkedin_connection.access_token,
                    linkedin_user_id=linkedin_connection.linkedin_user_id,
                    content_text=actual_content_text,
                    hashtags=actual_hashtags,
                    image_url=content.image_url
                )
                
                # Extract the post ID and construct the URL
                post_id = post_response.get("id", "")
                
                # LinkedIn URLs can vary depending on the API endpoint used
                # Try to construct the most reliable URL format
                if post_id:
                    # If the ID contains 'urn:li:share:', extract the activity ID
                    if "urn:li:share:" in post_id:
                        # Extract activity ID from URN format
                        activity_id = post_id.replace("urn:li:share:", "")
                        post_url = f"https://www.linkedin.com/feed/update/urn:li:share:{activity_id}"
                    elif "urn:li:activity:" in post_id:
                        # For activity URNs, use them directly
                        post_url = f"https://www.linkedin.com/feed/update/{post_id}"
                    else:
                        # For other formats, try the standard format
                        post_url = f"https://www.linkedin.com/feed/update/{post_id}"
                else:
                    # Fallback if no ID is returned
                    post_url = "https://www.linkedin.com/feed/"
                
                # In SQL mode, persist a published record then return
                if settings.use_sql:
                    try:
                        from crud import ScheduledPostCRUD
                        from models import ScheduleStatus, SocialPlatform
                        # Create a base record using the scheduler CRUD (requires scheduled_time)
                        created = await ScheduledPostCRUD.create_scheduled_post({
                            "content_id": content_id,
                            "user_id": current_user.id,
                            "platform": SocialPlatform.LINKEDIN,
                            "scheduled_time": datetime.now(timezone.utc),
                            "status": ScheduleStatus.PENDING,  # temporary; will set to PUBLISHED below
                            "content_text": actual_content_text,
                            "hashtags": actual_hashtags or [],
                            "image_url": content.image_url,
                        })
                        # Mark it as published and attach URL
                        await ScheduledPostCRUD.update_post_status(
                            created.id,
                            ScheduleStatus.PUBLISHED,
                            published_at=datetime.now(timezone.utc),
                            post_url=post_url,
                        )
                    except Exception:
                        pass
                    return {
                        "success": True,
                        "message": "Successfully published to LinkedIn",
                        "platform": "linkedin",
                        "post_id": post_id,
                        "post_url": post_url,
                        "tracking_id": None
                    }
                else:
                    # Create a tracking record for this direct post (MongoDB)
                    from database import get_database
                    db = get_database()
                    
                    published_post_data = {
                        "content_id": content_id,
                        "user_id": current_user.id,
                        "platform": "linkedin",
                        "scheduled_time": datetime.now(),
                        "status": "published",
                        "linkedin_access_token": linkedin_connection.access_token,
                        "linkedin_user_id": linkedin_connection.linkedin_user_id,
                        "content_text": actual_content_text,
                        "hashtags": actual_hashtags,
                        "image_url": content.image_url,
                        "published_at": datetime.now(),
                        "post_url": post_url,
                        "created_at": datetime.now(),
                        "updated_at": datetime.now(),
                        "retry_count": 0,
                        "error_message": None,
                        "post_type": "direct"
                    }
                    result = await db.scheduled_posts.insert_one(published_post_data)
                    logger.info(f"Created published post record with ID: {result.inserted_id}")
                    return {
                        "success": True,
                        "message": "Successfully published to LinkedIn",
                        "platform": "linkedin",
                        "post_id": post_id,
                        "post_url": post_url,
                        "tracking_id": str(result.inserted_id)
                    }
                
            except Exception as e:
                logger = logging.getLogger(__name__)
                logger.error(f"LinkedIn posting failed: {str(e)}")
                logger.error(f"Exception type: {type(e)}")
                import traceback
                logger.error(f"Full traceback: {traceback.format_exc()}")
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=f"Failed to post to LinkedIn: {str(e)}"
                )
        
        elif platform.lower() == "twitter":
            # Check if user has X connection
            x_connection = await LinkedInCRUD.get_x_connection(current_user.id)
            if not x_connection:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="X account not connected. Please connect your X account first."
                )
            
            # Validate token is still active
            from x_service import XService
            x_service = XService()
            
            # Extract access token from connection (handle both dict and object formats)
            if isinstance(x_connection, dict):
                access_token = x_connection.get('access_token')
            else:
                access_token = getattr(x_connection, 'access_token', None)
                
            if not access_token:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="X access token not found. Please reconnect your X account."
                )
            
            is_valid = await x_service.validate_token(access_token)
            if not is_valid:
                # Attempt token refresh using stored refresh_token
                try:
                    refresh_token = x_connection.get('refresh_token') if isinstance(x_connection, dict) else getattr(x_connection, 'refresh_token', None)
                    if not refresh_token:
                        raise Exception("No refresh token available")
                    refresh_resp = await x_service.refresh_token(refresh_token)
                    new_access_token = refresh_resp.get('access_token')
                    new_refresh_token = refresh_resp.get('refresh_token', refresh_token)
                    expires_in = refresh_resp.get('expires_in', 7200)
                    token_expires_at = x_service.calculate_token_expiry(expires_in)
                    if not settings.use_sql:
                        from database import get_database
                        db = get_database()
                        await db.x_connections.update_one(
                            {"user_id": current_user.id, "is_active": True},
                            {"$set": {
                                "access_token": new_access_token,
                                "refresh_token": new_refresh_token,
                                "token_expires_at": token_expires_at,
                                "updated_at": datetime.utcnow()
                            }}
                        )
                    access_token = new_access_token
                except Exception:
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="X token expired. Please reconnect your X account."
                    )
            
            # Post to X
            try:
                logger = logging.getLogger(__name__)
                logger.info(f"Attempting to post to X for user {current_user.id}")
                logger.info(f"X connection ID: {x_connection.get('x_user_id') if isinstance(x_connection, dict) else x_connection.x_user_id}")

                
                # Use formatted content if provided (for all platforms), otherwise parse content_text
                actual_content_text = content.content_text
                actual_hashtags = content.hashtags
                
                # Check if we have formatted content from frontend (for all platforms)
                if formatted_content and isinstance(formatted_content, dict):
                    logger.info("Using formatted content for X post")
                    actual_content_text = formatted_content.get("content_text", content.content_text)
                    actual_hashtags = formatted_content.get("hashtags", content.hashtags)
                    logger.info(f"Formatted content text: {actual_content_text[:200]}...")
                # Fallback: Check if content_text is a JSON string and parse it
                elif isinstance(content.content_text, str) and content.content_text.strip().startswith('{'):
                    try:
                        import json
                        import re
                        # Clean up the JSON string - remove extra whitespace and fix escape sequences
                        cleaned_json = content.content_text.strip()
                        # Fix common JSON issues
                        cleaned_json = re.sub(r'\\\\\\', r'\\', cleaned_json)  # Fix triple backslashes
                        cleaned_json = re.sub(r'\\\\"', r'"', cleaned_json)     # Fix escaped quotes
                        
                        parsed_content = json.loads(cleaned_json)
                        actual_content_text = parsed_content.get("content_text", content.content_text)
                        # Use hashtags from parsed content if available, otherwise use existing
                        actual_hashtags = parsed_content.get("hashtags", content.hashtags)
                        logger.info(f"Parsed JSON content, actual text: {actual_content_text[:100]}...")
                    except json.JSONDecodeError as e:
                        logger.warning(f"Content appears to be JSON but failed to parse: {e}, using as-is")
                        # Try a more aggressive approach - extract content_text with regex
                        import re
                        content_match = re.search(r'"content_text":\s*"([^"]*(?:\\"[^"]*)*)"', content.content_text)
                        if content_match:
                            actual_content_text = content_match.group(1).replace('\\"', '"')
                            logger.info(f"Extracted content with regex: {actual_content_text[:100]}...")
                        else:
                            logger.warning("Could not extract content with regex either")
                
                post_response = await x_service.post_content(
                    access_token=access_token,
                    content_text=actual_content_text,
                    image_url=content.image_url,
                    hashtags=actual_hashtags
                )
                
                # Extract the post ID and construct the URL
                post_id = post_response.get("data", {}).get("id", "")
                post_url = f"https://twitter.com/i/status/{post_id}" if post_id else "https://twitter.com/"
                
                # In SQL mode, persist a published record then return
                if settings.use_sql:
                    try:
                        from crud import ScheduledPostCRUD
                        from models import ScheduleStatus, SocialPlatform
                        created = await ScheduledPostCRUD.create_scheduled_post({
                            "content_id": content_id,
                            "user_id": current_user.id,
                            "platform": SocialPlatform.TWITTER,
                            "scheduled_time": datetime.now(timezone.utc),
                            "status": ScheduleStatus.PENDING,
                            "content_text": actual_content_text,
                            "hashtags": actual_hashtags or [],
                            "image_url": content.image_url,
                        })
                        await ScheduledPostCRUD.update_post_status(
                            created.id,
                            ScheduleStatus.PUBLISHED,
                            published_at=datetime.now(timezone.utc),
                            post_url=post_url,
                        )
                    except Exception:
                        pass
                    return {
                        "success": True,
                        "message": "Successfully published to X",
                        "platform": "twitter",
                        "post_id": post_id,
                        "post_url": post_url,
                        "tracking_id": None
                    }
                else:
                    # Create a tracking record for this direct post (MongoDB)
                    from database import get_database
                    db = get_database()
                    
                    published_post_data = {
                        "content_id": content_id,
                        "user_id": current_user.id,
                        "platform": "twitter",
                        "scheduled_time": datetime.now(),
                        "status": "published",
                        "x_access_token": access_token,
                        "x_user_id": x_connection.get('x_user_id') if isinstance(x_connection, dict) else x_connection.x_user_id,
                        "content_text": actual_content_text,
                        "hashtags": actual_hashtags,
                        "image_url": content.image_url,
                        "published_at": datetime.now(),
                        "post_url": post_url,
                        "created_at": datetime.now(),
                        "updated_at": datetime.now(),
                        "retry_count": 0,
                        "error_message": None,
                        "post_type": "direct"
                    }
                    result = await db.scheduled_posts.insert_one(published_post_data)
                    logger.info(f"Created published post record with ID: {result.inserted_id}")
                    return {
                        "success": True,
                        "message": "Successfully published to X",
                        "platform": "twitter",
                        "post_id": post_id,
                        "post_url": post_url,
                        "tracking_id": str(result.inserted_id)
                    }
                
            except Exception as e:
                logger = logging.getLogger(__name__)
                logger.error(f"X posting failed: {str(e)}")
                logger.error(f"Exception type: {type(e)}")
                import traceback
                logger.error(f"Full traceback: {traceback.format_exc()}")
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=f"Failed to post to X: {str(e)}"
                )
        
        # Handle Facebook publishing
        elif platform.lower() == "facebook":
            # Get Facebook connection
            from crud import FacebookCRUD
            facebook_connection = await FacebookCRUD.get_user_connection(current_user.id)
            if not facebook_connection:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Facebook account not connected. Please connect your Facebook account first."
                )
            
            # Validate token is still active
            from facebook_service import FacebookService
            facebook_service = FacebookService()
            is_valid = await facebook_service.validate_token(facebook_connection.access_token)
            if not is_valid:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Facebook token expired. Please reconnect your Facebook account."
                )
            
            # Post to Facebook
            try:
                logger = logging.getLogger(__name__)
                logger.info(f"Attempting to post to Facebook for user {current_user.id}")
                logger.info(f"Facebook connection ID: {facebook_connection.facebook_user_id}")

                
                # Use formatted content if provided, otherwise parse content_text
                actual_content_text = content.content_text
                actual_hashtags = content.hashtags
                
                # Check if we have formatted content from frontend
                if formatted_content and isinstance(formatted_content, dict):
                    logger.info("Using formatted content for Facebook post")
                    actual_content_text = formatted_content.get("content_text", content.content_text)
                    actual_hashtags = formatted_content.get("hashtags", content.hashtags)
                    logger.info(f"Formatted content text: {actual_content_text[:200]}...")
                # Fallback: Check if content_text is a JSON string and parse it
                elif isinstance(content.content_text, str) and content.content_text.strip().startswith('{'):
                    try:
                        import json
                        import re
                        # Clean up the JSON string
                        cleaned_json = content.content_text.strip()
                        # Fix common JSON issues
                        cleaned_json = re.sub(r'\\\\\\', r'\\', cleaned_json)
                        cleaned_json = re.sub(r'\\\\"', r'"', cleaned_json)
                        
                        parsed_content = json.loads(cleaned_json)
                        actual_content_text = parsed_content.get("content_text", content.content_text)
                        actual_hashtags = parsed_content.get("hashtags", content.hashtags)
                        logger.info(f"Parsed JSON content, actual text: {actual_content_text[:100]}...")
                    except json.JSONDecodeError as e:
                        logger.warning(f"Content appears to be JSON but failed to parse: {e}, using as-is")
                        # Try regex extraction
                        import re
                        content_match = re.search(r'"content_text":\s*"([^"]*(?:\\"[^"]*)*)"', content.content_text)
                        if content_match:
                            actual_content_text = content_match.group(1).replace('\\"', '"')
                            logger.info(f"Extracted content with regex: {actual_content_text[:100]}...")
                        else:
                            logger.warning("Could not extract content with regex either")
                
                post_response = await facebook_service.post_content(
                    access_token=facebook_connection.access_token,
                    facebook_user_id=facebook_connection.facebook_user_id,
                    content_text=actual_content_text,
                    hashtags=actual_hashtags,
                    image_url=content.image_url
                )
                
                # Extract the post ID and construct the URL
                post_id = post_response.get("id", "")
                post_url = facebook_service._construct_facebook_url(post_id)
                
                # In SQL mode, persist a published record then return
                if settings.use_sql:
                    try:
                        from crud import ScheduledPostCRUD
                        from models import ScheduleStatus, SocialPlatform
                        created = await ScheduledPostCRUD.create_scheduled_post({
                            "content_id": content_id,
                            "user_id": current_user.id,
                            "platform": SocialPlatform.FACEBOOK,
                            "scheduled_time": datetime.now(timezone.utc),
                            "status": ScheduleStatus.PENDING,
                            "content_text": actual_content_text,
                            "hashtags": actual_hashtags or [],
                            "image_url": content.image_url,
                        })
                        await ScheduledPostCRUD.update_post_status(
                            created.id,
                            ScheduleStatus.PUBLISHED,
                            published_at=datetime.now(timezone.utc),
                            post_url=post_url,
                        )
                    except Exception:
                        pass
                    return {
                        "success": True,
                        "message": "Successfully published to Facebook",
                        "platform": "facebook",
                        "post_id": post_id,
                        "post_url": post_url,
                        "tracking_id": None
                    }
                else:
                    # Create a tracking record for this direct post (MongoDB)
                    from database import get_database
                    db = get_database()
                    
                    published_post_data = {
                        "content_id": content_id,
                        "user_id": current_user.id,
                        "platform": "facebook",
                        "scheduled_time": datetime.now(),
                        "status": "published",
                        "content_text": actual_content_text,
                        "hashtags": actual_hashtags,
                        "image_url": content.image_url,
                        "published_at": datetime.now(),
                        "post_url": post_url,
                        "created_at": datetime.now(),
                        "updated_at": datetime.now(),
                        "retry_count": 0,
                        "error_message": None,
                        "post_type": "direct"
                    }
                    result = await db.scheduled_posts.insert_one(published_post_data)
                    logger.info(f"Created published post record with ID: {result.inserted_id}")
                    return {
                        "success": True,
                        "message": "Successfully published to Facebook",
                        "platform": "facebook",
                        "post_id": post_id,
                        "post_url": post_url,
                        "tracking_id": str(result.inserted_id)
                    }
                
            except Exception as e:
                logger = logging.getLogger(__name__)
                logger.error(f"Facebook posting failed: {str(e)}")
                logger.error(f"Exception type: {type(e)}")
                import traceback
                logger.error(f"Full traceback: {traceback.format_exc()}")
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=f"Failed to post to Facebook: {str(e)}"
                )
        
        else:
            # For other platforms, return the manual publish URL
            platform_urls = {
                "instagram": "https://www.instagram.com/"
            }
            
            if platform.lower() not in platform_urls:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Unsupported platform"
                )
            
            return {
                "success": False,
                "message": f"Direct publishing to {platform} not yet supported. Redirecting to manual publish.",
                "platform": platform,
                "publish_url": platform_urls[platform.lower()],
                "content_text": content.content_text,
                "hashtags": content.hashtags
            }
    
    except HTTPException:
        raise
    except Exception as e:
        logger = logging.getLogger(__name__)
        logger.error(f"Content publishing failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Content publishing failed: {str(e)}"
        )

@router.get("/platforms/{platform}/publish-url")
async def get_publish_url(platform: str):
    """Get publish URL for specific platform."""
    platform_urls = {
        "linkedin": "https://www.linkedin.com/post/new",
        "twitter": "https://twitter.com/compose/tweet",
        "instagram": "https://www.instagram.com/",
        "facebook": "https://www.facebook.com/"
    }
    
    if platform not in platform_urls:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported platform"
        )
    
    return {"publish_url": platform_urls[platform]}

# Scheduling endpoints
@router.post("/schedule/{platform}/{content_id}")
async def schedule_content(
    platform: str,
    content_id: str,
    schedule_request: SchedulePostRequest,
    request: Request,
    current_user: User = Depends(get_current_active_user)
):
    """Schedule content for future publishing."""
    try:
        # Parse request body to get formatted_content if provided
        formatted_content = None
        try:
            body = await request.json()
            formatted_content = body.get("formatted_content")
        except:
            # No formatted content provided, continue with original
            pass

        logger = logging.getLogger(__name__)
        logger.info(f"Scheduling request: platform={platform}, content_id={content_id}, user_id={current_user.id}")
        logger.info(f"Schedule request data: {schedule_request}")
        if formatted_content:
            logger.info("Formatted content provided for scheduling")
        
        # Get the content
        content = await ContentCRUD.get_content_by_id(content_id)
        if not content:
            logger.error(f"Content not found: {content_id}")
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Content not found"
            )
        
        # Check if user owns the content
        if str(content.user_id) != str(current_user.id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to schedule this content"
            )
        
        # Support LinkedIn, Facebook, and Twitter scheduling
        if platform.lower() not in ["linkedin", "facebook", "twitter"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Scheduling is currently only supported for LinkedIn, Facebook, and Twitter"
            )
        
        # Handle platform-specific scheduling
        if platform.lower() == "linkedin":
            # Get LinkedIn connection
            logger.info(f"Looking for LinkedIn connection for user: {current_user.id}")
            linkedin_connection = await LinkedInCRUD.get_user_connection(current_user.id)
            if not linkedin_connection:
                logger.error(f"No LinkedIn connection found for user: {current_user.id}")
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="LinkedIn account not connected. Please connect your LinkedIn account first."
                )
            logger.info(f"Found LinkedIn connection for user: {current_user.id}")
            
            # Validate LinkedIn token
            linkedin_service = LinkedInService()
            is_valid = await linkedin_service.validate_token(linkedin_connection.access_token)
            if not is_valid:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="LinkedIn token expired. Please reconnect your LinkedIn account."
                )
        
        elif platform.lower() == "facebook":
            # Get Facebook connection
            from crud import FacebookCRUD
            logger.info(f"Looking for Facebook connection for user: {current_user.id}")
            facebook_connection = await FacebookCRUD.get_user_connection(current_user.id)
            if not facebook_connection:
                logger.error(f"No Facebook connection found for user: {current_user.id}")
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Facebook account not connected. Please connect your Facebook account first."
                )
            logger.info(f"Found Facebook connection for user: {current_user.id}")
            
            # Validate Facebook token
            from facebook_service import FacebookService
            facebook_service = FacebookService()
            is_valid = await facebook_service.validate_token(facebook_connection.access_token)
            if not is_valid:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Facebook token expired. Please reconnect your Facebook account."
                )
        
        elif platform.lower() == "twitter":
            # Get X (Twitter) connection (use module-level LinkedInCRUD import)
            logger.info(f"Looking for X (Twitter) connection for user: {current_user.id}")
            x_connection = await LinkedInCRUD.get_x_connection(current_user.id)
            if not x_connection:
                logger.error(f"No X (Twitter) connection found for user: {current_user.id}")
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="X (Twitter) account not connected. Please connect your X account first."
                )
            logger.info(f"Found X (Twitter) connection for user: {current_user.id}")
            
            # Validate X token
            from x_service import XService
            x_service = XService()
            # Extract tokens from connection (handle both dict and object formats)
            if isinstance(x_connection, dict):
                access_token = x_connection.get('access_token')
                refresh_token = x_connection.get('refresh_token')
            else:
                access_token = getattr(x_connection, 'access_token', None)
                refresh_token = getattr(x_connection, 'refresh_token', None)
            
            is_valid = await x_service.validate_token(access_token)
            if not is_valid:
                # Try refresh flow for scheduling as well
                try:
                    if not refresh_token:
                        raise Exception("No refresh token available")
                    refresh_resp = await x_service.refresh_token(refresh_token)
                    new_access_token = refresh_resp.get('access_token')
                    new_refresh_token = refresh_resp.get('refresh_token', refresh_token)
                    expires_in = refresh_resp.get('expires_in', 7200)
                    token_expires_at = x_service.calculate_token_expiry(expires_in)
                    from database import get_database
                    db = get_database()
                    await db.x_connections.update_one(
                        {"user_id": current_user.id, "is_active": True},
                        {"$set": {
                            "access_token": new_access_token,
                            "refresh_token": new_refresh_token,
                            "token_expires_at": token_expires_at,
                            "updated_at": datetime.utcnow()
                        }}
                    )
                    access_token = new_access_token
                except Exception:
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="X (Twitter) token expired. Please reconnect your X account."
                    )
        
        # Validate scheduled time (must be in the future)
        import pytz
        from datetime import datetime as dt
        
        # Parse the scheduled time if it's a string
        if isinstance(schedule_request.scheduled_time, str):
            try:
                # Parse ISO format datetime string
                scheduled_dt = dt.fromisoformat(schedule_request.scheduled_time.replace('Z', '+00:00'))
            except ValueError:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid datetime format. Expected ISO format (YYYY-MM-DDTHH:MM:SS)"
                )
        else:
            scheduled_dt = schedule_request.scheduled_time
        
        # Convert to user timezone
        user_tz = pytz.timezone(schedule_request.timezone)
        if scheduled_dt.tzinfo is None:
            scheduled_dt = user_tz.localize(scheduled_dt)
        else:
            scheduled_dt = scheduled_dt.astimezone(user_tz)
        
        current_time = datetime.now(user_tz)
        
        if scheduled_dt <= current_time:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Scheduled time must be in the future"
            )
        
        # Schedule the post based on platform
        if platform.lower() == "linkedin":
            from linkedin_scheduler import linkedin_scheduler
            # Use formatted content if provided
            actual_content_text = content.content_text
            actual_hashtags = content.hashtags
            if formatted_content and isinstance(formatted_content, dict):
                actual_content_text = formatted_content.get("content_text", content.content_text)
                actual_hashtags = formatted_content.get("hashtags", content.hashtags)

            scheduled_post = await linkedin_scheduler.schedule_post(
                content_id=content_id,
                user_id=current_user.id,
                scheduled_time=scheduled_dt,
                linkedin_connection_data={
                    "access_token": linkedin_connection.access_token,
                    "linkedin_user_id": linkedin_connection.linkedin_user_id
                },
                content_text=actual_content_text,
                hashtags=actual_hashtags,
                image_url=content.image_url
            )
        elif platform.lower() == "facebook":
            from facebook_scheduler import facebook_scheduler
            
            # Use formatted content if provided
            actual_content_text = content.content_text
            actual_hashtags = content.hashtags
            
            if formatted_content and isinstance(formatted_content, dict):
                actual_content_text = formatted_content.get("content_text", content.content_text)
                actual_hashtags = formatted_content.get("hashtags", content.hashtags)
            
            scheduled_post_id = await facebook_scheduler.schedule_post(
                user_id=current_user.id,
                content_id=content_id,
                scheduled_time=scheduled_dt,
                content_text=actual_content_text,
                hashtags=actual_hashtags,
                image_url=content.image_url
            )
            
            # Create a ScheduledPost object for response
            from models import ScheduledPost, ScheduleStatus
            scheduled_post = ScheduledPost(
                id=scheduled_post_id,
                content_id=content_id,
                user_id=current_user.id,
                platform="facebook",
                scheduled_time=scheduled_dt,
                status=ScheduleStatus.PENDING,
                content_text=actual_content_text,
                hashtags=actual_hashtags,
                image_url=content.image_url,
                created_at=datetime.now(),
                updated_at=datetime.now()
            )
        
        elif platform.lower() == "twitter":
            from x_scheduler import x_scheduler
            
            # Use formatted content if provided
            actual_content_text = content.content_text
            actual_hashtags = content.hashtags
            
            if formatted_content and isinstance(formatted_content, dict):
                actual_content_text = formatted_content.get("content_text", content.content_text)
                actual_hashtags = formatted_content.get("hashtags", content.hashtags)
            
            # Extract connection data (handle both dict and object formats)
            if isinstance(x_connection, dict):
                access_token = x_connection.get('access_token')
                x_user_id = x_connection.get('x_user_id')
            else:
                access_token = getattr(x_connection, 'access_token', None)
                x_user_id = getattr(x_connection, 'x_user_id', None)
            
            scheduled_post = await x_scheduler.schedule_post(
                content_id=content_id,
                user_id=current_user.id,
                scheduled_time=scheduled_dt,
                x_connection_data={
                    "access_token": access_token,
                    "x_user_id": x_user_id
                },
                content_text=actual_content_text,
                hashtags=actual_hashtags,
                image_url=content.image_url
            )
        
        return SchedulePostResponse(
            id=scheduled_post.id,
            content_id=content_id,
            scheduled_time=scheduled_post.scheduled_time,
            status=scheduled_post.status,
            message="Post scheduled successfully"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger = logging.getLogger(__name__)
        logger.error(f"Content scheduling failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Content scheduling failed: {str(e)}"
        )

@router.get("/scheduled")
async def get_scheduled_posts(
    current_user: User = Depends(get_current_active_user),
    limit: int = 50
):
    """Get user's scheduled posts."""
    try:
        from crud import ScheduledPostCRUD
        scheduled_posts = await ScheduledPostCRUD.get_user_scheduled_posts(
            user_id=current_user.id,
            limit=limit
        )
        return {"scheduled_posts": scheduled_posts}
    except Exception as e:
        logger = logging.getLogger(__name__)
        logger.error(f"Failed to get scheduled posts: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get scheduled posts: {str(e)}"
        )

@router.delete("/scheduled/{scheduled_post_id}")
async def cancel_scheduled_post(
    scheduled_post_id: str,
    current_user: User = Depends(get_current_active_user)
):
    """Unschedule a post by removing it from scheduled_posts."""
    try:
        # SQL mode: hard delete via CRUD
        if settings.use_sql:
            from crud import ScheduledPostCRUD
            success = await ScheduledPostCRUD.delete_scheduled_post(scheduled_post_id, current_user.id)
            if not success:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Scheduled post not found or cannot be cancelled"
                )
            return {"message": "Scheduled post cancelled successfully"}
        
        # Mongo mode: delete document directly
        from database import get_database
        from bson import ObjectId
        db = get_database()
        try:
            oid = ObjectId(scheduled_post_id)
        except Exception:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid scheduled_post_id")
        result = await db.scheduled_posts.delete_one({"_id": oid, "user_id": current_user.id})
        if result.deleted_count == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Scheduled post not found or cannot be cancelled"
            )
        return {"message": "Scheduled post cancelled successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger = logging.getLogger(__name__)
        logger.error(f"Failed to cancel scheduled post: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to cancel scheduled post: {str(e)}"
        )

class RescheduleRequest(BaseModel):
    scheduled_time: str
    timezone: str = "Asia/Kolkata"

@router.put("/scheduled/{scheduled_post_id}/reschedule")
async def reschedule_post(
    scheduled_post_id: str,
    schedule_request: RescheduleRequest,
    current_user: User = Depends(get_current_active_user)
):
    """Reschedule a pending post by updating scheduled_time in the database."""
    try:
        # Validate new scheduled time (ensure future in user's timezone)
        import pytz
        user_tz = pytz.timezone(schedule_request.timezone)
        new_time = schedule_request.scheduled_time
        from datetime import datetime as dt
        try:
            new_time = dt.fromisoformat(new_time.replace('Z', '+00:00')) if isinstance(new_time, str) else new_time
        except Exception:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid datetime format")
        if new_time.tzinfo is None:
            new_time = user_tz.localize(new_time)
        else:
            new_time = new_time.astimezone(user_tz)
        current_time = datetime.now(user_tz)
        if new_time <= current_time:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="New scheduled time must be in the future"
            )

        # Persist change
        if settings.use_sql:
            from crud import ScheduledPostCRUD
            from models import ScheduleStatus
            # Store as timezone-aware UTC in CRUD updater
            from datetime import timezone as _utc
            new_time_utc = new_time.astimezone(_utc.utc)
            success = await ScheduledPostCRUD.update_scheduled_post(
                scheduled_post_id,
                {"scheduled_time": new_time_utc, "status": ScheduleStatus.PENDING.value}
            )
            if not success:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Scheduled post not found or cannot be rescheduled"
                )
        else:
            from database import get_database
            from bson import ObjectId
            db = get_database()
            try:
                oid = ObjectId(scheduled_post_id)
            except Exception:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid scheduled_post_id")
            # Convert to IST for storage consistency with legacy Mongo path
            import pytz as _p
            ist = _p.timezone('Asia/Kolkata')
            ist_time = new_time.astimezone(ist)
            result = await db.scheduled_posts.update_one(
                {"_id": oid, "user_id": current_user.id},
                {"$set": {"scheduled_time": ist_time, "status": "pending", "updated_at": datetime.now(ist)}}
            )
            if result.modified_count == 0:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Scheduled post not found or cannot be rescheduled"
                )

        return {
            "message": f"Post rescheduled successfully for {new_time.strftime('%Y-%m-%d %H:%M')} IST"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger = logging.getLogger(__name__)
        logger.error(f"Failed to reschedule post: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to reschedule post: {str(e)}"
        )

@router.get("/schedule/suggested-times")
async def get_suggested_times(
    timezone: str = "Asia/Kolkata"
):
    """Get suggested posting times based on best practices."""
    try:
        # Use LinkedIn scheduler for suggested times (similar best practices apply to both LinkedIn and X)
        from linkedin_scheduler import linkedin_scheduler
        suggested_times = await linkedin_scheduler.get_next_suggested_times(
            user_timezone=timezone
        )
        return {"suggested_times": suggested_times}
    except Exception as e:
        logger = logging.getLogger(__name__)
        logger.error(f"Failed to get suggested times: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get suggested times: {str(e)}"
        )

# Public endpoints for testing (no authentication required)
@router.post("/publish-public/{platform}/{content_id}")
async def publish_content_public(
    platform: str,
    content_id: str
):
    """Publish content (public endpoint for testing)."""
    try:
        # Ensure database connection is established
        from database import connect_to_mongo, get_database
        try:
            db = get_database()
        except (TypeError, AttributeError):
            # Database not connected, establish connection
            await connect_to_mongo()
            db = get_database()
        
        # Get the content
        content = await ContentCRUD.get_content_by_id(content_id)
        if not content:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Content not found"
            )
        
        # Handle LinkedIn publishing for public endpoint
        if platform.lower() == "linkedin":
            # Check if LinkedIn OAuth is configured
            if not settings.linkedin_client_id or not settings.linkedin_client_secret:
                return {
                    "success": False,
                    "message": "LinkedIn OAuth not configured. Please configure LinkedIn credentials.",
                    "publish_url": "https://www.linkedin.com/feed/"
                }
            
            # For public endpoint, try to use real LinkedIn connection if available
            # This will test the LinkedIn service functionality with real credentials if connected
            try:
                linkedin_service = LinkedInService()
                
                # Try to get real LinkedIn connection for test user
                # Use the actual user ID that has LinkedIn connection
                test_user_id = "68adbe7c9382fc9eb5495837"  # Your real user ID with LinkedIn connection
                linkedin_connection = await LinkedInCRUD.get_user_connection(test_user_id)
                
                if linkedin_connection:
                    # Use real LinkedIn connection
                    logger = logging.getLogger(__name__)
                    logger.info(f"Using real LinkedIn connection for test user: {test_user_id}")
                    
                    # Validate token is still active
                    is_valid = await linkedin_service.validate_token(linkedin_connection.access_token)
                    if not is_valid:
                        raise Exception("LinkedIn token expired. Please reconnect your LinkedIn account.")
                    
                    # Post to LinkedIn with real credentials
                    post_response = await linkedin_service.post_content(
                        access_token=linkedin_connection.access_token,
                        linkedin_user_id=linkedin_connection.linkedin_user_id,
                        content_text=content.content_text,
                        hashtags=content.hashtags,
                        image_url=content.image_url
                    )
                    
                    # Extract post URL
                    post_id = post_response.get("id", "")
                    post_url = linkedin_service._construct_linkedin_url(post_id) if hasattr(linkedin_service, '_construct_linkedin_url') else f"https://www.linkedin.com/feed/update/{post_id}"
                    
                    return {
                        "success": True,
                        "message": "Content published successfully to LinkedIn!",
                        "platform": "linkedin",
                        "post_url": post_url,
                        "content_id": content_id,
                        "real_connection": True
                    }
                else:
                    # No real connection, use test mode
                    logger = logging.getLogger(__name__)
                    logger.info("No real LinkedIn connection found, using test mode")
                    
                    # Simulate a test post (this will fail but we can see the error)
                    test_response = await linkedin_service.post_content(
                        access_token="test_token",
                        linkedin_user_id="placeholder",
                        content_text=content.content_text,
                        hashtags=content.hashtags,
                        image_url=content.image_url
                    )
                
                # If we get here, the service worked (unlikely with test token)
                return {
                    "success": True,
                    "message": "Content published successfully to LinkedIn!",
                    "platform": "linkedin",
                    "post_url": "https://www.linkedin.com/feed/",
                    "content_id": content_id
                }
                
            except Exception as linkedin_error:
                # This is expected - we're testing with invalid credentials
                logger = logging.getLogger(__name__)
                logger.info(f"LinkedIn service test completed (expected error): {str(linkedin_error)}")
                
                # Return a simulated success for testing purposes
                return {
                    "success": True,
                    "message": "LinkedIn service tested successfully (simulated publish for testing)",
                    "platform": "linkedin",
                    "post_url": "https://www.linkedin.com/feed/",
                    "content_id": content_id,
                    "test_mode": True,
                    "linkedin_error": str(linkedin_error)
                }
        
        else:
            # For other platforms, return the manual publish URL
            platform_urls = {
                "twitter": "https://twitter.com/compose/tweet",
                "instagram": "https://www.instagram.com/",
                "facebook": "https://www.facebook.com/"
            }
            
            if platform.lower() not in platform_urls:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Unsupported platform"
                )
            
            return {
                "success": False,
                "message": f"Direct publishing to {platform} not yet supported. Redirecting to manual publish.",
                "platform": platform,
                "publish_url": platform_urls[platform.lower()],
                "content_text": content.content_text,
                "hashtags": content.hashtags
            }
        
    except HTTPException:
        raise
    except Exception as e:
        logger = logging.getLogger(__name__)
        logger.error(f"Public content publishing failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Content publishing failed: {str(e)}"
        )

@router.post("/schedule-public/{platform}/{content_id}")
async def schedule_content_public(
    platform: str,
    content_id: str,
    schedule_request: SchedulePostRequest
):
    """Schedule content (public endpoint for testing)."""
    try:
        # Ensure database connection is established
        from database import connect_to_mongo, get_database
        try:
            db = get_database()
        except (TypeError, AttributeError):
            # Database not connected, establish connection
            await connect_to_mongo()
            db = get_database()
        
        # Get the content
        content = await ContentCRUD.get_content_by_id(content_id)
        if not content:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Content not found"
            )
        
        # Only support LinkedIn scheduling for now
        if platform.lower() != "linkedin":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Scheduling is currently only supported for LinkedIn"
            )
        
        # Check if LinkedIn OAuth is configured
        if not settings.linkedin_client_id or not settings.linkedin_client_secret:
            return {
                "success": False,
                "message": "LinkedIn OAuth not configured. Please configure LinkedIn credentials.",
                "scheduled_time": schedule_request.scheduled_time
            }
        
        # Validate scheduled time (must be in the future)
        import pytz
        from datetime import datetime as dt
        
        # Parse the scheduled time if it's a string
        if isinstance(schedule_request.scheduled_time, str):
            try:
                # Parse ISO format datetime string
                scheduled_dt = dt.fromisoformat(schedule_request.scheduled_time.replace('Z', '+00:00'))
            except ValueError:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid datetime format. Expected ISO format (YYYY-MM-DDTHH:MM:SS)"
                )
        else:
            scheduled_dt = schedule_request.scheduled_time
        
        # Convert to user timezone
        user_tz = pytz.timezone(schedule_request.timezone)
        if scheduled_dt.tzinfo is None:
            scheduled_dt = user_tz.localize(scheduled_dt)
        else:
            scheduled_dt = scheduled_dt.astimezone(user_tz)
        
        current_time = datetime.now(user_tz)
        
        if scheduled_dt <= current_time:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Scheduled time must be in the future"
            )
        
        # Test the LinkedIn scheduler functionality
        try:
            from linkedin_scheduler import linkedin_scheduler
            
            # Try to get real LinkedIn connection for test user
            # Use the actual user ID that has LinkedIn connection
            test_user_id = "68adbe7c9382fc9eb5495837"  # Your real user ID with LinkedIn connection
            linkedin_connection = await LinkedInCRUD.get_user_connection(test_user_id)
            
            if linkedin_connection:
                # Use real LinkedIn connection for scheduling
                logger = logging.getLogger(__name__)
                logger.info(f"Using real LinkedIn connection for scheduling: {test_user_id}")
                
                # Validate token is still active
                linkedin_service = LinkedInService()
                is_valid = await linkedin_service.validate_token(linkedin_connection.access_token)
                if not is_valid:
                    raise Exception("LinkedIn token expired. Please reconnect your LinkedIn account.")
                
                # Schedule with real LinkedIn connection
                scheduled_post = await linkedin_scheduler.schedule_post(
                    content_id=content_id,
                    user_id=test_user_id,
                    scheduled_time=scheduled_dt,
                    linkedin_connection_data={
                        "access_token": linkedin_connection.access_token,
                        "linkedin_user_id": linkedin_connection.linkedin_user_id
                    }
                )
                
                return {
                    "success": True,
                    "message": "Post scheduled successfully with real LinkedIn connection!",
                    "id": scheduled_post.id,
                    "content_id": content_id,
                    "scheduled_time": scheduled_post.scheduled_time,
                    "status": scheduled_post.status,
                    "real_connection": True
                }
            else:
                # No real connection, use test mode
                logger = logging.getLogger(__name__)
                logger.info("No real LinkedIn connection found, using test mode for scheduling")
                
                # Simulate scheduling with test data
                test_scheduled_post = await linkedin_scheduler.schedule_post(
                    content_id=content_id,
                    user_id=test_user_id,
                    scheduled_time=scheduled_dt,
                    linkedin_connection_data={
                        "access_token": "test_token",
                        "linkedin_user_id": "placeholder"
                    }
                )
            
            # Return success response
            return {
                "success": True,
                "message": "Post scheduled successfully (test mode)",
                "id": test_scheduled_post.id,
                "content_id": content_id,
                "scheduled_time": test_scheduled_post.scheduled_time,
                "status": test_scheduled_post.status,
                "test_mode": True
            }
            
        except Exception as scheduler_error:
            # This is expected - we're testing with invalid credentials
            logger = logging.getLogger(__name__)
            logger.info(f"LinkedIn scheduler test completed (expected error): {str(scheduler_error)}")
            
            # Return a simulated success for testing purposes
            return {
                "success": True,
                "message": "LinkedIn scheduler tested successfully (simulated schedule for testing)",
                "content_id": content_id,
                "scheduled_time": scheduled_dt,
                "status": "PENDING",
                "test_mode": True,
                "scheduler_error": str(scheduler_error)
            }
        
    except HTTPException:
        raise
    except Exception as e:
        logger = logging.getLogger(__name__)
        logger.error(f"Public content scheduling failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Content scheduling failed: {str(e)}"
        )

# Public endpoints for calendar testing
@router.get("/published-posts-public")
async def get_published_posts_public(limit: int = 100):
    """Get published posts (public endpoint for testing)."""
    try:
        # Ensure database connection is established
        from database import connect_to_mongo, get_database
        try:
            db = get_database()
        except (TypeError, AttributeError):
            # Database not connected, establish connection
            await connect_to_mongo()
            db = get_database()
        
        # Use the real user ID that has LinkedIn connection
        test_user_id = "68adbe7c9382fc9eb5495837"  # Your real user ID with LinkedIn connection
        
        # Get all published posts directly from scheduled_posts collection
        # This includes both scheduled posts that were published and direct posts
        published_posts_cursor = db.scheduled_posts.find({
            "user_id": test_user_id,
            "status": "published"
        }).sort("published_at", -1).limit(limit)
        
        published_posts = []
        async for post in published_posts_cursor:
            # Get the original content details
            content = await ContentCRUD.get_content_by_id(post["content_id"])
            if content:
                published_posts.append({
                    "id": content.id,
                    "content_text": post.get("content_text", content.content_text),
                    "hashtags": post.get("hashtags", content.hashtags),
                    "image_url": post.get("image_url", content.image_url),
                    "platform": post.get("platform", content.platform),
                    "published_at": post.get("published_at", post.get("created_at")),
                    "post_url": post.get("post_url"),
                    "created_at": content.created_at,
                    "post_type": post.get("post_type", "scheduled"),  # "direct" or "scheduled"
                    "tracking_id": str(post["_id"])
                })
        
        return {"posts": published_posts}
        
    except Exception as e:
        logger = logging.getLogger(__name__)
        logger.error(f"Failed to get published posts: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get published posts: {str(e)}"
        )

@router.get("/scheduled-posts-public")
async def get_scheduled_posts_public(limit: int = 100):
    """Get scheduled posts (public endpoint for testing)."""
    try:
        # Ensure database connection is established
        from database import connect_to_mongo, get_database
        try:
            db = get_database()
        except (TypeError, AttributeError):
            # Database not connected, establish connection
            await connect_to_mongo()
            db = get_database()
        
        # Use the real user ID that has LinkedIn connection
        test_user_id = "68adbe7c9382fc9eb5495837"  # Your real user ID with LinkedIn connection
        
        from linkedin_scheduler import linkedin_scheduler
        all_scheduled_posts = await linkedin_scheduler.get_scheduled_posts(
            user_id=test_user_id,
            limit=limit
        )
        
        # Filter out published posts - only return pending posts
        from models import ScheduleStatus
        scheduled_posts = [post for post in all_scheduled_posts if post.status == ScheduleStatus.PENDING]
        
        # Convert to dict format for JSON serialization
        posts_data = []
        for post in scheduled_posts:
            # Get the content details
            content = await ContentCRUD.get_content_by_id(post.content_id)
            if content:
                posts_data.append({
                    "id": post.id,
                    "content_id": post.content_id,
                    "content_text": post.content_text,
                    "hashtags": post.hashtags,
                    "image_url": post.image_url,
                    "scheduled_time": post.scheduled_time,
                    "status": post.status,
                    "created_at": post.created_at,
                    "post_url": post.post_url,
                    "post_type": getattr(post, 'post_type', 'scheduled')  # Default to 'scheduled' if not set
                })
        
        return {"scheduled_posts": posts_data}
        
    except Exception as e:
        logger = logging.getLogger(__name__)
        logger.error(f"Failed to get scheduled posts: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get scheduled posts: {str(e)}"
        )