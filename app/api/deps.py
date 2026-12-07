"""Shared API dependencies — rate limiter and common utilities."""

from slowapi import Limiter
from slowapi.util import get_remote_address

from app.config import get_settings

# IP-based rate limiter (no auth, so we rate-limit by client IP)
limiter = Limiter(key_func=get_remote_address)


def get_analysis_rate_limit() -> str:
    """Return the configured per-minute rate limit string for compute endpoints."""
    return f"{get_settings().ANALYSIS_RATE_LIMIT_PER_MINUTE}/minute"
