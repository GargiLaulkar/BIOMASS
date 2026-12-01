# BioPlan AI — Member 2 Execution Roadmap (6 Phases)

**Role:** Member 2 — Backend Security, Authentication, and Authorization Specialist  
**Target Branch:** `m2/security-hardening` (branched from `main`)  
**Standard:** Verified against repository commit `50cb698` / `881c904`  
**Guiding Principle:** **Zero Regressions & Zero Hallucinations.** Preserve frozen repository architecture (Section 4 of `BIOPLAN_AI_MASTER_HANDOFF.md`), never break running frontend views, keep additive backward-compatibility aliases, and verify every step with automated test suites.

---

## Roadmap Overview

```
┌──────────────────────────────────────────────────────────────────────────────┐
│ Phase 1: Test Baseline & JWT Token Hardening (SEC-00, SEC-01)                 │
│ • Write failing security test suite (test_authorization.py, test_security.py)│
│ • Kill hardcoded JWT fallback, enforce 32+ char secret, isolate token types  │
└──────────────────────────────────────┬───────────────────────────────────────┘
                                       │
┌──────────────────────────────────────▼───────────────────────────────────────┐
│ Phase 2: Password Reset Vulnerability Remediation (SEC-02)                    │
│ • Stop reset token leak in API response; prevent user email enumeration      │
│ • Dev console logging, single-use token lifecycle, safe reset flow           │
└──────────────────────────────────────┬───────────────────────────────────────┘
                                       │
┌──────────────────────────────────────▼───────────────────────────────────────┐
│ Phase 3: Resource Ownership & IDOR Protection (SEC-03, SEC-04)                │
│ • Farmers can only access/predict/match their own farms                       │
│ • Buyers can only query nearby farms via their own facilities                │
│ • Authenticate buyer profile & demand endpoints; redact contact information  │
└──────────────────────────────────────┬───────────────────────────────────────┘
                                       │
┌──────────────────────────────────────▼───────────────────────────────────────┐
│ Phase 4: Role-Separated Auth & Input Validation (SEC-05, SEC-06)              │
│ • Distinct /farmer/* and /buyer/* login/register endpoints                   │
│ • Keep legacy /api/auth/login and /register as backward-compatible aliases   │
│ • Pydantic v2 strict input validation (password strength, email, phone)      │
└──────────────────────────────────────┬───────────────────────────────────────┘
                                       │
┌──────────────────────────────────────▼───────────────────────────────────────┐
│ Phase 5: Rate Limiting & Seed Sanitization (SEC-07, SEC-12)                   │
│ • Throttle login/forgot-password brute-force attacks (HTTP 429)              │
│ • Clean hardcoded password123 from seed.py; gate demo data by APP_ENV        │
└──────────────────────────────────────┬───────────────────────────────────────┘
                                       │
┌──────────────────────────────────────▼───────────────────────────────────────┐
│ Phase 6: Security Headers, Error Sanitization & Docs (SEC-09, SEC-10)         │
│ • HTTP security response headers, generic 500 handler without tracebacks     │
│ • Comprehensive threat model and audit documentation in docs/SECURITY.md     │
└──────────────────────────────────────────────────────────────────────────────┘
```

---

## Phase Summary Table

| Phase | Tasks Included | Key Outcome | Backwards Compatibility Guarantee |
|---|---|---|---|
| **Phase 1** | SEC-00, SEC-01 | Failing test harness created; hardcoded JWT fallback removed; distinct `access` vs `reset` token claim enforced. | Existing valid access tokens with proper secret continue to work. |
| **Phase 2** | SEC-02 | `POST /api/auth/forgot-password` stops returning token in JSON; identical generic 200 response stops user enumeration. | Frontend forgot-password UI continues to receive HTTP 200 message. |
| **Phase 3** | SEC-03, SEC-04 | IDOR protection on predictions, matches, and GIS; buyer profiles and demands require authentication; contact info redacted. | Legitimately authenticated farmers and buyers continue normal dashboard operations. |
| **Phase 4** | SEC-05, SEC-06 | Role-specific auth routes (`/farmer/*`, `/buyer/*`) added; password and input validation rules enforced. | Legacy `/login` and `/register` retained as working aliases so frontend does not crash. |
| **Phase 5** | SEC-07, SEC-12 | In-memory rate limiting on auth routes; seed script sanitised of plain `password123`. | Legitimate user request rates are unaffected; dev environment supported via `.env`. |
| **Phase 6** | SEC-09, SEC-10 | OWASP security headers added; generic 500 handler; threat model and docs completed. | No API contract changes; purely protective middleware and documentation. |

