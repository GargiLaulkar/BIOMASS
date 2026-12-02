import os
import hmac
import hashlib
import uuid
from datetime import datetime, timedelta
from typing import Optional
import bcrypt
import jwt
from dotenv import load_dotenv
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from database.db import get_db
from database.models import User

load_dotenv()

# --- SEC-01 / INT-01: Enforce a secure JWT_SECRET at module load time ---
_INSECURE_PLACEHOLDERS = {
    "supersecretjwtsecretkeyreplaceinproduction1234567890",
    "REPLACE_WITH_SECURE_32_CHAR_HEX_KEY",
    "REPLACE_WITH_SECURE_64_CHAR_HEX_KEY",
    "your-secret-key-here-change-in-production",
    "changeme",
}
_JWT_SECRET_RAW = os.getenv("JWT_SECRET")

if not _JWT_SECRET_RAW:
    raise RuntimeError(
        "CRITICAL: JWT_SECRET environment variable is not set. "
        "Generate a secure key with: python3 -c \"import secrets; print(secrets.token_hex(32))\""
    )
if len(_JWT_SECRET_RAW) < 32:
    raise RuntimeError(
        f"CRITICAL: JWT_SECRET is only {len(_JWT_SECRET_RAW)} characters long. "
        "It must be at least 32 characters. "
        "Generate a secure key with: python3 -c \"import secrets; print(secrets.token_hex(32))\""
    )
if _JWT_SECRET_RAW in _INSECURE_PLACEHOLDERS or _JWT_SECRET_RAW.upper().startswith("REPLACE_WITH_"):
    raise RuntimeError(
        "CRITICAL: JWT_SECRET is set to a known insecure default or placeholder value. "
        "Replace it with a unique secret. "
        "Generate one with: python3 -c \"import secrets; print(secrets.token_hex(32))\""
    )

JWT_SECRET = _JWT_SECRET_RAW
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1440"))

# SEC-02: In-memory store of consumed reset token JTIs (JWT IDs).
# A token is added here after first successful use and rejected on reuse.
# This is process-local (single-worker). Multi-worker deployments would need
# a shared store such as Redis. Documented in docs/SECURITY.md.
_used_reset_token_jtis: set = set()

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="api/auth/login-form-compat", auto_error=False)

# Password hashing helpers using bcrypt directly to bypass passlib deprecation issues
def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))
    except Exception:
        return False

def get_password_hash(password: str) -> str:
    pwd_bytes = password.encode('utf-8')
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(pwd_bytes, salt).decode('utf-8')

def compute_password_fingerprint(password_hash: str) -> str:
    """Compute an HMAC-SHA256 fingerprint of a user's password_hash keyed with JWT_SECRET."""
    return hmac.new(
        JWT_SECRET.encode("utf-8"),
        password_hash.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

# JWT Helpers
def create_access_token(
    data: dict,
    expires_delta: timedelta = None,
    password_hash: Optional[str] = None,
) -> str:
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    # SEC-01: explicitly stamp every access token with type="access"
    to_encode.setdefault("type", "access")
    # INT-01 (P8): bind token to current password_hash via HMAC fingerprint
    if password_hash is not None:
        to_encode["pw_fp"] = compute_password_fingerprint(password_hash)
    encoded_jwt = jwt.encode(to_encode, JWT_SECRET, algorithm=JWT_ALGORITHM)
    return encoded_jwt

def create_password_reset_token(
    email: str,
    password_hash: Optional[str] = None,
    expires_delta: timedelta = timedelta(minutes=30),
) -> str:
    """Generates a secure password reset token valid for 30 minutes with a unique jti."""
    expire = datetime.utcnow() + expires_delta
    token_jti = uuid.uuid4().hex
    to_encode = {"sub": email, "type": "password_reset", "jti": token_jti, "exp": expire}
    if password_hash is not None:
        to_encode["pw_fp"] = compute_password_fingerprint(password_hash)
    return jwt.encode(to_encode, JWT_SECRET, algorithm=JWT_ALGORITHM)

def verify_password_reset_token(
    token: str,
    current_password_hash: Optional[str] = None,
) -> Optional[str]:
    """Verifies a password reset token, checks it has not been consumed (and optionally matches password_hash), and returns the email if valid."""
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        if payload.get("type") != "password_reset":
            return None
        jti = payload.get("jti") or token
        if jti in _used_reset_token_jtis:
            return None
        if current_password_hash is not None:
            token_fp = payload.get("pw_fp")
            expected_fp = compute_password_fingerprint(current_password_hash)
            if not token_fp or not isinstance(token_fp, str) or not hmac.compare_digest(token_fp, expected_fp):
                return None
        email: str = payload.get("sub")
        return email
    except jwt.PyJWTError:
        return None

def invalidate_password_reset_token(token: str) -> None:
    """Marks a password reset token as consumed/used so it cannot be re-used."""
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        jti = payload.get("jti") or token
        _used_reset_token_jtis.add(jti)
    except Exception:
        _used_reset_token_jtis.add(token)

# Dependency to fetch the currently logged-in user
def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not token:
        raise credentials_exception

    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        email: str = payload.get("sub")
        role: str = payload.get("role")
        user_id: int = payload.get("user_id")

        if email is None or role is None or user_id is None:
            raise credentials_exception

        # SEC-01: Reject any token that is not explicitly an access token.
        # This prevents password-reset tokens from being used as authentication.
        if payload.get("type") != "access":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token type or corrupted credentials",
                headers={"WWW-Authenticate": "Bearer"},
            )
    except jwt.PyJWTError:
        raise credentials_exception

    user = db.query(User).filter(User.id == user_id).first()
    if user is None:
        raise credentials_exception

    # INT-01 (P8): verify access token matches user's current password_hash
    token_fp = payload.get("pw_fp")
    expected_fp = compute_password_fingerprint(user.password_hash)
    if not token_fp or not isinstance(token_fp, str) or not hmac.compare_digest(token_fp, expected_fp):
        raise credentials_exception

    return user

# Helper dependency to check role is 'farmer'
def get_current_farmer(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != "farmer":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: Only farmers are allowed to perform this action"
        )
    return current_user

# Helper dependency to check role is 'buyer'
def get_current_buyer(current_user: User = Depends(get_current_user)) -> User:
    if current_user.role != "buyer":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Forbidden: Only buyers are allowed to perform this action"
        )
    return current_user
