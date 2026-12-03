# BioPlan AI Security Architecture & Threat Model

**Author:** Member 2 (Backend Security, Authentication & Authorization — Sprint 2 completed, hardened in `INT-01`)  
**Status:** Implemented & Verified (`SEC-00`–`SEC-07`, `SEC-09`, `SEC-10`, `SEC-12`, and `P1`–`P10` merged; `SEC-08` deferred)  
**Standard:** OWASP Top 10 API Security Risks (2023) Alignment (prototype scope)  

---

## 1. Executive Summary

BioPlan AI coordinates biomass supply chains by linking agricultural producers (farmers) with biomass power plants, bio-refineries, and industrial aggregators (buyers). Because this platform handles sensitive agricultural yield predictions, farm land GPS coordinates, confidential industrial procurement price bids, and buyer contact information, robust end-to-end security is paramount.

This document articulates the platform's threat model, role-based access control matrix, implemented defensive controls, and operational guidelines for production deployments.

---

## 2. Threat Model & Asset Inventory

### 2.1 Critical Data Assets

| Asset | Sensitivity | Impact of Compromise |
| :--- | :--- | :--- |
| **Farmer Coordinates & Farm Size** | High | Location harassment, unauthorized harvest surveys, crop poaching, or land speculation. |
| **ML Crop Yield & Biomass Estimates** | High | Unfair price manipulation and predatory bidding by industrial cartels ahead of harvests. |
| **Buyer Procurement Demands & Pricing** | Confidential | Commercial espionage, front-running biomass bids, and distortion of competitive market dynamics. |
| **Buyer Contact Information** | Private | Telemarketing spam, unsolicited cold outreach, and competitive customer poaching. |
| **JWT Secrets & Password Hashes** | Critical | Universal account takeover (ATO), complete data exfiltration, and unauthorized system access. |

### 2.2 Threat Actors & Attack Vectors

1. **Anonymous Internet Attacker:**
   - Brute-force attacks against authentication endpoints (`/login`, `/forgot-password`).
   - Token forgery or exploiting weak cryptographic keys.
   - User enumeration through differential password reset error responses.
2. **Malicious / Competitor Farmer:**
   - Insecure Direct Object References (IDOR): attempting to query another farmer's yield forecasts or farm records using sequential IDs.
3. **Malicious / Opportunistic Buyer:**
   - Harvesting geographic locations of all farms without owning legitimate demand profiles.
   - Scraping competitor buyer profiles and pricing strategies.
4. **Network Man-in-the-Middle (MitM) / Cross-Site Attackers:**
   - Clickjacking, MIME confusion, and cross-site scripting (XSS) attacks.

---

## 3. Role-Based Access Control (RBAC) Matrix

| Endpoint | Method | Public | Farmer | Buyer | Notes |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `/` | `GET` | ✅ | ✅ | ✅ | Health / status |
| `/api/crops` | `GET` | ✅ | ✅ | ✅ | Reference crop catalogue |
| `/api/auth/register` (legacy) | `POST` | ✅ | ✅ | ✅ | Rate limited (15/min/IP); `StrictUserRegister` password complexity |
| `/api/auth/login` (legacy) | `POST` | ✅ | ✅ | ✅ | Rate limited (5 failed/min per IP+email) |
| `/api/auth/farmer/register` | `POST` | ✅ | — | — | Role fixed to `farmer`; rate limited (15/min/IP) |
| `/api/auth/farmer/login` | `POST` | ✅ | ✅ | ❌ (401) | Role check + rate limited (5 failed/min per IP+email) |
| `/api/auth/buyer/register` | `POST` | ✅ | — | — | Role fixed to `buyer`; rate limited (15/min/IP) |
| `/api/auth/buyer/login` | `POST` | ✅ | ❌ (401) | ✅ | Role check + rate limited (5 failed/min per IP+email) |
| `/api/auth/forgot-password` | `POST` | ✅ | ✅ | ✅ | Rate limited (3/hr/IP); uniform 200 response |
| `/api/auth/reset-password` | `POST` | ✅ | ✅ | ✅ | Rate limited (5/15min/IP); `StrictResetPasswordRequest` |
| `/api/farms` | `POST` / `GET` | ❌ (401) | ✅ (own farms) | ❌ (403) | Enforced via `get_current_farmer` |
| `/api/farms/{id}` | `GET` / `DELETE` | ❌ (401) | ✅ (own farm) | ❌ (403) | Enforced via `get_current_farmer` + ownership check (`403` / `404`) |
| `/api/predictions/biomass` | `POST` | ❌ (401) | ✅ (own farm) | ❌ (403)* | `get_current_user` + `farm.farmer_id == current_user.id` (`403` / `404`) |
| `/api/predictions/{farm_id}` | `GET` | ❌ (401) | ✅ (own farm) | ❌ (403)* | `get_current_user` + `farm.farmer_id == current_user.id` (`403` / `404`) |
| `/api/matching/{farm_id}` | `GET` | ❌ (401) | ✅ (own farm) | ❌ (403)* | `get_current_user` + `farm.farmer_id == current_user.id` (`403` / `404`); unredacted buyer contact for matched farm owner (Decision D-02) |
| `/api/gis/nearby-buyers` | `GET` | ❌ (401) | ✅ (own farm) | ❌ (403)* | `get_current_user` + `farm.farmer_id == current_user.id` (`403` / `404`); buyer contact redacted for non-owners |
| `/api/gis/nearby-farms` | `GET` | ❌ (401) | ❌ (403) | ✅ (own profile) | Enforced via `get_current_buyer` + own buyer profile (`C-04` reduced farm payload planned) |
| `/api/buyers` | `POST` | ❌ (401) | ❌ (403) | ✅ | Enforced via `get_current_buyer` |
| `/api/buyers/me` | `GET` | ❌ (401) | ❌ (403) | ✅ | Enforced via `get_current_buyer` |
| `/api/buyers/{id}` | `GET` | ❌ (401) | ✅ (Redacted) | ✅ (Redacted / Full) | `get_current_user`; redacts `contact_information` for non-owners |
| `/api/buyers/{id}` | `PUT` | ❌ (401) | ❌ (403) | ✅ (own profile) | `get_current_buyer` + `buyer.user_id == current_user.id` (`403` / `404`) |
| `/api/demand` | `POST` | ❌ (401) | ❌ (403) | ✅ | Enforced via `get_current_buyer` |
| `/api/demand` | `GET` | ❌ (401) | ✅ (Redacted) | ✅ (Redacted / Full) | `get_current_user`; redacts nested buyer `contact_information` for non-owners |
| `/api/demand/me` | `GET` | ❌ (401) | ❌ (403) | ✅ | Enforced via `get_current_buyer` |
| `/api/demand/buyer/{buyer_id}`| `GET` | ❌ (401) | ✅ (Redacted) | ✅ (Redacted / Full) | `get_current_user`; redacts nested buyer `contact_information` for non-owners |

