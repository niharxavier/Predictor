# OAuth Setup Instructions for Claude for Chrome

These instructions are for an AI agent (Claude for Chrome) to set up OAuth applications for Gmail, Slack, Notion, and Google Calendar.

---

## PART 1: GOOGLE OAUTH (Gmail & Calendar)

### Step 1: Access Google Cloud Console

1. Navigate to: https://console.cloud.google.com/
2. Wait for the page to fully load

### Step 2: Create or Select Project

**IF you see "Select a project" dropdown at the top:**
1. Click on the project dropdown (top left, near "Google Cloud")
2. Click "NEW PROJECT" button
3. Enter project name: `Life Predictor`
4. Click "CREATE"
5. Wait for project creation (may take 10-30 seconds)
6. Select the newly created "Life Predictor" project from the dropdown

**IF you already have projects:**
- You can use an existing project OR create a new one as above

### Step 3: Enable Gmail API

1. Click on the hamburger menu (☰) in top-left
2. Navigate to: **APIs & Services** > **Library**
3. In the search bar, type: `Gmail API`
4. Click on "Gmail API" from the results
5. Click the blue "ENABLE" button
6. Wait for it to enable (shows green checkmark)

### Step 4: Enable Google Calendar API

1. Click the back arrow or navigate back to **APIs & Services** > **Library**
2. In the search bar, type: `Google Calendar API`
3. Click on "Google Calendar API" from the results
4. Click the blue "ENABLE" button
5. Wait for it to enable

### Step 5: Configure OAuth Consent Screen

1. Navigate to: **APIs & Services** > **OAuth consent screen** (use left sidebar)
2. Select User Type: **External**
3. Click "CREATE" button

**On the OAuth consent screen form:**

4. Fill in the form:
   - App name: `Life Predictor`
   - User support email: **[HUMAN: Enter your email address]**
   - App logo: Leave empty (optional)
   - Application home page: Leave empty (optional)
   - Application privacy policy link: Leave empty (optional)
   - Application terms of service link: Leave empty (optional)
   - Authorized domains: Leave empty
   - Developer contact information: **[HUMAN: Enter your email address]**

5. Click "SAVE AND CONTINUE"

**Scopes page:**
6. Click "ADD OR REMOVE SCOPES"
7. In the filter box, search for: `gmail.readonly`
8. Check the box for: `https://www.googleapis.com/auth/gmail.readonly`
9. In the filter box, search for: `calendar.readonly`
10. Check the box for: `https://www.googleapis.com/auth/calendar.readonly`
11. Scroll down and click "UPDATE"
12. Click "SAVE AND CONTINUE"

**Test users page:**
13. Click "ADD USERS"
14. Enter: **[HUMAN: Enter your Gmail address]**
15. Click "ADD"
16. Click "SAVE AND CONTINUE"

**Summary page:**
17. Review and click "BACK TO DASHBOARD"

### Step 6: Create OAuth Credentials

1. Navigate to: **APIs & Services** > **Credentials** (left sidebar)
2. Click "+ CREATE CREDENTIALS" at the top
3. Select "OAuth client ID"

**On the Create OAuth client ID page:**

4. Application type: Select **Web application**
5. Name: `Life Predictor Web Client`
6. Under "Authorized JavaScript origins":
   - Click "ADD URI"
   - Enter: `http://localhost:3000`
7. Under "Authorized redirect URIs":
   - Click "ADD URI"
   - Enter: `http://localhost:8000/api/auth/google/callback`
8. Click "CREATE"

**OAuth client created popup will appear:**

