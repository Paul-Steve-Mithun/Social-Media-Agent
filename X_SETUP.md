# X (Twitter) Integration Setup Guide

This guide explains how to set up and use the X (Twitter) integration in the Simbli Content Creation platform.

## Prerequisites

1. X Developer Account
2. X App with OAuth 2.0 enabled
3. Backend server running
4. Frontend application running

## X Developer Setup

### 1. Create X Developer Account

1. Go to [X Developer Portal](https://developer.x.com/)
2. Sign in with your X account
3. Apply for a developer account if you don't have one

### 2. Create a New App

1. In the developer portal, click "Create App"
2. Fill in the app details:
   - App name: `Simbli Content Creation`
   - App description: `AI-powered social media content creation platform`
   - Use case: Select appropriate use case
3. Click "Create"

### 3. Configure OAuth 2.0 Settings

1. In your app dashboard, go to "Settings" → "User authentication settings"
2. Enable OAuth 2.0
3. Set the following:
   - **App permissions**: Read and Write
   - **Type of App**: Web App
   - **Callback URLs**: `http://localhost:8000/auth/x/callback`
   - **Website URL**: `http://localhost:5173`
4. Save the settings

### 4. Get OAuth Credentials

1. Go to "Keys and tokens" tab
2. Copy the following:
   - **Client ID** (API Key)
   - **Client Secret** (API Secret)
3. Keep these secure - you'll need them for the backend configuration

## Backend Configuration

### 1. Environment Variables

Add the following to your `.env` file in the backend directory:

```env
# X (Twitter) OAuth Configuration
X_CLIENT_ID=your_x_client_id_here
X_CLIENT_SECRET=your_x_client_secret_here
X_REDIRECT_URI=http://localhost:8000/auth/x/callback
```

### 2. Database Collections

The X integration uses the following MongoDB collections:
- `x_connections` - Stores user X account connections
- `oauth_states` - Stores OAuth state for security
- `scheduled_posts` - Stores scheduled X posts (shared with LinkedIn)

### 3. Start the Backend

The X scheduler will automatically start when you run the backend:

```bash
cd backend
uvicorn main:app --reload
```

## Frontend Integration

### 1. Social Connections Page

The X integration is automatically available in the Social Connections page. Users can:
- Connect their X account
- View connection status
- Disconnect their account

### 2. Content Generation

When generating content for Twitter/X:
1. Select "Twitter" as the platform
2. Generate content using AI
3. Post directly to X or schedule for later

### 3. Chat Interface

The chat interface supports X posting:
- Ask to create content for Twitter/X
- Post immediately or schedule
- View posting history

## API Endpoints

### Authentication
- `GET /auth/x/connect` - Generate OAuth URL
- `GET /auth/x/callback` - Handle OAuth callback
- `GET /auth/x/connections` - Get user's X connections
- `DELETE /auth/x/connections/{id}` - Disconnect X account

### Posting
- `POST /auth/x/post/{content_id}` - Post content immediately
- `POST /auth/x/schedule/{content_id}` - Schedule a post
- `GET /auth/x/scheduled-posts` - Get scheduled posts
- `DELETE /auth/x/scheduled-posts/{id}` - Cancel scheduled post
- `GET /auth/x/suggested-times` - Get suggested posting times

### Content Generation
- `POST /content/publish/{content_id}` - Publish content (supports X)

## Features

### 1. OAuth 2.0 Authentication
- Secure OAuth 2.0 flow with PKCE
- Automatic token refresh
- Profile data retrieval

### 2. Content Posting
- Text-only posts
- Posts with images
- Hashtag support
- Character limit compliance

### 3. Scheduling
- Schedule posts for future publishing
- Suggested posting times based on best practices
- Automatic retry on failure
- Post status tracking

### 4. Image Support
- Upload images to X
- Support for multiple image formats
- Automatic image processing

## Best Practices

### 1. Content Guidelines
- Keep posts under 280 characters
- Use relevant hashtags
- Include engaging visuals when possible
- Post during peak engagement hours

### 2. Scheduling
- Use suggested posting times
- Avoid posting too frequently
- Consider your audience's timezone
- Mix content types

### 3. Security
- Never share OAuth credentials
- Use environment variables for configuration
- Regularly rotate access tokens
- Monitor for suspicious activity

## Troubleshooting

### Common Issues

1. **OAuth Error**: Check callback URL configuration
2. **Token Expired**: Reconnect your X account
3. **Post Failed**: Check content length and format
4. **Image Upload Failed**: Verify image format and size

### Debug Mode

Enable debug logging by setting the log level:

```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

### Support

For issues with the X integration:
1. Check the backend logs
2. Verify OAuth configuration
3. Test with X's API documentation
4. Contact the development team

## Security Notes

- OAuth tokens are encrypted in the database
- State parameters prevent CSRF attacks
- Tokens are automatically refreshed
- Failed authentication attempts are logged
- User consent is required for all permissions

## Future Enhancements

Planned features for the X integration:
- Thread posting support
- Quote tweet functionality
- Analytics integration
- Bulk posting capabilities
- Advanced scheduling options

