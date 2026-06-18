# Agent Redis Key Operations Logging Modifications

## Overview
This document describes the comprehensive logging modifications added to `redis_connection_manager.py` to track all agent Redis key operations.

## Modifications Made

### 1. Import and Logger Setup
- Added `traceback` import for stack trace logging
- Created dedicated logger `AGENT_OPS_LOGGER` for agent operations with DEBUG level

### 2. Operation Types Logged

#### CREATE Operation (in `connect_agent`)
- **When**: Agent connects via WebSocket
- **Logged Information**:
  - Operation type: CREATE
  - Agent ID
  - Previous TTL (if key already existed)
  - New TTL (300 seconds)
  - Caller method and context
  - Worker ID
  - Timestamp
  - Stack trace

#### DELETE Operation (in `disconnect_agent`)
- **When**: Agent disconnects from WebSocket
- **Logged Information**:
  - Operation type: DELETE
  - Agent ID
  - TTL before deletion
  - Delete operation result
  - Caller method and context
  - Worker ID
  - Timestamp
  - Stack trace

#### REFRESH Operation (in `refresh_agent_ttl`)
- **When**: Agent TTL is explicitly refreshed
- **Logged Information**:
  - Operation type: REFRESH or REFRESH_FAILED
  - Agent ID
  - TTL before refresh
  - TTL after refresh
  - Refresh operation result
  - Caller method and context
  - Worker ID
  - Timestamp
  - Stack trace

#### CHECK Operations
Multiple check operations are logged in different contexts:

1. **In `create_session`**:
   - Checks if agent exists before creating session
   - Logs CHECK with result (FOUND/NOT_FOUND)
   - Includes current TTL if found

2. **In `route_to_agent`**:
   - Checks if agent exists before routing message
   - Logs CHECK with result (FOUND/NOT_FOUND)
   - Includes current TTL if found

3. **In `get_available_agents`**:
   - Bulk check operation (CHECK_BULK) for all agent keys
   - Individual checks (CHECK) for each agent with TTL
   - Expired key detection (CHECK_EXPIRED)
   - Summary operation (CHECK_SUMMARY) with statistics

### 3. Log Format
All log entries follow this format:
```
[AGENT_KEY_OPERATION] Operation=<TYPE> | AgentID=<ID> | <Additional Fields> | Timestamp=<ISO8601>
```

### 4. Log Levels
- **INFO**: CREATE, DELETE, REFRESH, CHECK operations that change state
- **WARNING**: REFRESH_FAILED, CHECK_EXPIRED operations
- **DEBUG**: Successful CHECK operations during normal flow

### 5. Additional Enhancements
- TTL information added to available agents response
- Detection of naturally expired keys during availability checks
- Stack trace information for debugging caller context

## Usage Examples

### Example Log Entries

1. **Agent Connection**:
```
[AGENT_KEY_OPERATION] Operation=CREATE | AgentID=agent123 | PreviousTTL=None | NewTTL=300 | Caller=connect_agent | Context=WebSocket_connection | WorkerID=worker_12345 | Timestamp=2025-01-20T10:30:45.123456 | Stack=websocket_handler
```

2. **TTL Refresh**:
```
[AGENT_KEY_OPERATION] Operation=REFRESH | AgentID=agent123 | TTLBefore=150 | TTLAfter=300 | RefreshResult=True | Caller=refresh_agent_ttl | Context=TTL_refresh | WorkerID=worker_12345 | Timestamp=2025-01-20T10:32:45.654321 | Stack=heartbeat_handler
```

3. **Agent Disconnection**:
```
[AGENT_KEY_OPERATION] Operation=DELETE | AgentID=agent123 | TTLBeforeDeletion=250 | DeleteResult=1 | Caller=disconnect_agent | Context=WebSocket_disconnection | WorkerID=worker_12345 | Timestamp=2025-01-20T10:35:45.789012 | Stack=websocket_handler
```

4. **Expired Key Detection**:
```
[AGENT_KEY_OPERATION] Operation=CHECK_EXPIRED | AgentID=agent456 | Result=KEY_EXPIRED | Caller=get_available_agents | Context=Available_agents_scan | WorkerID=worker_12345 | Timestamp=2025-01-20T10:40:00.234567
```

## Benefits
1. **Complete Audit Trail**: Every agent key operation is logged
2. **TTL Tracking**: Current TTL is logged for most operations
3. **Context Information**: Caller and context help understand why operations occur
4. **Debugging Support**: Stack traces help identify calling code paths
5. **Expiration Detection**: Natural key expiration is detected and logged
6. **Performance Monitoring**: Can analyze agent connection patterns and TTL refreshes

## Configuration
To enable detailed agent operation logging, ensure the logger level is set appropriately:
```python
logging.getLogger("redis_connection_manager.agent_ops").setLevel(logging.DEBUG)
```

## Notes
- All timestamps are in ISO 8601 format
- TTL values are in seconds
- Stack traces show the calling function name
- The logging is designed to have minimal performance impact