"""API Key Authentication Middleware (Stub)

This is a stub implementation for API Key authentication.
Replace the `_verify_api_key` method with real verification logic for production.
"""
import logging
from typing import Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

logger = logging.getLogger(__name__)


class APIKeyMiddleware(BaseHTTPMiddleware):
    """API Key authentication middleware (stub)

    Currently always passes - replace _verify_api_key with real logic for production.
    """

    # Paths that don't require API key authentication
    EXEMPT_PATHS = {
        "/health",
        "/ready",
        "/docs",
        "/redoc",
        "/openapi.json",
    }

    async def dispatch(self, request: Request, call_next: Callable):
        """Process each request and check API key if required"""
        # Skip authentication for exempt paths
        if request.url.path in self.EXEMPT_PATHS:
            return await call_next(request)

        # Stub middleware: always pass without checking API key
        # TODO: Replace with real verification logic for production
        return await call_next(request)

    def _verify_api_key(self, api_key: str) -> bool:
        """Verify API key (stub implementation)

        TODO: Replace with real verification logic:
        - Check against database of valid keys
        - Verify key has not expired
        - Check key has required permissions/scopes
        - Log access for audit

        Args:
            api_key: The API key to verify

        Returns:
            True if valid, False otherwise
        """
        # Stub: always returns True (allows all requests)
        # In production, implement real verification:
        #
        # Example:
        # from src.backend.auth import verify_key
        # return verify_key(api_key)
        #
        # Or check against environment variable:
        # expected_key = os.getenv("API_KEY")
        # return api_key == expected_key if expected_key else False
        return True


def create_auth_middleware() -> APIKeyMiddleware:
    """Factory function to create auth middleware instance"""
    return APIKeyMiddleware