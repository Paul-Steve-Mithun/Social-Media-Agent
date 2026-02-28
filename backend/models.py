from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime, timezone, timedelta
from enum import Enum

# IST timezone (GMT+5:30)
IST_TIMEZONE = timezone(timedelta(hours=5, minutes=30))

def get_ist_now():
    """Get current time in IST timezone."""
    return datetime.now(IST_TIMEZONE)

class SocialPlatform(str, Enum):
    LINKEDIN = "linkedin"
    TWITTER = "twitter"
    INSTAGRAM = "instagram"
    FACEBOOK = "facebook"

class ContentDomain(str, Enum):
    NEWS = "news"
    SPORTS = "sports"
    TECH = "tech"
    BUSINESS = "business"
    ENTERTAINMENT = "entertainment"
    HEALTH = "health"
    EDUCATION = "education"

class UserBase(BaseModel):
    email: str = Field(..., description="User email address")
    name: str = Field(..., description="User full name")
    profile_picture: Optional[str] = Field(None, description="User profile picture URL")

class UserCreate(UserBase):
    password: str = Field(..., description="User password")

class UserLogin(BaseModel):
    email: str = Field(..., description="User email address")
    password: str = Field(..., description="User password")

class User(UserBase):
    id: str = Field(..., description="User ID")
    created_at: datetime = Field(default_factory=get_ist_now)
    updated_at: datetime = Field(default_factory=get_ist_now)
    is_active: bool = Field(default=True)

class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    email: Optional[str] = None

class ContentRequest(BaseModel):
    prompt: str = Field(..., description="User prompt for content generation")
    platform: SocialPlatform = Field(..., description="Target social media platform")
    domain: ContentDomain = Field(..., description="Content domain/category")
    tone: Optional[str] = Field("professional", description="Content tone")

class ContentResponse(BaseModel):
    id: str = Field(..., description="Content ID")
    user_id: str = Field(..., description="User ID who requested the content")
    prompt: str = Field(..., description="Original user prompt")
    platform: SocialPlatform = Field(..., description="Target social media platform")
    domain: ContentDomain = Field(..., description="Content domain/category")
    content_text: str = Field(..., description="Generated content text")
    hashtags: List[str] = Field(..., description="Generated hashtags")
    image_url: Optional[str] = Field(None, description="Generated or uploaded image URL")
    created_at: datetime = Field(default_factory=get_ist_now)
    updated_at: datetime = Field(default_factory=get_ist_now)

class ContentUpdate(BaseModel):
    content_text: Optional[str] = None
    hashtags: Optional[List[str]] = None
    image_url: Optional[str] = None

class GoogleAuthRequest(BaseModel):
    id_token: str = Field(..., description="Google ID token")

class LinkedInConnection(BaseModel):
    id: str = Field(..., description="Connection ID")
    user_id: str = Field(..., description="User ID")
    linkedin_user_id: str = Field(..., description="LinkedIn user ID")
    access_token: str = Field(..., description="LinkedIn access token")
    token_expires_at: datetime = Field(..., description="Token expiration time")
    profile_data: Optional[dict] = Field(None, description="LinkedIn profile data")
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=get_ist_now)
    updated_at: datetime = Field(default_factory=get_ist_now)

class LinkedInAuthRequest(BaseModel):
    code: str = Field(..., description="LinkedIn authorization code")
    state: str = Field(..., description="State parameter for CSRF protection")

class LinkedInProfile(BaseModel):
    linkedin_user_id: str = Field(..., description="LinkedIn user ID")
    first_name: str = Field(..., description="LinkedIn user first name")
    last_name: str = Field(..., description="LinkedIn user last name")
    profile_picture_url: Optional[str] = Field(None, description="LinkedIn profile picture URL")

# X (Twitter) Models
class XConnection(BaseModel):
    id: str = Field(..., description="Connection ID")
    user_id: str = Field(..., description="User ID")
    x_user_id: str = Field(..., description="X user ID")
    access_token: str = Field(..., description="X access token")
    refresh_token: Optional[str] = Field(None, description="X refresh token")
    token_expires_at: datetime = Field(..., description="Token expiration time")
    profile_data: Optional[dict] = Field(None, description="X profile data")
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=get_ist_now)
    updated_at: datetime = Field(default_factory=get_ist_now)

class XAuthRequest(BaseModel):
    code: str = Field(..., description="X authorization code")
    state: str = Field(..., description="State parameter for CSRF protection")

class XProfile(BaseModel):
    x_user_id: str = Field(..., description="X user ID")
    username: str = Field(..., description="X username")
    name: str = Field(..., description="X display name")
    profile_picture_url: Optional[str] = Field(None, description="X profile picture URL")

# Facebook Models
class FacebookConnection(BaseModel):
    id: str = Field(..., description="Connection ID")
    user_id: str = Field(..., description="User ID")
    facebook_user_id: str = Field(..., description="Facebook user ID")
    access_token: str = Field(..., description="Facebook access token")
    token_expires_at: datetime = Field(..., description="Token expiration time")
    profile_data: Optional[dict] = Field(None, description="Facebook profile data")
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=get_ist_now)
    updated_at: datetime = Field(default_factory=get_ist_now)

class FacebookAuthRequest(BaseModel):
    code: str = Field(..., description="Facebook authorization code")
    state: str = Field(..., description="State parameter for CSRF protection")

