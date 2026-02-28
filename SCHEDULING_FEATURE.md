# LinkedIn Post Scheduling Feature

## Overview

This feature allows users to schedule LinkedIn posts for future publishing. The system includes a modern UI for scheduling posts and a robust background scheduler that automatically publishes posts at the specified times using the Groq AI-powered content generation.

## Features

### 🚀 Core Functionality
- **Immediate Publishing**: Existing functionality preserved - users can still publish posts immediately
- **LinkedIn Scheduling**: Schedule posts for future publishing on LinkedIn with full OAuth integration
- **Smart Scheduling**: Suggested optimal posting times based on LinkedIn best practices
- **Custom Scheduling**: Pick any date and time for publishing with timezone handling
- **Real-time Status**: Track scheduled posts with comprehensive status updates
- **Background Processing**: Automated publishing using background scheduler daemon

### 🎨 Modern UI Components
- **Dual Action Buttons**: "Publish Now" and "Schedule" options with distinct styling
- **Beautiful Modal**: Professional scheduling interface with glassmorphism design
- **Suggested Times**: Pre-populated optimal posting times with smart labeling
- **Date/Time Picker**: Custom scheduling with validation and timezone support
- **Success Feedback**: Celebration animations and toast notifications
- **Status Indicators**: Real-time scheduling status with visual feedback

### ⚙️ Backend Architecture
- **Scheduler Service**: Background daemon for processing scheduled posts every 60 seconds
- **Database Models**: Comprehensive data modeling for scheduled posts with full lifecycle tracking
- **API Endpoints**: RESTful endpoints for scheduling operations with error handling
- **Error Recovery**: Robust retry logic with up to 3 attempts and graceful degradation

## Technical Implementation

### Backend Components

#### 1. LinkedIn Scheduler Service (`linkedin_scheduler.py`)
```python
class LinkedInScheduler:
    """Main scheduler service with comprehensive post management."""
    
    # Core functionality:
    async def schedule_post():         # Schedule a post for future publishing
    async def process_pending_posts(): # Background processor for due posts
    def get_suggested_times():         # Smart time recommendations
    async def cancel_scheduled_post(): # Cancel pending posts
    async def reschedule_post():       # Modify scheduled times
    async def start_scheduler():       # Background daemon
    def stop_scheduler():              # Graceful shutdown
```

**Key Features:**
- **IST Timezone Handling**: All times converted and stored in Indian Standard Time
- **Token Validation**: Automatic LinkedIn token validation before posting
- **Retry Logic**: Up to 3 retry attempts with exponential backoff
- **Status Tracking**: Comprehensive status updates throughout lifecycle
- **Error Handling**: Graceful error recovery and logging

#### 2. Database Models (`models.py`)
```python
# Enums for status tracking
class ScheduleStatus(str, Enum):
    PENDING = "pending"           # Awaiting publish time
    PROCESSING = "processing"     # Currently being published
    PUBLISHED = "published"       # Successfully published
    FAILED = "failed"            # Failed after retries
    CANCELLED = "cancelled"      # User cancelled

# Complete scheduled post model
class ScheduledPost(BaseModel):
    id: str                       # Unique identifier
    content_id: str              # Reference to original content
    user_id: str                 # User who scheduled
    platform: SocialPlatform    # Currently supports LinkedIn
    scheduled_time: datetime     # When to publish (IST)
    status: ScheduleStatus       # Current status
    linkedin_access_token: str   # Encrypted token
    linkedin_user_id: str        # LinkedIn user ID
    content_text: str            # Post content
    hashtags: List[str]          # Hashtags array
    image_url: Optional[str]     # Optional image
    created_at: datetime         # When scheduled
    updated_at: datetime         # Last modification
    published_at: Optional[datetime]  # Actual publish time
    retry_count: int             # Failed attempt counter
    error_message: Optional[str] # Last error details
    post_url: Optional[str]      # LinkedIn post URL

# API request/response models
class SchedulePostRequest(BaseModel):
    content_id: str
    scheduled_time: datetime
    timezone: str = "Asia/Kolkata"

class SchedulePostResponse(BaseModel):
    id: str
    content_id: str
    scheduled_time: datetime
    status: ScheduleStatus
    message: str
```

