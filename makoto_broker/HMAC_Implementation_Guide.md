# HMAC Authentication Implementation Guide

## Overview
This document details the implementation of HMAC-SHA256 authentication between services and the broker, including lessons learned from the container-broker implementation.

## Architecture

### Security Model
- **Broker**: The only externally exposed service requiring authentication
- **Container/Agent/Object Services**: Protected by internal IP firewalls, communicate only with broker
- **Authentication Type**: Static shared secrets with HMAC-SHA256 signatures

### HMAC Components
1. **Service ID**: Identifies the service type (container/agent/object)
2. **Timestamp**: Unix timestamp for replay attack prevention
3. **Signature**: HMAC-SHA256 hash of request details
4. **Shared Secret**: Pre-configured key shared between service and broker

## Implementation Details

### 1. Broker Side Configuration

#### Environment Variables (.env or docker-compose.yml)

**Multi-Instance Configuration (Required)**
```bash
# Service Authentication Settings
SERVICE_AUTH_ENABLED=true
SERVICE_AUTH_MAX_AGE=300  # 5 minutes replay protection window

# Agent Instances
AGENT_1_ID=agent1
AGENT_1_SECRET=your-unique-secret-for-agent1
AGENT_2_ID=agent2
AGENT_2_SECRET=your-unique-secret-for-agent2

# Container Instances
CONTAINER_1_ID=container1
CONTAINER_1_SECRET=your-unique-secret-for-container1
CONTAINER_2_ID=container2
CONTAINER_2_SECRET=your-unique-secret-for-container2

# Object Service Instances
OBJECT_1_ID=object1
OBJECT_1_SECRET=your-unique-secret-for-object1

# CRITICAL: Timezone must match all services!
TZ=Asia/Shanghai
```

**⚠️ Important: Single-secret format is NO LONGER SUPPORTED**
```bash
# DEPRECATED - These will NOT work:
# CONTAINER_SERVICE_SECRET=xxx
# AGENT_SERVICE_SECRET=xxx
# OBJECT_SERVICE_SECRET=xxx
```

#### Key Files Created/Modified

**auth_related/hmac_utils.py**
- `generate_signature()`: Creates HMAC-SHA256 signature
- `verify_signature()`: Validates incoming signatures
- `is_timestamp_valid()`: Prevents replay attacks (300s window)

**auth_related/service_auth.py**
- `ServiceAuthConfig`: Manages multi-instance secrets from environment
  - Loads `AGENT_N_ID` and `AGENT_N_SECRET` pairs
  - Loads `CONTAINER_N_ID` and `CONTAINER_N_SECRET` pairs
  - Loads `OBJECT_N_ID` and `OBJECT_N_SECRET` pairs
- `get_secret_for_service(service_type, service_id)`: Returns instance-specific secret
- `verify_service_request()`: Main verification function with instance ID validation
- `RequireServiceAuth`: FastAPI dependency class

**container_related/container_routes.py**
- Modified route handlers to include `Request` parameter
- Manual authentication call inside route functions
- Pass Pydantic model to authentication for proper body handling

### 2. Container Side Configuration

#### Configuration (setup_config.py)
```python
DEFAULT_CONFIG = {
    # ...
    'ENABLE_HMAC_AUTH': 'true',
    'CONTAINER_SERVICE_SECRET': 'your-shared-secret-key',  # Must match broker
    # ...
}
```

#### BrokerClient Updates (utils/broker_client.py)
- `_generate_hmac_signature()`: Creates signature matching broker's format
- `_add_hmac_headers()`: Adds X-Service-ID, X-Timestamp, X-Signature headers
- All request methods updated to include HMAC headers

### 3. HMAC Signature Format

```
Message = METHOD|PATH|TIMESTAMP|BODY
Signature = HMAC-SHA256(Secret, Message)
```

Example:
```
POST|/register|1757502580|{"container_id":"memory-container-1",...}
```

### 4. Request Headers

```http
X-Service-ID: container
X-Timestamp: 1757502580
X-Signature: 2213ecb371499eb0d7e7aa92cf7ca0f37cf043eb44c19b13e782310cbc527534
```

## Critical Issues Encountered & Solutions

### Issue 1: FastAPI Body Double-Read Problem
**Problem**: FastAPI reads request body for Pydantic model validation, making it unavailable for HMAC verification.

**Solution**: 
- Modified route handlers to pass Pydantic model to auth function
- Auth function uses the parsed model instead of reading raw body
```python
@router.post("/register")
async def register_container(
    registration: ContainerRegistration,
    request: Request
):
    # Verify HMAC with parsed model
    await verify_service_request(request, "container", registration)
```

### Issue 2: Timezone Mismatch
**Problem**: Different timezones between services caused timestamp differences, leading to signature mismatches.

**Solution**: 
- Add `TZ=Asia/Shanghai` to ALL docker-compose.yml files
- Ensure all services use the same timezone

### Issue 3: JSON Field Ordering
**Problem**: Different JSON serialization could produce different field orders.

**Solution**:
- Use `json.dumps(data, sort_keys=True, separators=(',', ':'))` on both sides
- Ensures consistent JSON string representation

### Issue 4: Pydantic Model Field Mismatch
**Problem**: Container sent fields not in broker's Pydantic model, causing signature mismatch.

