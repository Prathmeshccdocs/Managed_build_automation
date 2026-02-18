"""
API rate limiting to prevent exceeding Google API quotas.

Google API Quotas:
- Drive API: 1,000 queries per 100 seconds per user
- Sheets API: 100 requests per 100 seconds per user

This module provides simple rate limiting with configurable delays.
"""
import logging
import time
from typing import Callable, Any
from functools import wraps

logger = logging.getLogger(__name__)


class RateLimiter:
    """Simple rate limiter with minimum delay between calls."""
    
    def __init__(self, min_delay: float = 0.1):
        """
        Initialize rate limiter.
        
        Args:
            min_delay: Minimum delay in seconds between API calls
        """
        self.min_delay = min_delay
        self.last_call_time = 0
    
    def wait(self):
        """Wait if needed to respect rate limit."""
        current_time = time.time()
        elapsed = current_time - self.last_call_time
        
        if elapsed < self.min_delay:
            sleep_time = self.min_delay - elapsed
            logger.debug(f"Rate limiting: sleeping {sleep_time:.3f}s")
            time.sleep(sleep_time)
        
        self.last_call_time = time.time()


# Global rate limiters for different APIs
_drive_limiter = RateLimiter(min_delay=0.1)  # 10 calls/second max
_sheets_limiter = RateLimiter(min_delay=0.2)  # 5 calls/second max
_clickup_limiter = RateLimiter(min_delay=0.15)  # ~7 calls/second max


def rate_limit_drive(func: Callable) -> Callable:
    """
    Decorator to rate limit Google Drive API calls.
    
    Args:
        func: Function to rate limit
        
    Returns:
        Wrapped function with rate limiting
    """
    @wraps(func)
    def wrapper(*args, **kwargs):
        _drive_limiter.wait()
        return func(*args, **kwargs)
    return wrapper


def rate_limit_sheets(func: Callable) -> Callable:
    """
    Decorator to rate limit Google Sheets API calls.
    
    Args:
        func: Function to rate limit
        
    Returns:
        Wrapped function with rate limiting
    """
    @wraps(func)
    def wrapper(*args, **kwargs):
        _sheets_limiter.wait()
        return func(*args, **kwargs)
    return wrapper


def rate_limit_clickup(func: Callable) -> Callable:
    """
    Decorator to rate limit ClickUp API calls.
    
    Args:
        func: Function to rate limit
        
    Returns:
        Wrapped function with rate limiting
    """
    @wraps(func)
    def wrapper(*args, **kwargs):
        _clickup_limiter.wait()
        return func(*args, **kwargs)
    return wrapper


def configure_rate_limits(drive_delay: float = None, sheets_delay: float = None, clickup_delay: float = None):
    """
    Configure rate limit delays globally.
    
    Args:
        drive_delay: Minimum delay between Drive API calls (seconds)
        sheets_delay: Minimum delay between Sheets API calls (seconds)
        clickup_delay: Minimum delay between ClickUp API calls (seconds)
    """
    global _drive_limiter, _sheets_limiter, _clickup_limiter
    
    if drive_delay is not None:
        _drive_limiter = RateLimiter(min_delay=drive_delay)
        logger.info(f"Drive API rate limit: {drive_delay}s between calls")
    
    if sheets_delay is not None:
        _sheets_limiter = RateLimiter(min_delay=sheets_delay)
        logger.info(f"Sheets API rate limit: {sheets_delay}s between calls")
    
    if clickup_delay is not None:
        _clickup_limiter = RateLimiter(min_delay=clickup_delay)
        logger.info(f"ClickUp API rate limit: {clickup_delay}s between calls")


def with_retry(max_retries: int = 3, retry_delay: float = 2.0, backoff: float = 2.0):
    """
    Decorator to retry API calls with exponential backoff.
    
    Args:
        max_retries: Maximum number of retry attempts
        retry_delay: Initial delay before retry (seconds)
        backoff: Multiplier for exponential backoff
        
    Returns:
        Decorator function
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_exception = None
            
            for attempt in range(1, max_retries + 1):
                try:
                    return func(*args, **kwargs)
                    
                except Exception as e:
                    last_exception = e
                    
                    # Check if it's a rate limit error
                    error_str = str(e).lower()
                    is_rate_limit = any(phrase in error_str for phrase in [
                        'rate limit',
                        'quota exceeded',
                        'too many requests',
                        '429',
                        'rateLimitExceeded',
                        'userRateLimitExceeded'
                    ])
                    
                    if is_rate_limit:
                        wait_time = retry_delay * (backoff ** (attempt - 1))
                        logger.warning(f"Rate limit hit, retrying in {wait_time:.1f}s (attempt {attempt}/{max_retries})")
                        time.sleep(wait_time)
                    elif attempt < max_retries:
                        wait_time = retry_delay * (backoff ** (attempt - 1))
                        logger.warning(f"API call failed, retrying in {wait_time:.1f}s (attempt {attempt}/{max_retries}): {e}")
                        time.sleep(wait_time)
                    else:
                        # Last attempt failed
                        logger.error(f"API call failed after {max_retries} attempts: {e}")
                        raise
            
            # Should never reach here, but just in case
            if last_exception:
                raise last_exception
            
        return wrapper
    return decorator

