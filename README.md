# Simbli Content Creation AI Agent

An AI-powered social media content creation platform that helps users generate engaging posts for multiple platforms with built-in image generation, direct publishing, and reliable schedulers for LinkedIn, X (Twitter), and Facebook.

## 🚀 Features

- **AI-Powered Content Generation**: OpenAI GPT models (default: gpt-4o-mini)
- **Image Generation**: Stability AI (primary) with Pollinations fallback; auto-saves to `/uploads`
- **Image Analysis**: Google Gemini for smart image insights integrated into chat sessions
- **Live News Integration (GNews)**: Pull latest headlines and summaries inside chat to ground content in current events
- **Multi-Platform**: LinkedIn, X (Twitter), Facebook (Instagram manual publishing link)
- **Direct Publishing**: One-click posting to LinkedIn, X, and Facebook (pages)
- **Reliable Scheduling**: Background schedulers for LinkedIn, X, and Facebook with retry logic
- **Suggested Times**: Best-time suggestions per platform and timezone
- **Dual Databases**: MongoDB (default) or MySQL via SQLAlchemy (toggle with `use_sql`)
- **Content Editing & History**: Edit generated content and view history
- **Calendar Views**: Published and scheduled posts endpoints for calendar UIs
- **OAuth Integrations**: LinkedIn, X (OAuth 2.0 PKCE), Facebook (pages)
- **JWT Auth Utilities**: Token-based auth; `allow_unverified_jwt` for local/dev
- **Modern UI/UX**: React 18 + Tailwind CSS frontend

## 🛠️ Tech Stack

### Backend
- **Python 3.10+**
- **FastAPI**
- **MongoDB** (Motor) or **MySQL** (SQLAlchemy Async + asyncmy)
- **OpenAI API** for content generation
- **Google Gemini** for image analysis
- **Stability AI** (optional) with Pollinations fallback for images
- **OAuth**: LinkedIn, X (Twitter), Facebook
- **JWT**
- **Background Schedulers** for publishing

### Frontend
- **React 18**, **Vite**, **Tailwind CSS**
- **React Router**, **Axios**, **React Hook Form**, **React Hot Toast**, **Lucide**, **Framer Motion**, **React Dropzone**

## 📋 Prerequisites

- Python 3.10 or higher
- Node.js 18 or higher
- MongoDB (local or Atlas) or MySQL (optional)
- OpenAI API key (required for content generation)
- Google Gemini API key (for image analysis)
- LinkedIn, X, and Facebook developer credentials (for publishing)
- Stability AI API key (optional, for higher-quality images)

## 🚀 Installation & Setup

### 1. Clone the Repository

```bash
git clone <repository-url>
cd Simbli-Content-Creation-DCI
```

### 2. Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv venv

# Activate virtual environment
# On Windows:
venv\Scripts\activate
# On macOS/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Frontend Setup

```bash
cd frontend

# Install dependencies
npm install
```

### 4. Environment Variables

Create a `.env` file in the `backend` directory (field names match `backend/config.py`):

```env
# Database (Mongo default)
mongodb_url=mongodb://localhost:27017
database_name=simbli_content_creation

# Enable SQL (MySQL) instead of Mongo
use_sql=false
mysql_host=127.0.0.1
mysql_port=3306
mysql_user=root
mysql_password=
mysql_db=simbli_content_creation

# JWT
secret_key=your-secret-key-here
algorithm=HS256
access_token_expire_minutes=30
# DEV ONLY: allow decoding unverified JWTs (set false in prod)
allow_unverified_jwt=true

# OAuth - LinkedIn
linkedin_client_id=your-linkedin-client-id
linkedin_client_secret=your-linkedin-client-secret
linkedin_redirect_uri=http://localhost:8000/auth/linkedin/callback

# OAuth - X (Twitter)
x_client_id=your-x-client-id
x_client_secret=your-x-client-secret
x_redirect_uri=http://localhost:8000/auth/x/callback

# OAuth - Facebook (pages)
facebook_client_id=your-facebook-client-id
facebook_client_secret=your-facebook-client-secret
facebook_redirect_uri=http://localhost:8000/auth/facebook/callback

# AI Providers
openai_api_key=your-openai-api-key
gemini_api_key=your-gemini-api-key
stability_api_key=your-stability-api-key

# GNews (optional for news-grounded content)
gnews_api_key=your-gnews-api-key
gnews_base_url=https://gnews.io/api/v4

# Frontend URL for redirects
frontend_url=http://localhost:5173
```

