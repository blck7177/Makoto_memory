#!/usr/bin/env python3
"""
Development server runner with proper hot reload configuration
"""

import uvicorn
import sys
import os

# Add parent directory to path to ensure imports work
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

if __name__ == "__main__":
    # Configure uvicorn with proper settings for development
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        reload_dirs=[".", "../src"],  # Watch both FastAPI and src directories
        reload_delay=0.25,  # Delay before reloading (seconds)
        log_level="info",
        access_log=True,
        # Important: Set timeout for graceful shutdown
        timeout_graceful_shutdown=2,  # Give 2 seconds for WebSocket cleanup
        # Limit request size if needed
        limit_max_requests=1000,
        # Force exit after timeout
        timeout_keep_alive=5,
    ) 