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
    UserRegister,
    UserLogin,
    Token,
    UserResponse,
    ForgotPasswordRequest,
    ResetPasswordRequest,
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
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

# --- SEC-07: In-Memory Rate Limiting ---
_failed_login_attempts = defaultdict(deque)  # client_ip -> deque of timestamps
_forgot_pw_attempts = defaultdict(deque)     # client_ip -> deque of timestamps

LOGIN_RATE_LIMIT_WINDOW = 60.0       # 1 minute window
LOGIN_MAX_FAILED_ATTEMPTS = 5        # max 5 failed attempts per minute
FORGOT_PW_RATE_LIMIT_WINDOW = 3600.0 # 1 hour window
FORGOT_PW_MAX_ATTEMPTS = 3           # max 3 requests per hour

def get_client_ip(request: Request) -> str:
    """Extract client IP from request, supporting reverse-proxy headers."""
    if not request:
        return "127.0.0.1"
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "127.0.0.1"

def check_login_rate_limit(client_ip: str):
    """Enforce max 5 failed login attempts per minute per IP."""
    now = time.time()
    timestamps = _failed_login_attempts[client_ip]
    while timestamps and timestamps[0] <= now - LOGIN_RATE_LIMIT_WINDOW:
        timestamps.popleft()
    if len(timestamps) >= LOGIN_MAX_FAILED_ATTEMPTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many attempts. Please try again later.",
            headers={"Retry-After": "60"},
        )

def record_failed_login_attempt(client_ip: str):
    """Record a failed login attempt timestamp for client IP."""
    _failed_login_attempts[client_ip].append(time.time())

def check_and_record_forgot_password_rate_limit(client_ip: str):
    """Enforce max 3 forgot-password requests per hour per IP."""
    now = time.time()
    timestamps = _forgot_pw_attempts[client_ip]
    while timestamps and timestamps[0] <= now - FORGOT_PW_RATE_LIMIT_WINDOW:
        timestamps.popleft()
    if len(timestamps) >= FORGOT_PW_MAX_ATTEMPTS:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many attempts. Please try again later.",
            headers={"Retry-After": "60"},
        )
    timestamps.append(now)

def reset_rate_limiters():
    """Reset in-memory rate limiting state (for testing isolation)."""
    _failed_login_attempts.clear()
    _forgot_pw_attempts.clear()

@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(user_in: UserRegister, db: Session = Depends(get_db)):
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
    check_login_rate_limit(client_ip)
    user = db.query(User).filter(User.email == login_in.email).first()
    if not user or not verify_password(login_in.password, user.password_hash):
        record_failed_login_attempt(client_ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    _failed_login_attempts[client_ip].clear()
    
    # Create token payload
    token_data = {"sub": user.email, "role": user.role, "user_id": user.id}
    access_token = create_access_token(data=token_data)
    
    return Token(
        access_token=access_token,
        token_type="bearer",
        role=user.role
    )

# --- SEC-05: Dedicated Role-Separated Auth Endpoints ---

@router.post("/farmer/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def farmer_register(user_in: FarmerRegisterRequest, db: Session = Depends(get_db)):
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
        role="farmer"
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

@router.post("/farmer/login", response_model=Token)
def farmer_login(request: Request, login_in: RoleLoginRequest, db: Session = Depends(get_db)):
    client_ip = get_client_ip(request)
    check_login_rate_limit(client_ip)
    user = db.query(User).filter(User.email == login_in.email).first()
    if not user or not verify_password(login_in.password, user.password_hash) or user.role != "farmer":
        record_failed_login_attempt(client_ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email, password, or account role",
            headers={"WWW-Authenticate": "Bearer"},
        )
    _failed_login_attempts[client_ip].clear()
    
    token_data = {"sub": user.email, "role": user.role, "user_id": user.id}
    access_token = create_access_token(data=token_data)
    return Token(
        access_token=access_token,
        token_type="bearer",
        role=user.role
    )

@router.post("/buyer/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def buyer_register(user_in: BuyerRegisterRequest, db: Session = Depends(get_db)):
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
        role="buyer"
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

@router.post("/buyer/login", response_model=Token)
def buyer_login(request: Request, login_in: RoleLoginRequest, db: Session = Depends(get_db)):
    client_ip = get_client_ip(request)
    check_login_rate_limit(client_ip)
    user = db.query(User).filter(User.email == login_in.email).first()
    if not user or not verify_password(login_in.password, user.password_hash) or user.role != "buyer":
        record_failed_login_attempt(client_ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email, password, or account role",
            headers={"WWW-Authenticate": "Bearer"},
        )
    _failed_login_attempts[client_ip].clear()
    
    token_data = {"sub": user.email, "role": user.role, "user_id": user.id}
    access_token = create_access_token(data=token_data)
    return Token(
        access_token=access_token,
        token_type="bearer",
        role=user.role
    )

@router.post("/forgot-password", response_model=ForgotPasswordResponse)
def forgot_password(request: Request, forgot_in: ForgotPasswordRequest, db: Session = Depends(get_db)):
    client_ip = get_client_ip(request)
    check_and_record_forgot_password_rate_limit(client_ip)
    user = db.query(User).filter(User.email == forgot_in.email).first()
    if user:
        reset_token = create_password_reset_token(user.email)
        if os.getenv("APP_ENV") == "development":
            logger.info(f"[DEV ONLY] Password reset token for {user.email}: {reset_token}")
            print(f"[DEV ONLY] Password reset token for {user.email}: {reset_token}")
    
    # Generic message returned unconditionally to prevent user enumeration; reset_token is never returned
    return ForgotPasswordResponse(
        message="If your email is registered in our system, password reset instructions have been generated."
    )

@router.post("/reset-password", response_model=ForgotPasswordResponse)
def reset_password(request: ResetPasswordRequest, db: Session = Depends(get_db)):
    # Verify token
    verified_email = verify_password_reset_token(request.token)
    if not verified_email:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token."
        )
    
    # If caller provided an email, verify it matches token
    if request.email and request.email.lower() != verified_email.lower():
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
    
    # Invalidate token so it cannot be re-used
    invalidate_password_reset_token(request.token)
    
    # Update password
    user.password_hash = get_password_hash(request.new_password)
    db.commit()
    
    return ForgotPasswordResponse(
        message="Password has been reset successfully. You can now log in with your new password."
    )

# FastAPI OAuth2PasswordBearer compatibility login endpoint (Form-based)
@router.post("/login-form-compat", include_in_schema=False)
def login_form_compat(request: Request, form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    client_ip = get_client_ip(request)
    check_login_rate_limit(client_ip)
    user = db.query(User).filter(User.email == form_data.username).first()
    if not user or not verify_password(form_data.password, user.password_hash):
        record_failed_login_attempt(client_ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    _failed_login_attempts[client_ip].clear()
    token_data = {"sub": user.email, "role": user.role, "user_id": user.id}
    access_token = create_access_token(data=token_data)
    return {"access_token": access_token, "token_type": "bearer"}
