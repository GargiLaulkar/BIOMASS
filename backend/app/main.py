import os
import logging
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import HTTPException as FastAPIHTTPException
from starlette.exceptions import HTTPException as StarletteHTTPException
from sqlalchemy import text
from dotenv import load_dotenv

# Import database engine to initialize tables on startup
from database.db import engine
from database.models import Base

# SEC-01: auth_utils performs a startup-time JWT_SECRET validation at import.
# If JWT_SECRET is missing, too short, or equals the known insecure default,
# it raises RuntimeError immediately — preventing the app from serving requests
# with an unsafe signing key.
from backend.app.api import auth, chat, crops, farms, buyers, gis, matching, predictions, procurement

load_dotenv()
logger = logging.getLogger(__name__)

# Initialize database tables on startup
print("Initializing database schema...")
Base.metadata.create_all(bind=engine)
if engine.dialect.name == "sqlite":
    with engine.begin() as conn:
        cols = [row[1] for row in conn.execute(text("PRAGMA table_info(users)")).fetchall()]
        if "phone" not in cols:
            conn.execute(text("ALTER TABLE users ADD COLUMN phone VARCHAR"))

app = FastAPI(
    title="BioPlan AI API",
    description="Agricultural biomass availability planning and buyer matching API.",
    version="1.0.0"
)

# --- SEC-09: Security Headers Middleware ---
@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"

    app_env = os.getenv("APP_ENV", "production").strip().lower()
    if not (app_env == "development" and request.url.path in ("/docs", "/redoc", "/openapi.json")):
        response.headers["Content-Security-Policy"] = "default-src 'self'"

    if app_env != "development":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

    return response

# --- SEC-09: Global Error Sanitization Handler ---
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Sanitize all unhandled exceptions so internal tracebacks are never leaked to clients."""
    if isinstance(exc, (FastAPIHTTPException, StarletteHTTPException)):
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail},
            headers=getattr(exc, "headers", None)
        )
    
    logger.exception(f"Unhandled server error during request to {request.url.path}: {exc}")
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred. Please contact support."}
    )

# --- SEC-09: CORS configurations restricted via environment ---
cors_origins_str = os.getenv("CORS_ALLOWED_ORIGINS")
if cors_origins_str:
    origins = [origin.strip() for origin in cors_origins_str.split(",") if origin.strip()]
else:
    origins = ["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:3000", "http://127.0.0.1:3000"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Attach routers
app.include_router(auth.router)
app.include_router(chat.router)
app.include_router(crops.router)
app.include_router(farms.router)
app.include_router(buyers.router)
app.include_router(gis.router)
app.include_router(matching.router)
app.include_router(predictions.router)
app.include_router(procurement.router)

@app.get("/")
def read_root():
    return {
        "status": "online",
        "message": "Welcome to BioPlan AI API. Visit /docs for documentation."
    }

if __name__ == "__main__":
    import uvicorn
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run("backend.app.main:app", host=host, port=port, reload=True)
