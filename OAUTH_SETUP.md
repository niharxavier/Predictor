# OAuth Setup Guide

This guide explains how to set up OAuth authentication for Gmail, Slack, Notion, and Google Calendar so users can connect their accounts through the web interface.

## Overview

Each service requires:
1. Creating an OAuth application in the service's developer console
2. Configuring redirect URLs
3. Adding credentials to your `.env` file
4. Users clicking "Connect" in the web UI to authorize

---

## 1. Google (Gmail & Calendar)

### A. Create OAuth Credentials

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select an existing one
3. Enable APIs:
   - Go to **APIs & Services > Library**
   - Search and enable **Gmail API**
   - Search and enable **Google Calendar API**

4. Create OAuth Credentials:
   - Go to **APIs & Services > Credentials**
   - Click **Create Credentials > OAuth 2.0 Client ID**
   - Configure OAuth consent screen if prompted:
     - User Type: **External**
     - App name: `Life Predictor`
     - User support email: Your email
     - Developer contact: Your email
     - Scopes: Add these scopes:
       - `https://www.googleapis.com/auth/gmail.readonly`
       - `https://www.googleapis.com/auth/calendar.readonly`
   - Application type: **Web application**
   - Name: `Life Predictor Web`
   - Authorized redirect URIs:
     ```
     http://localhost:8000/api/auth/google/callback
     http://localhost:3000/auth/google/callback
     ```
   - Click **Create**

5. Download the credentials:
   - Click the download icon next to your OAuth 2.0 Client ID
   - Save as `google_credentials.json`

### B. Add to .env

```env
# Google OAuth
GOOGLE_CLIENT_ID=your-client-id.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=your-client-secret
GOOGLE_REDIRECT_URI=http://localhost:8000/api/auth/google/callback
```

---

## 2. Slack

### A. Create Slack App

