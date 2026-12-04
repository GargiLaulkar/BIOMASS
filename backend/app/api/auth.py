import os
import time
import logging
from collections import defaultdict, deque
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from database.db import get_db
from database.models import User
from backend.app.schemas.schemas import (
    StrictUserRegister,
    UserLogin,
    Token,
    UserResponse,
    ForgotPasswordRequest,
    StrictResetPasswordRequest,
    PasswordResetResponse,
    ForgotPasswordResponse,
    FarmerRegisterRequest,
    BuyerRegisterRequest,
    RoleLoginRequest,
)
from backend.app.auth_utils import (
    get_password_hash,
    verify_password,
    create_access_token,
    create_password_reset_token,
    verify_password_reset_token,
    invalidate_password_reset_token,
    get_current_user,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

# --- SEC-07 / INT-01: In-Memory Rate Limiting ---
_failed_login_attempts = defaultdict(deque)  # (client_ip, email) -> deque of timestamps
_forgot_pw_attempts = defaultdict(deque)     # client_ip -> deque of timestamps
_reset_pw_attempts = defaultdict(deque)      # client_ip -> deque of timestamps
_register_attempts = defaultdict(deque)      # client_ip -> deque of timestamps

LOGIN_RATE_LIMIT_WINDOW = 60.0       # 1 minute window
LOGIN_MAX_FAILED_ATTEMPTS = 5        # max 5 failed attempts per minute per (IP, email)
FORGOT_PW_RATE_LIMIT_WINDOW = 3600.0 # 1 hour window
FORGOT_PW_MAX_ATTEMPTS = 3           # max 3 requests per hour
RESET_PW_RATE_LIMIT_WINDOW = 900.0   # 15 minute window
RESET_PW_MAX_ATTEMPTS = 5            # max 5 reset attempts per 15 min per IP
REGISTER_RATE_LIMIT_WINDOW = 60.0    # 1 minute window
REGISTER_MAX_ATTEMPTS = 15           # max 15 register attempts per minute per IP

def get_client_ip(request: Request) -> str:
    """Extract client IP from request; honour X-Forwarded-For only when TRUST_PROXY=true."""
    if not request:
        return "127.0.0.1"
    if os.getenv("TRUST_PROXY", "false").strip().lower() == "true":
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "127.0.0.1"

def _login_rate_key(client_ip: str, email: str) -> tuple[str, str]:
    return (client_ip, email.strip().lower())

def _prune_and_check_limit(buckets: dict, key, window: float, max_attempts: int) -> None:
    """Prune expired timestamps for key and raise HTTP 429 if max_attempts is reached."""
    now = time.time()
    timestamps = buckets[key]
    while timestamps and timestamps[0] <= now - window:
        timestamps.popleft()
    if len(timestamps) >= max_attempts:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many attempts. Please try again later.",
            headers={"Retry-After": "60"},
        )

def check_login_rate_limit(client_ip: str, email: str = ""):
    """Enforce max 5 failed login attempts per minute per (IP, email)."""
    _prune_and_check_limit(
        _failed_login_attempts,
        _login_rate_key(client_ip, email),
        LOGIN_RATE_LIMIT_WINDOW,
        LOGIN_MAX_FAILED_ATTEMPTS,
    )

def record_failed_login_attempt(client_ip: str, email: str = ""):
    """Record a failed login attempt timestamp for (IP, email)."""
    _failed_login_attempts[_login_rate_key(client_ip, email)].append(time.time())

def check_and_record_forgot_password_rate_limit(client_ip: str):
    """Enforce max 3 forgot-password requests per hour per IP."""
    _prune_and_check_limit(_forgot_pw_attempts, client_ip, FORGOT_PW_RATE_LIMIT_WINDOW, FORGOT_PW_MAX_ATTEMPTS)
    _forgot_pw_attempts[client_ip].append(time.time())