### 5. API Keys Setup

#### OpenAI (Required)
1. Create an account at `https://platform.openai.com/`
2. Create an API key and add `openai_api_key` to `.env`

#### Google Gemini (Image analysis)
1. Create a key at `https://ai.google.dev/`
2. Add `gemini_api_key` to `.env`

#### LinkedIn OAuth (Required for publishing)
1. Go to [LinkedIn Developer Portal](https://www.linkedin.com/developers/)
2. Create an app and configure OAuth
3. Add redirect URI: `http://localhost:8000/auth/linkedin/callback`
4. Get Client ID and Secret

#### X (Twitter) OAuth
1. Create an app at `https://developer.twitter.com/`
2. Enable OAuth2 with PKCE, request scopes: `tweet.read tweet.write users.read offline.access`
3. Add redirect URI: `http://localhost:8000/auth/x/callback`

#### Facebook OAuth (Pages)
1. Create an app at `https://developers.facebook.com/`
2. Request permissions: `pages_manage_posts`, `pages_read_engagement`
3. Add redirect URI: `http://localhost:8000/auth/facebook/callback`

#### Stability AI (Optional)
1. Go to [Stability AI Platform](https://platform.stability.ai/)
2. Get API key for high-quality image generation
3. Add `STABILITY_API_KEY` to your `.env` file

### 6. Database Setup

MongoDB (default)
1. Install MongoDB locally or use Atlas
2. Create a database named `simbli_content_creation`
3. Collections are created on demand

MySQL (optional SQL mode)
1. Install MySQL (e.g., XAMPP) and create database `simbli_content_creation`
2. Set `use_sql=true` in `.env`
3. Tables are auto-created on startup via SQLAlchemy

## 🚀 Running the Application

### Quick Start (Windows)
```bash
start-dev.bat
```

### Quick Start (macOS/Linux)
```bash
chmod +x start-dev.sh
./start-dev.sh
```

### Manual Setup

#### Backend
```bash
cd backend

# Activate virtual environment
venv\Scripts\activate  # Windows
source venv/bin/activate  # macOS/Linux

# Run the server
python main.py

# Or using uvicorn directly
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

The backend will be available at `http://localhost:8000`

#### Frontend
```bash
cd frontend

# Start development server
npm run dev
```

The frontend will be available at `http://localhost:5173`

## 📖 API Documentation

Once the backend is running, you can access the interactive API documentation at:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

## 🔧 API Endpoints

### Health & System
- `GET /` - Welcome message and version info
- `GET /health` - Health check
- `GET /health/sql` - SQL health check (enabled when `use_sql=true`)
- `GET /health/ai` - AI service health check
- `GET /ai/models` - List available OpenAI models
- `POST /ai/set-model` - Set OpenAI model
- `GET /uploads/{filename}` - Serve uploaded images

### Authentication & Connections
- `GET /auth/me` - Get current user info (decoded from JWT)
- `POST /auth/refresh` - Refresh access token
- `GET /auth/social-connections` - Get LinkedIn/X/Facebook connection status
- Note: `POST /auth/register`, `POST /auth/login`, and `POST /auth/google` are disabled (501) in this service.

### LinkedIn
- `GET /auth/linkedin/connect`
- `GET /auth/linkedin/callback`
- `DELETE /auth/linkedin/disconnect`

### X (Twitter)
- `GET /auth/x/connect`
- `GET /auth/x/callback`
- `GET /auth/x/connections`
- `GET /auth/x/debug-profile`
- `POST /auth/x/refresh-profile`
- `DELETE /auth/x/connections/{connection_id}`
- `POST /auth/x/post/{content_id}` - Post immediately
- `POST /auth/x/schedule/{content_id}` - Schedule post
- `GET /auth/x/scheduled-posts` - List scheduled posts
- `DELETE /auth/x/scheduled-posts/{post_id}` - Cancel scheduled
- `GET /auth/x/suggested-times` - Best-time suggestions

### Facebook (Pages)
- `GET /auth/facebook/connect`
- `GET /auth/facebook/callback`
- `GET /auth/facebook/connections`
- `DELETE /auth/facebook/connections/{connection_id}`
- `POST /auth/facebook/post/{content_id}` - Post to page immediately
- `POST /auth/facebook/schedule/{content_id}` - Schedule page post
- `DELETE /auth/facebook/schedule/{scheduled_post_id}` - Cancel scheduled
- `PUT /auth/facebook/schedule/{scheduled_post_id}` - Reschedule

### Content
- `POST /content/generate` - Generate content (OpenAI)
- `POST /content/generate-image` - Generate image for content (query: `content_id`)
- `POST /content/upload-image/{content_id}` - Upload custom image
- `GET /content/{content_id}` - Get content by id
- `GET /content/` - Get user's content history
- `PUT /content/{content_id}` - Update content
- `DELETE /content/{content_id}` - Delete content
- `POST /content/publish/{platform}/{content_id}` - Publish now (linkedin|twitter|facebook)
- `GET /content/platforms/{platform}/publish-url` - Manual publish URL for unsupported platforms
- `POST /content/schedule/{platform}/{content_id}` - Schedule for later (linkedin|twitter|facebook)
- `GET /content/scheduled` - Get scheduled posts
- `DELETE /content/scheduled/{id}` - Cancel scheduled
- `PUT /content/scheduled/{id}/reschedule` - Reschedule
- `GET /content/schedule/suggested-times` - Suggested posting times

### Calendar & Public Testing (no auth)
- `GET /content/published-posts` - Published posts for calendar (auth)
- `GET /content/scheduled-posts` - Pending scheduled posts (auth)
- `POST /content/publish-public/{platform}/{content_id}` - Public test publish (LinkedIn)
- `POST /content/schedule-public/{platform}/{content_id}` - Public test scheduling (LinkedIn)
- `GET /content/published-posts-public` - Public test: published posts
- `GET /content/scheduled-posts-public` - Public test: scheduled posts

### Chat & Image Analysis
- `POST /chat/message` - Conversational assistant (auth)
- `POST /chat/message-public` - Public test
- `POST /chat/analyze-image` - Gemini-based analysis; auto-logs to chat session
- `POST /chat/analyze-image-public` - Public test
- `GET /chat/sessions` | `POST /chat/sessions` | `DELETE /chat/sessions/{session_id}`
- `GET /chat/sessions/{session_id}/messages`
- `GET /chat/test-image-analyzer`

### News (via Chat with GNews)
- Ask in chat using recency cues such as “latest”, “breaking”, “top headlines”, “trending”, “today”, or a month/timeframe
- Two modes detected automatically:
  - **Summary**: Returns a numbered markdown list of grounded summaries
  - **Create Post**: Generates platform-ready content grounded in recent articles
- Parameter extraction (AI-assisted): `q`, `lang`, `country`, `max`, `in`, `from`, `to`, `sortby`, `page`
- Example prompts:
  - “Latest AI safety news” (summary)
  - “Create a LinkedIn post about today’s GenAI regulation updates” (create post)

## 🎯 Usage

1. **Sign Up/Login**: Create an account or sign in with Google
2. **Connect LinkedIn**: Link your LinkedIn account for direct publishing (optional)
3. **Select Platform & Domain**: Choose your target social media platform and content domain
4. **Generate Content**: Describe what you want to create in natural language
5. **Review & Edit**: Review the AI-generated content and make any necessary edits
6. **Add Images**: Generate AI images or upload custom images
7. **Publish or Schedule**: 
   - Click "Publish Now" for immediate posting
   - Click "Schedule" to set a future publish time with smart suggestions

## 🎨 Customization

### Adding New Platforms
1. Update the `SocialPlatform` enum in `models.py`
2. Add platform-specific logic in `ai_service.py`
3. Update the frontend platform selection
4. Implement OAuth and publishing logic

### Adding New Domains
1. Update the `ContentDomain` enum in `models.py`
2. Modify AI prompts in `ai_service.py` for domain-specific content

### AI Model Configuration
- Default model: `gpt-4o-mini`
- Switch models via API: `POST /ai/set-model`
- View available models: `GET /ai/models`

## 🔧 Advanced Features

### Scheduling
- **Background Schedulers**: LinkedIn, X, and Facebook run every 60s
- **Smart Timing**: Suggested posting times per platform
- **Retry Logic**: Automatic retries (up to 3) on failure
- **Timezone Handling**: Mongo mode uses IST; SQL mode stores UTC

### Image Generation
- **Primary**: Stability AI Stable Diffusion XL (high quality)
- **Fallback**: Pollinations API (free, reliable)
- **Smart Prompts**: Domain-specific image generation
- **Automatic Integration**: Generated images auto-attach to content

### Authentication & Security
- **JWT Tokens** with refresh
- **OAuth**: LinkedIn, X (PKCE), Facebook Pages
- **CORS**: Configured in FastAPI
- **Input Validation** with Pydantic v2

## 🐛 Troubleshooting

### Common Issues

1. **OpenAI API Error**
   - Verify `openai_api_key`
   - Check quota and network
   - Test: `GET /health/ai`

2. **Database Connection Error**
   - Ensure MongoDB is running
   - Or ensure MySQL is running and `use_sql=true`
   - Verify credentials/DSN in `.env`

3. **LinkedIn/X/Facebook Issues**
4. **GNews Issues**
   - Ensure `gnews_api_key` is set
   - Verify `gnews_base_url` (default `https://gnews.io/api/v4`)
   - Try simpler queries (English default `lang=en`, `max` ≤ 10)
   - Verify OAuth credentials in LinkedIn Developer Portal
   - Do the same for X Developer Portal and Facebook Developers
   - Check redirect URIs and required permissions

4. **Image Generation Fails**
   - Check Stability AI API key (optional)
   - Fallback to Pollinations should work automatically
   - Verify internet connection

5. **Frontend Build Issues**
   - Clear node_modules: `rm -rf node_modules && npm install`
   - Check Node.js version compatibility (18+)
   - Verify all dependencies are installed

6. **Scheduling Not Working**
   - Verify social connection and token validity
   - Confirm schedulers started (see server logs)
   - Use SQL health: `GET /health/sql` when in SQL mode

## 📊 Performance & Monitoring

### Health Checks
- Main service: `GET /health`
- AI service: `GET /health/ai`
- Model status: `GET /ai/models`

### Logging
- Application logs in console
- Structured logging for debugging
- Error tracking for failed operations

### Background Tasks
- LinkedIn scheduler runs every 60 seconds
- Automatic retry logic for failed posts
- Graceful error handling and recovery

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- Groq AI for advanced content generation
- Stability AI for high-quality image generation
- FastAPI for the robust backend framework
- React and Tailwind CSS for the beautiful frontend
- LinkedIn Developer Platform for publishing capabilities
- The open-source community for various libraries and tools

## 📞 Support

If you encounter any issues or have questions:
1. Check the troubleshooting section
2. Review the API documentation at `/docs`
3. Test health endpoints for service status
4. Open an issue on GitHub
5. Contact the development team

---

**Happy Content Creating! 🚀**

*Built with ❤️ using cutting-edge AI technology*