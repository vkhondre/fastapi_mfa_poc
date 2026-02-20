from datetime import datetime, timedelta
from jose import jwt, JWTError, ExpiredSignatureError
import os
import logging

logger = logging.getLogger(__name__)

SECRET_KEY = os.getenv("SECRET_KEY", "super-secret-key")  # move to env var
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30
INTERMEDIATE_TOKEN_EXPIRE_MINUTES = 10  # 5-10 minute expiration for intermediate tokens

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def decode_access_token(token: str):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except ExpiredSignatureError:
        logger.warning("Token has expired")
        return None
    except JWTError as e:
        logger.warning(f"JWT decode error: {e}")
        return None
    except Exception as e:
        logger.error(f"Unexpected error decoding token: {e}")
        return None

def create_intermediate_token(data: dict) -> str:
    """
    Create an intermediate JWT token for MFA verification flow.
    This token is issued after password authentication when MFA is enabled.
    
    Args:
        data: Dictionary containing token payload (must include 'sub' for user email)
    
    Returns:
        Encoded JWT token string with mfa_pending flag and shorter expiration
    
    Note:
        This function does not modify existing token creation functions.
        It is an additional function for MFA flow only.
    """
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=INTERMEDIATE_TOKEN_EXPIRE_MINUTES)
    to_encode.update({
        "exp": expire,
        "mfa_pending": True  # Flag indicating MFA verification is required
    })
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
