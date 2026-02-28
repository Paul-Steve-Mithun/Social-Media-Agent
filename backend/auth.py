from datetime import datetime, timedelta
from typing import Optional
from jose import JWTError, jwt
from passlib.context import CryptContext
from config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash."""
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str) -> str:
    """Generate password hash."""
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    """Create JWT access token."""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.access_token_expire_minutes)
    
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.secret_key, algorithm=settings.algorithm)
    return encoded_jwt

def verify_token(token: str) -> Optional[dict]:
    """Verify JWT token and return payload.
    If signature verification fails and settings.allow_unverified_jwt is true,
    decode without verifying signature but still enforce exp claim if present.
    """
    try:
        return jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
    except JWTError:
        if not getattr(settings, "allow_unverified_jwt", False):
            return None
        try:
            # Decode without verifying signature
            unverified = jwt.get_unverified_claims(token)
            # Enforce exp manually if present
            exp = unverified.get("exp")
            if exp is not None:
                from datetime import datetime, timezone
                if datetime.now(timezone.utc).timestamp() > float(exp):
                    return None
            return unverified
        except Exception:
            return None