*\*Note on farm-scoped routes (`/api/predictions/*`, `/api/matching/*`, `/api/gis/nearby-buyers`):* these routes depend on `get_current_user` (not `get_current_farmer`) and check `farm.farmer_id != current_user.id` (`403`), returning `404` if `farm_id` does not exist. Because only farmers can create farms (`POST /api/farms` requires `get_current_farmer`), buyers cannot own a farm and receive `403` for any existing farm ID (or `404` for a non-existent ID).

> **Note on Buyer Contact Redaction:** Any non-owner user (whether farmer or rival buyer) querying `GET /api/buyers/{id}`, `GET /api/demand`, `GET /api/demand/buyer/{buyer_id}`, or `GET /api/gis/nearby-buyers` receives `contact_information: "[Contact details available upon confirmed match]"` (`REDACTED_CONTACT_INFO` in `backend/app/api/buyers.py`). On `GET /api/matching/{farm_id}`, matched buyer contact details remain visible to the farm owner per Decision D-02.

---

## 4. Implemented Security Controls

### 4.1 SEC-01: Cryptographic JWT Hardening & Token Type Isolation
- **Startup Secret Validation:** On import of `auth_utils.py`, the system verifies `JWT_SECRET`. If the key is missing, shorter than 32 characters, or matches a known insecure default or `REPLACE_WITH_*` placeholder, a `RuntimeError` is raised immediately, halting startup.
- **Token Type Isolation:** Tokens explicitly carry a `"type"` claim and a password-hash HMAC fingerprint (`"pw_fp"`):
  - Access tokens: `{"type": "access", "sub": ..., "role": ..., "user_id": ..., "pw_fp": ...}`
  - Reset tokens: `{"type": "password_reset", "sub": ..., "jti": ..., "pw_fp": ...}`
- **Verification Guard:** `get_current_user` verifies `payload.get("type") == "access"` and matches `pw_fp` against the user's current `password_hash`. Presenting a password reset token (or an access token issued prior to a password reset) to an authenticated API route triggers an immediate `HTTP 401 Unauthorized`.

### 4.2 SEC-02: Secure Password Reset & User Enumeration Protection
- **No Token Leaks:** `POST /api/auth/forgot-password` unconditionally returns a static 200 OK response:
  ```json
  {"message": "If your email is registered in our system, password reset instructions have been generated."}
  ```
  The reset token is **never** included in HTTP response payloads.
- **Local Developer Visibility:** When `APP_ENV=development`, reset tokens are emitted to server stdout/logs only, allowing frontend and test verification without outbound SMTP services.
- **Single-Use & Password-Change Replay Protection:** Tokens embed a unique cryptographic `jti` (JWT ID) and `pw_fp`. Once consumed via `POST /api/auth/reset-password`, the token is invalidated in `_used_reset_token_jtis`, and updating `password_hash` automatically invalidates all prior access tokens and unused reset tokens via `pw_fp` mismatch.

