"""Rate limiting for API endpoints."""
import time
from collections import defaultdict
from threading import Lock
from fastapi import Request, HTTPException


class RateLimiter:
    """Simple in-memory rate limiter with sliding window."""
    
    def __init__(self, requests_per_minute: int = 60):
        self.requests_per_minute = requests_per_minute
        self.requests = defaultdict(list)
        self.lock = Lock()
    
    def check_rate_limit(self, client_ip: str) -> bool:
        """Check if client is within rate limit.
        
        Returns:
            True if allowed, False if rate limited
        """
        now = time.time()
        window_start = now - 60  # 1 minute window
        
        with self.lock:
            # Remove old requests outside the window
            self.requests[client_ip] = [
                req_time for req_time in self.requests[client_ip]
                if req_time > window_start
            ]
            
            # Check if within limit
            if len(self.requests[client_ip]) >= self.requests_per_minute:
                return False
            
            # Record this request
            self.requests[client_ip].append(now)
            return True
    
    def cleanup_old_entries(self):
        """Periodically clean up old IP entries (call from background task)."""
        now = time.time()
        window_start = now - 300  # Keep 5 minutes of history
        
        with self.lock:
            # Remove IPs with no recent requests
            to_remove = []
            for ip, times in self.requests.items():
                self.requests[ip] = [t for t in times if t > window_start]
                if not self.requests[ip]:
                    to_remove.append(ip)
            
            for ip in to_remove:
                del self.requests[ip]


# Global rate limiters for different endpoints
generate_limiter = RateLimiter(requests_per_minute=10)  # Strict limit for generation
fetch_limiter = RateLimiter(requests_per_minute=120)    # Higher limit for fetching


def get_client_ip(request: Request) -> str:
    """Extract client IP from request, handling proxies."""
    # Check X-Forwarded-For header (from proxies)
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        # Take the first IP (original client)
        return forwarded.split(",")[0].strip()
    
    # Fallback to direct connection
    return request.client.host if request.client else "unknown"


async def rate_limit_generate(request: Request):
    """Dependency for rate limiting /generate endpoint."""
    client_ip = get_client_ip(request)
    if not generate_limiter.check_rate_limit(client_ip):
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded. Max 10 requests per minute for generation.",
            headers={"Retry-After": "60"}
        )


async def rate_limit_fetch(request: Request):
    """Dependency for rate limiting /facts endpoint."""
    client_ip = get_client_ip(request)
    if not fetch_limiter.check_rate_limit(client_ip):
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded. Max 120 requests per minute for fetching.",
            headers={"Retry-After": "60"}
        )
