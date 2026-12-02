# BioPlan AI Security Architecture & Threat Model

**Author:** Member 2 (Backend Security, Authentication & Authorization Specialist)  
**Status:** Implemented & Verified (Commit Phases 1–6)  
**Standard:** OWASP Top 10 API Security Risks (2023) Compliant  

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

| Endpoint | Method | Public | Farmer | Buyer | System / Internal |
| :--- | :--- | :---: | :---: | :---: | :---: |
| `/` | `GET` | ✅ | ✅ | ✅ | ✅ |
| `/api/crops` | `GET` | ✅ | ✅ | ✅ | ✅ |
| `/api/auth/register` (legacy) | `POST` | ✅ | ✅ | ✅ | ✅ |
| `/api/auth/login` (legacy) | `POST` | ✅ | ✅ | ✅ | ✅ |
| `/api/auth/farmer/register` | `POST` | ✅ | — | — | — |
| `/api/auth/farmer/login` | `POST` | ✅ | ✅ | ❌ (401) | — |
| `/api/auth/buyer/register` | `POST` | ✅ | — | — | — |
| `/api/auth/buyer/login` | `POST` | ✅ | ❌ (401) | ✅ | — |
| `/api/auth/forgot-password` | `POST` | ✅ | ✅ | ✅ | ✅ |
| `/api/auth/reset-password` | `POST` | ✅ | ✅ | ✅ | ✅ |
| `/api/farms` | `POST` / `GET` | ❌ (401) | ✅ (own farms) | ❌ (403) | ✅ |
| `/api/farms/{id}` | `GET` | ❌ (401) | ✅ (own farm) | ❌ (403) | ✅ |
| `/api/predictions/biomass` | `POST` | ❌ (401) | ✅ (own farm) | ❌ (403) | ✅ |
| `/api/predictions/{farm_id}` | `GET` | ❌ (401) | ✅ (own farm) | ❌ (403) | ✅ |
| `/api/matching/{farm_id}` | `GET` | ❌ (401) | ✅ (own farm) | ❌ (403) | ✅ |
| `/api/gis/nearby-buyers` | `GET` | ❌ (401) | ✅ (own farm) | ❌ (403) | ✅ |
| `/api/gis/nearby-farms` | `GET` | ❌ (401) | ❌ (403) | ✅ (own profile) | ✅ |
| `/api/buyers` | `POST` | ❌ (401) | ❌ (403) | ✅ | ✅ |
| `/api/buyers/me` | `GET` | ❌ (401) | ❌ (403) | ✅ | ✅ |
| `/api/buyers/{id}` | `GET` | ❌ (401) | ✅ (Redacted) | ✅ (Redacted / Full) | ✅ |
| `/api/demand` | `POST` | ❌ (401) | ❌ (403) | ✅ | ✅ |
| `/api/demand` | `GET` | ❌ (401) | ✅ | ✅ | ✅ |
| `/api/demand/me` | `GET` | ❌ (401) | ❌ (403) | ✅ | ✅ |
| `/api/demand/buyer/{buyer_id}`| `GET` | ❌ (401) | ✅ | ✅ | ✅ |

> **Note on Buyer Contact Redaction:** Any non-owner user (whether farmer or rival buyer) querying `GET /api/buyers/{id}` receives `contact_information: "[Redacted — Viewable only by profile owner]"`.

---

## 4. Implemented Security Controls

### 4.1 SEC-01: Cryptographic JWT Hardening & Token Type Isolation
- **Startup Secret Validation:** On import of `auth_utils.py`, the system verifies `JWT_SECRET`. If the key is missing, shorter than 32 characters, or matches the legacy default (`supersecretjwtsecretkey...`), a `RuntimeError` is raised immediately, halting startup.
- **Token Type Isolation:** Tokens explicitly carry a `"type"` claim:
  - Access tokens: `{"type": "access", "sub": ..., "role": ..., "user_id": ...}`
  - Reset tokens: `{"type": "password_reset", "sub": ..., "jti": ...}`
- **Verification Guard:** `get_current_user` verifies `payload.get("type") == "access"`. Presenting a password reset token to an authenticated API route triggers an immediate `HTTP 401 Unauthorized`.

### 4.2 SEC-02: Secure Password Reset & User Enumeration Protection
- **No Token Leaks:** `POST /api/auth/forgot-password` unconditionally returns a static 200 OK response:
  ```json
  {"message": "If your email is registered in our system, password reset instructions have been generated."}
  ```
  The reset token is **never** included in HTTP response payloads.