9. **[HUMAN: Copy the Client ID and Client Secret - you'll need these for the .env file]**
10. Click "DOWNLOAD JSON" button to save the credentials file (optional backup)
11. Click "OK" to close the popup

### Step 7: Record Google Credentials

**[HUMAN: Please provide the following information:]**
- Google Client ID: `_________________________________`
- Google Client Secret: `_________________________________`

---

## PART 2: SLACK OAUTH

### Step 1: Access Slack API

1. Navigate to: https://api.slack.com/apps
2. Sign in to your Slack account if prompted

### Step 2: Create Slack App

1. Click the green "Create New App" button
2. Select "From scratch"

**In the modal:**
3. App Name: `Life Predictor`
4. Pick a workspace: **[HUMAN: Select your workspace from the dropdown]**
5. Click "Create App"

### Step 3: Configure OAuth & Permissions

1. In the left sidebar, click "OAuth & Permissions"
2. Scroll down to "Redirect URLs" section
3. Click "Add New Redirect URL"
4. Enter: `http://localhost:8000/api/auth/slack/callback`
5. Click "Add"
6. Click "Save URLs"

### Step 4: Add User Token Scopes

1. Scroll down to "Scopes" section
2. Under "User Token Scopes", click "Add an OAuth Scope" for each of these:
   - `channels:history`
   - `channels:read`
   - `groups:history`
   - `groups:read`
   - `im:history`
   - `mpim:history`
   - `users:read`

### Step 5: Get Slack Credentials

1. In the left sidebar, click "Basic Information"
2. Scroll down to "App Credentials" section
3. **[HUMAN: Copy Client ID and Client Secret - you'll need these]**

### Step 6: Record Slack Credentials

**[HUMAN: Please provide the following information:]**
- Slack Client ID: `_________________________________`
- Slack Client Secret: `_________________________________`

---

## PART 3: NOTION OAUTH

**Note:** Notion has two modes:
- **Simple Mode**: Use an internal integration (single user, easier)
- **OAuth Mode**: Public integration (multi-user, more complex)

### OPTION A: Simple Mode (Recommended for Single User)

### Step 1: Create Notion Integration

1. Navigate to: https://www.notion.so/my-integrations
2. Sign in to Notion if prompted
3. Click "+ New integration" button

**In the integration form:**
4. Name: `Life Predictor`
5. Associated workspace: **[HUMAN: Select your workspace]**
6. Logo: Leave empty (optional)
7. Under "Capabilities":
   - Check: ✅ Read content
   - Check: ✅ Read comments
   - Uncheck: ⬜ Update content
   - Uncheck: ⬜ Insert content
8. Under "Content Capabilities":
   - Select: "No user information"
9. Click "Submit"

### Step 2: Get Integration Token

1. On the integration page, find "Internal Integration Token"
2. Click "Show" to reveal the token
3. **[HUMAN: Copy the token - it starts with "secret_"]**

### Step 3: Record Notion Credentials

**[HUMAN: Please provide the following information:]**
- Notion API Key: `secret__________________________________`

### Step 4: Share Pages with Integration

**[HUMAN: For each Notion page/database you want to access:]**
1. Open the Notion page
2. Click "Share" in the top right
3. Click "Invite"
4. Search for "Life Predictor"
5. Click "Invite"

---

### OPTION B: OAuth Mode (For Multi-User)

### Step 1: Create Public Integration

1. Navigate to: https://www.notion.so/my-integrations
2. Click "+ New integration"
3. Name: `Life Predictor`
4. Associated workspace: **[HUMAN: Select your workspace]**
5. Capabilities: Same as Option A
6. Click "Submit"

### Step 2: Enable OAuth

1. On the integration page, go to "Distribution" tab
2. Toggle "Make public" to ON
3. Under "OAuth Domain & URIs":
   - Redirect URI: Enter `http://localhost:8000/api/auth/notion/callback`
4. Click "Submit"

### Step 3: Get OAuth Credentials

1. In "Distribution" tab, find "OAuth Configuration"
2. **[HUMAN: Copy OAuth client ID and OAuth client secret]**

### Step 4: Record Notion OAuth Credentials

**[HUMAN: Please provide the following information:]**
- Notion Client ID: `_________________________________`
- Notion Client Secret: `_________________________________`

---

## PART 4: UPDATE .ENV FILE

### Instructions for Human:

1. Open your `.env` file in the project root: `C:\Users\nihar\Downloads\Predictor\.env`

2. Add the following lines (replace the placeholders with the actual values you copied):

```env
# ===== Google OAuth (Gmail & Calendar) =====
GOOGLE_CLIENT_ID=<your-google-client-id-here>
GOOGLE_CLIENT_SECRET=<your-google-client-secret-here>
GOOGLE_REDIRECT_URI=http://localhost:8000/api/auth/google/callback

# ===== Slack OAuth =====
SLACK_CLIENT_ID=<your-slack-client-id-here>
SLACK_CLIENT_SECRET=<your-slack-client-secret-here>
SLACK_REDIRECT_URI=http://localhost:8000/api/auth/slack/callback

# ===== Notion =====
# Option A: Simple mode (single user)
NOTION_API_KEY=<your-notion-api-key-starting-with-secret_>

# Option B: OAuth mode (multi-user) - only use if you chose Option B
# NOTION_CLIENT_ID=<your-notion-client-id-here>
# NOTION_CLIENT_SECRET=<your-notion-client-secret-here>
# NOTION_REDIRECT_URI=http://localhost:8000/api/auth/notion/callback
```

3. Save the file

---

## PART 5: RESTART DOCKER SERVICES

### Instructions for Human:

1. Open a terminal/command prompt
2. Navigate to project directory:
   ```bash
   cd C:\Users\nihar\Downloads\Predictor
   ```

3. Restart Docker services:
   ```bash
   docker compose restart
   ```

4. Wait for services to be healthy (about 30 seconds)

5. Verify all services are running:
   ```bash
   docker ps
   ```

---

## PART 6: TEST THE OAUTH SETUP

### Instructions for Human:

1. Open browser and navigate to: http://localhost:3000

2. Click on "Data Sources" tab

3. You should see:
   - Gmail with "Connect Gmail" button
   - Slack with "Connect Slack" button
   - Notion with "Connect Notion" button
   - Google Calendar with "Connect Google Calendar" button

4. Click "Connect Gmail" button:
   - You'll be redirected to Google login
   - Sign in with your Google account
   - Click "Allow" to grant permissions
   - You'll be redirected back to the app
   - Gmail should now show as "Connected" with a green badge

5. Repeat for Slack:
   - Click "Connect Slack"
   - Authorize the app
   - Should show as "Connected"

6. Repeat for Notion:
   - Click "Connect Notion"
   - Authorize the app
   - Should show as "Connected"

7. Test data import:
   - Click "Import Data" button for any connected service
   - Should see success message with number of items imported

---

## SUMMARY CHECKLIST

**Human must complete these tasks:**

- [ ] Part 1: Google OAuth setup
  - [ ] Created/selected Google Cloud project
  - [ ] Enabled Gmail API
  - [ ] Enabled Google Calendar API
  - [ ] Configured OAuth consent screen
  - [ ] Created OAuth credentials
  - [ ] Copied Client ID and Client Secret

- [ ] Part 2: Slack OAuth setup
  - [ ] Created Slack app
  - [ ] Added redirect URL
  - [ ] Added user token scopes
  - [ ] Copied Client ID and Client Secret

- [ ] Part 3: Notion setup
  - [ ] Created Notion integration
  - [ ] Copied API key OR OAuth credentials
  - [ ] Shared Notion pages with integration (if using API key)

- [ ] Part 4: Updated .env file
  - [ ] Added all credentials to .env
  - [ ] Saved the file

- [ ] Part 5: Restarted services
  - [ ] Ran `docker compose restart`
  - [ ] Verified all containers are healthy

- [ ] Part 6: Tested OAuth
  - [ ] Connected Gmail successfully
  - [ ] Connected Slack successfully
  - [ ] Connected Notion successfully
  - [ ] Tested data import

---

## TROUBLESHOOTING

**If you get "Redirect URI mismatch":**
- Double-check that redirect URIs in OAuth apps exactly match:
  - Google: `http://localhost:8000/api/auth/google/callback`
  - Slack: `http://localhost:8000/api/auth/slack/callback`
  - Notion: `http://localhost:8000/api/auth/notion/callback`

**If you get "Invalid client":**
- Verify Client ID and Client Secret in .env have no extra spaces
- Make sure you copied the full values

**If data import fails:**
- Check Docker logs: `docker logs predictor-integration`
- Verify tokens were saved: Check `integration-service/credentials/tokens/` directory

---

## NOTES FOR CLAUDE FOR CHROME

**Human input required at these points:**
1. Entering email addresses in Google OAuth consent screen
2. Selecting Slack workspace
3. Selecting Notion workspace
4. Copying and providing all Client IDs and Secrets
5. Updating the .env file with credentials
6. Running Docker commands
7. Testing the OAuth flows in the browser

**What you can automate:**
- Navigating to URLs
- Clicking buttons and links
- Filling in text fields with provided values
- Following the step-by-step process

**At each "HUMAN:" marker, pause and request the required information before proceeding.**