#### 3. CRUD Operations (`crud.py`)
```python
class ScheduledPostCRUD:
    """Database operations for scheduled posts."""
    
    @staticmethod
    async def create_scheduled_post():    # Create new scheduled post
    @staticmethod
    async def get_user_scheduled_posts(): # Retrieve user's posts
    @staticmethod
    async def update_scheduled_post():    # Update status/details
    @staticmethod
    async def delete_scheduled_post():    # Remove scheduled post
    @staticmethod
    async def get_pending_posts():        # Get posts ready for publishing
    @staticmethod
    async def get_scheduled_post_by_id(): # Get specific post
```

#### 4. API Endpoints (`routers/content.py`)
```python
# Scheduling endpoints
@router.post("/schedule/{platform}/{content_id}")
async def schedule_post():              # Schedule a post

@router.get("/scheduled")
async def get_scheduled_posts():        # Get user's scheduled posts

@router.delete("/scheduled/{id}")
async def cancel_scheduled_post():      # Cancel scheduled post

@router.put("/scheduled/{id}/reschedule")
async def reschedule_post():            # Reschedule post

@router.get("/schedule/suggested-times")
async def get_suggested_times():        # Get optimal posting times

# Publishing endpoints
@router.post("/publish/{platform}/{content_id}")
async def publish_content():            # Immediate publishing
```

### Frontend Components

#### 1. Enhanced ChatInterface (`ChatInterface.jsx`)

**New State Management:**
```javascript
const [showScheduleModal, setShowScheduleModal] = useState(false);
const [scheduleDate, setScheduleDate] = useState('');
const [scheduleTime, setScheduleTime] = useState('');
const [scheduling, setScheduling] = useState(false);
const [suggestedTimes, setSuggestedTimes] = useState([]);
```

**Key Functions:**
```javascript
// Schedule post for future publishing
const handleSchedule = async () => {
    // Validates time, calls API, shows success
};

// Open scheduling modal with suggested times
const openScheduleModal = async (contentId) => {
    // Fetches suggested times, opens modal
};

// Quick-select suggested time
const handleSuggestedTimeClick = (suggestedTime) => {
    // Auto-fills date/time inputs
};
```

**UI Enhancements:**
- **Dual Action Buttons**: Side-by-side "Publish Now" and "Schedule" buttons
- **Glassmorphism Modal**: Modern design with backdrop blur and transparency
- **Suggested Times Grid**: Smart time recommendations with labels like "Today", "Tomorrow"
- **Custom Date/Time**: Full calendar picker with time validation
- **Success Celebrations**: Animated checkmarks and toast notifications
- **Loading States**: Skeleton loading and progress indicators

#### 2. Dashboard Integration (`Dashboard.jsx`)
- **Social Connections**: LinkedIn connection status display
- **Scheduled Posts**: View and manage scheduled content
- **Real-time Updates**: Automatic refresh of scheduling status

## Database Schema

### ScheduledPost Collection
```json
{
  "_id": "ObjectId",                    // MongoDB document ID
  "content_id": "string",               // Reference to content collection
  "user_id": "string",                  // User who scheduled
  "platform": "linkedin",              // Target platform
  "scheduled_time": "ISODate",          // When to publish (IST)
  "status": "pending|processing|published|failed|cancelled",
  "linkedin_access_token": "string",    // Encrypted OAuth token
  "linkedin_user_id": "string",         // LinkedIn user identifier
  "content_text": "string",            // Post content
  "hashtags": ["string"],               // Array of hashtags
  "image_url": "string?",               // Optional image URL
  "created_at": "ISODate",              // When scheduled
  "updated_at": "ISODate",              // Last modification
  "published_at": "ISODate?",           // When actually published
  "retry_count": 0,                     // Failed attempt counter
  "error_message": "string?",           // Last error (if any)
  "post_url": "string?"                 // LinkedIn post URL after publishing
}
```

