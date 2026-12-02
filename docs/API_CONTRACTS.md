# BioPlan AI — API Contracts

This document formalises the cross-member API contracts agreed between **Member 2 (Backend Security & Auth — Sprint 2 complete)** and **Member 3 (Data, ML, Infra & Frontend — merged from former Member 4 role)**.

## Contract Implementation Status

| ID | Contract | Status | Proving File(s) | Notes |
| :--- | :--- | :--- | :--- | :--- |
| **C-01** | Role-specific registration and login | **PARTIAL** | `backend/app/api/auth.py`, `backend/app/schemas/schemas.py`, `database/models.py` | Endpoints implemented; `phone` is accepted and validated in `FarmerRegisterRequest`/`BuyerRegisterRequest` but not stored in `User` or returned in `UserResponse`. |
| **C-02** | Secure password recovery | **IMPLEMENTED** | `backend/app/api/auth.py`, `backend/app/auth_utils.py`, `backend/app/schemas/schemas.py` | Uniform 200 response (no token leak), dev-only console log, single-use `jti` + `pw_fp` invalidation. |
| **C-03** | Prediction response additive extensions (`inputs_used`, `uncertainty`, `model_version`) | **PLANNED** | `backend/app/schemas/schemas.py`, `backend/app/services/biomass.py`, `backend/app/api/predictions.py` | Not yet implemented; `BiomassPredictionResponse` still returns static `confidence=0.92` and `model_version` strings without `inputs_used` or `uncertainty`. |
| **C-04** | Sanitized farm view for buyers (Decision D-01) | **PLANNED** | `backend/app/api/gis.py`, `backend/app/schemas/schemas.py` | Not yet implemented; `GET /api/gis/nearby-farms` currently returns full `FarmResponse` (deferred for joint Member 3 backend + frontend change). |
| **C-05** | Validation rules specification | **PARTIAL** | `backend/app/schemas/schemas.py` | Password complexity, `EmailStr`, and `phone` regex are enforced; `company_name` max length is 100 (not 150); `name` control-char check is not yet implemented; Pydantic returns per-rule messages. |
| **C-06** | Standard error format & rate limiting | **IMPLEMENTED** | `backend/app/main.py`, `backend/app/api/auth.py` | Standard `{"detail": ...}` error format and `429` + `Retry-After: 60` on auth rate limits. |

---

## 1. Authentication Contracts

### C-01: Role-Specific Registration and Login — **PARTIAL** (`backend/app/api/auth.py`, `backend/app/schemas/schemas.py`, `database/models.py`)

Endpoints:
- `POST /api/auth/farmer/register`
- `POST /api/auth/farmer/login`
- `POST /api/auth/buyer/register`
- `POST /api/auth/buyer/login`

#### Registration Request Body
```json
{
  "name": "Ramesh Kumar",
  "email": "ramesh@example.com",
  "password": "ExampleUserPass99!",
  "phone": "9876543210"
}
```
*Note: `phone` is optional. In current code (`database/models.py`, `backend/app/api/auth.py`), `phone` is accepted and regex-validated on the request body, **not stored** on `User`, and **not returned** in the response.*

#### Registration Response (HTTP 201 — actual `UserResponse` shape in `schemas.py`)
```json
{
  "id": 1,
  "name": "Ramesh Kumar",
  "email": "ramesh@example.com",
  "role": "farmer",
  "created_at": "2026-12-02T12:00:00"
}
```

#### Login Request Body
```json
{
  "email": "ramesh@example.com",
  "password": "ExampleUserPass99!"
}
```

#### Login Response (HTTP 200)
```json
{
  "access_token": "eyJhbGciOi...",
  "token_type": "bearer",
  "role": "farmer"
}
```

#### Error Behaviors
- **Role Mismatch or Invalid Credentials on Login:** If a registered `farmer` tries to log in at `/api/auth/buyer/login` (or vice versa), or credentials are invalid, the server returns (`backend/app/api/auth.py`):
  - **Status:** `401 Unauthorized`
  - **Body:** `{"detail": "Incorrect email, password, or account role"}`
- **Duplicate Email:** Returns `400 Bad Request` with `{"detail": "Email is already registered"}`.
- **Validation Failure:** Returns `422 Unprocessable Entity` with FastAPI/Pydantic validation details.

---

### C-02: Secure Password Recovery — **IMPLEMENTED** (`backend/app/api/auth.py`, `backend/app/auth_utils.py`, `backend/app/schemas/schemas.py`)

#### Forgot Password Request
`POST /api/auth/forgot-password`
```json
{
  "email": "user@example.com"
}
```

#### Forgot Password Response (HTTP 200 - Always Generic)
Regardless of whether the email is registered or not (preventing user enumeration):
```json
{
  "message": "If your email is registered in our system, password reset instructions have been generated."
}
```
*Security rule:* **No reset token is ever returned in this response.** In development mode (`APP_ENV=development`), the token is logged to the server console/logger.

#### Reset Password Request
`POST /api/auth/reset-password`
```json
{
  "token": "reset-token-string",
  "new_password": "NewExampleUserPass99!"
}
```
*(Optional `email` field is also accepted by `StrictResetPasswordRequest`; if supplied, it must match the token subject.)*

