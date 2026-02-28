import asyncio
import logging
from datetime import datetime, timezone, timedelta
from typing import List, Optional
from crud import ScheduledPostCRUD, FacebookCRUD
from facebook_service import FacebookService
from models import ScheduledPost, ScheduleStatus, SocialPlatform
from config import settings

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class FacebookScheduler:
    def __init__(self):
        self.facebook_service = FacebookService()
        self.running = False
        self.scheduler_task = None
        
    async def start_scheduler(self):
        """Start the Facebook post scheduler."""
        if self.running:
            logger.info("Facebook scheduler is already running")
            return
            
        self.running = True
        logger.info("Starting Facebook post scheduler...")
        
        while self.running:
            try:
                if settings.use_sql:
                    from models import SocialPlatform, ScheduleStatus
                    from datetime import datetime, timezone
                    # fetch due posts
                    scheduled_posts = await ScheduledPostCRUD.get_due_posts(SocialPlatform.FACEBOOK)
                    for post in scheduled_posts:
                        try:
                            await ScheduledPostCRUD.update_post_status(str(post.id), ScheduleStatus.PROCESSING)
                            # Get and validate connection
                            facebook_connection = await FacebookCRUD.get_user_connection(post.user_id)
                            if not facebook_connection:
                                await ScheduledPostCRUD.update_post_status(str(post.id), ScheduleStatus.FAILED, error_message="No active Facebook connection")
                                continue
                            is_valid = await self.facebook_service.validate_token(facebook_connection.access_token)
                            if not is_valid:
                                await ScheduledPostCRUD.update_post_status(str(post.id), ScheduleStatus.FAILED, error_message="Facebook access token invalid")
                                continue
                            # Post
                            result = await self.facebook_service.post_content(
                                access_token=facebook_connection.access_token,
                                facebook_user_id=facebook_connection.facebook_user_id,
                                content_text=post.content_text,
                                hashtags=post.hashtags,
                                image_url=post.image_url
                            )
                            post_id = result.get('id', '')
                            post_url = self.facebook_service._construct_facebook_url(post_id)
                            await ScheduledPostCRUD.update_post_status(
                                str(post.id),
                                ScheduleStatus.PUBLISHED,
                                published_at=datetime.now(timezone.utc),
                                post_url=post_url
                            )
                        except Exception as e:
                            logger.error(f"Failed to publish Facebook post {post.id}: {e}")
                            await ScheduledPostCRUD.update_post_status(str(post.id), ScheduleStatus.FAILED, error_message=str(e))
                else:
                    await self.process_scheduled_posts()
                await asyncio.sleep(60)  # Check every minute
            except Exception as e:
                logger.error(f"Error in Facebook scheduler: {e}")
                await asyncio.sleep(60)  # Wait before retrying
    
    def stop_scheduler(self):
        """Stop the Facebook post scheduler."""
        self.running = False
        logger.info("Facebook scheduler stopped")
    
    async def process_scheduled_posts(self):
        """Process all pending Facebook posts that are due to be published."""
        try:
            # Get all pending Facebook posts that are due
            now = datetime.now(timezone.utc)
            scheduled_posts = await ScheduledPostCRUD.get_due_posts(SocialPlatform.FACEBOOK)
            
            for post in scheduled_posts:
                try:
                    await self.publish_post(post)
                except Exception as e:
                    logger.error(f"Failed to publish Facebook post {post.id}: {e}")
                    await self.mark_post_failed(post.id, str(e))
                    
        except Exception as e:
            logger.error(f"Error processing Facebook scheduled posts: {e}")
    
    async def publish_post(self, post: ScheduledPost):
        """Publish a scheduled Facebook post."""
        try:
            # Update status to processing
            await ScheduledPostCRUD.update_post_status(post.id, ScheduleStatus.PROCESSING)
            
            # Get Facebook connection for the user
            facebook_connection = await FacebookCRUD.get_user_connection(post.user_id)
            if not facebook_connection:
                raise Exception("No active Facebook connection found")
            
            # Validate token before posting
            is_valid = await self.facebook_service.validate_token(facebook_connection.access_token)
            if not is_valid:
                raise Exception("Facebook access token is invalid or expired")
            
            # Post to Facebook page using the unified post_content method
            result = await self.facebook_service.post_content(
                access_token=facebook_connection.access_token,
                facebook_user_id=facebook_connection.facebook_user_id,
                content_text=post.content_text,
                hashtags=post.hashtags,
                image_url=post.image_url
            )
            
            # Extract post ID and construct URL
            post_id = result.get('id', '')
            post_url = self.facebook_service._construct_facebook_url(post_id)
            
            # Update post status to published
            await ScheduledPostCRUD.update_post_status(
                post.id, 
                ScheduleStatus.PUBLISHED,
                published_at=datetime.now(timezone.utc),
                post_url=post_url
            )
            
            logger.info(f"Successfully published Facebook post {post.id}. Post URL: {post_url}")
            
        except Exception as e:
            logger.error(f"Failed to publish Facebook post {post.id}: {e}")
            await self.mark_post_failed(post.id, str(e))
            raise
    
    async def mark_post_failed(self, post_id: str, error_message: str):
        """Mark a post as failed with error message."""
        try:
            await ScheduledPostCRUD.update_post_status(
                post_id,
                ScheduleStatus.FAILED,
                error_message=error_message
            )
        except Exception as e:
            logger.error(f"Failed to mark post {post_id} as failed: {e}")
    
    async def schedule_post(self, user_id: str, content_id: str, scheduled_time: datetime, content_text: str, hashtags: List[str], image_url: Optional[str] = None) -> str:
        """Schedule a new Facebook post."""
        try:
            # Verify Facebook connection exists
            facebook_connection = await FacebookCRUD.get_user_connection(user_id)
            if not facebook_connection:
                raise Exception("No active Facebook connection found")
            
            # Create scheduled post
            scheduled_post_data = {
                "content_id": content_id,
                "user_id": user_id,
                "platform": SocialPlatform.FACEBOOK,
                "scheduled_time": scheduled_time,
                "status": ScheduleStatus.PENDING,
                "content_text": content_text,
                "hashtags": hashtags,
                "image_url": image_url
            }
            
            scheduled_post = await ScheduledPostCRUD.create_scheduled_post(scheduled_post_data)
            logger.info(f"Scheduled Facebook post {scheduled_post.id} for {scheduled_time}")
            
            return scheduled_post.id
            
        except Exception as e:
            logger.error(f"Failed to schedule Facebook post: {e}")
            raise
    
    async def cancel_scheduled_post(self, scheduled_post_id: str, user_id: str) -> bool:
        """Cancel a scheduled Facebook post."""
        try:
            from crud import ScheduledPostCRUD
            
            # Get the scheduled post
            scheduled_post = await ScheduledPostCRUD.get_scheduled_post_by_id(scheduled_post_id)
            if not scheduled_post:
                logger.warning(f"Scheduled post {scheduled_post_id} not found")
                return False
            
            # Check if user owns the post
            if scheduled_post.user_id != user_id:
                logger.warning(f"User {user_id} does not own scheduled post {scheduled_post_id}")
                return False
            
            # Check if post can be cancelled (only pending posts)
            if scheduled_post.status != ScheduleStatus.PENDING:
                logger.warning(f"Cannot cancel post {scheduled_post_id} with status {scheduled_post.status}")
                return False
            
            # Update status to cancelled
            success = await ScheduledPostCRUD.update_post_status(
                scheduled_post_id,
                ScheduleStatus.CANCELLED
            )
            
            if success:
                logger.info(f"Cancelled Facebook scheduled post {scheduled_post_id}")
            
            return success
            
        except Exception as e:
            logger.error(f"Failed to cancel Facebook scheduled post {scheduled_post_id}: {e}")
            return False
    
    async def reschedule_post(self, scheduled_post_id: str, user_id: str, new_scheduled_time: datetime) -> bool:
        """Reschedule a Facebook post to a new time."""
        try:
            from crud import ScheduledPostCRUD
            
            # Get the scheduled post
            scheduled_post = await ScheduledPostCRUD.get_scheduled_post_by_id(scheduled_post_id)
            if not scheduled_post:
                logger.warning(f"Scheduled post {scheduled_post_id} not found")
                return False
            
            # Check if user owns the post
            if scheduled_post.user_id != user_id:
                logger.warning(f"User {user_id} does not own scheduled post {scheduled_post_id}")
                return False
            
            # Check if post can be rescheduled (only pending posts)
            if scheduled_post.status != ScheduleStatus.PENDING:
                logger.warning(f"Cannot reschedule post {scheduled_post_id} with status {scheduled_post.status}")
                return False
            
            # Update scheduled time
            success = await ScheduledPostCRUD.update_scheduled_post(
                scheduled_post_id,
                {"scheduled_time": new_scheduled_time}
            )
            
            if success:
                logger.info(f"Rescheduled Facebook post {scheduled_post_id} to {new_scheduled_time}")
            
            return success
            
        except Exception as e:
            logger.error(f"Failed to reschedule Facebook post {scheduled_post_id}: {e}")
            return False

# Global instance
facebook_scheduler = FacebookScheduler()