### Indexes for Performance
```javascript
// Compound index for efficient querying
db.scheduled_posts.createIndex({
  "status": 1,
  "scheduled_time": 1,
  "platform": 1
});

// User-specific queries
db.scheduled_posts.createIndex({
  "user_id": 1,
  "created_at": -1
});
```

## Scheduling Flow

### 1. User Schedules Post
```mermaid
sequenceDiagram
    participant U as User
    participant F as Frontend
    participant B as Backend
    participant DB as MongoDB

    U->>F: Click "Schedule"
    F->>B: GET /content/schedule/suggested-times
    B->>F: Return optimal times
    F->>U: Show modal with suggestions
    U->>F: Select time and confirm
    F->>B: POST /content/schedule/linkedin/{id}
    B->>DB: Store scheduled post
    DB->>B: Confirm storage
    B->>F: Success response
    F->>U: Show celebration animation
```

### 2. Background Processing
```mermaid
sequenceDiagram
    participant S as Scheduler
    participant DB as MongoDB
    participant L as LinkedIn API

    loop Every 60 seconds
        S->>DB: Query pending posts due now
        DB->>S: Return due posts
        
        loop For each due post
            S->>S: Validate LinkedIn token
            S->>DB: Update status to "processing"
            S->>L: POST content to LinkedIn
            
            alt Success
                L->>S: Return post URL
                S->>DB: Update status to "published"
            else Failure
                L->>S: Return error
                S->>S: Increment retry count
                
                alt Retry count < 3
                    S->>DB: Keep status "pending"
                else Max retries reached
                    S->>DB: Update status to "failed"
                end
            end
        end
    end
```

### 3. Error Handling & Recovery
```mermaid
flowchart TD
    A[Post Due for Publishing] --> B{Valid LinkedIn Token?}
    B -->|No| C[Mark as Failed]
    B -->|Yes| D[Attempt to Post]
    D --> E{Post Successful?}
    E -->|Yes| F[Mark as Published]
    E -->|No| G{Retry Count < 3?}
    G -->|Yes| H[Increment Retry Count]
    H --> I[Schedule Next Retry]
    I --> D
    G -->|No| J[Mark as Failed]
    J --> K[Log Error Message]
```

## Optimal Posting Times

The system suggests posting times based on LinkedIn best practices and business hours:

### Time Generation Logic
```python
def get_suggested_times() -> List[Dict[str, Any]]:
    """Generate optimal posting times for LinkedIn."""
    suggested_times = []
    ist_now = datetime.now(IST_TIMEZONE)
    
    # Define optimal time slots (IST)
    optimal_hours = [8, 9, 10, 12, 17, 18]  # 8-10 AM, 12 PM, 5-6 PM
    
    for day_offset in range(7):  # Next 7 days
        target_date = ist_now.date() + timedelta(days=day_offset)
        
        # Skip weekends for business content
        if target_date.weekday() >= 5:
            continue
            
        for hour in optimal_hours:
            suggested_time = IST_TIMEZONE.localize(
                datetime.combine(target_date, time(hour, 0))
            )
            
            # Only suggest future times
            if suggested_time > ist_now:
                suggested_times.append({
                    "datetime": suggested_time,
                    "label": format_time_label(suggested_time, ist_now),
                    "reason": get_time_reason(hour)
                })
    
    return suggested_times[:6]  # Return top 6 suggestions
```

### Smart Labeling
- **"Today at 5:00 PM"** - Same day suggestions
- **"Tomorrow at 9:00 AM"** - Next day suggestions  
- **"Wednesday at 12:00 PM"** - Future weekdays
- **Reasoning**: "Peak engagement time" / "Lunch break optimal" / "Morning productivity"

## Security & Reliability

### Security Measures
- **Token Encryption**: LinkedIn access tokens encrypted in database
- **User Authorization**: Users can only schedule their own content
- **Input Validation**: Comprehensive validation of dates, times, and content
- **CSRF Protection**: State parameters in OAuth flow
- **Rate Limiting**: Respects LinkedIn API rate limits