**Solution**:
- Add optional fields to Pydantic models: `timestamp: Optional[str] = None`
- Allows flexibility while maintaining signature consistency

### Issue 5: Secret Key Mismatch
**Problem**: Initial implementation had different secrets on each side.

**Solution**:
- Centralize secret configuration in broker
- All containers use the same shared secret
- Document clearly that secrets must match

## Implementation Checklist for Agent Service

### Prerequisites
- [ ] Ensure timezone consistency across all services
- [ ] Configure shared secret in both broker and agent
- [ ] Update broker's docker-compose.yml with AGENT_SERVICE_SECRET

### Broker Side Changes
- [ ] Add agent secret to environment configuration
- [ ] Update route handlers that agent calls:
  - [ ] Add `Request` parameter to route functions
  - [ ] Call `verify_service_request(request, "agent", data)`
  - [ ] Handle authentication before business logic

### Agent Side Changes
- [ ] Implement HMAC signature generation:
  ```python
  def _generate_hmac_signature(method, path, timestamp, body=None):
      body_str = ""
      if body:
          body_str = json.dumps(body, sort_keys=True, separators=(',', ':'))
      message = f"{method.upper()}|{path}|{timestamp}|{body_str}"
      signature = hmac.new(secret.encode(), message.encode(), hashlib.sha256).hexdigest()
      return signature
  ```

- [ ] Add HMAC headers to all broker requests:
  ```python
  headers = {
      'X-Service-ID': 'agent',
      'X-Timestamp': str(int(time.time())),
      'X-Signature': signature
  }
  ```

- [ ] Update all HTTP client methods to include HMAC headers

### Testing Strategy
1. **Enable debug logging** on both sides to compare:
   - Method, Path, Timestamp, Body
   - Generated signatures
   - Received vs Expected values

2. **Common test scenarios**:
   - Successful authentication with correct signature
   - Rejection with wrong secret
   - Rejection with expired timestamp (>5 minutes old)
   - Handling of optional fields in Pydantic models

## Debug Logging

Add these debug logs when troubleshooting:

**Service Side (Container/Agent)**:
```python
logger.info(f"[SERVICE] HMAC Generation Debug:")
logger.info(f"  Method: {method}")
logger.info(f"  Path: {path}")
logger.info(f"  Timestamp: {timestamp}")
logger.info(f"  Body: {body_str}")
logger.info(f"  Message: {message}")
logger.info(f"  Secret: {secret[:10]}...{secret[-10:]}")
logger.info(f"  Generated Signature: {signature}")
```

**Broker Side**:
```python
logger.info(f"[BROKER] Received HMAC headers:")
logger.info(f"  Service ID: {service_id}")
logger.info(f"  Timestamp: {timestamp}")
logger.info(f"  Signature: {signature}")
logger.info(f"[BROKER] Expected signature: {expected_signature}")
```

## Multi-Instance Secret Management

### Migration from Single Secret

**Old Format (Deprecated)**:
```bash
# These NO LONGER WORK:
CONTAINER_SERVICE_SECRET=shared-secret
AGENT_SERVICE_SECRET=shared-secret
OBJECT_SERVICE_SECRET=shared-secret
```

**New Format (Required)**:
```bash
# Each instance has its own ID and secret
AGENT_1_ID=agent1
AGENT_1_SECRET=unique-secret-for-agent1
AGENT_2_ID=agent2
AGENT_2_SECRET=unique-secret-for-agent2
```

### Configuration Format
- Each service instance requires two environment variables:
  - `<SERVICE_TYPE>_<NUMBER>_ID`: The service instance identifier
  - `<SERVICE_TYPE>_<NUMBER>_SECRET`: The corresponding HMAC secret
- Supports up to 10 instances per service type (configurable in code)
- Service ID in `X-Service-ID` header must exactly match configured ID

### No Fallback Policy
- The system will NOT fall back to default secrets
- Each service instance MUST have explicit configuration
- Unknown service IDs will be rejected with 401: "Unknown service: {type}/{id}"

### Migration Steps
1. Generate unique secrets for each service instance:
   ```bash
   openssl rand -hex 32
   ```
2. Update .env file with new format
3. Remove old single-secret variables
4. Update each service to use its specific ID in `X-Service-ID` header
5. Restart all services with updated configuration

## Security Considerations

1. **Instance Isolation**: 
   - Each service instance has its own secret
   - Compromise of one instance doesn't affect others
   - Can revoke access for specific instances

2. **Secret Management**: 
   - Never commit real secrets to version control
   - Use environment variables for production secrets
   - Rotate secrets periodically per instance

3. **Replay Protection**:
   - 300-second window prevents replay attacks
   - Consider reducing for higher security (may cause issues with clock drift)

4. **Clock Synchronization**:
   - Ensure all services have synchronized clocks
   - Consider NTP synchronization for production

## Summary

The HMAC implementation provides a secure authentication mechanism for service-to-service communication. Key success factors:
1. Consistent timezone configuration
2. Proper handling of FastAPI's request body parsing
3. Matching JSON serialization format
4. Clear secret management
5. Comprehensive debug logging during implementation

This approach balances security with simplicity, suitable for internal service communication where the number of services is limited and known in advance.