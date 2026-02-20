# Fix: Swagger UI Authorization Not Working

## The Problem
Swagger UI's "Authorize" button might not be sending the token correctly with OAuth2PasswordBearer.

## Solution 1: Use Swagger's Authorize Button Correctly

1. **Login first:**
   ```
   POST /login
   {
     "email": "poojacore2web@gmail.com",
     "password": "ABC12345"
   }
   ```

2. **Copy the access_token** (the entire long string)

3. **Click the green "Authorize" button** at the top right

4. **In the dialog that opens:**
   - You should see a security scheme (might be named "OAuth2PasswordBearer" or similar)
   - There should be a field to enter the token
   - **IMPORTANT:** Enter ONLY the token value (no "Bearer " prefix)
   - Click "Authorize"
   - Click "Close"

5. **Verify:** You should see a lock icon 🔒 next to `/mfa/enable`

## Solution 2: Manual Header (If Authorize Button Doesn't Work)

If the "Authorize" button doesn't work, you can manually add the header:

1. In Swagger UI, go to `/mfa/enable` endpoint
2. Click "Try it out"
3. Look for a way to add custom headers (some Swagger versions have this)
4. Or use the curl command below

## Solution 3: Use curl (Most Reliable)

This bypasses Swagger UI completely:

```bash
# Step 1: Login and get token
curl -X POST "http://127.0.0.1:8000/login" \
  -H "Content-Type: application/json" \
  -d '{"email": "poojacore2web@gmail.com", "password": "ABC12345"}'

# Copy the access_token from the response, then:

# Step 2: Enable MFA (replace YOUR_TOKEN with the actual token)
curl -X POST "http://127.0.0.1:8000/mfa/enable" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_TOKEN_HERE" \
  -d '{}'
```

## Solution 4: Check Server Logs

After trying `/mfa/enable`, check your server console. You should see:
- `Authentication attempt - Token received: True/False`
- This will tell you if the token is being sent

If you see `Token received: False`, the token is not being sent from Swagger.
