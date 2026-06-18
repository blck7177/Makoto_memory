"""
Gunicorn configuration for WebSocket-compatible workers
"""

# Server socket
bind = "0.0.0.0:8080"
backlog = 2048

# Worker processes
workers = 4
worker_class = "uvicorn.workers.UvicornWorker"
worker_connections = 1000
max_requests = 0  # Disable max requests for WebSocket compatibility
max_requests_jitter = 0

# Timeouts
timeout = 0  # Disable timeout completely for WebSocket support
keepalive = 5
graceful_timeout = 30

# Logging
accesslog = "-"
errorlog = "-"
loglevel = "info"
access_log_format = '%(h)s %(l)s %(u)s %(t)s "%(r)s" %(s)s %(b)s "%(f)s" "%(a)s" %(D)s'

# Process naming
proc_name = "broker-fastapi"

# Server mechanics
daemon = False
pidfile = None
user = None
group = None
tmp_upload_dir = None

# SSL/TLS
keyfile = None
certfile = None

# Note: Removed worker_abort as it's not a valid Gunicorn option
# The timeout setting above handles worker timeout behavior