import requests
import json
import time
import sys

BASE_URL = "http://127.0.0.1:8000"

# Test user credentials
TEST_EMAIL = "testuser@example.com"
TEST_PASSWORD = "testpass123"

def print_step(step_num, description):
    print(f"\n{'='*60}")
    print(f"Step {step_num}: {description}")
    print('='*60)

def test_mfa_flow():
    print("\n>>> Starting MFA Flow Test")
    print(f"Base URL: {BASE_URL}")
    
    # Step 1: Register user
    print_step(1, "Registering User")
    try:
        register_response = requests.post(
            f"{BASE_URL}/register",
            json={"email": TEST_EMAIL, "password": TEST_PASSWORD},
            timeout=5
        )
        print(f"Status: {register_response.status_code}")
        if register_response.status_code == 201:
            print(f"[OK] User registered: {register_response.json()}")
        elif register_response.status_code == 400:
            print(f"[INFO] User already exists (continuing...)")
        else:
            print(f"[ERROR] Error: {register_response.text}")
            return False
    except requests.exceptions.ConnectionError:
        print("[ERROR] Cannot connect to server. Is FastAPI running?")
        print("   Start server with: uvicorn main_handler:app --reload")
        return False
    except Exception as e:
        print(f"[ERROR] Error: {e}")
        return False
    
    # Step 2: Login to get access token
    print_step(2, "Logging In")
    try:
        login_response = requests.post(
            f"{BASE_URL}/login",
            json={"email": TEST_EMAIL, "password": TEST_PASSWORD},
            timeout=5
        )
        print(f"Status: {login_response.status_code}")
        
        if login_response.status_code != 200:
            print(f"[ERROR] Login failed: {login_response.text}")
            return False
        
        login_data = login_response.json()
        access_token = login_data.get("access_token")
        if not access_token:
            print(f"[ERROR] No access token in response: {login_data}")
            return False
        
        print(f"[OK] Login successful")
        print(f"  Token: {access_token[:50]}...")
    except Exception as e:
        print(f"[ERROR] Error: {e}")
        return False
    
    # Step 3: Enable MFA (Request OTP)
    print_step(3, "Requesting MFA Setup (OTP)")
    try:
        mfa_enable_response = requests.post(
            f"{BASE_URL}/mfa/enable",
            headers={"Authorization": f"Bearer {access_token}"},
            json={},
            timeout=5
        )
        print(f"Status: {mfa_enable_response.status_code}")
        print(f"Response: {json.dumps(mfa_enable_response.json(), indent=2)}")
        
        if mfa_enable_response.status_code == 401:
            print("\n[ERROR] Authentication failed!")
            print("  This might be a token issue. Let's check the token...")
            # Try to decode token manually
            try:
                from jose import jwt
                decoded = jwt.decode(access_token, options={"verify_signature": False})
                print(f"  Token payload: {decoded}")
            except:
                pass
            return False
        
        if mfa_enable_response.status_code != 200:
            print(f"[ERROR] MFA enable failed!")
            return False
        
        print("[OK] OTP code sent to email (check your email inbox)")
        print("  NOTE: In a real scenario, you would check your email for the OTP")
        print("  For testing, we'll need to get the OTP from the database or logs")
        
    except Exception as e:
        print(f"[ERROR] Error: {e}")
        return False
    
    # Step 4: Get OTP from database (for testing)
    print_step(4, "Getting OTP from Database (for testing)")
    print("  In production, user would get this from email")
    print("  For testing, we'll query the database...")
    
    # Note: We can't directly access the database from here
    # The OTP is hashed, so we can't retrieve it
    # In a real test, you'd need to either:
    # 1. Mock the email service to capture the OTP
    # 2. Use a test email service that exposes the OTP
    # 3. Query the database if you have access
    
    print("\n[INFO] For complete testing, you need to:")
    print("  1. Check your email for the OTP code")
    print("  2. Or configure a test email service that logs OTPs")
    print("  3. Or modify the code temporarily to log OTPs to console")
    
    # Step 5: Verify MFA Setup (would need actual OTP)
    print_step(5, "Verifying MFA Setup")
    print("  This step requires the actual OTP code from email")
    print("  Enter the OTP code when prompted, or press Enter to skip")
    
    otp_code = input("  Enter 6-digit OTP code (or press Enter to skip): ").strip()
    
    if not otp_code:
        print("  [SKIP] Skipping verification (no OTP provided)")
        print("\n[OK] MFA setup request completed successfully!")
        print("  To complete setup, verify the OTP code from your email")
        return True
    
    if len(otp_code) != 6 or not otp_code.isdigit():
        print("  [ERROR] Invalid OTP format (must be 6 digits)")
        return False
    
    try:
        verify_response = requests.post(
            f"{BASE_URL}/mfa/verify-setup",
            headers={"Authorization": f"Bearer {access_token}"},
            json={"otp_code": otp_code},
            timeout=5
        )
        print(f"Status: {verify_response.status_code}")
        print(f"Response: {json.dumps(verify_response.json(), indent=2)}")
        
        if verify_response.status_code == 200:
            print("\n[OK] MFA enabled successfully!")
            return True
        else:
            print(f"[ERROR] MFA verification failed!")
            return False
    except Exception as e:
        print(f"[ERROR] Error: {e}")
        return False

if __name__ == "__main__":
    success = test_mfa_flow()
    if success:
        print("\n" + "="*60)
        print("[SUCCESS] MFA Flow Test Completed Successfully!")
        print("="*60)
        sys.exit(0)
    else:
        print("\n" + "="*60)
        print("[FAILED] MFA Flow Test Failed")
        print("="*60)
        sys.exit(1)