### Reliability Features
- **Atomic Operations**: Database operations are atomic and consistent
- **Retry Logic**: Exponential backoff with maximum retry limits
- **Graceful Degradation**: System continues working even if scheduling fails
- **Health Monitoring**: Background scheduler health checks
- **Error Recovery**: Automatic recovery from transient failures

### Monitoring & Observability
```python
# Comprehensive logging
logger.info(f"Scheduled post {post_id} created for {scheduled_time}")
logger.warning(f"LinkedIn token expired for user {user_id}")
logger.error(f"Failed to post {post_id} after {retry_count} attempts: {error}")

# Health check endpoint
@app.get("/health/scheduler")
async def scheduler_health():
    return {
        "scheduler_running": linkedin_scheduler.is_running,
        "pending_posts": await get_pending_posts_count(),
        "last_check": linkedin_scheduler.last_check_time
    }
```

## API Usage Examples

### Schedule a Post
```javascript
// POST /content/schedule/linkedin/{content_id}
const response = await axios.post(`/content/schedule/linkedin/${contentId}`, {
  content_id: "648a1b2c3d4e5f6789012345",
  scheduled_time: "2024-12-25T10:00:00",
  timezone: "Asia/Kolkata"
}, {
  headers: { Authorization: `Bearer ${token}` }
});

// Response
{
  "id": "648b1c2d3e4f5a6789012346",
  "content_id": "648a1b2c3d4e5f6789012345",
  "scheduled_time": "2024-12-25T10:00:00+05:30",
  "status": "pending",
  "message": "Post scheduled successfully for Dec 25, 2024 at 10:00 AM IST"
}
```

### Get Scheduled Posts
```javascript
// GET /content/scheduled
const response = await axios.get('/content/scheduled', {
  headers: { Authorization: `Bearer ${token}` }
});

// Response
{
  "scheduled_posts": [
    {
      "id": "648b1c2d3e4f5a6789012346",
      "content_id": "648a1b2c3d4e5f6789012345",
      "platform": "linkedin",
      "scheduled_time": "2024-12-25T10:00:00+05:30",
      "status": "pending",
      "content_text": "Exciting tech update...",
      "hashtags": ["#tech", "#innovation"],
      "created_at": "2024-12-20T15:30:00+05:30",
      "retry_count": 0
    }
  ]
}
```

### Cancel Scheduled Post
```javascript
// DELETE /content/scheduled/{scheduled_post_id}
const response = await axios.delete(`/content/scheduled/${postId}`, {
  headers: { Authorization: `Bearer ${token}` }
});

// Response
{
  "message": "Scheduled post cancelled successfully",
  "cancelled_post_id": "648b1c2d3e4f5a6789012346"
}
```

### Get Suggested Times
```javascript
// GET /content/schedule/suggested-times
const response = await axios.get('/content/schedule/suggested-times', {
  headers: { Authorization: `Bearer ${token}` }
});

// Response
{
  "suggested_times": [
    {
      "datetime": "2024-12-21T09:00:00+05:30",
      "label": "Tomorrow at 9:00 AM",
      "reason": "Peak engagement time",
      "day_of_week": "Saturday"
    },
    {
      "datetime": "2024-12-23T12:00:00+05:30",
      "label": "Monday at 12:00 PM", 
      "reason": "Lunch break optimal",
      "day_of_week": "Monday"
    }
  ]
}
```

## Performance Optimizations

### Database Optimizations
- **Compound Indexes**: Efficient queries for pending posts
- **TTL Indexes**: Automatic cleanup of old completed posts
- **Projection**: Only fetch required fields for list operations

### Background Scheduler Optimizations
- **Batching**: Process multiple posts in parallel where possible
- **Connection Pooling**: Reuse HTTP connections for LinkedIn API
- **Memory Management**: Efficient handling of large post queues

### Frontend Optimizations
- **Lazy Loading**: Load scheduling modal components on demand
- **Debouncing**: Debounce API calls for suggested times
- **Caching**: Cache suggested times for repeated use