---

## Antigravity Prompts for Each Phase

Copy and paste the exact prompt block below for each phase into your Antigravity agent turn.

---

### PHASE 1 PROMPT: Security Test Baseline & JWT Token Hardening

```text
PROMPT SEC-01-PHASE1 — Security Test Baseline and JWT Hardening
(Member 2. Depends on: None. Do not start other tasks.)

A. CONTEXT:
   - Repo: BioPlan AI, commit 50cb698 / 881c904.
   - VERIFIED: In backend/app/auth_utils.py line 16, JWT_SECRET falls back to "supersecretjwtsecretkeyreplaceinproduction1234567890", and the identical string is in .env.example.
   - VERIFIED: get_current_user in backend/app/auth_utils.py does not verify the "type" claim of tokens. A password reset token can be used as an access token.
   - VERIFIED: tests/test_authorization.py exists as a test harness draft.
   - UNKNOWN: Whether any tests break when JWT_SECRET fallback is removed without setting it in conftest/fixture.

B. OBJECTIVE:
   Establish a strict security test suite in tests/test_authorization.py and tests/test_security.py, remove the hardcoded JWT secret fallback in auth_utils.py, enforce a minimum 32-character secret length at startup/import, and segregate token types so password reset tokens are rejected by get_current_user.

C. FILES TO INSPECT FIRST:
   - backend/app/auth_utils.py
   - backend/app/main.py
   - .env.example
   - tests/test_authorization.py
   - tests/test_bioplan.py

D. FILES TO MODIFY:
   - backend/app/auth_utils.py
   - backend/app/main.py
   - .env.example
   - tests/test_authorization.py

E. FILES TO CREATE:
   - tests/test_security.py

F. REQUIREMENTS:
   1. In backend/app/auth_utils.py:
      - Read JWT_SECRET from os.getenv("JWT_SECRET").
      - If JWT_SECRET is unset, shorter than 32 characters, or equal to the known fallback "supersecretjwtsecretkeyreplaceinproduction1234567890", raise a clear RuntimeError during module import/startup explaining that a secure 32+ character key is required.
      - In create_access_token, explicitly include {"type": "access"} in the payload dictionary.
      - In get_current_user, decode payload and assert payload.get("type") == "access". If type is missing or not "access", raise HTTPException(status_code=401, detail="Invalid token type or corrupted credentials").
   2. In .env.example:
      - Replace the hardcoded secret with:
        JWT_SECRET=REPLACE_WITH_SECURE_32_CHAR_HEX_KEY  # generate with: python3 -c "import secrets; print(secrets.token_hex(32))"
   3. In tests/test_security.py:
      - Test that missing JWT_SECRET or secret < 32 chars raises RuntimeError.
      - Test that create_access_token produces a token with type="access".
      - Test that create_password_reset_token produces a token with type="password_reset".
      - Test that calling an authenticated endpoint with a reset token returns 401 Unauthorized.
   4. In tests/test_authorization.py:
      - Ensure test fixtures set an explicit 32+ character JWT_SECRET in os.environ before importing app/auth modules so tests run reliably.

G. TESTS:
   - Run: .venv/bin/pytest tests/test_security.py tests/test_authorization.py -q
   - Run full suite: .venv/bin/pytest tests/test_bioplan.py -q

H. ACCEPTANCE CRITERIA:
   - tests/test_security.py passes 100%.
   - The app refuses to start if JWT_SECRET is missing or insecure.
   - A password-reset token cannot access any authenticated route (returns 401).
   - grep -rn "supersecretjwt" backend/ .env.example returns 0 matches.

I. OUT OF SCOPE:
   - Modifying frontend code, modifying ML inference/training code, changing pricing/matching engine formulas.

J. CONSTRAINTS:
   - Inspect before modifying. Read every file listed in section C completely.
   - DO NOT move, rename, copy, or reorganise any file or folder. Edit in place. Do not create new top-level folders. Create only files listed in section E.
   - Preserve existing behaviour and public API shapes unless a requirement says otherwise. Shared files (schemas.py, models.py, README.md, docs/*) are additive-only: append under a "# <TASK-ID>" comment, never reorder or reformat existing code.
   - Do not change files outside section D/E. If you believe another file must change, STOP and report it instead.
   - Never commit secrets, .env, *.db, node_modules, __pycache__. Never hardcode keys, passwords or tokens.
   - Never fabricate data, sources, citations, credentials, or "verified" features. Never silently substitute fake or default values for missing real data; any fallback must be explicit, logged and visible in the API response.
   - Do not add dependencies unless a requirement says so; if needed, report the exact package and reason.
   - Write failing tests first where the task says so, then implement, then run: `python3 -m pytest -q` and (frontend tasks) `cd frontend && npm run lint && npm run build`.
   - Report every failure honestly. Do not edit or delete an existing test to make it pass unless the requirement says so, and explain why.
   - Final report must list: files changed, test output, anything you could not verify, and limitations.

K. REPORT BACK:
   - List files modified and created.
   - Paste the pytest execution output for tests/test_security.py.
   - Note any test adjustments needed for environment variable mocking.
```

