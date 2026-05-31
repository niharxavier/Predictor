"""
Integration Service - FastAPI application
Connects OpenViking context database with MiroFish prediction engine
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import logging
from dotenv import load_dotenv
import os

from pathlib import Path

from app.routers import ingest, prediction, voice, auth, users
from app.services.openviking_client import OpenVikingClient

# Load from the single project-root .env (Predictor/.env)
_root_env = Path(__file__).parent.parent.parent / ".env"
load_dotenv(_root_env if _root_env.exists() else None)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events"""
    # Startup
    logger.info("Starting Integration Service...")

    # Initialize OpenViking client
    try:
        ov_client = OpenVikingClient()
        app.state.ov_client = ov_client
        logger.info("OpenViking client initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize OpenViking client: {e}")
        raise

    # Validate required environment variables
    required_vars = ["ANTHROPIC_API_KEY"]
    missing_vars = [var for var in required_vars if not os.getenv(var)]
    if missing_vars:
        logger.warning(f"Missing environment variables: {', '.join(missing_vars)}")

    yield

    # Shutdown
    logger.info("Shutting down Integration Service...")


# Create FastAPI app
app = FastAPI(
    title="Life Predictor Integration Service",
    description="Integration layer between OpenViking and MiroFish for personal life prediction",
    version="0.1.0",
    lifespan=lifespan
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:3001",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(users.router, prefix="/api/users", tags=["Users"])
app.include_router(auth.router, prefix="/api/auth", tags=["OAuth Authentication"])
app.include_router(ingest.router, prefix="/api/ingest", tags=["Data Ingestion"])
app.include_router(prediction.router, prefix="/api/predict", tags=["Prediction"])
app.include_router(voice.router, prefix="/api/voice", tags=["Voice Input"])


@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "service": "Life Predictor Integration Service",
        "version": "0.1.0"
    }


@app.get("/api/health")
async def health_check():
    """Detailed health check"""
    health = {
        "status": "healthy",
        "services": {
            "openviking": "unknown",
            "mirofish": "unknown",
            "anthropic": "unknown"
        }
    }

    # Check OpenViking
    try:
        if hasattr(app.state, 'ov_client'):
            health["services"]["openviking"] = "connected"
    except Exception as e:
        health["services"]["openviking"] = f"error: {str(e)}"

    # Check Anthropic API key
    if os.getenv("ANTHROPIC_API_KEY"):
        health["services"]["anthropic"] = "configured"
    else:
        health["services"]["anthropic"] = "not configured"

    return health


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