#### Reset Password Response (HTTP 200)
```json
{
  "message": "Password has been reset successfully. You can now log in with your new password."
}
```

---

## 2. Farm and Prediction Contracts

### C-03: Prediction Response Shape (Additive Extensions) — **PLANNED** (`backend/app/schemas/schemas.py`, `backend/app/services/biomass.py`, `backend/app/api/predictions.py`)

Endpoints:
- `POST /api/predictions/biomass`
- `GET /api/predictions/{farm_id}`

Target additive shape (not yet implemented in code; current `BiomassPredictionResponse` returns `id`, `farm_id`, `biomass_quantity`, `availability_start`, `availability_end`, `confidence`, `model_version`):
```json
{
  "id": 1,
  "farm_id": 1,
  "crop_name": "Rice (Paddy)",
  "predicted_yield_tons_per_ha": 3.45,
  "recoverable_biomass_tons": 17.25,
  "availability_start": "2026-11-15",
  "availability_end": "2026-12-30",
  "inputs_used": {
    "temperature_c": 28.5,
    "rainfall_mm": 650.0,
    "source": "district_normal"
  },
  "uncertainty": {
    "method": "holdout_mae",
    "lower": 14.8,
    "upper": 19.7,
    "note": "Based on validation set MAE of 1.89 MT/ha"
  },
  "model_version": "xgboost_v1.0"
}
```

---

### C-04: Sanitized Farm View for Buyers (Decision D-01) — **PLANNED** (`backend/app/api/gis.py`, `backend/app/schemas/schemas.py`)

Endpoint: `GET /api/gis/nearby-farms`

Target reduced payload (not yet implemented in code; `gis.py` currently returns `NearbyFarmResponse` with full `FarmResponse` so `BuyerDashboard.jsx` and `BiomassMap.jsx` continue working until Member 3 updates backend + frontend together):
```json
{
  "farm": {
    "id": 12,
    "district": "Ludhiana",
    "state": "Punjab",
    "total_area": 5.0,
    "crop_name": "Rice (Paddy)",
    "season": "Kharif",
    "cultivated_area": 5.0,
    "expected_harvest_date": "2026-11-20",
    "estimated_biomass_tons": 17.25
  },
  "distance_km": 24.3
}
```

---

## 3. Validation Rules Specification (C-05) — **PARTIAL** (`backend/app/schemas/schemas.py`)

| Field | Implemented Rule in `schemas.py` | Actual Error Message(s) in Code | Status / Gap |
| :--- | :--- | :--- | :--- |
| `email` | `EmailStr` validation (`FarmerRegisterRequest`, `BuyerRegisterRequest`, `UserRegister`, `UserLogin`, `RoleLoginRequest`, `ForgotPasswordRequest`) | Standard Pydantic `EmailStr` 422 message | Implemented |
| `password` | `validate_password_complexity` (`FarmerRegisterRequest`, `BuyerRegisterRequest`, `StrictUserRegister`, `StrictResetPasswordRequest`): `len >= 10`, `len(utf8) <= 72`, `>= 1` ASCII letter, `>= 1` digit | `"Password must be at least 10 characters long"`, `"Password cannot exceed 72 bytes"`, `"Password must contain at least one letter"`, `"Password must contain at least one digit"` (plus Pydantic `min_length=10` / `max_length=72` on `FarmerRegisterRequest`/`BuyerRegisterRequest`) | Implemented |
| `phone` | Optional (`None` allowed); if present, matches `^[6-9]\d{9}$` (`FarmerRegisterRequest`, `BuyerRegisterRequest`) | Standard Pydantic `string_pattern_mismatch` 422 message | Partial (validated on input, not stored in `User`) |
| `name` | `min_length=2, max_length=100` on `FarmerRegisterRequest`/`BuyerRegisterRequest` (`max_length=50` on legacy `UserRegister`) | Standard Pydantic `string_too_short` / `string_too_long` 422 message | Partial (control-character rejection not yet implemented) |
| `company_name` | `min_length=2, max_length=100` (`BuyerCreate`) | Standard Pydantic `string_too_short` / `string_too_long` 422 message | Implemented (`max_length` is 100 in `schemas.py`, not 150) |

---

## 4. Standard Error Format & Rate Limiting (C-06) — **IMPLEMENTED** (`backend/app/main.py`, `backend/app/api/auth.py`)

All API errors return standard FastAPI error detail (and unhandled 500s return `{"detail": "An internal server error occurred. Please contact support."}`):
```json
{
  "detail": "Error description message"
}
```

### Rate Limiting (HTTP 429)
When rate limits are exceeded (per-process in-memory sliding windows in `backend/app/api/auth.py`: 5 failed logins/min per `(IP, email)`, 15 registrations/min per IP, 3 forgot-password requests/hr per IP, 5 reset-password attempts/15min per IP):
- **Status:** `429 Too Many Requests`
- **Header:** `Retry-After: 60`
- **Body:**
```json
{
  "detail": "Too many attempts. Please try again later."
}
```

