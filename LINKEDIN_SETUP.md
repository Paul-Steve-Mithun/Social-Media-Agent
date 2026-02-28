# LinkedIn OAuth Integration Setup Guide

This guide will help you set up LinkedIn OAuth integration for direct content publishing and scheduling in your Simbli application.

## Prerequisites

1. A LinkedIn account
2. LinkedIn Developer account access
3. Your Simbli application running
4. Basic understanding of OAuth 2.0 flow

## Step 1: Create LinkedIn App

1. Go to [LinkedIn Developer Portal](https://www.linkedin.com/developers/)
2. Click "Create app"
3. Fill in the required information:
   - **App name**: "Simbli Content Creator" (or your preferred name)
   - **LinkedIn Page**: Select your company page or create one
   - **Privacy policy URL**: Your app's privacy policy URL
   - **App logo**: Upload your app logo (optional)
   - **Legal agreement**: Accept LinkedIn's API Terms of Use

## Step 2: Configure OAuth Settings

1. In your LinkedIn app dashboard, go to the **Auth** tab
2. Add the following **Authorized redirect URLs for your app**:
   
   **For Development:**
   ```
   http://localhost:8000/auth/linkedin/callback
   ```
   
   **For Production:**
   ```
   https://yourdomain.com/auth/linkedin/callback
   ```

3. In the **Application credentials** section, note down:
   - **Client ID**
   - **Client Secret**

## Step 3: Request Required Permissions

1. In the **Products** tab, request access to:
   - **Share on LinkedIn** (for posting content)
   - **Sign In with LinkedIn** (for user authentication)

2. **Important**: You might need to submit your app for review depending on your use case. LinkedIn requires review for:
   - Production applications
   - Apps requesting member data
   - Apps with high usage volumes

3. **Scopes used by Simbli**:
   - `w_member_social` - Post on behalf of members
   - `r_liteprofile` - Access basic profile information

## Step 4: Update Environment Variables

Create or update your `.env` file in the backend directory:

```bash
# LinkedIn OAuth Configuration
LINKEDIN_CLIENT_ID=your_linkedin_client_id_here
LINKEDIN_CLIENT_SECRET=your_linkedin_client_secret_here
LINKEDIN_REDIRECT_URI=http://localhost:8000/auth/linkedin/callback

# Required for AI content generation
GROQ_API_KEY=your_groq_api_key_here

# MongoDB Configuration
MONGODB_URL=mongodb://localhost:27017
DATABASE_NAME=simbli_content_creation

# JWT Configuration
SECRET_KEY=your_secret_key_here
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

# Frontend URL for CORS
FRONTEND_URL=http://localhost:5173

# Optional: For high-quality image generation
STABILITY_API_KEY=your_stability_api_key_here
```

## Step 5: Install Dependencies

All required dependencies are already included in `requirements.txt`:

```bash
cd backend
pip install -r requirements.txt
```

Key dependencies for LinkedIn integration:
- `requests==2.31.0`
- `requests-oauthlib==1.3.1`
- `authlib==1.2.1`
- `pytz==2023.3`

## Step 6: Test the Integration

1. Start your backend server:
   ```bash
   cd backend
   python main.py
   ```

2. Start your frontend:
   ```bash
   cd frontend
   npm run dev
   ```

3. **Test the OAuth Flow**:
   - Open `http://localhost:5173`
   - Log into your application
   - Navigate to Dashboard
   - Look for the "Social Media" section or connections
   - Click "Connect" next to LinkedIn
   - Complete the OAuth flow
   - You should be redirected back with a success message

4. **Test Content Publishing**:
   - Generate some content using the AI chat interface
   - Click "Publish Now" - should post directly to LinkedIn
   - Or click "Schedule" to schedule for later

## API Endpoints Reference

### Authentication Endpoints
- `GET /auth/linkedin/connect` - Initiate LinkedIn OAuth flow
- `GET /auth/linkedin/callback` - Handle OAuth callback and token exchange
- `DELETE /auth/linkedin/disconnect` - Disconnect LinkedIn account
- `GET /auth/social-connections` - Get all social media connection statuses

### Content Publishing Endpoints
- `POST /content/publish/linkedin/{content_id}` - Publish content immediately to LinkedIn
- `POST /content/schedule/linkedin/{content_id}` - Schedule content for future publishing
- `GET /content/scheduled` - Get user's scheduled posts
- `DELETE /content/scheduled/{id}` - Cancel scheduled post
- `PUT /content/scheduled/{id}/reschedule` - Reschedule post
- `GET /content/schedule/suggested-times` - Get optimal posting times

## How It Works

### 1. Connection Flow
```mermaid
sequenceDiagram
    participant U as User
    participant F as Frontend
    participant B as Backend
    participant L as LinkedIn

    U->>F: Click "Connect LinkedIn"
    F->>B: GET /auth/linkedin/connect
    B->>B: Generate auth URL with state
    B->>F: Return auth URL
    F->>L: Redirect to LinkedIn OAuth
    L->>U: User authorizes app
    L->>B: Redirect to callback with code
    B->>L: Exchange code for access token
    L->>B: Return access token
    B->>B: Store token and user info
    B->>F: Redirect to success page
```

### 2. Publishing Flow
```mermaid
sequenceDiagram
    participant U as User
    participant F as Frontend
    participant B as Backend
    participant L as LinkedIn

    U->>F: Click "Publish Now"
    F->>B: POST /content/publish/linkedin/{id}
    B->>B: Validate token & content
    B->>L: Post content to LinkedIn
    L->>B: Return post URL
    B->>F: Success response
    F->>U: Show success message
```

### 3. Scheduling Flow
```mermaid
sequenceDiagram
    participant U as User
    participant F as Frontend
    participant B as Backend
    participant S as Scheduler
    participant L as LinkedIn

    U->>F: Click "Schedule" & set time
    F->>B: POST /content/schedule/linkedin/{id}
    B->>B: Store scheduled post in DB
    B->>F: Confirmation response
    
    Note over S: Background scheduler runs every 60s
    S->>B: Check for due posts
    B->>S: Return due posts
    S->>L: Publish post
    L->>S: Return result
    S->>B: Update post status
```

## Security Features

- **State Parameter**: CSRF protection during OAuth flow using cryptographically secure random states
- **Token Validation**: Automatic token validation before posting attempts
- **Secure Storage**: Tokens are encrypted and stored securely in MongoDB
- **User Authorization**: Only content owners can publish their content
- **Scope Limitation**: Only requests necessary permissions (`w_member_social`, `r_liteprofile`)
- **Expiry Handling**: Automatic detection and handling of expired tokens

## Troubleshooting

### Common Issues

1. **"LinkedIn OAuth credentials not configured"**
   - Ensure `LINKEDIN_CLIENT_ID` and `LINKEDIN_CLIENT_SECRET` are set in `.env`
   - Restart the backend server after adding environment variables
   - Check for typos in variable names

2. **"LinkedIn account not connected"**
   - User needs to complete the OAuth flow first
   - Check if the connection exists in `/auth/social-connections`
   - Verify the OAuth callback completed successfully

3. **"LinkedIn token expired"**
   - LinkedIn tokens expire after 60 days
   - User needs to reconnect their LinkedIn account
   - The app will automatically detect expired tokens

4. **"Failed to post to LinkedIn"**
   - Verify your LinkedIn app has "Share on LinkedIn" permission
   - Check if the LinkedIn app is approved for production use
   - Ensure the user's LinkedIn account has posting permissions
   - Check API rate limits

5. **"OAuth redirect_uri mismatch"**
   - Ensure the redirect URI in LinkedIn app settings exactly matches your backend URL
   - Check for trailing slashes or protocol mismatches (http vs https)

6. **"Invalid client_id or client_secret"**
   - Double-check your LinkedIn app credentials
   - Ensure there are no extra spaces or characters
   - Verify you're using the correct app's credentials

### Debug Mode

Enable detailed logging by setting the log level in your backend:

```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

This will show:
- OAuth flow details
- API request/response information
- Token validation steps
- Error details

### Testing OAuth Flow

Test the OAuth endpoints directly:

1. **Test connection initiation**:
   ```bash
   curl -H "Authorization: Bearer YOUR_JWT_TOKEN" \
        http://localhost:8000/auth/linkedin/connect
   ```

2. **Check connection status**:
   ```bash
   curl -H "Authorization: Bearer YOUR_JWT_TOKEN" \
        http://localhost:8000/auth/social-connections
   ```

## Production Considerations

### 1. SSL Certificate
- LinkedIn requires HTTPS for production OAuth redirects
- Ensure your production domain has a valid SSL certificate
- Update redirect URIs to use `https://`

### 2. Environment Variables
- Use secure environment variable management (AWS Secrets Manager, etc.)
- Never commit `.env` files to version control
- Use different LinkedIn apps for development and production

### 3. Rate Limiting
- **Personal Profiles**: 250 API calls per user per day
- **Organization Pages**: 500 API calls per organization per day
- Implement client-side rate limiting awareness
- Monitor usage in LinkedIn Developer Portal

### 4. Error Handling
- Implement comprehensive error handling for all LinkedIn API responses
- Provide clear user feedback for different error scenarios
- Log errors for monitoring and debugging

### 5. Monitoring
- Monitor OAuth success/failure rates
- Track token expiration patterns
- Set up alerts for API errors or rate limit issues

## LinkedIn API Limits & Best Practices

### API Limits
- **Share Frequency**: Follow LinkedIn's best practices for posting frequency
- **Content Guidelines**: Ensure content follows LinkedIn's professional standards
- **Rate Limits**: Monitor and respect API call limits

### Best Practices
1. **Content Quality**: Generate professional, engaging content
2. **Posting Times**: Use the suggested times feature for optimal engagement
3. **Image Usage**: Include relevant images for better engagement
4. **Hashtag Strategy**: Use relevant, professional hashtags
5. **Scheduling**: Avoid over-scheduling to prevent spam detection

## Support

If you encounter issues:

1. **Check Logs**: Review backend logs for detailed error messages
2. **Verify Credentials**: Ensure all LinkedIn app credentials are correct
3. **Test Endpoints**: Use the health check endpoints to verify functionality
4. **LinkedIn Documentation**: Refer to [LinkedIn API documentation](https://docs.microsoft.com/en-us/linkedin/)
5. **GitHub Issues**: Open an issue with detailed error information

## Next Steps

After LinkedIn integration is working:

1. **Analytics Integration**: Track post performance and engagement
2. **Advanced Scheduling**: Implement recurring posts and bulk scheduling
3. **Multi-Account Support**: Support multiple LinkedIn accounts per user
4. **Content Templates**: Create reusable content templates
5. **Team Collaboration**: Add team features for content approval workflows
6. **Other Platforms**: Extend to Twitter, Instagram, Facebook using similar patterns

## Additional Resources

- [LinkedIn Marketing API Documentation](https://docs.microsoft.com/en-us/linkedin/marketing/)
- [LinkedIn OAuth 2.0 Documentation](https://docs.microsoft.com/en-us/linkedin/shared/authentication/authorization-code-flow)
- [LinkedIn Developer Portal](https://www.linkedin.com/developers/)
- [LinkedIn API Terms of Use](https://legal.linkedin.com/api-terms-of-use)

---

**Need Help?** Contact the development team or open an issue on GitHub for additional support.