---

### PHASE 2 PROMPT: Password Reset Remediation & Token Leak Elimination

```text
PROMPT SEC-02-PHASE2 — Password Reset Vulnerability Remediation
(Member 2. Depends on: Phase 1 (SEC-01). Do not start other tasks.)

A. CONTEXT:
   - Repo: BioPlan AI.
   - VERIFIED: In backend/app/api/auth.py lines 54-68, POST /api/auth/forgot-password returns PasswordResetResponse containing reset_token in the HTTP JSON response body. This enables an attacker to immediately take over any account.
   - VERIFIED: If an email does not exist, forgot-password returns 404 Not Found, enabling user enumeration.
   - VERIFIED: Tokens currently have no single-use invalidation mechanism; they remain valid until expiration regardless of password changes.
   - VERIFIED: docs/API_CONTRACTS.md section C-02 specifies that forgot-password must always return generic HTTP 200 with no token.

B. OBJECTIVE:
   Eliminate the token leak in POST /api/auth/forgot-password, prevent email enumeration by returning a uniform 200 OK message, add server console logging for developers when APP_ENV=development, and ensure reset tokens are single-use.

C. FILES TO INSPECT FIRST:
   - backend/app/api/auth.py
   - backend/app/schemas/schemas.py
   - backend/app/auth_utils.py
   - docs/API_CONTRACTS.md
   - tests/test_authorization.py

D. FILES TO MODIFY:
   - backend/app/api/auth.py
   - backend/app/schemas/schemas.py (additive under # SEC-02 comment)
   - backend/app/auth_utils.py
   - tests/test_authorization.py

E. FILES TO CREATE:
   - None

F. REQUIREMENTS:
   1. In backend/app/schemas/schemas.py:
      - Add under # SEC-02 comment:
        ```python
        class ForgotPasswordResponse(BaseModel):
            message: str
        ```
   2. In backend/app/api/auth.py:
      - Update POST /api/auth/forgot-password:
        - Response model: ForgotPasswordResponse.
        - Check if user exists.
        - Whether user exists or not, return:
          {"message": "If your email is registered in our system, password reset instructions have been generated."}
        - If user exists and os.getenv("APP_ENV") == "development":
          log the reset token clearly to logger.info so developers can test without email servers.
        - NEVER include reset_token in the returned HTTP response.
      - Update POST /api/auth/reset-password:
        - Verify token type is "password_reset".
        - Verify token has not already been used (track consumed jti / token hash in memory or user attribute).
        - Update user password_hash with get_password_hash(request.new_password).
        - Invalidate the token so it cannot be re-used.
        - Return 200 with message "Password has been reset successfully. You can now log in with your new password."
   3. In tests/test_authorization.py:
      - Verify forgot-password never contains "reset_token" in JSON response for existing user.
      - Verify forgot-password returns 200 with identical message for non-existent email.
      - Verify reset token cannot be used twice.

G. TESTS:
   - Run: .venv/bin/pytest tests/test_authorization.py -k "forgot_password or reset" -q
   - Run: .venv/bin/pytest tests/test_bioplan.py -q

H. ACCEPTANCE CRITERIA:
   - test_forgot_password_does_not_leak_token passes.
   - test_forgot_password_prevents_user_enumeration passes.
   - Attempting to reset a password with an already-used token returns 400 Bad Request.
   - Frontend forgot password views continue functioning with the generic message.

I. OUT OF SCOPE:
   - Integrating third-party SMTP/SendGrid providers (mock/dev console only per decision D-05).
   - Changing frontend UI components.

J. CONSTRAINTS:
   - Paste verbatim block from Section 10.2 of BIOPLAN_AI_MASTER_HANDOFF.md.

K. REPORT BACK:
   - Output of tests run.
   - Code diff of forgot_password and reset_password endpoints.
```