## Future Enhancements

### Planned Features
- **Multi-Platform Scheduling**: Extend to Twitter, Instagram, Facebook
- **Recurring Posts**: Schedule repeating content with custom intervals
- **Bulk Scheduling**: Upload CSV files for bulk post scheduling
- **Content Calendar**: Visual calendar interface for managing scheduled posts
- **Analytics Integration**: Track scheduled post performance and engagement
- **Team Collaboration**: Shared scheduling with approval workflows
- **Advanced Templates**: Create and reuse scheduling templates
- **Smart Recommendations**: AI-powered optimal timing based on audience data

### Technical Improvements
- **Queue System**: Redis-based job queue for better scalability
- **Microservices**: Split scheduler into separate service
- **Real-time Updates**: WebSocket notifications for scheduling status
- **Advanced Monitoring**: Prometheus metrics and Grafana dashboards
- **Multi-timezone Support**: Enhanced timezone handling for global users
- **Content Versioning**: Track changes to scheduled content

## Installation & Setup

### Prerequisites
- Python 3.8+
- MongoDB 4.4+
- LinkedIn Developer Account
- React/Node.js 18+ environment
- Groq API key

### Backend Setup
```bash
# Install dependencies
cd backend
pip install -r requirements.txt

# Configure environment variables
cp .env.example .env
# Edit .env with your LinkedIn OAuth credentials

# Start the server (scheduler starts automatically)
python main.py
```

### Frontend Setup
```bash
# Install dependencies
cd frontend
npm install

# Start development server
npm run dev
```

### Verification Steps
1. **Health Check**: `GET /health/scheduler`
2. **LinkedIn Connection**: Test OAuth flow
3. **Schedule Test**: Schedule a post 1 minute in future
4. **Monitor Logs**: Watch for scheduler activity

## Monitoring & Troubleshooting

### Health Monitoring
```python
# Check scheduler status
GET /health/scheduler

# Response
{
  "scheduler_running": true,
  "pending_posts": 5,
  "last_check": "2024-12-20T15:45:30+05:30",
  "next_check": "2024-12-20T15:46:30+05:30"
}
```

### Common Issues

1. **Scheduler Not Running**
   ```bash
   # Check server logs for scheduler startup
   tail -f server.log | grep "scheduler"
   
   # Restart server if needed
   python main.py
   ```

2. **Posts Not Publishing**
   ```python
   # Check LinkedIn token validity
   GET /auth/social-connections
   
   # Look for expired tokens
   "linkedin": {
     "is_connected": false,
     "error": "Token expired"
   }
   ```

3. **Timezone Issues**
   ```python
   # All times stored in IST
   # Frontend should display in user's local timezone
   scheduled_time = moment(post.scheduled_time).local();
   ```

4. **Rate Limiting**
   ```python
   # Monitor LinkedIn API limits
   logger.warning(f"LinkedIn rate limit approaching: {remaining_calls}/day")
   ```

### Debug Logging
```python
# Enable debug mode
logging.basicConfig(level=logging.DEBUG)

# Key log messages to watch for:
"LinkedIn post scheduler started"
"Processing pending posts: found X posts"
"Successfully posted to LinkedIn: {post_url}"
"Failed to post after 3 attempts: {error}"
```

## Conclusion

The LinkedIn scheduling feature provides a professional, reliable way to schedule social media content while maintaining immediate publishing capabilities. The robust backend architecture ensures reliability and scalability, while the modern UI provides an excellent user experience.

Key benefits:
- **Professional Scheduling**: Enterprise-grade scheduling with retry logic
- **User-Friendly Interface**: Intuitive design with smart suggestions
- **Reliable Publishing**: Background daemon with comprehensive error handling
- **Future-Ready**: Built for scalability and multi-platform expansion

The system successfully handles the complexity of OAuth tokens, timezone conversions, and background processing while providing a seamless user experience for content creators.

---

**Need Help?** Check the troubleshooting section above or contact the development team for additional support.