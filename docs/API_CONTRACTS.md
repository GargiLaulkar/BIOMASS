# BioPlan AI — API Contracts

This document formalises the cross-member API contracts agreed between **Member 2 (Backend Security & Auth)**, **Member 3 (ML & Data)**, and **Member 4 (Frontend UI/UX)**.

---

## 1. Authentication Contracts

### C-01: Role-Specific Registration and Login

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
  "password": "SecurePassword123!",
  "phone": "9876543210"
}
```
*Note: `phone` is optional.*

#### Registration Response (HTTP 201)
```json
{
  "id": 1,
  "name": "Ramesh Kumar",
  "email": "ramesh@example.com",
  "role": "farmer",
  "phone": "9876543210"
}
```

#### Login Request Body
```json
{
  "email": "ramesh@example.com",
  "password": "SecurePassword123!"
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
- **Role Mismatch on Login:** If a registered `farmer` tries to log in at `/api/auth/buyer/login` (or vice versa), the server returns:
  - **Status:** `401 Unauthorized`
  - **Body:** `{"detail": "Incorrect email, password, or role mismatch"}`
- **Duplicate Email:** Returns `400 Bad Request` with `{"detail": "Email is already registered"}`.
- **Validation Failure:** Returns `422 Unprocessable Entity` with details.

---

### C-02: Secure Password Recovery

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
  "message": "If this email is registered, password reset instructions have been generated."
}
```
*Security rule:* **No reset token is ever returned in this response.** In development mode (`APP_ENV=development`), the token is logged to the server console.

#### Reset Password Request
`POST /api/auth/reset-password`
```json
{
  "token": "reset-token-string",
  "new_password": "NewSecurePassword123!"
}
```

#### Reset Password Response (HTTP 200)
```json
{
  "message": "Password has been reset successfully. You can now log in with your new password."
}
```

---

## 2. Farm and Prediction Contracts

### C-03: Prediction Response Shape (Additive Extensions)

Endpoints:
- `POST /api/predictions/biomass`
- `GET /api/predictions/{farm_id}`

The existing fields remain unchanged. The additive fields include:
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

### C-04: Sanitized Farm View for Buyers (Decision D-01)

Endpoint: `GET /api/gis/nearby-farms`

When a buyer searches for nearby farms, private identifiers (farmer full name, personal phone, exact farm sub-plot) are withheld.

#### Response Item Shape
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

## 3. Validation Rules Specification (C-05)

| Field | Rule | Error Message |
| :--- | :--- | :--- |
| `email` | Standard valid email RFC 5322 via `EmailStr` | `Invalid email address` |
| `password` | Min 10 chars, at least 1 letter, at least 1 digit, max 72 bytes | `Password must be 10-72 characters long and contain both letters and numbers` |
| `phone` | Optional; if present, exactly 10 digits starting with 6-9 (`^[6-9]\d{9}$`) | `Invalid phone number format. Must be a 10-digit Indian mobile number` |
| `name` | Min 2 chars, max 100 chars, no control characters | `Name must be between 2 and 100 characters` |
| `company_name` | Min 2 chars, max 150 chars | `Company name must be between 2 and 150 characters` |

---

## 4. Standard Error Format & Rate Limiting (C-06)

All API errors return standard FastAPI error detail:
```json
{
  "detail": "Error description message"
}
```

### Rate Limiting (HTTP 429)
When rate limits are exceeded (e.g. login brute-force):
- **Status:** `429 Too Many Requests`
- **Header:** `Retry-After: <seconds>`
- **Body:**
```json
{
  "detail": "Too many requests. Please try again in 60 seconds."
}
```