class FacebookProfile(BaseModel):
    facebook_user_id: str = Field(..., description="Facebook user ID")
    name: str = Field(..., description="Facebook display name")
    email: Optional[str] = Field(None, description="Facebook email")
    first_name: Optional[str] = Field(None, description="Facebook first name")
    last_name: Optional[str] = Field(None, description="Facebook last name")
    profile_picture_url: Optional[str] = Field(None, description="Facebook profile picture URL")

class SocialConnectionStatus(BaseModel):
    platform: SocialPlatform = Field(..., description="Social media platform")
    is_connected: bool = Field(..., description="Whether the platform is connected")
    profile_info: Optional[dict] = Field(None, description="Platform profile information")
    connected_at: Optional[datetime] = Field(None, description="When the connection was established")
    id: Optional[str] = Field(None, description="Connection ID for disconnection")

class ScheduleStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    PUBLISHED = "published"
    FAILED = "failed"
    CANCELLED = "cancelled"

class ScheduledPost(BaseModel):
    id: str = Field(..., description="Scheduled post ID")
    content_id: str = Field(..., description="Content ID to be posted")
    user_id: str = Field(..., description="User ID who scheduled the post")
    platform: SocialPlatform = Field(..., description="Social media platform")
    scheduled_time: datetime = Field(..., description="When the post should be published")
    status: ScheduleStatus = Field(..., description="Current status of the scheduled post")
    linkedin_access_token: Optional[str] = Field(None, description="LinkedIn access token")
    linkedin_user_id: Optional[str] = Field(None, description="LinkedIn user ID")
    content_text: str = Field(..., description="Content text to be posted")
    hashtags: List[str] = Field(..., description="Hashtags to be included")
    image_url: Optional[str] = Field(None, description="Image URL to be posted")
    created_at: datetime = Field(default_factory=get_ist_now)
    updated_at: datetime = Field(default_factory=get_ist_now)
    published_at: Optional[datetime] = Field(None, description="When the post was actually published")
    retry_count: int = Field(default=0, description="Number of retry attempts")
    error_message: Optional[str] = Field(None, description="Error message if posting failed")
    post_url: Optional[str] = Field(None, description="URL of the published post")

class SchedulePostRequest(BaseModel):
    content_id: str = Field(..., description="Content ID to schedule")
    scheduled_time: datetime = Field(..., description="When to publish the post")
    timezone: Optional[str] = Field("Asia/Kolkata", description="User timezone")

class SchedulePostResponse(BaseModel):
    id: str = Field(..., description="Scheduled post ID")
    content_id: str = Field(..., description="Content ID")
    scheduled_time: datetime = Field(..., description="Scheduled publish time")
    status: ScheduleStatus = Field(..., description="Current status")
    message: str = Field(..., description="Success message")

# Chat Session and Conversation Models
class MessageType(str, Enum):
    USER = "user"
    AI = "ai"
    SYSTEM = "system"

class ChatMessage(BaseModel):
    id: str = Field(..., description="Message ID")
    session_id: str = Field(..., description="Chat session ID")
    type: MessageType = Field(..., description="Message type")
    content: str = Field(..., description="Message content")
    metadata: Optional[dict] = Field(None, description="Additional message metadata")
    timestamp: datetime = Field(default_factory=get_ist_now)

class ChatSession(BaseModel):
    id: str = Field(..., description="Session ID")
    user_id: str = Field(..., description="User ID")
    title: Optional[str] = Field(None, description="Session title")
    created_at: datetime = Field(default_factory=get_ist_now)
    updated_at: datetime = Field(default_factory=get_ist_now)
    is_active: bool = Field(default=True)
    context: Optional[dict] = Field(None, description="Session context (platform, domain preferences)")

class ChatRequest(BaseModel):
    message: str = Field(..., description="User message")
    session_id: Optional[str] = Field(None, description="Existing session ID")
    image_analysis_context: Optional[dict] = Field(None, description="Image analysis context if available")

class ChatResponse(BaseModel):
    message_id: str = Field(..., description="AI message ID")
    session_id: str = Field(..., description="Chat session ID")
    content: str = Field(..., description="AI response content")
    message_type: str = Field(..., description="Response type: 'chat' or 'content'")
    generated_content: Optional[ContentResponse] = Field(None, description="Generated content if applicable")
    suggestions: Optional[List[str]] = Field(None, description="Follow-up suggestions")
    extracted_intent: Optional[dict] = Field(None, description="Extracted user intent")

class ContentGenerationIntent(BaseModel):
    platform: Optional[SocialPlatform] = Field(None, description="Detected platform")
    domain: Optional[ContentDomain] = Field(None, description="Detected domain")
    topic: Optional[str] = Field(None, description="Content topic")
    tone: Optional[str] = Field("professional", description="Content tone")
    should_generate: bool = Field(False, description="Whether to generate content")
    confidence: float = Field(0.0, description="Confidence score for intent detection")

# Image Analysis Models
class ImageAnalysisRequest(BaseModel):
    image_data: bytes = Field(..., description="Raw image data")
    user_prompt: Optional[str] = Field("", description="User's specific question about the image")
    template_message: Optional[str] = Field("", description="Template message for context")
    platform: Optional[SocialPlatform] = Field(None, description="Target social media platform")
    domain: Optional[ContentDomain] = Field(None, description="Content domain/topic area")
    session_id: Optional[str] = Field(None, description="Chat session ID for context")