### 4.3 SEC-03 & SEC-04: IDOR Mitigation & Resource Ownership Checks
- **Farm Resource Verification:** In `farms.py` (`get_current_farmer` + ownership check), `predictions.py`, `matching.py`, and `gis.py` (`nearby-buyers`), endpoints taking a farm ID verify `farm.farmer_id == current_user.id` and return `403` on mismatch.
- **Buyer GIS Boundary:** In `gis.py`, `GET /api/gis/nearby-farms` requires `get_current_buyer`, binds strictly to the authenticated buyer's own profile (`buyer.user_id == current_user.id`, ignoring arbitrary lat/lon parameters), and clamps `radius_km` to `1.0`–`100.0` on both GIS routes.

### 4.4 SEC-05 & SEC-06: Role Separation & Strict Input Validation
- **Dedicated Role Endpoints:**
  - `POST /api/auth/farmer/register` & `POST /api/auth/farmer/login`
  - `POST /api/auth/buyer/register` & `POST /api/auth/buyer/login`
  - Cross-role logins return `HTTP 401 Unauthorized` (`"Incorrect email, password, or account role"`).
- **Password Complexity Policy:** Enforced via `validate_password_complexity` on `FarmerRegisterRequest`, `BuyerRegisterRequest`, `StrictUserRegister` (legacy `/api/auth/register`), and `StrictResetPasswordRequest` (`/api/auth/reset-password`):
  - Minimum length: 10 characters
  - Maximum size: 72 bytes (preventing bcrypt truncation)
  - Character composition: Must contain at least one ASCII letter and at least one numeric digit.
- **Phone Validation:** Validated via regex `^[6-9]\d{9}$` on `FarmerRegisterRequest` and `BuyerRegisterRequest` (accepted on input, not currently persisted in `User`).

### 4.5 SEC-07: In-Memory Rate Limiting
- **Proxy Handling:** `X-Forwarded-For` is ignored unless `TRUST_PROXY=true`.
- **Failed Login Protection:** Sliding window tracking maximum 5 failed attempts per 60 seconds per `(client_ip, email)` pair (cleared on successful login for that pair only). Exceeding the threshold returns `HTTP 429 Too Many Requests` with `Retry-After: 60` and `"Too many attempts. Please try again later."`.
- **Forgot Password Protection:** Maximum 3 requests per hour (3600s) per IP (`HTTP 429`, `Retry-After: 60`).
- **Reset Password Protection:** Maximum 5 attempts per 15 minutes (900s) per IP (`HTTP 429`, `Retry-After: 60`).
- **Registration Protection:** Maximum 15 attempts per 60 seconds per IP across `/api/auth/register`, `/api/auth/farmer/register`, and `/api/auth/buyer/register` (`HTTP 429`, `Retry-After: 60`).

### 4.6 SEC-09: OWASP Security Headers & Error Sanitization
- **Defensive Headers Middleware:**
  - `X-Content-Type-Options: nosniff` (prevents MIME type sniffing)
  - `X-Frame-Options: DENY` (clickjacking protection)
  - `X-XSS-Protection: 1; mode=block` (legacy XSS filter)
  - `Content-Security-Policy: default-src 'self'` (omitted on `/docs`, `/redoc`, and `/openapi.json` only when `APP_ENV=development`; enforced everywhere else and in production)
  - `Strict-Transport-Security: max-age=31536000; includeSubDomains` (enforced when `APP_ENV != "development"`; missing `APP_ENV` defaults to production)
- **Unhandled 500 Sanitization:** Global exception handler catches all unexpected server exceptions and returns generic JSON `{"detail": "An internal server error occurred. Please contact support."}`, logging full stack traces internally.

### 4.7 SEC-12: Sanitized Dev Seed
- **Zero Hardcoded Passwords:** Legacy hardcoded demo passwords were removed from `database/seed/seed.py`.
- **Environment Gating:** Demo users are only seeded if `APP_ENV == "development"` **and** `SEED_DEV_PASSWORD` is explicitly set in the shell environment (`seed.py` does not call `load_dotenv()`). Otherwise, `seed.py` seeds only crops and logs warnings while skipping demo accounts.
- **No Fallback Seed Password:** `SEED_DEV_PASSWORD` has no default value in `seed.py` (`os.getenv("SEED_DEV_PASSWORD")`).

---

## 5. Deployment Considerations & Architecture Limitations

### 5.1 Distributed Rate Limiting (Redis)
- **Current State:** Rate limiting and reset token replay prevention use in-memory state (`defaultdict(deque)` and `set`).
- **Production Architecture Requirement:** When scaling horizontally across multiple Uvicorn worker processes or container replicas (e.g. Kubernetes, AWS ECS), state must be externalized to a Redis cluster using Redis sorted sets (ZSET) with TTLs.

### 5.2 Token Storage in Browsers (SEC-08 Recommendation)
- **Current State:** JWTs are returned in response bodies for SPA local storage/memory handling.
- **Recommended Evolution:** Transition to `httpOnly`, `Secure`, `SameSite=Lax` cookies with a short-lived access token (15 mins) and a server-side rotated refresh token family.