---

### PHASE 3 PROMPT: Resource Ownership & IDOR Protection

```text
PROMPT SEC-03-PHASE3 — Resource Ownership and IDOR Protection
(Member 2. Depends on: Phase 1 & 2. Do not start other tasks.)

A. CONTEXT:
   - Repo: BioPlan AI.
   - VERIFIED: In backend/app/api/predictions.py, predict_biomass and get_latest_prediction only call Depends(get_current_user). Any logged-in farmer or buyer can generate or view predictions for any other farmer's farm_id.
   - VERIFIED: In backend/app/api/matching.py, get_farm_matches takes farm_id and runs the matching engine without verifying that current_user owns the farm.
   - VERIFIED: In backend/app/api/gis.py, nearby-buyers does not verify farm ownership, and nearby-farms allows any logged-in user to query all farms.
   - VERIFIED: In backend/app/api/buyers.py, GET /api/buyers/{id}, GET /api/demand, and GET /api/demand/buyer/{buyer_id} have NO authentication dependencies, and buyer contact_information is exposed publicly.

B. OBJECTIVE:
   Implement strict resource ownership checks across predictions, matching, and GIS endpoints, require authentication on all buyer and demand endpoints, and redact private buyer contact information unless the requester owns the profile.

C. FILES TO INSPECT FIRST:
   - backend/app/api/predictions.py
   - backend/app/api/matching.py
   - backend/app/api/gis.py
   - backend/app/api/buyers.py
   - backend/app/auth_utils.py
   - tests/test_authorization.py

D. FILES TO MODIFY:
   - backend/app/api/predictions.py
   - backend/app/api/matching.py
   - backend/app/api/gis.py
   - backend/app/api/buyers.py
   - tests/test_authorization.py

E. FILES TO CREATE:
   - None

F. REQUIREMENTS:
   1. In backend/app/api/predictions.py:
      - On POST /api/predictions/biomass:
        Query Farm with request.farm_id. If not found, raise 404.
        If farm.user_id != current_user.id: raise HTTPException(status_code=403, detail="Forbidden: You do not own this farm.")
      - On GET /api/predictions/{farm_id}:
        Query Farm with farm_id. If not found, raise 404.
        If farm.user_id != current_user.id: raise HTTPException(status_code=403, detail="Forbidden: You do not own this farm.")
   2. In backend/app/api/matching.py:
      - On GET /api/matching/{farm_id}:
        Query Farm with farm_id. If not found, raise 404.
        If farm.user_id != current_user.id: raise HTTPException(status_code=403, detail="Forbidden: You do not own this farm.")
   3. In backend/app/api/gis.py:
      - On GET /api/gis/nearby-buyers:
        Query Farm with farm_id. If not found, raise 404.
        If farm.user_id != current_user.id: raise HTTPException(status_code=403, detail="Forbidden: You do not own this farm.")
      - On GET /api/gis/nearby-farms:
        Require current_user: User = Depends(get_current_buyer).
        If buyer_id is provided, verify that buyer.user_id == current_user.id (or if current_user has a buyer profile, enforce matching ownership).
        Apply sanitized farm output per contract C-04: do not expose farmer user_id or personal contact info.
   4. In backend/app/api/buyers.py:
      - Add current_user: User = Depends(get_current_user) to:
        - GET /api/buyers/{id}
        - GET /api/demand
        - GET /api/demand/buyer/{buyer_id}
      - In GET /api/buyers/{id}:
        If current_user.id != buyer.user_id:
          redact or omit contact_information (e.g., set to "[Contact details available upon confirmed match]").

G. TESTS:
   - Run: .venv/bin/pytest tests/test_authorization.py -q
   - Run: .venv/bin/pytest tests/test_bioplan.py -q

H. ACCEPTANCE CRITERIA:
   - All tests in tests/test_authorization.py related to cross-user predictions, matches, GIS, and unauthenticated buyer access pass.
   - Legitimate farmers can still view and predict their own farms without error.
   - Legitimate buyers can still query their own demands and view nearby farms.

I. OUT OF SCOPE:
   - Modifying Haversine formula logic or PostGIS migration (Member 3 task DB-02).
   - Changing frontend dashboard state.

J. CONSTRAINTS:
   - Paste verbatim block from Section 10.2 of BIOPLAN_AI_MASTER_HANDOFF.md.

K. REPORT BACK:
   - Test results for tests/test_authorization.py.
   - Summary of endpoints secured and ownership rules enforced.
```