- **Local Developer Visibility:** When `APP_ENV=development`, reset tokens are emitted to secure server stdout/logs only, allowing frontend and test verification without outbound SMTP services.
- **Single-Use Replay Protection:** Tokens embed a unique cryptographic `jti` (JWT ID). Once consumed via `POST /api/auth/reset-password`, the token is invalidated in `_used_reset_token_jtis` and cannot be replayed.

### 4.3 SEC-03 & SEC-04: IDOR Mitigation & Resource Ownership Checks
- **Farm Resource Verification:** In `predictions.py`, `matching.py`, and `gis.py`, all endpoints taking a `farm_id` execute a database ownership check:
  ```python
  if farm.farmer_id != current_user.id:
      raise HTTPException(status_code=403, detail="Forbidden: You do not own this farm.")
  ```
- **Buyer GIS Boundary:** In `gis.py`, `GET /api/gis/nearby-farms` requires `get_current_buyer` and validates that `buyer.user_id == current_user.id`. Farmers cannot execute bulk farm harvesting.

### 4.4 SEC-05 & SEC-06: Role Separation & Strict Input Validation
- **Dedicated Role Endpoints:**
  - `POST /api/auth/farmer/register` & `POST /api/auth/farmer/login`
  - `POST /api/auth/buyer/register` & `POST /api/auth/buyer/login`
  - Cross-role logins return `HTTP 401 Unauthorized` ("Incorrect email, password, or account role").
- **Password Complexity Policy:** Enforced via Pydantic validators on all role registration models:
  - Minimum length: 10 characters
  - Maximum size: 72 bytes (preventing bcrypt truncation attacks)
  - Character composition: Must contain at least one letter and at least one numeric digit.
- **Phone Validation:** Validated via regex `^[6-9]\d{9}$` (Indian 10-digit mobile phone standard).

### 4.5 SEC-07: In-Memory Rate Limiting
- **Failed Login Protection:** Sliding window tracking maximum 5 failed attempts per minute per IP address. Exceeding the threshold returns `HTTP 429 Too Many Requests` with header `Retry-After: 60`.
- **Forgot Password Protection:** Maximum 3 password reset requests per hour per client IP. Exceeding returns `HTTP 429` with `Retry-After: 60`.

### 4.6 SEC-09: OWASP Security Headers & Error Sanitization
- **Defensive Headers Middleware:**
  - `X-Content-Type-Options: nosniff` (prevents MIME type sniffing)
  - `X-Frame-Options: DENY` (clickjacking protection)
  - `X-XSS-Protection: 1; mode=block` (legacy XSS filter)
  - `Content-Security-Policy: default-src 'self'` (restricts script/content origins)
  - `Strict-Transport-Security: max-age=31536000; includeSubDomains` (enforced when `APP_ENV != "development"`)
- **Unhandled 500 Sanitization:** Global exception handler catches all unexpected server exceptions and returns generic JSON `{"detail": "An internal server error occurred. Please contact support."}`, logging full stack traces internally to prevent credentials or SQL leakages.

### 4.7 SEC-12: Sanitized Dev Seed
- **Zero Plaintext Credentials:** Removed all instances of `password123`.
- **Environment Gating:** Demo users are only seeded if `APP_ENV == "development"`. In production, seeding accounts is refused and logged.
- **Configurable Seed Secret:** Passwords default to `os.getenv("SEED_DEV_PASSWORD", "BioPlan2026!SecureDev")`.

---

## 5. Deployment Considerations & Architecture Limitations

### 5.1 Distributed Rate Limiting (Redis)
- **Current State:** Rate limiting and reset token replay prevention use in-memory state (`defaultdict(deque)` and `set`).
- **Production Architecture Requirement:** When scaling horizontally across multiple Uvicorn worker processes or container replicas (e.g. Kubernetes, AWS ECS), state must be externalized to a Redis cluster using Redis sorted sets (ZSET) with TTLs.

### 5.2 Token Storage in Browsers (SEC-08 Recommendation)
- **Current State:** JWTs are returned in response bodies for SPA local storage/memory handling.
- **Recommended Evolution:** Transition to `httpOnly`, `Secure`, `SameSite=Lax` cookies with a short-lived access token (15 mins) and a server-side rotated refresh token family.
