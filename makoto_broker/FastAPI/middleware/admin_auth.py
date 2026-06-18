"""
Admin authentication middleware using HMAC
Protects all /admin/* endpoints with multi-user HMAC authentication
"""

import os
import json
import time
import logging
from typing import Dict, Optional, Tuple
from fastapi import Request, HTTPException
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from datetime import datetime

# Import existing HMAC utilities
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from auth_related.hmac_utils import verify_signature, is_timestamp_valid

logger = logging.getLogger(__name__)


class AdminAuthMiddleware(BaseHTTPMiddleware):
    """
    Middleware to enforce HMAC authentication on all /admin/* endpoints
    Supports multiple admin users with individual keys
    """
    
    def __init__(self, app):
        super().__init__(app)
        self.admin_keys = self._load_admin_keys()
        self.audit_logger = self._setup_audit_logger()
        
    def _load_admin_keys(self) -> Dict[str, str]:
        """Load admin keys from environment variables"""
        admin_keys = {}
        
        # Load up to 10 admin keys (can be extended)
        for i in range(1, 11):
            key_env = f"ADMIN_HMAC_KEY_{i}"
            user_env = f"ADMIN_HMAC_KEY_{i}_USER"
            
            key = os.getenv(key_env)
            user = os.getenv(user_env)
            
            if key and user:
                admin_keys[user] = key
                logger.info(f"Loaded admin key for user: {user}")
        
        if not admin_keys:
            logger.warning("No admin keys configured! Admin endpoints will be inaccessible.")
        
        return admin_keys
    
    def _setup_audit_logger(self) -> logging.Logger:
        """Setup a separate logger for audit logs"""
        audit_logger = logging.getLogger("admin_audit")
        audit_logger.setLevel(logging.INFO)
        
        # Create audit log handler if not exists
        if not audit_logger.handlers:
            handler = logging.FileHandler("admin_audit.log")
            formatter = logging.Formatter(
                '%(asctime)s - %(levelname)s - %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S'
            )
            handler.setFormatter(formatter)
            audit_logger.addHandler(handler)
        
        return audit_logger
    
    def _log_access(self, admin_user: str, method: str, path: str, 
                   status: str, response_time: float, ip: str, user_agent: str):
        """Log admin access for audit purposes"""
        audit_entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "admin_user": admin_user,
            "endpoint": path,
            "method": method,
            "ip_address": ip,
            "user_agent": user_agent,
            "result": status,
            "response_time_ms": round(response_time * 1000, 2)
        }
        self.audit_logger.info(json.dumps(audit_entry))
    
    def _log_failure(self, reason: str, method: str, path: str, 
                    attempted_user: Optional[str], ip: str):
        """Log failed authentication attempts"""
        alert_entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "alert_type": "UNAUTHORIZED_ADMIN_ACCESS",
            "attempted_user": attempted_user or "Unknown",
            "endpoint": path,
            "method": method,
            "ip_address": ip,
            "reason": reason
        }
        self.audit_logger.warning(json.dumps(alert_entry))
        logger.warning(f"Unauthorized admin access attempt: {alert_entry}")
    
    def _extract_request_body(self, body: bytes) -> Optional[str]:
        """Extract and return request body as string"""
        if not body:
            return None
        try:
            return body.decode('utf-8')
        except:
            return None
    
    def _verify_hmac_auth(self, request: Request, body: Optional[str]) -> Tuple[bool, Optional[str], str]:
        """
        Verify HMAC authentication headers
        Returns: (is_valid, admin_user, error_reason)
        """
        # Extract headers
        admin_id = request.headers.get('X-Admin-ID')
        timestamp = request.headers.get('X-Admin-Timestamp')
        signature = request.headers.get('X-Admin-Signature')
        
        # Check required headers
        if not admin_id:
            return False, None, "Missing X-Admin-ID header"
        if not timestamp:
            return False, admin_id, "Missing X-Admin-Timestamp header"
        if not signature:
            return False, admin_id, "Missing X-Admin-Signature header"
        
        # Check if admin user exists
        if admin_id not in self.admin_keys:
            return False, admin_id, f"Invalid admin ID: {admin_id}"
        
        # Verify timestamp (prevent replay attacks)
        if not is_timestamp_valid(timestamp, max_age_seconds=300):
            return False, admin_id, "Timestamp expired or invalid"
        
        # Get the secret key for this admin
        secret = self.admin_keys[admin_id]
        
        # Parse body if it's JSON
        body_data = None
        if body:
            try:
                body_data = json.loads(body)
            except:
                body_data = body
        
        # Verify signature
        path = str(request.url.path)
        method = request.method
        
        is_valid = verify_signature(
            secret=secret,
            provided_signature=signature,
            method=method,
            path=path,
            timestamp=timestamp,
            body=body_data
        )
        
        if not is_valid:
            return False, admin_id, "Invalid signature"
        
        return True, admin_id, ""
    
    async def dispatch(self, request: Request, call_next):
        """Process the request and apply authentication if needed"""
        
        # Only apply to /admin/* paths
        if not request.url.path.startswith("/admin/"):
            return await call_next(request)
        
        # Allow OPTIONS requests for CORS preflight
        if request.method == "OPTIONS":
            return await call_next(request)
        
        start_time = time.time()
        
        # Get request details
        client_ip = request.client.host if request.client else "unknown"
        user_agent = request.headers.get("User-Agent", "unknown")
        
        # Read body for POST/PUT/PATCH requests
        body = None
        if request.method in ["POST", "PUT", "PATCH", "DELETE"]:
            body_bytes = await request.body()
            body = self._extract_request_body(body_bytes)
            # Create new request with body since we consumed it
            from starlette.datastructures import Headers
            from starlette.requests import Request as StarletteRequest
            
            async def receive():
                return {"type": "http.request", "body": body_bytes}
            
            request = StarletteRequest(
                scope=request.scope,
                receive=receive,
                send=request._send
            )
        
        # Verify HMAC authentication
        is_valid, admin_user, error_reason = self._verify_hmac_auth(request, body)
        
        if not is_valid:
            # Log the failure
            self._log_failure(
                reason=error_reason,
                method=request.method,
                path=str(request.url.path),
                attempted_user=admin_user,
                ip=client_ip
            )
            
            # Return 401 Unauthorized
            return JSONResponse(
                status_code=401,
                content={
                    "detail": "Unauthorized: " + error_reason,
                    "timestamp": datetime.utcnow().isoformat()
                }
            )
        
        # Authentication successful - add admin_user to request state
        request.state.admin_user = admin_user
        
        # Process the request
        try:
            response = await call_next(request)
            
            # Log successful access
            response_time = time.time() - start_time
            self._log_access(
                admin_user=admin_user,
                method=request.method,
                path=str(request.url.path),
                status="success",
                response_time=response_time,
                ip=client_ip,
                user_agent=user_agent
            )
            
            return response
            
        except Exception as e:
            # Log error
            response_time = time.time() - start_time
            self._log_access(
                admin_user=admin_user,
                method=request.method,
                path=str(request.url.path),
                status=f"error: {str(e)}",
                response_time=response_time,
                ip=client_ip,
                user_agent=user_agent
            )
            raise


# TODO: Phase 2 - IP Whitelist Verification
"""
class IPWhitelistMiddleware(BaseHTTPMiddleware):
    # Configuration: ADMIN_ALLOWED_IPS environment variable
    # Support CIDR notation (e.g., 10.0.0.0/8)
    # Log blocked attempts
    pass
"""

# TODO: Phase 3 - TOTP/OTP Verification
"""
class TOTPMiddleware(BaseHTTPMiddleware):
    # Configuration: ADMIN_OTP_ENABLED environment variable
    # Each admin has unique TOTP secret
    # 30-second time window
    # Support backup codes
    pass
"""