---

### PHASE 4 PROMPT: Role-Separated Auth & Strict Input Validation

```text
PROMPT SEC-05-PHASE4 — Role-Separated Auth and Strict Input Validation
(Member 2. Depends on: Phase 3. Do not start other tasks.)

A. CONTEXT:
   - Repo: BioPlan AI.
   - VERIFIED: In backend/app/api/auth.py, POST /api/auth/register and /login take an arbitrary role in request or permit any user to authenticate regardless of intent.
   - VERIFIED: Password validation allows passwords as short as 6 characters with no complexity check. Bcrypt 72-byte truncation is unhandled.
   - VERIFIED: docs/API_CONTRACTS.md sections C-01 and C-05 establish the contract for role-specific auth endpoints and strict validation rules.
   - CRITICAL REQUIREMENT: To avoid breaking the current React frontend (Member 4), legacy /api/auth/register and /api/auth/login MUST be retained as working aliases while new endpoints are deployed.

B. OBJECTIVE:
   Deploy role-separated registration and login endpoints (/farmer/register, /farmer/login, /buyer/register, /buyer/login), enforce role integrity (farmer cannot log in at buyer endpoint), implement strict Pydantic v2 input validation (min 10 chars, letter+digit, max 72 bytes, EmailStr, phone regex), and keep legacy auth endpoints fully backward-compatible.

C. FILES TO INSPECT FIRST:
   - backend/app/api/auth.py
   - backend/app/schemas/schemas.py
   - backend/app/auth_utils.py
   - docs/API_CONTRACTS.md
   - tests/test_authorization.py

D. FILES TO MODIFY:
   - backend/app/api/auth.py
   - backend/app/schemas/schemas.py (additive under # SEC-05 comment)
   - tests/test_authorization.py

E. FILES TO CREATE:
   - None

F. REQUIREMENTS:
   1. In backend/app/schemas/schemas.py (additive under # SEC-05 comment):
      - Create FarmerRegisterRequest, BuyerRegisterRequest with:
        name: str (min_length=2, max_length=100)
        email: EmailStr
        password: str (min_length=10, max_length=72)
        phone: Optional[str] (validated with regex r"^[6-9]\d{9}$")
      - Add field validator on password: must contain at least one letter and at least one digit; length in bytes <= 72.
      - Create RoleLoginRequest with email: EmailStr, password: str.
   2. In backend/app/api/auth.py:
      - Add POST /api/auth/farmer/register:
        Always sets user.role = "farmer". Returns UserResponse.
      - Add POST /api/auth/farmer/login:
        Verifies credentials AND verifies user.role == "farmer". If role != "farmer", raise 401 Unauthorized with detail "Incorrect email, password, or account role".
      - Add POST /api/auth/buyer/register:
        Always sets user.role = "buyer". Returns UserResponse.
      - Add POST /api/auth/buyer/login:
        Verifies credentials AND verifies user.role == "buyer". If role != "buyer", raise 401 Unauthorized with detail "Incorrect email, password, or account role".
      - PRESERVE legacy POST /api/auth/register and POST /api/auth/login with existing signatures so existing frontend calls continue to succeed.
   3. In tests/test_authorization.py:
      - Test that registering via /farmer/register creates a farmer.
      - Test that logging in with farmer credentials at /buyer/login returns 401 Unauthorized.
      - Test that passwords < 10 characters or without letters+numbers return 422 Unprocessable Entity.
      - Test that legacy /register and /login endpoints still function properly.

G. TESTS:
   - Run: .venv/bin/pytest tests/test_authorization.py -k "role or validation" -q
   - Run: .venv/bin/pytest tests/test_bioplan.py -q

H. ACCEPTANCE CRITERIA:
   - Farmer credentials rejected at buyer login endpoint with 401.
   - Buyer credentials rejected at farmer login endpoint with 401.
   - Input validation strictly rejects weak passwords and invalid email formats with 422.
   - Existing tests in tests/test_bioplan.py continue to pass without regression.

I. OUT OF SCOPE:
   - Modifying frontend login pages (Member 4 will connect to these in FE-03).
   - Touching seed data (covered in Phase 5).

J. CONSTRAINTS:
   - Paste verbatim block from Section 10.2 of BIOPLAN_AI_MASTER_HANDOFF.md.

K. REPORT BACK:
   - Pytest execution log.
   - List of newly exposed endpoints in OpenAPI schema (/docs).
```

