import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
from bson import ObjectId
import pytz
from database import get_database
from x_service import XService
from models import ScheduledPost, ScheduleStatus, SocialPlatform
from config import settings
from crud import ScheduledPostCRUD
import json

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# IST timezone
IST_TIMEZONE = pytz.timezone('Asia/Kolkata')

class XScheduler:
    def __init__(self):
        self.x_service = XService()
        self.is_running = False
        self.check_interval = 60  # Check every 60 seconds
        
    async def schedule_post(
        self,
        content_id: str,
        user_id: str,
        scheduled_time: datetime,
        x_connection_data: Dict[str, Any],
        content_text: Optional[str] = None,
        hashtags: Optional[List[str]] = None,
        image_url: Optional[str] = None
    ) -> ScheduledPost:
        """Schedule an X post for future publishing."""
        # SQL mode: use ScheduledPostCRUD, avoid Mongo
        if settings.use_sql:
            scheduled_post_data = {
                "content_id": content_id,
                "user_id": user_id,
                "platform": SocialPlatform.TWITTER,
                "scheduled_time": scheduled_time,
                "status": ScheduleStatus.PENDING,
                "content_text": content_text,
                "hashtags": hashtags or [],
                "image_url": image_url,
            }
            scheduled_post = await ScheduledPostCRUD.create_scheduled_post(scheduled_post_data)
            logger.info(f"Scheduled X post (SQL) for {scheduled_time}")
            return scheduled_post
        
        # Mongo mode (legacy)
        db = get_database()
        
        # Get content details
        content_doc = await db.content.find_one({"_id": ObjectId(content_id)})
        if not content_doc:
            raise ValueError("Content not found")
        
        # Ensure scheduled time is in IST
        if scheduled_time.tzinfo is None:
            scheduled_time = IST_TIMEZONE.localize(scheduled_time)
        elif scheduled_time.tzinfo != IST_TIMEZONE:
            scheduled_time = scheduled_time.astimezone(IST_TIMEZONE)
        
        scheduled_post_doc = {
            "content_id": content_id,
            "user_id": user_id,
            "platform": "twitter",
            "scheduled_time": scheduled_time,
            "status": ScheduleStatus.PENDING,
            "x_access_token": x_connection_data["access_token"],
            "x_user_id": x_connection_data["x_user_id"],
            "content_text": content_text if content_text is not None else content_doc["content_text"],
            "hashtags": hashtags if hashtags is not None else content_doc.get("hashtags", []),
            "image_url": image_url if image_url is not None else content_doc.get("image_url"),
            "created_at": datetime.now(IST_TIMEZONE),
            "updated_at": datetime.now(IST_TIMEZONE),
            "retry_count": 0,
            "error_message": None,
            "post_url": None
        }
        result = await db.scheduled_posts.insert_one(scheduled_post_doc)
        scheduled_post_doc["id"] = str(result.inserted_id)
        logger.info(f"Scheduled X post for {scheduled_time} (IST)")
        return ScheduledPost(**scheduled_post_doc)
    
    async def get_scheduled_posts(
        self,
        user_id: Optional[str] = None,
        status: Optional[ScheduleStatus] = None,
        limit: int = 50
    ) -> List[ScheduledPost]:
        """Get scheduled posts with optional filters."""
        db = get_database()
        
        filter_query = {"platform": "twitter"}
        if user_id:
            filter_query["user_id"] = user_id
        if status:
            filter_query["status"] = status
        
        cursor = db.scheduled_posts.find(filter_query).sort("scheduled_time", 1).limit(limit)
        
        scheduled_posts = []
        async for doc in cursor:
            doc["id"] = str(doc["_id"])
            scheduled_posts.append(ScheduledPost(**doc))
        
        return scheduled_posts
    
    async def cancel_scheduled_post(self, scheduled_post_id: str, user_id: str) -> bool:
        """Cancel a scheduled post."""
        db = get_database()
        
        result = await db.scheduled_posts.update_one(
            {
                "_id": ObjectId(scheduled_post_id),
                "user_id": user_id,
                "platform": "twitter",
                "status": ScheduleStatus.PENDING
            },
            {
                "$set": {
                    "status": ScheduleStatus.CANCELLED,
                    "updated_at": datetime.now(IST_TIMEZONE)
                }
            }
        )
        
        if result.modified_count > 0:
            logger.info(f"Cancelled scheduled X post {scheduled_post_id}")
            return True
        return False
    
    async def reschedule_post(
        self,
        scheduled_post_id: str,
        user_id: str,
        new_scheduled_time: datetime
    ) -> bool:
        """Reschedule a pending post to a new time."""
        db = get_database()
        
        # Ensure new scheduled time is in IST
        if new_scheduled_time.tzinfo is None:
            new_scheduled_time = IST_TIMEZONE.localize(new_scheduled_time)
        elif new_scheduled_time.tzinfo != IST_TIMEZONE:
            new_scheduled_time = new_scheduled_time.astimezone(IST_TIMEZONE)
        
        result = await db.scheduled_posts.update_one(
            {
                "_id": ObjectId(scheduled_post_id),
                "user_id": user_id,
                "platform": "twitter",
                "status": ScheduleStatus.PENDING
            },
            {
                "$set": {
                    "scheduled_time": new_scheduled_time,
                    "updated_at": datetime.now(IST_TIMEZONE)
                }
            }
        )
        
        if result.modified_count > 0:
            logger.info(f"Rescheduled X post {scheduled_post_id} to {new_scheduled_time}")
            return True
        return False
    
    async def process_pending_posts(self):
        """Process posts that are due for publishing."""
        db = get_database()
        current_time = datetime.now(IST_TIMEZONE)
        
        # Find X posts that are due for publishing
        due_posts = await db.scheduled_posts.find({
            "platform": "twitter",
            "status": ScheduleStatus.PENDING,
            "scheduled_time": {"$lte": current_time}
        }).sort("scheduled_time", 1).to_list(length=10)  # Process up to 10 at a time
        
        for post_doc in due_posts:
            try:
                # Mark as processing
                await db.scheduled_posts.update_one(
                    {"_id": post_doc["_id"]},
                    {
                        "$set": {
                            "status": ScheduleStatus.PROCESSING,
                            "updated_at": datetime.now(IST_TIMEZONE)
                        }
                    }
                )
                
                # Validate token before posting
                is_valid = await self.x_service.validate_token(post_doc["x_access_token"])
                if not is_valid:
                    await self._mark_post_failed(
                        post_doc["_id"],
                        "X access token is invalid or expired"
                    )
                    continue
                
                # Publish the post
                post_response = await self.x_service.post_content(
                    access_token=post_doc["x_access_token"],
                    content_text=post_doc["content_text"],
                    image_url=post_doc.get("image_url"),
                    hashtags=post_doc.get("hashtags", [])
                )
                
                # Extract post URL
                post_id = post_response.get("data", {}).get("id", "")
                post_url = self._construct_x_url(post_id)
                
                # Mark as published
                await db.scheduled_posts.update_one(
                    {"_id": post_doc["_id"]},
                    {
                        "$set": {
                            "status": ScheduleStatus.PUBLISHED,
                            "post_url": post_url,
                            "updated_at": datetime.now(IST_TIMEZONE),
                            "published_at": datetime.now(IST_TIMEZONE)
                        }
                    }
                )
                
                logger.info(f"Successfully published scheduled X post {post_doc['_id']}")
                
            except Exception as e:
                logger.error(f"Failed to publish scheduled X post {post_doc['_id']}: {str(e)}")
                await self._mark_post_failed(post_doc["_id"], str(e))
    
    async def _mark_post_failed(self, post_id: ObjectId, error_message: str):
        """Mark a post as failed with error message."""
        db = get_database()
        
        # Get current retry count
        post = await db.scheduled_posts.find_one({"_id": post_id})
        retry_count = post.get("retry_count", 0) + 1
        
        update_data = {
            "retry_count": retry_count,
            "error_message": error_message,
            "updated_at": datetime.now(IST_TIMEZONE)
        }
        
        # If retry count exceeds limit, mark as failed permanently
        if retry_count >= 3:
            update_data["status"] = ScheduleStatus.FAILED
            logger.error(f"X post {post_id} failed permanently after {retry_count} retries: {error_message}")
        else:
            # Keep as pending for retry
            update_data["status"] = ScheduleStatus.PENDING
            logger.warning(f"X post {post_id} failed (retry {retry_count}/3): {error_message}")
        
        await db.scheduled_posts.update_one(
            {"_id": post_id},
            {"$set": update_data}
        )
    
    def _construct_x_url(self, post_id: str) -> str:
        """Construct X post URL from post ID."""
        if not post_id:
            return "https://twitter.com/"
        
        return f"https://twitter.com/i/status/{post_id}"
    
    async def start_scheduler(self):
        """Start the background scheduler."""
        if self.is_running:
            logger.warning("X scheduler is already running")
            return
        
        self.is_running = True
        logger.info("Starting X post scheduler...")
        
        while self.is_running:
            try:
                if settings.use_sql:
                    # SQL path: use CRUD to fetch due posts
                    from models import SocialPlatform, ScheduleStatus
                    from datetime import datetime, timezone
                    due_posts = await ScheduledPostCRUD.get_due_posts(SocialPlatform.TWITTER)
                    for post in due_posts:
                        try:
                            await ScheduledPostCRUD.update_post_status(str(post.id), ScheduleStatus.PROCESSING)
                            # Validate token
                            from crud import LinkedInCRUD  # reusing get_x_connection
                            x_conn = await LinkedInCRUD.get_x_connection(post.user_id)
                            if not x_conn:
                                await ScheduledPostCRUD.update_post_status(str(post.id), ScheduleStatus.FAILED, error_message="No active X connection")
                                continue
                            from x_service import XService
                            x_service = XService()
                            access_token = x_conn.get('access_token') if isinstance(x_conn, dict) else getattr(x_conn, 'access_token', None)
                            is_valid = await x_service.validate_token(access_token)
                            if not is_valid:
                                await ScheduledPostCRUD.update_post_status(str(post.id), ScheduleStatus.FAILED, error_message="X access token invalid")
                                continue
                            resp = await x_service.post_content(
                                access_token=access_token,
                                content_text=post.content_text,
                                image_url=post.image_url,
                                hashtags=post.hashtags or []
                            )
                            post_id = resp.get("data", {}).get("id", "")
                            post_url = self._construct_x_url(post_id)
                            await ScheduledPostCRUD.update_post_status(
                                str(post.id),
                                ScheduleStatus.PUBLISHED,
                                published_at=datetime.now(timezone.utc),
                                post_url=post_url,
                            )
                        except Exception as e:
                            logger.error(f"Failed to publish scheduled X post {post.id}: {str(e)}")
                            await ScheduledPostCRUD.update_post_status(str(post.id), ScheduleStatus.FAILED, error_message=str(e))
                else:
                    await self.process_pending_posts()
            except Exception as e:
                logger.error(f"Error in X scheduler loop: {str(e)}")
            
            # Wait before next check
            await asyncio.sleep(self.check_interval)
    
    def stop_scheduler(self):
        """Stop the background scheduler."""
        self.is_running = False
        logger.info("X post scheduler stopped")
    
    async def get_next_suggested_times(self, user_timezone: str = "Asia/Kolkata") -> List[datetime]:
        """Get suggested posting times based on best practices for X."""
        user_tz = pytz.timezone(user_timezone)
        now = datetime.now(user_tz)
        
        # Best times for X posting (in user's timezone)
        # X engagement is typically higher during business hours and evenings
        best_hours = [8, 9, 12, 13, 17, 18, 19, 20]  # 8-9 AM, 12-1 PM, 5-8 PM
        suggested_times = []
        
        # Get next 7 days
        for days_ahead in range(7):
            target_date = now + timedelta(days=days_ahead)
            
            # X is active 7 days a week, so include weekends
            for hour in best_hours:
                suggested_time = target_date.replace(
                    hour=hour,
                    minute=0,
                    second=0,
                    microsecond=0
                )
                
                # Only suggest future times
                if suggested_time > now:
                    suggested_times.append(suggested_time)
        
        return suggested_times[:20]  # Return top 20 suggestions

# Global scheduler instance
x_scheduler = XScheduler()

