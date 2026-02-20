# Troubleshooting: 401 Unauthorized on /mfa/enable

## Issue
Getting `401 Unauthorized` when calling `/mfa/enable` even after logging in and authorizing.

## Step-by-Step Debugging

### Step 1: Verify Login Token

1. **Call `/login` endpoint:**
   ```json
   POST /login
   {
     "email": "poojacore2web@gmail.com",
     "password": "ABC12345"
   }
   ```

2. **Check the response:**
   - Should return: `{"access_token": "eyJ...", "token_type": "bearer"}`
   - Copy the ENTIRE `access_token` value (it's a long string)

3. **Verify token is valid:**
   - Token should start with `eyJ`
   - Token should be very long (hundreds of characters)
   - Token should NOT include "Bearer " prefix

### Step 2: Authorize in Swagger UI

**IMPORTANT:** There are TWO ways to authorize in Swagger. Try BOTH:

#### Method A: Using the "Authorize" Button (Recommended)

1. Click the green **"Authorize"** button at the top right
2. You'll see a dialog with "Available authorizations"
3. Find the security scheme (usually named after your OAuth2 scheme)
4. In the "Value" field, paste **ONLY the token** (no "Bearer " prefix)
   - ✅ Correct: `eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...`
   - ❌ Wrong: `Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...`
5. Click **"Authorize"**
6. You should see a lock icon 🔒 next to protected endpoints
7. Click **"Close"**

#### Method B: Manual Header (If Method A doesn't work)

1. In the `/mfa/enable` endpoint, expand the request
2. Look for "Authorization" or "Headers" section
3. Add header:
   - Key: `Authorization`
   - Value: `Bearer <your-token>` (WITH "Bearer " prefix this time!)

### Step 3: Check Server Logs

After adding better logging, check your server console/terminal. You should see:

```
INFO: Authentication attempt - Token received: True, Token length: XXX
INFO: Attempting to decode token: eyJhbGciOiJIUzI1NiIs...
```

**If you see:**
- `Token received: False` → Token is not being sent (authorization issue)
- `Failed to decode token` → Token is invalid or expired
- `Successfully authenticated user: ...` → Authentication worked!

### Step 4: Common Issues & Solutions

#### Issue 1: "No token provided"
**Cause:** Token not being sent in Authorization header

**Solutions:**
- Make sure you clicked "Authorize" and then "Close"
- Try Method B (manual header) above
- Refresh Swagger UI and try again
- Check if lock icon 🔒 appears next to `/mfa/enable`

#### Issue 2: "Invalid or expired token"
**Cause:** Token expired (tokens expire after 30 minutes) or token is corrupted

**Solutions:**
- Login again to get a fresh token
- Make sure you copied the ENTIRE token (it's very long)
- Don't add/remove any characters from the token

#### Issue 3: Token format wrong
**Cause:** Token includes "Bearer " prefix when it shouldn't (or vice versa)

**Solutions:**
- In Swagger "Authorize" dialog: Use token WITHOUT "Bearer "
- In manual header: Use token WITH "Bearer " prefix

### Step 5: Test with curl (Alternative)

If Swagger still doesn't work, test with curl:

```bash
# First, login and get token
curl -X POST "http://127.0.0.1:8000/login" \
  -H "Content-Type: application/json" \
  -d '{"email": "poojacore2web@gmail.com", "password": "ABC12345"}'

# Copy the access_token from response, then:
curl -X POST "http://127.0.0.1:8000/mfa/enable" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_TOKEN_HERE" \
  -d '{}'
```

## Quick Checklist

- [ ] Successfully logged in at `/login`
- [ ] Copied the entire `access_token` (long string starting with `eyJ`)
- [ ] Clicked "Authorize" button in Swagger
- [ ] Pasted token in "Value" field (WITHOUT "Bearer " prefix)
- [ ] Clicked "Authorize" and then "Close"
- [ ] See lock icon 🔒 next to `/mfa/enable` endpoint
- [ ] Token is fresh (logged in within last 30 minutes)
- [ ] Checked server logs for detailed error messages

## Still Not Working?

1. **Check server console** for the detailed log messages I added
2. **Try logging in again** to get a fresh token
3. **Try the curl method** above to bypass Swagger UI
4. **Share the server log output** - it will show exactly what's wrong