---

### PHASE 5 PROMPT: Rate Limiting & Dev Seed Sanitization

```text
PROMPT SEC-07-PHASE5 — Rate Limiting and Dev Seed Sanitization
(Member 2. Depends on: Phase 4. Do not start other tasks.)

A. CONTEXT:
   - Repo: BioPlan AI.
   - VERIFIED: There is currently no rate limiting on /api/auth endpoints, permitting infinite brute-force attempts on passwords and tokens.
   - VERIFIED: In database/seed/seed.py, accounts farmer@bioplan.com and buyer@bioplan.com are seeded with hardcoded plaintext "password123".
   - VERIFIED: tests/test_bioplan.py seeds test users with password123.

B. OBJECTIVE:
   Implement in-memory rate limiting on authentication routes (returning HTTP 429 with Retry-After header on abuse), clean up hardcoded default passwords from database/seed/seed.py, require APP_ENV=development for dev seeds, and update tests to use strong policy-compliant passwords.

C. FILES TO INSPECT FIRST:
   - backend/app/api/auth.py
   - database/seed/seed.py
   - tests/test_bioplan.py
   - backend/app/main.py

D. FILES TO MODIFY:
   - backend/app/api/auth.py
   - database/seed/seed.py (account seeding section only)
   - tests/test_bioplan.py (update test passwords to satisfy SEC-06)
   - tests/test_authorization.py

E. FILES TO CREATE:
   - None

F. REQUIREMENTS:
   1. Rate Limiting in backend/app/api/auth.py:
      - Implement a clean, dependency-free in-memory rate limiter (tracking IP address timestamp windows in a dict/deque):
        - Max 5 failed login attempts per minute per IP.
        - Max 3 forgot-password requests per hour per IP.
      - If threshold exceeded, raise HTTPException(status_code=429, detail="Too many attempts. Please try again later.", headers={"Retry-After": "60"}).
   2. In database/seed/seed.py:
      - Read dev password from os.getenv("SEED_DEV_PASSWORD", "BioPlan2026!SecureDev").
      - Only seed demo user accounts if os.getenv("APP_ENV") == "development". If APP_ENV is production and seed script is invoked, refuse to seed demo accounts and log a warning.
      - Never use "password123" anywhere.
   3. In tests/test_bioplan.py:
      - Update any seeded test user passwords from "password123" to a strong password matching SEC-06 (e.g. "TestPass123!Secure").
   4. In tests/test_authorization.py:
      - Add a test verifying that exceeding rate limit triggers HTTP 429 with Retry-After header.

G. TESTS:
   - Run: .venv/bin/pytest tests/test_authorization.py -k "rate_limit" -q
   - Run full test suite: .venv/bin/pytest -q

H. ACCEPTANCE CRITERIA:
   - Rapidly repeating failed login calls returns HTTP 429.
   - grep -rn "password123" database/seed/ returns 0 matches.
   - All 35+ backend tests pass.

I. OUT OF SCOPE:
   - Adding external Redis infrastructure (document in docs/SECURITY.md that multi-worker clusters require Redis).
   - Changing crops or coefficient seeding logic in seed.py (owned by Member 3).

J. CONSTRAINTS:
   - Paste verbatim block from Section 10.2 of BIOPLAN_AI_MASTER_HANDOFF.md.

K. REPORT BACK:
   - Test results for rate limiting.
   - Verification that database/seed/seed.py contains no hardcoded default passwords.
```

