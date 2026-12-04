import re
from pydantic import BaseModel, EmailStr, Field, field_validator
from datetime import date, datetime
from typing import List, Optional, Literal

# --- Authentication ---
class UserRegister(BaseModel):
    name: str = Field(..., min_length=2, max_length=50)
    email: EmailStr
    password: str = Field(..., min_length=6)
    role: str = Field(..., pattern="^(farmer|buyer)$")

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class Token(BaseModel):
    access_token: str
    token_type: str
    role: str
    name: Optional[str] = None

class TokenData(BaseModel):
    email: Optional[str] = None
    role: Optional[str] = None
    user_id: Optional[int] = None

class UserResponse(BaseModel):
    id: int
    name: str
    email: EmailStr
    role: str
    phone: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True

class ForgotPasswordRequest(BaseModel):
    email: EmailStr

class ResetPasswordRequest(BaseModel):
    email: Optional[EmailStr] = None
    token: str = Field(..., min_length=4)
    new_password: str = Field(..., min_length=6)

class PasswordResetResponse(BaseModel):
    message: str
    reset_token: Optional[str] = None
    email: Optional[str] = None

# --- Crops ---
class CropResponse(BaseModel):
    id: int
    crop_name: str
    residue_ratio: float
    recovery_factor: float

    class Config:
        from_attributes = True

# --- Farm Crops ---
class FarmCropCreate(BaseModel):
    crop_id: int
    season: str = Field(..., pattern="^(Kharif|Rabi)$")
    cultivated_area: float = Field(..., gt=0)
    expected_harvest_date: date

class FarmCropResponse(BaseModel):
    id: int
    farm_id: int
    crop_id: int
    season: str
    cultivated_area: float
    expected_harvest_date: date
    crop: Optional[CropResponse] = None

    class Config:
        from_attributes = True

# --- Farms ---
class FarmCreate(BaseModel):
    farm_name: str = Field(..., min_length=2, max_length=100)
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    area: float = Field(..., gt=0)  # total area in hectares
    district: str
    state: str
    crops: Optional[List[FarmCropCreate]] = None

class FarmLocationUpdate(BaseModel):
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)

class FarmResponse(BaseModel):
    id: int
    farmer_id: int
    farm_name: str
    latitude: float
    longitude: float
    area: float
    district: str
    state: str
    created_at: datetime
    farm_crops: List[FarmCropResponse] = []
    biomass_predictions: List["BiomassPredictionResponse"] = []

    class Config:
        from_attributes = True

# --- Buyers ---
class BuyerCreate(BaseModel):
    company_name: str = Field(..., min_length=2, max_length=100)
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    contact_information: str

class BuyerResponse(BaseModel):
    id: int
    user_id: int
    company_name: str
    latitude: float
    longitude: float
    contact_information: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True

# --- Buyer Demands ---
class BuyerDemandCreate(BaseModel):
    biomass_type: str  # Matches crop_name
    required_quantity: float = Field(..., gt=0)
    procurement_start: date
    procurement_end: date
    offered_price: float = Field(..., gt=0)

class BuyerDemandResponse(BaseModel):
    id: int
    buyer_id: int
    biomass_type: str
    required_quantity: float
    procurement_start: date
    procurement_end: date
    offered_price: float
    created_at: datetime
    buyer: Optional[BuyerResponse] = None

    class Config:
        from_attributes = True

# --- Predictions ---
class BiomassPredictionRequest(BaseModel):
    farm_id: int
    crop_id: int
    cultivated_area: float = Field(..., gt=0)
    expected_harvest_date: date

# DATA-01
class InputsUsed(BaseModel):
    temperature_c: float
    rainfall_mm: float
    source: Literal["live_weather", "district_normal", "default_fallback"]
    note: str

# DATA-02/03
class Uncertainty(BaseModel):
    method: Literal["holdout_residual_quantiles"]
    lower: float
    upper: float
    note: str

class BiomassPredictionResponse(BaseModel):
    id: int
    farm_id: int
    biomass_quantity: float
    availability_start: date
    availability_end: date
    confidence: Optional[float] = None
    model_version: str
    inputs_used: Optional[InputsUsed] = None
    uncertainty: Optional[Uncertainty] = None

    class Config:
        from_attributes = True

# Resolve forward reference for FarmResponse.biomass_predictions
FarmResponse.model_rebuild()

class FarmPredictionDetail(BaseModel):
    yield_prediction: Optional[float] = None
    biomass_prediction: Optional[BiomassPredictionResponse] = None
    residue_ratio: Optional[float] = None
    recovery_factor: Optional[float] = None
    cultivated_area: Optional[float] = None

# --- Matches ---
class MatchResponse(BaseModel):
    id: Optional[int] = None
    farm_id: int
    buyer_id: int
    biomass_quantity: float
    distance_km: float
    estimated_transport_cost: float
    estimated_price: float
    estimated_profit: float
    match_score: float
    reason_text: str
    created_at: datetime
    buyer: BuyerResponse

    class Config:
        from_attributes = True

class FarmerMatchingResult(BaseModel):
    farm_id: int
    biomass_quantity: float
    crop_name: str
    availability_start: date
    availability_end: date
    recommended_buyer: Optional[MatchResponse] = None
    matches: List[MatchResponse] = []