def check_and_record_reset_password_rate_limit(client_ip: str):
    """Enforce max 5 reset-password attempts per 15 minutes per IP."""
    _prune_and_check_limit(_reset_pw_attempts, client_ip, RESET_PW_RATE_LIMIT_WINDOW, RESET_PW_MAX_ATTEMPTS)
    _reset_pw_attempts[client_ip].append(time.time())

def check_and_record_register_rate_limit(client_ip: str):
    """Enforce registration rate limit per IP across registration endpoints."""
    _prune_and_check_limit(_register_attempts, client_ip, REGISTER_RATE_LIMIT_WINDOW, REGISTER_MAX_ATTEMPTS)
    _register_attempts[client_ip].append(time.time())

def reset_rate_limiters():
    """Reset in-memory rate limiting state (for testing isolation)."""
    _failed_login_attempts.clear()
    _forgot_pw_attempts.clear()
    _reset_pw_attempts.clear()
    _register_attempts.clear()

@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(request: Request, user_in: StrictUserRegister, db: Session = Depends(get_db)):
    check_and_record_register_rate_limit(get_client_ip(request))
    # Check if email is already taken
    existing_user = db.query(User).filter(User.email == user_in.email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email is already registered"
        )
    
    # Create new user
    db_user = User(
        name=user_in.name,
        email=user_in.email,
        password_hash=get_password_hash(user_in.password),
        role=user_in.role
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

@router.post("/login", response_model=Token)
def login(request: Request, login_in: UserLogin, db: Session = Depends(get_db)):
    client_ip = get_client_ip(request)
    check_login_rate_limit(client_ip, login_in.email)
    user = db.query(User).filter(User.email == login_in.email).first()
    if not user or not verify_password(login_in.password, user.password_hash):
        record_failed_login_attempt(client_ip, login_in.email)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    _failed_login_attempts[_login_rate_key(client_ip, login_in.email)].clear()
    
    # Create token payload
    token_data = {"sub": user.email, "role": user.role, "user_id": user.id}
    access_token = create_access_token(data=token_data, password_hash=user.password_hash)
    
    return Token(
        access_token=access_token,
        token_type="bearer",
        role=user.role,
        name=user.name
    )

# --- SEC-05: Dedicated Role-Separated Auth Endpoints ---

@router.post("/farmer/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def farmer_register(request: Request, user_in: FarmerRegisterRequest, db: Session = Depends(get_db)):
    check_and_record_register_rate_limit(get_client_ip(request))
    existing_user = db.query(User).filter(User.email == user_in.email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email is already registered"
        )
    
    db_user = User(
        name=user_in.name,
        email=user_in.email,
        password_hash=get_password_hash(user_in.password),
        role="farmer",
        phone=user_in.phone
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

@router.post("/farmer/login", response_model=Token)
def farmer_login(request: Request, login_in: RoleLoginRequest, db: Session = Depends(get_db)):
    client_ip = get_client_ip(request)
    check_login_rate_limit(client_ip, login_in.email)
    user = db.query(User).filter(User.email == login_in.email).first()
    if not user or not verify_password(login_in.password, user.password_hash) or user.role != "farmer":
        record_failed_login_attempt(client_ip, login_in.email)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email, password, or account role",
            headers={"WWW-Authenticate": "Bearer"},
        )
    _failed_login_attempts[_login_rate_key(client_ip, login_in.email)].clear()
    
    token_data = {"sub": user.email, "role": user.role, "user_id": user.id}
    access_token = create_access_token(data=token_data, password_hash=user.password_hash)
    return Token(
        access_token=access_token,
        token_type="bearer",
        role=user.role,
        name=user.name
    )

@router.post("/buyer/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def buyer_register(request: Request, user_in: BuyerRegisterRequest, db: Session = Depends(get_db)):
    check_and_record_register_rate_limit(get_client_ip(request))
    existing_user = db.query(User).filter(User.email == user_in.email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email is already registered"
        )
    
    db_user = User(
        name=user_in.name,
        email=user_in.email,
        password_hash=get_password_hash(user_in.password),
        role="buyer",
        phone=user_in.phone
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

@router.post("/buyer/login", response_model=Token)
def buyer_login(request: Request, login_in: RoleLoginRequest, db: Session = Depends(get_db)):
    client_ip = get_client_ip(request)
    check_login_rate_limit(client_ip, login_in.email)
    user = db.query(User).filter(User.email == login_in.email).first()
    if not user or not verify_password(login_in.password, user.password_hash) or user.role != "buyer":
        record_failed_login_attempt(client_ip, login_in.email)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email, password, or account role",
            headers={"WWW-Authenticate": "Bearer"},
        )
    _failed_login_attempts[_login_rate_key(client_ip, login_in.email)].clear()
    
    token_data = {"sub": user.email, "role": user.role, "user_id": user.id}
    access_token = create_access_token(data=token_data, password_hash=user.password_hash)
    return Token(
        access_token=access_token,
        token_type="bearer",
        role=user.role,
        name=user.name
    )

@router.post("/forgot-password", response_model=ForgotPasswordResponse)
def forgot_password(request: Request, forgot_in: ForgotPasswordRequest, db: Session = Depends(get_db)):
    client_ip = get_client_ip(request)
    check_and_record_forgot_password_rate_limit(client_ip)
    user = db.query(User).filter(User.email == forgot_in.email).first()
    if user:
        reset_token = create_password_reset_token(user.email, password_hash=user.password_hash)
        if os.getenv("APP_ENV", "").strip().lower() == "development":
            logger.info(f"[DEV ONLY] Password reset token for {user.email}: {reset_token}")
            print(f"[DEV ONLY] Password reset token for {user.email}: {reset_token}")
    
    # Generic message returned unconditionally to prevent user enumeration; reset_token is never returned
    return ForgotPasswordResponse(
        message="If your email is registered in our system, password reset instructions have been generated."
    )

@router.post("/reset-password", response_model=ForgotPasswordResponse)
def reset_password(request: Request, reset_in: StrictResetPasswordRequest, db: Session = Depends(get_db)):
    check_and_record_reset_password_rate_limit(get_client_ip(request))
    # Verify token signature, type, and single-use jti
    verified_email = verify_password_reset_token(reset_in.token)
    if not verified_email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token."
        )
    
    # If caller provided an email, verify it matches token
    if reset_in.email and reset_in.email.lower() != verified_email.lower():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token."
        )
    
    user = db.query(User).filter(User.email == verified_email).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User account not found."
        )

    # INT-01 (P8): Verify token fingerprint matches user's current password_hash
    if not verify_password_reset_token(reset_in.token, current_password_hash=user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token."
        )
    
    # Invalidate token so it cannot be re-used
    invalidate_password_reset_token(reset_in.token)
    
    # Update password (also invalidates all other reset and access tokens via pw_fp mismatch)
    user.password_hash = get_password_hash(reset_in.new_password)
    db.commit()
    
    return ForgotPasswordResponse(
        message="Password has been reset successfully. You can now log in with your new password."
    )

@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user


# FastAPI OAuth2PasswordBearer compatibility login endpoint (Form-based)
@router.post("/login-form-compat", include_in_schema=False)
def login_form_compat(request: Request, form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    client_ip = get_client_ip(request)
    check_login_rate_limit(client_ip, form_data.username)
    user = db.query(User).filter(User.email == form_data.username).first()
    if not user or not verify_password(form_data.password, user.password_hash):
        record_failed_login_attempt(client_ip, form_data.username)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    _failed_login_attempts[_login_rate_key(client_ip, form_data.username)].clear()
    token_data = {"sub": user.email, "role": user.role, "user_id": user.id}
    access_token = create_access_token(data=token_data, password_hash=user.password_hash)
    return {"access_token": access_token, "token_type": "bearer"}