1. Go to [Slack API](https://api.slack.com/apps)
2. Click **Create New App > From scratch**
3. App Name: `Life Predictor`
4. Pick a workspace to develop your app in

5. Configure OAuth & Permissions:
   - Go to **OAuth & Permissions**
   - Add Redirect URL:
     ```
     http://localhost:8000/api/auth/slack/callback
     ```
   - Scroll to **Scopes** and add these **User Token Scopes**:
     - `channels:history` - View messages in public channels
     - `channels:read` - View basic channel info
     - `groups:history` - View messages in private channels
     - `groups:read` - View basic private channel info
     - `im:history` - View messages in DMs
     - `mpim:history` - View messages in group DMs
     - `users:read` - View people in workspace

6. Install to Workspace:
   - Scroll up and click **Install to Workspace**
   - Authorize the app

7. Get credentials:
   - Copy **OAuth Tokens** (you'll get this after user authorizes)
   - Copy **Client ID** and **Client Secret** from **Basic Information**

### B. Add to .env

```env
# Slack OAuth
SLACK_CLIENT_ID=your-slack-client-id
SLACK_CLIENT_SECRET=your-slack-client-secret
SLACK_REDIRECT_URI=http://localhost:8000/api/auth/slack/callback
```

---

## 3. Notion

### A. Create Notion Integration

1. Go to [Notion Integrations](https://www.notion.so/my-integrations)
2. Click **New integration**
3. Name: `Life Predictor`
4. Associated workspace: Select your workspace
5. Capabilities:
   - ✅ Read content
   - ✅ No user information
6. Click **Submit**

7. Copy the **Internal Integration Token** (this is your API key)

### B. For OAuth (Optional - for multi-user):

1. In your integration settings, go to **Distribution**
2. Make integration public
3. Configure OAuth:
   - Redirect URI:
     ```
     http://localhost:8000/api/auth/notion/callback
     ```
4. Copy **OAuth client ID** and **OAuth client secret**

### C. Add to .env

For single-user (API key):
```env
# Notion API Key (single user)
NOTION_API_KEY=secret_your-notion-integration-token
```

For multi-user (OAuth):
```env
# Notion OAuth (multi-user)
NOTION_CLIENT_ID=your-notion-oauth-client-id
NOTION_CLIENT_SECRET=your-notion-oauth-client-secret
NOTION_REDIRECT_URI=http://localhost:8000/api/auth/notion/callback
```

### D. Share Pages with Integration

For users to access their Notion pages:
1. Open a Notion page
2. Click **Share**
3. Click **Invite**
4. Search for your integration name (`Life Predictor`)
5. Click **Invite**

Repeat for all pages/databases you want to access.

---

## 4. Complete .env File Example

Here's a complete example of your `.env` file with all OAuth credentials:

```env
# ===== Claude API =====
ANTHROPIC_API_KEY=sk-ant-your-anthropic-api-key

# ===== OpenAI API (for Whisper transcription and OpenViking embeddings) =====
OPENAI_API_KEY=sk-your-openai-api-key

# ===== Google OAuth (Gmail & Calendar) =====
GOOGLE_CLIENT_ID=your-client-id.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=your-client-secret
GOOGLE_REDIRECT_URI=http://localhost:8000/api/auth/google/callback

# ===== Slack OAuth =====
SLACK_CLIENT_ID=your-slack-client-id
SLACK_CLIENT_SECRET=your-slack-client-secret
SLACK_REDIRECT_URI=http://localhost:8000/api/auth/slack/callback

# ===== Notion =====
# Option 1: Simple API Key (single user)
NOTION_API_KEY=secret_your-notion-integration-token

# Option 2: OAuth (multi-user) - comment out NOTION_API_KEY if using OAuth
# NOTION_CLIENT_ID=your-notion-oauth-client-id
# NOTION_CLIENT_SECRET=your-notion-oauth-client-secret
# NOTION_REDIRECT_URI=http://localhost:8000/api/auth/notion/callback
```

---

## 5. How Users Connect Their Accounts

### Via Web Interface:

1. User opens http://localhost:3000
2. Clicks **Data Sources** tab
3. Clicks **Connect Gmail**, **Connect Slack**, etc.
4. Gets redirected to the service's authorization page
5. Authorizes the app
6. Gets redirected back to your app
7. Backend receives the authorization code and exchanges it for access tokens
8. Tokens are stored securely for future API calls

### Security Notes:

- **Tokens are stored encrypted** in the database
- **Refresh tokens** are used to automatically renew access
- **Users can revoke access** at any time through the service's settings
- **Scopes are minimal** - only requesting read access

---

## 6. Testing the Setup

1. **Restart Docker containers** after adding credentials:
   ```bash
   docker compose restart
   ```

2. **Open the frontend**:
   ```
   http://localhost:3000
   ```

3. **Go to Data Sources tab**

4. **Click "Connect Gmail"** (or any service)

5. **You should see**:
   - Redirect to Google/Slack/Notion login
   - Authorization screen
   - Redirect back with success message

6. **Check logs**:
   ```bash
   docker logs predictor-integration
   ```

---

## 7. Troubleshooting

### "Redirect URI mismatch" error:
- Make sure the redirect URI in your OAuth app settings **exactly matches** the one in your .env file
- Check for trailing slashes, http vs https, etc.

### "Invalid client" error:
- Double-check your Client ID and Client Secret
- Make sure there are no extra spaces in your .env file

### "Access denied" error:
- User canceled the authorization
- Or required scopes are not enabled in your OAuth app

### Tokens not being saved:
- Check Docker logs: `docker logs predictor-integration`
- Verify the database connection is working
- Check file permissions in the credentials directory

---

## 8. Production Deployment

When deploying to production:

1. **Update redirect URIs** to your production domain:
   ```
   https://yourdomain.com/api/auth/google/callback
   https://yourdomain.com/api/auth/slack/callback
   https://yourdomain.com/api/auth/notion/callback
   ```

2. **Update .env** with new redirect URIs

3. **Enable HTTPS** (required for OAuth in production)

4. **Use secure token storage** (database with encryption)

5. **Verify OAuth apps** (submit for verification with Google, Slack if needed for public use)

---

## Summary

| Service | Setup Complexity | Notes |
|---------|-----------------|-------|
| Gmail | Medium | Need Google Cloud project, enable APIs |
| Calendar | Medium | Same OAuth app as Gmail |
| Slack | Easy | Straightforward app creation |
| Notion | Easy | Simple integration for single user, OAuth for multi-user |

All services are now ready for users to connect through the web interface!