# --- SEC-02: Secure password recovery response schema ---
# Always returns only a generic message; never exposes reset_token.
class ForgotPasswordResponse(BaseModel):
    message: str

# --- SEC-05: Role-specific auth and strict input validation schemas ---

def validate_password_complexity(v: str) -> str:
    if len(v) < 10:
        raise ValueError("Password must be at least 10 characters long")
    if len(v.encode('utf-8')) > 72:
        raise ValueError("Password cannot exceed 72 bytes")
    if not re.search(r"[A-Za-z]", v):
        raise ValueError("Password must contain at least one letter")
    if not re.search(r"\d", v):
        raise ValueError("Password must contain at least one digit")
    return v

PHONE_REGEX = r"^[6-9]\d{9}$"

class FarmerRegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(..., min_length=10, max_length=72)
    phone: Optional[str] = Field(None, pattern=PHONE_REGEX)

    @field_validator("password")
    @classmethod
    def check_password(cls, v: str) -> str:
        return validate_password_complexity(v)

class BuyerRegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(..., min_length=10, max_length=72)
    phone: Optional[str] = Field(None, pattern=PHONE_REGEX)

    @field_validator("password")
    @classmethod
    def check_password(cls, v: str) -> str:
        return validate_password_complexity(v)

class RoleLoginRequest(BaseModel):
    email: EmailStr
    password: str

# --- Chat ---
class ChatHistoryMessage(BaseModel):
    """A prior, text-only turn supplied by the browser; kept intentionally small."""
    role: Literal["user", "model"]
    content: str = Field(..., min_length=1, max_length=2000)

    @field_validator("content")
    @classmethod
    def reject_blank_content(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("History message must not be blank")
        return value


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    history: List[ChatHistoryMessage] = Field(default_factory=list, max_length=8)

    @field_validator("message")
    @classmethod
    def reject_blank_message(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Message must not be blank")
        return value


class ChatResponse(BaseModel):
    response: str

# --- INT-01: Enforce password complexity on legacy registration & password reset ---
class StrictUserRegister(UserRegister):
    @field_validator("password")
    @classmethod
    def check_password(cls, v: str) -> str:
        return validate_password_complexity(v)

class StrictResetPasswordRequest(ResetPasswordRequest):
    @field_validator("new_password")
    @classmethod
    def check_new_password(cls, v: str) -> str:
        return validate_password_complexity(v)


# --- Procurement Request Applications & Slot Booking ---
class ProcurementApplicationCreate(BaseModel):
    demand_id: int
    farm_id: int
    offered_quantity: float = Field(..., gt=0)
    farmer_contact: Optional[str] = Field(None, max_length=120)
    notes: Optional[str] = Field(None, max_length=300)


class ProcurementApplicationResponse(BaseModel):
    id: int
    demand_id: int
    farm_id: int
    farmer_id: int
    offered_quantity: float
    farmer_contact: Optional[str] = None
    notes: Optional[str] = None
    status: str
    created_at: datetime
    updated_at: datetime
    company_name: Optional[str] = None
    buyer_id: Optional[int] = None
    biomass_type: Optional[str] = None
    offered_price: Optional[float] = None
    required_quantity: Optional[float] = None
    farmer_name: Optional[str] = None
    farm_name: Optional[str] = None
    district: Optional[str] = None
    state: Optional[str] = None
    crop_name: Optional[str] = None

    class Config:
        from_attributes = True


class ProcurementSlotCreate(BaseModel):
    buyer_id: Optional[int] = None
    demand_id: Optional[int] = None
    application_id: Optional[int] = None
    farm_id: Optional[int] = None
    slot_date: date
    time_window: str = Field(..., min_length=3, max_length=60)
    quantity_tonnes: float = Field(..., gt=0)
    location_note: Optional[str] = Field(None, max_length=200)


class ProcurementSlotBook(BaseModel):
    farm_id: int


class ProcurementSlotResponse(BaseModel):
    id: int
    buyer_id: int
    demand_id: Optional[int] = None
    application_id: Optional[int] = None
    farm_id: Optional[int] = None
    booked_by_user_id: int
    booked_by_role: str
    slot_date: date
    time_window: str
    quantity_tonnes: float
    location_note: Optional[str] = None
    status: str
    created_at: datetime
    company_name: Optional[str] = None
    biomass_type: Optional[str] = None
    farmer_name: Optional[str] = None
    farmer_contact: Optional[str] = None
    farm_name: Optional[str] = None
    farm_district: Optional[str] = None
    farm_state: Optional[str] = None
    crop_name: Optional[str] = None

    class Config:
        from_attributes = True


# --- INT-04: Reduced buyer-safe GIS farm payload (D-01) ---
class NearbyFarmSummary(BaseModel):
    id: int
    farmer_id: Optional[int] = None
    farm_name: str
    latitude: float
    longitude: float
    location_approximate: bool = True
    district: str
    state: str
    farm_crops: List[FarmCropResponse] = []
    biomass_predictions: List[BiomassPredictionResponse] = []

    class Config:
        from_attributes = True