---

### PHASE 6 PROMPT: Security Headers, Error Sanitization & Security Docs

```text
PROMPT SEC-09-PHASE6 — Security Headers, Error Sanitization and Security Documentation
(Member 2. Depends on: Phase 1 through 5. Do not start other tasks.)

A. CONTEXT:
   - Repo: BioPlan AI.
   - VERIFIED: backend/app/main.py currently has open CORS defaults and does not add standard OWASP defensive headers (X-Content-Type-Options, X-Frame-Options, CSP, HSTS).
   - VERIFIED: Unhandled exceptions can expose internal Python tracebacks to API clients.
   - VERIFIED: docs/SECURITY.md does not yet exist.

B. OBJECTIVE:
   Add standard security response headers to all FastAPI responses, sanitize unhandled 500 exceptions so internal tracebacks are never leaked, restrict production CORS via environment variables, and author the complete threat model and security audit in docs/SECURITY.md.

C. FILES TO INSPECT FIRST:
   - backend/app/main.py
   - backend/app/auth_utils.py
   - README.md (endpoint authentication table)
   - PROJECT.md (architecture and security section)

D. FILES TO MODIFY:
   - backend/app/main.py
   - README.md (additive update to API table under # SEC-10 comment)

E. FILES TO CREATE:
   - docs/SECURITY.md

F. REQUIREMENTS:
   1. In backend/app/main.py:
      - Add a security headers middleware that attaches:
        - X-Content-Type-Options: nosniff
        - X-Frame-Options: DENY
        - X-XSS-Protection: 1; mode=block
        - Strict-Transport-Security: max-age=31536000; includeSubDomains (in non-dev mode)
        - Content-Security-Policy: default-src 'self'
      - Add a global custom 500 exception handler that logs the error internally but returns:
        {"detail": "An internal server error occurred. Please contact support."}
      - Tighten CORS configuration: read allowed origins strictly from os.getenv("CORS_ALLOWED_ORIGINS").
   2. In docs/SECURITY.md:
      - Document BioPlan AI Threat Model:
        - Assets: Farmer location data, crop yield estimates, buyer facility coordinates, industrial procurement pricing.
        - Roles & Permissions: Public vs Farmer vs Buyer vs System.
        - Implemented Controls: Token type isolation, IDOR ownership checks, rate limiting, generic password reset, password complexity.
        - Known Limitations & Future Work: In-memory rate limiting needs Redis in distributed setups; token refresh rotation with httpOnly cookies (Phase 2 / SEC-08).
   3. Update API reference table in README.md to accurately state authentication requirements for every endpoint.

G. TESTS:
   - Test headers with client.get("/") in tests/test_security.py.
   - Run full test suite: .venv/bin/pytest -q

H. ACCEPTANCE CRITERIA:
   - Responses from the backend include security headers.
   - 500 errors return a sanitized message without tracebacks.
   - docs/SECURITY.md is complete, professional, and accurate.
   - README.md matches the actual code.

I. OUT OF SCOPE:
   - Modifying frontend styling or React components.
   - Retraining ML models or touching ML processed data.

J. CONSTRAINTS:
   - Paste verbatim block from Section 10.2 of BIOPLAN_AI_MASTER_HANDOFF.md.

K. REPORT BACK:
   - Summary of middleware headers verified via curl or pytest.
   - Path to docs/SECURITY.md.
```

---

## Safety & Non-Regression Checklist

Before marking any phase complete:
1. **Run backend tests:** `.venv/bin/pytest -q`
2. **Verify frontend builds without errors:** `cd frontend && npm run build` (ensures changes didn't break any shared contracts).
3. **Check git status:** Ensure only files owned by Member 2 were modified.
4. **Never commit `.env` or `*.db` files.**
