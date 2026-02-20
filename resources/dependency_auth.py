from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, HTTPBearer, HTTPAuthorizationCredentials
from resources.auth import decode_access_token
import logging

logger = logging.getLogger(__name__)

# Use HTTPBearer for better Swagger UI compatibility
# OAuth2PasswordBearer doesn't work well with Swagger UI when login uses JSON instead of form data
http_bearer = HTTPBearer()

# Keep OAuth2PasswordBearer for backward compatibility, but use HTTPBearer for actual auth
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login", auto_error=False)

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(http_bearer)):
    """
    Get current user from JWT token.
    Uses HTTPBearer for better Swagger UI compatibility.
    
    Args:
        credentials: HTTPBearer credentials containing the token
        
    Returns:
        User email (str) from token payload
        
    Raises:
        HTTPException: If token is invalid, expired, or missing user email
    """
    token = credentials.credentials
    
    logger.info(f"Authentication attempt - Token received: {bool(token)}, Token length: {len(token) if token else 0}")
    
    if not token:
        logger.warning("No token provided in Authorization header")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No token provided. Please login and authorize in Swagger UI."
        )
    
    # Log first few characters of token for debugging (not the full token for security)
    token_preview = token[:20] + "..." if len(token) > 20 else token
    logger.info(f"Attempting to decode token: {token_preview}")
    
    payload = decode_access_token(token)
    if not payload:
        logger.warning(f"Failed to decode token. Token might be expired or invalid.")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token. Please login again to get a new token."
        )
    
    user_email = payload.get("sub")
    if not user_email:
        logger.warning(f"Token payload missing 'sub' field. Payload keys: {payload.keys()}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token: missing user information"
        )
    
    logger.info(f"Successfully authenticated user: {user_email}")
    return user_email
