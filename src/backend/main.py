"""
Rx-Isolate Backend - FastAPI Entry Point
处方AI「隔离舱」确认界面后端服务
"""
import os
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

load_dotenv()

# Configure logging
log_level = os.getenv("LOG_LEVEL", "INFO")
logging.basicConfig(
    level=log_level,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for startup/shutdown events."""
    logger.info("Rx-Isolate Backend starting up...")
    yield
    logger.info("Rx-Isolate Backend shutting down...")


# Create FastAPI app
app = FastAPI(
    title="Rx-Isolate",
    description="处方AI「隔离舱」确认界面后端服务",
    version="1.0.0",
    lifespan=lifespan
)

# Configure CORS - allow HIS frontend iframe cross-domain calls
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Import API routers and middleware
from src.api import routes, stats_routes, llm_routes, import_routes
from src.api.auth import APIKeyMiddleware

# Add API Key authentication middleware (stub)
app.add_middleware(APIKeyMiddleware)


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "ok"}


@app.get("/ready")
async def ready():
    """Ready check endpoint - verifies database connection."""
    # TODO: Add database connection check
    return {"status": "ready"}


# Mount API routes
app.include_router(routes.router, prefix="/audit")
app.include_router(stats_routes.router, prefix="/stats")
app.include_router(llm_routes.router, prefix="/llm")
app.include_router(import_routes.router, prefix="/import")

# Import and mount export routes
from src.backend.export import router as export_router
app.include_router(export_router, prefix="/export")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)