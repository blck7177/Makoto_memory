// Parse and process all_endpoints_detailed.jsonl data

export interface EndpointDetail {
  endpoint_path: string;
  endpoint_type: string;
  endpoint_stack: string;
  endpoint_caller: string[];
  endpoint_requirement: string;
  endpoint_payload: string;
  endpoint_protection: string;
  is_routing: boolean;
  routing_target: string | null;
  description: string;
}

// Raw JSONL data - imported as string and parsed
const endpointsRawData = `
{"endpoint_path": "/", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["client", "monitor"], "endpoint_requirement": "None", "endpoint_payload": "None", "endpoint_protection": "None", "is_routing": false, "routing_target": null, "description": "Broker status and container routing information"}
{"endpoint_path": "/broker/health", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor", "container"], "endpoint_requirement": "None", "endpoint_payload": "None", "endpoint_protection": "None", "is_routing": false, "routing_target": null, "description": "Broker health check with container count"}
{"endpoint_path": "/health", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["client", "monitor"], "endpoint_requirement": "None", "endpoint_payload": "None", "endpoint_protection": "None", "is_routing": false, "routing_target": null, "description": "Simple health check for frontend"}
{"endpoint_path": "/agents/register", "endpoint_type": "POST", "endpoint_stack": "http", "endpoint_caller": ["agent"], "endpoint_requirement": "agent_id, base_url, capabilities", "endpoint_payload": "{\\"agent_id\\": \\"string\\", \\"base_url\\": \\"string\\", \\"capabilities\\": \\"array\\", \\"meta\\": \\"object\\"}", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Agent registration with broker"}
{"endpoint_path": "/agents/registration_confirmation", "endpoint_type": "POST", "endpoint_stack": "http", "endpoint_caller": ["agent"], "endpoint_requirement": "agent_id, session_id", "endpoint_payload": "{\\"agent_id\\": \\"string\\", \\"session_id\\": \\"string\\"}", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Confirm agent registration"}
{"endpoint_path": "/agents/session", "endpoint_type": "POST", "endpoint_stack": "http", "endpoint_caller": ["agent"], "endpoint_requirement": "agent_id, user_id, action", "endpoint_payload": "{\\"agent_id\\": \\"string\\", \\"user_id\\": \\"string\\", \\"action\\": \\"string\\"}", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Manage agent sessions"}
{"endpoint_path": "/admin/agents/status", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "None", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Get all agents status (admin protected)"}
{"endpoint_path": "/admin/agents/{agent_id}/status", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "agent_id", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Get specific agent status (admin protected)"}
{"endpoint_path": "/admin/agents/available", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "None", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Get available agents for load balancing (admin protected)"}
{"endpoint_path": "/admin/agents/{agent_id}", "endpoint_type": "DELETE", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "agent_id", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Delete agent registration (admin protected)"}
{"endpoint_path": "/auth/check-user", "endpoint_type": "POST", "endpoint_stack": "http", "endpoint_caller": ["client"], "endpoint_requirement": "username", "endpoint_payload": "{\\"username\\": \\"string\\"}", "endpoint_protection": "None", "is_routing": false, "routing_target": null, "description": "Check if user exists"}
{"endpoint_path": "/auth/login", "endpoint_type": "POST", "endpoint_stack": "http", "endpoint_caller": ["client"], "endpoint_requirement": "username, password", "endpoint_payload": "{\\"username\\": \\"string\\", \\"password\\": \\"string\\"}", "endpoint_protection": "None", "is_routing": false, "routing_target": null, "description": "User login with credentials"}
{"endpoint_path": "/auth/register", "endpoint_type": "POST", "endpoint_stack": "http", "endpoint_caller": ["client"], "endpoint_requirement": "username, password, invite_code", "endpoint_payload": "{\\"username\\": \\"string\\", \\"password\\": \\"string\\", \\"invite_code\\": \\"string\\"}", "endpoint_protection": "None", "is_routing": false, "routing_target": null, "description": "User registration with invite code"}
{"endpoint_path": "/auth/logout", "endpoint_type": "POST", "endpoint_stack": "http", "endpoint_caller": ["client"], "endpoint_requirement": "JWT token", "endpoint_payload": "None", "endpoint_protection": "JWT", "is_routing": false, "routing_target": null, "description": "User logout"}
{"endpoint_path": "/auth/refresh", "endpoint_type": "POST", "endpoint_stack": "http", "endpoint_caller": ["client"], "endpoint_requirement": "refresh_token", "endpoint_payload": "{\\"refresh_token\\": \\"string\\"}", "endpoint_protection": "JWT", "is_routing": false, "routing_target": null, "description": "Refresh JWT token"}
{"endpoint_path": "/auth/validate", "endpoint_type": "POST", "endpoint_stack": "http", "endpoint_caller": ["client"], "endpoint_requirement": "token", "endpoint_payload": "{\\"token\\": \\"string\\"}", "endpoint_protection": "JWT", "is_routing": false, "routing_target": null, "description": "Validate JWT token"}
{"endpoint_path": "/admin/invites/generate", "endpoint_type": "POST", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "count", "endpoint_payload": "{\\"count\\": \\"integer\\", \\"metadata\\": \\"object\\"}", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Generate invite codes (admin protected)"}
{"endpoint_path": "/admin/invites/{code}", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "code", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Get specific invite code details (admin protected)"}
{"endpoint_path": "/admin/invites/{code}", "endpoint_type": "DELETE", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "code", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Deactivate invite code (admin protected)"}
{"endpoint_path": "/admin/invites/{code}/activate", "endpoint_type": "POST", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "code", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Reactivate invite code (admin protected)"}
{"endpoint_path": "/admin/invites/stats/summary", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "None", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Get invite statistics (admin protected)"}
{"endpoint_path": "/container/register", "endpoint_type": "POST", "endpoint_stack": "http", "endpoint_caller": ["container"], "endpoint_requirement": "container_id, container_url", "endpoint_payload": "{\\"container_id\\": \\"string\\", \\"container_url\\": \\"string\\", \\"internal_ip\\": \\"string\\", \\"port\\": \\"integer\\"}", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Container registration"}
{"endpoint_path": "/container/registration_confirmation", "endpoint_type": "POST", "endpoint_stack": "http", "endpoint_caller": ["container"], "endpoint_requirement": "container_id, session_id", "endpoint_payload": "{\\"container_id\\": \\"string\\", \\"session_id\\": \\"string\\"}", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Confirm container registration"}
{"endpoint_path": "/container/report", "endpoint_type": "POST", "endpoint_stack": "http", "endpoint_caller": ["container"], "endpoint_requirement": "container_id, stats", "endpoint_payload": "{\\"container_id\\": \\"string\\", \\"database_stats\\": \\"object\\", \\"container_stats\\": \\"object\\"}", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Container health reports"}
{"endpoint_path": "/admin/container/containers/status", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "None", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "All containers status (admin protected)"}
{"endpoint_path": "/admin/container/containers/{container_id}/status", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "container_id", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Specific container status (admin protected)"}
{"endpoint_path": "/conversation/history/{user_id}", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["client"], "endpoint_requirement": "user_id, limit, offset", "endpoint_payload": "None", "endpoint_protection": "JWT", "is_routing": true, "routing_target": "container", "description": "Get conversation history"}
{"endpoint_path": "/admin/conversation/containers/load", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "None", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Container load balancing info (admin protected)"}
{"endpoint_path": "/admin/search/entities", "endpoint_type": "POST", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "user_id, query", "endpoint_payload": "{\\"user_id\\": \\"string\\", \\"query\\": \\"string\\", \\"limit\\": \\"integer\\"}", "endpoint_protection": "HMAC", "is_routing": true, "routing_target": "container", "description": "Search entities in user memory (admin protected)"}
{"endpoint_path": "/admin/frontend/containers", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor", "admin"], "endpoint_requirement": "None", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Get all containers for frontend (admin protected)"}
{"endpoint_path": "/admin/frontend/object-services", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor", "admin"], "endpoint_requirement": "None", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Get all object services (admin protected)"}
{"endpoint_path": "/admin/frontend/object-service-reports/{object_service_id}", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "object_service_id", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Service reports (admin protected)"}
{"endpoint_path": "/admin/frontend/database-users", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "None", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Database users mapping (admin protected)"}
{"endpoint_path": "/admin/frontend/reset-container-mappings", "endpoint_type": "DELETE", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "confirmation string", "endpoint_payload": "{\\"confirmation\\": \\"string\\"}", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Reset container mappings (admin protected)"}
{"endpoint_path": "/admin/frontend/reset-users", "endpoint_type": "DELETE", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "confirmation string", "endpoint_payload": "{\\"confirmation\\": \\"string\\"}", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Reset all users (admin protected)"}
{"endpoint_path": "/admin/frontend/reset-agent-sessions", "endpoint_type": "DELETE", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "confirmation string", "endpoint_payload": "{\\"confirmation\\": \\"string\\"}", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Reset agent sessions (admin protected)"}
{"endpoint_path": "/admin/hot-reload/pull/{user_id}", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "user_id", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": true, "routing_target": "container", "description": "Pull hot reload data for user (admin protected)"}
{"endpoint_path": "/admin/hot-reload/status/{user_id}", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "user_id", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": true, "routing_target": "container", "description": "Get hot reload status for user (admin protected)"}
{"endpoint_path": "/object-service/register", "endpoint_type": "POST", "endpoint_stack": "http", "endpoint_caller": ["object_service"], "endpoint_requirement": "service_id, base_url", "endpoint_payload": "{\\"service_id\\": \\"string\\", \\"base_url\\": \\"string\\", \\"storage_type\\": \\"string\\"}", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Register object service"}
{"endpoint_path": "/object-service/confirm", "endpoint_type": "POST", "endpoint_stack": "http", "endpoint_caller": ["object_service"], "endpoint_requirement": "service_id, session_id", "endpoint_payload": "{\\"service_id\\": \\"string\\", \\"session_id\\": \\"string\\"}", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Confirm registration"}
{"endpoint_path": "/object-service/report", "endpoint_type": "POST", "endpoint_stack": "http", "endpoint_caller": ["object_service"], "endpoint_requirement": "service_id, stats", "endpoint_payload": "{\\"service_id\\": \\"string\\", \\"stats\\": \\"object\\"}", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Submit service reports"}
{"endpoint_path": "/admin/object-service/status", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "None", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "All services status (admin protected)"}
{"endpoint_path": "/admin/object-service/{object_service_id}/status", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "object_service_id", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Specific service status (admin protected)"}
{"endpoint_path": "/admin/object-service/summary", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "None", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Service statistics (admin protected)"}
{"endpoint_path": "/admin/object/service/stats", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "None", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Service statistics (admin protected)"}
{"endpoint_path": "/object/upload/auto/file", "endpoint_type": "POST", "endpoint_stack": "http", "endpoint_caller": ["client"], "endpoint_requirement": "file, user_id", "endpoint_payload": "FormData with file", "endpoint_protection": "None", "is_routing": true, "routing_target": "object_service", "description": "Auto-route file uploads"}
{"endpoint_path": "/podcast/generate", "endpoint_type": "POST", "endpoint_stack": "http", "endpoint_caller": ["client"], "endpoint_requirement": "user_id, duration", "endpoint_payload": "{\\"user_id\\": \\"string\\", \\"duration\\": \\"integer\\", \\"style\\": \\"string\\"}", "endpoint_protection": "JWT", "is_routing": true, "routing_target": "agent", "description": "Generate podcast"}
{"endpoint_path": "/podcast/recent", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["client"], "endpoint_requirement": "user_id, limit", "endpoint_payload": "None", "endpoint_protection": "JWT", "is_routing": false, "routing_target": null, "description": "Get recent podcasts"}
{"endpoint_path": "/podcast/task/{execution_id}", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["client"], "endpoint_requirement": "execution_id, user_id", "endpoint_payload": "None", "endpoint_protection": "JWT", "is_routing": false, "routing_target": null, "description": "Get podcast task details"}
{"endpoint_path": "/podcast/audio/{object_id}", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["client"], "endpoint_requirement": "object_id", "endpoint_payload": "None", "endpoint_protection": "JWT", "is_routing": true, "routing_target": "object_service", "description": "Proxy audio files"}
{"endpoint_path": "/admin/profile/generate", "endpoint_type": "POST", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "user_id", "endpoint_payload": "{\\"user_id\\": \\"string\\"}", "endpoint_protection": "HMAC", "is_routing": true, "routing_target": "container", "description": "Generate user profile (admin protected)"}
{"endpoint_path": "/admin/profile/retrieve", "endpoint_type": "POST", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "user_id", "endpoint_payload": "{\\"user_id\\": \\"string\\"}", "endpoint_protection": "HMAC", "is_routing": true, "routing_target": "container", "description": "Retrieve user profile (admin protected)"}
{"endpoint_path": "/admin/monitoring/agents", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "None", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Get monitoring-capable agents (admin protected)"}
{"endpoint_path": "/admin/monitoring/agents/{agent_id}/users", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "agent_id", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": true, "routing_target": "agent", "description": "Get agent users from graph states (admin protected)"}
{"endpoint_path": "/admin/monitoring/agents/{agent_id}/users/{user_id}/executions", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "agent_id, user_id", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": true, "routing_target": "agent", "description": "Get user executions from agent (admin protected)"}
{"endpoint_path": "/admin/monitoring/agents/{agent_id}/users/{user_id}/executions/{execution_id}", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "agent_id, user_id, execution_id", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": true, "routing_target": "agent", "description": "Get specific execution state (admin protected)"}
{"endpoint_path": "/admin/monitoring/agents/{agent_id}/users/{user_id}/latest", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "agent_id, user_id", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": true, "routing_target": "agent", "description": "Get latest execution for user (admin protected)"}
{"endpoint_path": "/admin/monitoring/agents/{agent_id}/storage-info", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "agent_id", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": true, "routing_target": "agent", "description": "Get agent storage information (admin protected)"}
{"endpoint_path": "/service/podcast/{user_id}/keywords", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["client"], "endpoint_requirement": "user_id", "endpoint_payload": "None", "endpoint_protection": "JWT", "is_routing": true, "routing_target": "container", "description": "Get podcast keywords"}
{"endpoint_path": "/service/{user_id}/{service}/{execution_id}", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["client", "agent"], "endpoint_requirement": "user_id, service, execution_id", "endpoint_payload": "None", "endpoint_protection": "None", "is_routing": true, "routing_target": "container", "description": "Get service execution"}
{"endpoint_path": "/service/history/{user_id}/{service}", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["client"], "endpoint_requirement": "user_id, service", "endpoint_payload": "None", "endpoint_protection": "JWT", "is_routing": true, "routing_target": "container", "description": "Get service history"}
{"endpoint_path": "/users/register", "endpoint_type": "POST", "endpoint_stack": "http", "endpoint_caller": ["client"], "endpoint_requirement": "username", "endpoint_payload": "{\\"username\\": \\"string\\"}", "endpoint_protection": "None", "is_routing": false, "routing_target": null, "description": "User registration"}
{"endpoint_path": "/users/{user_id}", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["client"], "endpoint_requirement": "user_id", "endpoint_payload": "None", "endpoint_protection": "JWT", "is_routing": false, "routing_target": null, "description": "Get user info"}
{"endpoint_path": "/admin/users/", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "limit, offset", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "List users with pagination (admin protected)"}
{"endpoint_path": "/admin/users/stats/summary", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "None", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "User statistics (admin protected)"}
{"endpoint_path": "/admin/users/health", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "None", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Service health check (admin protected)"}
{"endpoint_path": "/ws/client/{user_id}", "endpoint_type": "WEBSOCKET", "endpoint_stack": "ws", "endpoint_caller": ["client"], "endpoint_requirement": "user_id, JWT token", "endpoint_payload": "WebSocket messages", "endpoint_protection": "JWT", "is_routing": false, "routing_target": null, "description": "Client WebSocket connection"}
{"endpoint_path": "/ws/agent/{agent_id}", "endpoint_type": "WEBSOCKET", "endpoint_stack": "ws", "endpoint_caller": ["agent"], "endpoint_requirement": "agent_id", "endpoint_payload": "WebSocket messages", "endpoint_protection": "None", "is_routing": false, "routing_target": null, "description": "Agent WebSocket connection"}
{"endpoint_path": "/admin/ws/stats", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "None", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "WebSocket connection statistics (admin protected)"}
{"endpoint_path": "/admin/ws/debug", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "None", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Debug connection information (admin protected)"}
{"endpoint_path": "/ws/sessions/{session_id}/end", "endpoint_type": "POST", "endpoint_stack": "http", "endpoint_caller": ["client", "agent"], "endpoint_requirement": "session_id", "endpoint_payload": "None", "endpoint_protection": "None", "is_routing": false, "routing_target": null, "description": "End WebSocket session"}
{"endpoint_path": "/admin/invites", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "only_active, only_unused, limit, offset", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "List invite codes with filtering (admin protected)"}
{"endpoint_path": "/ws-redis/client/{user_id}", "endpoint_type": "WEBSOCKET", "endpoint_stack": "ws", "endpoint_caller": ["client"], "endpoint_requirement": "user_id, JWT token via query params", "endpoint_payload": "WebSocket messages", "endpoint_protection": "JWT", "is_routing": false, "routing_target": null, "description": "Client WebSocket with Redis backing"}
{"endpoint_path": "/ws-redis/agent/{agent_id}", "endpoint_type": "WEBSOCKET", "endpoint_stack": "ws", "endpoint_caller": ["agent"], "endpoint_requirement": "agent_id", "endpoint_payload": "WebSocket messages", "endpoint_protection": "None", "is_routing": false, "routing_target": null, "description": "Agent WebSocket with Redis backing"}
{"endpoint_path": "/admin/ws-redis/stats", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "None", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Redis WebSocket statistics (admin protected)"}
{"endpoint_path": "/admin/ws-redis/debug", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "None", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Debug Redis connections (admin protected)"}
{"endpoint_path": "/ws-redis/sessions/{session_id}/end", "endpoint_type": "POST", "endpoint_stack": "http", "endpoint_caller": ["client", "agent"], "endpoint_requirement": "session_id", "endpoint_payload": "None", "endpoint_protection": "None", "is_routing": false, "routing_target": null, "description": "End Redis-backed session"}
{"endpoint_path": "/{path:path}", "endpoint_type": "ALL", "endpoint_stack": "http", "endpoint_caller": ["agent"], "endpoint_requirement": "path, X-Container-Target header", "endpoint_payload": "Any", "endpoint_protection": "None", "is_routing": true, "routing_target": "container", "description": "Generic proxy for agent requests to containers"}
{"endpoint_path": "/admin/health", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor", "admin"], "endpoint_requirement": "None", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Admin panel health check (admin protected)"}
{"endpoint_path": "/admin/frontend/users", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["admin"], "endpoint_requirement": "None", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "List all users for admin"}
{"endpoint_path": "/admin/memory-container/{user_id}", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["admin"], "endpoint_requirement": "user_id", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": true, "routing_target": "container", "description": "Get memory container health for specific user"}
{"endpoint_path": "/admin/task-monitoring/{user_id}", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["admin"], "endpoint_requirement": "user_id", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": true, "routing_target": "container", "description": "Get task monitoring data for specific user"}
{"endpoint_path": "/admin/database/info/{user_id}/{database_type}", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["admin"], "endpoint_requirement": "user_id, database_type", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": true, "routing_target": "container", "description": "Get database info for specific user"}
{"endpoint_path": "/admin/database/extract/{user_id}/{database_type}", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["admin"], "endpoint_requirement": "user_id, database_type", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": true, "routing_target": "container", "description": "Extract database data for specific user"}
{"endpoint_path": "/admin/memory-graph/qdrant/{user_id}", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["admin"], "endpoint_requirement": "user_id", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": true, "routing_target": "container", "description": "Get memory graph Qdrant data for specific user"}
{"endpoint_path": "/admin/memory-graph/search/{user_id}", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["admin"], "endpoint_requirement": "user_id, query", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": true, "routing_target": "container", "description": "Search memory graph for specific user"}
{"endpoint_path": "/admin/agent-memory/databases/{user_id}", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["admin"], "endpoint_requirement": "user_id", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": true, "routing_target": "container", "description": "Get agent memory databases for specific user"}
{"endpoint_path": "/admin/agent-memory/tree/{user_id}", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["admin"], "endpoint_requirement": "user_id", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": true, "routing_target": "container", "description": "Get agent memory tree for specific user"}
{"endpoint_path": "/admin/agent-memory/node/{user_id}/{node_id}", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["admin"], "endpoint_requirement": "user_id, node_id", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": true, "routing_target": "container", "description": "Get agent memory node details for specific user"}
{"endpoint_path": "/admin/agent-memory/time-view/{user_id}", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["admin"], "endpoint_requirement": "user_id", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": true, "routing_target": "container", "description": "Get agent memory time view for specific user"}
{"endpoint_path": "/admin/user-statistics/health/{user_id}", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["admin"], "endpoint_requirement": "user_id", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": true, "routing_target": "container", "description": "Get user statistics health for specific user"}
{"endpoint_path": "/admin/logs/health/{user_id}", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["admin"], "endpoint_requirement": "user_id", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": true, "routing_target": "container", "description": "Get logs health for specific user"}
{"endpoint_path": "/admin/logs/memory-processing", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["admin"], "endpoint_requirement": "None", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": true, "routing_target": "container", "description": "List memory processing log files with optional user filter"}
{"endpoint_path": "/admin/logs/memory-processing/{user_id}", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["admin"], "endpoint_requirement": "user_id", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": true, "routing_target": "container", "description": "Get memory processing logs for specific user"}
{"endpoint_path": "/admin/logs/duplication-check/{user_id}/{session_id}", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["admin"], "endpoint_requirement": "user_id, session_id", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": true, "routing_target": "container", "description": "Get duplication check logs for specific user and session"}
{"endpoint_path": "/agent/conversation/route", "endpoint_type": "POST", "endpoint_stack": "http", "endpoint_caller": ["agent"], "endpoint_requirement": "user_id, conversation_data", "endpoint_payload": "{\\"user_id\\": \\"string\\", \\"conversation_data\\": \\"object\\"}", "endpoint_protection": "HMAC", "is_routing": true, "routing_target": "container", "description": "Route conversation data to container"}
{"endpoint_path": "/agent/service/result", "endpoint_type": "POST", "endpoint_stack": "http", "endpoint_caller": ["agent"], "endpoint_requirement": "user_id, service, result", "endpoint_payload": "{\\"user_id\\": \\"string\\", \\"service\\": \\"string\\", \\"result\\": \\"object\\"}", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Store service execution results"}
{"endpoint_path": "/agent/service/error", "endpoint_type": "POST", "endpoint_stack": "http", "endpoint_caller": ["agent"], "endpoint_requirement": "user_id, service, error", "endpoint_payload": "{\\"user_id\\": \\"string\\", \\"service\\": \\"string\\", \\"error\\": \\"object\\"}", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Store service execution errors"}
{"endpoint_path": "/agent/service/podcast/titles/{user_id}", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["agent"], "endpoint_requirement": "user_id", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": true, "routing_target": "container", "description": "Get podcast titles for user"}
{"endpoint_path": "/agent/podcast/progress", "endpoint_type": "POST", "endpoint_stack": "http", "endpoint_caller": ["agent"], "endpoint_requirement": "user_id, execution_id, progress", "endpoint_payload": "{\\"user_id\\": \\"string\\", \\"execution_id\\": \\"string\\", \\"progress\\": \\"object\\"}", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Report podcast generation progress"}
{"endpoint_path": "/agent/object/upload/audio", "endpoint_type": "POST", "endpoint_stack": "http", "endpoint_caller": ["agent"], "endpoint_requirement": "file, user_id, metadata", "endpoint_payload": "FormData with audio file", "endpoint_protection": "HMAC", "is_routing": true, "routing_target": "object_service", "description": "Upload audio files to object service"}
{"endpoint_path": "/agent/profile/retrieve", "endpoint_type": "POST", "endpoint_stack": "http", "endpoint_caller": ["agent"], "endpoint_requirement": "user_id", "endpoint_payload": "{\\"user_id\\": \\"string\\"}", "endpoint_protection": "HMAC", "is_routing": true, "routing_target": "container", "description": "Retrieve user profile from memory"}
{"endpoint_path": "/agent/memory/hot-reload/{user_id}", "endpoint_type": "POST", "endpoint_stack": "http", "endpoint_caller": ["agent"], "endpoint_requirement": "user_id", "endpoint_payload": "{\\"reload_type\\": \\"string\\"}", "endpoint_protection": "HMAC", "is_routing": true, "routing_target": "container", "description": "Hot reload memory data for user"}
{"endpoint_path": "/agent/search/entities", "endpoint_type": "POST", "endpoint_stack": "http", "endpoint_caller": ["agent"], "endpoint_requirement": "user_id, query", "endpoint_payload": "{\\"user_id\\": \\"string\\", \\"query\\": \\"string\\", \\"filters\\": \\"object\\"}", "endpoint_protection": "HMAC", "is_routing": true, "routing_target": "container", "description": "Search entities in user memory (secondary)"}
{"endpoint_path": "/report/token-usage", "endpoint_type": "POST", "endpoint_stack": "http", "endpoint_caller": ["agent", "container"], "endpoint_requirement": "task_id, worker_id, provider, model, input_tokens, output_tokens", "endpoint_payload": "{\\"task_id\\": \\"string\\", \\"worker_id\\": \\"string\\", \\"provider\\": \\"string\\", \\"model\\": \\"string\\", \\"input_tokens\\": \\"integer\\", \\"output_tokens\\": \\"integer\\", \\"success\\": \\"boolean\\", \\"key_used\\": \\"string\\", \\"user_id\\": \\"string\\", \\"request_type\\": \\"string\\", \\"response_time_ms\\": \\"float\\", \\"error_message\\": \\"string\\", \\"metadata\\": \\"object\\"}", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Report token usage from services"}
{"endpoint_path": "/admin/token-usage/raw", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "limit, offset, user_id, provider, start_date, end_date", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Get raw token usage data (admin protected)"}
{"endpoint_path": "/admin/token-usage/task/{task_id}", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "task_id", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Get token usage by task (admin protected)"}
{"endpoint_path": "/admin/token-usage/user/{user_id}", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "user_id, limit, offset", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Get token usage by user (admin protected)"}
{"endpoint_path": "/admin/token-usage/summary", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "user_id, start_date, end_date", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Get token usage summary statistics (admin protected)"}
{"endpoint_path": "/admin/token-usage/range", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "start_date, end_date, user_id, provider, limit", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Get token usage by date range (admin protected)"}
{"endpoint_path": "/admin/token-usage/providers", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "start_date, end_date", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Get provider statistics (admin protected)"}
{"endpoint_path": "/admin/token-usage/cleanup", "endpoint_type": "DELETE", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "days_to_keep", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Clean up old token usage records (admin protected)"}
{"endpoint_path": "/admin/metrics/raw", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "hours, limit, offset", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Get raw traffic metrics data (admin protected)"}
{"endpoint_path": "/admin/metrics/summary", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "hours", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Get traffic metrics summary (admin protected)"}
{"endpoint_path": "/admin/metrics/realtime", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "minutes", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Get real-time traffic metrics (admin protected)"}
{"endpoint_path": "/admin/metrics/endpoint", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "path, method, hours", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Get endpoint-specific metrics (admin protected)"}
{"endpoint_path": "/admin/metrics/slow-queries", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "threshold_ms, hours, limit", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Get slow query analysis (admin protected)"}
{"endpoint_path": "/admin/metrics/cleanup", "endpoint_type": "POST", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "retention_days", "endpoint_payload": "{\\"retention_days\\": \\"integer\\"}", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Manual cleanup of old metrics data (admin protected)"}
{"endpoint_path": "/admin/endpoints", "endpoint_type": "GET", "endpoint_stack": "http", "endpoint_caller": ["monitor"], "endpoint_requirement": "None", "endpoint_payload": "None", "endpoint_protection": "HMAC", "is_routing": false, "routing_target": null, "description": "Get all API endpoints documentation (admin protected)"}
`.trim();

// Parse JSONL data
export const endpointsData: EndpointDetail[] = endpointsRawData
  .split('\n')
  .filter(line => line.trim())
  .map(line => JSON.parse(line));

// Generate edges from endpoint relationships
export function generateEdgesFromEndpoints(): Array<{
  source: string;
  target: string;
  protocol: string;
  endpoints: EndpointDetail[];
}> {
  const edgeMap = new Map<string, { source: string; target: string; protocol: string; endpoints: EndpointDetail[] }>();
  
  endpointsData.forEach(endpoint => {
    // Map callers to component types
    const callerComponents = endpoint.endpoint_caller.map(caller => {
      switch (caller) {
        case 'client': return 'client';
        case 'agent': return 'agent'; 
        case 'container': return 'container';
        case 'object_service': return 'object_service';
        case 'monitor': 
        case 'admin': return 'broker'; // Admin/monitor calls go through broker
        default: return null;
      }
    }).filter(Boolean);

    // Determine target
    let targetComponent = 'broker'; // Default target is broker
    if (endpoint.is_routing && endpoint.routing_target) {
      switch (endpoint.routing_target) {
        case 'container': targetComponent = 'container'; break;
        case 'agent': targetComponent = 'agent'; break;
        case 'object_service': targetComponent = 'object_service'; break;
      }
    }

    // Create edges for each caller
    callerComponents.forEach(source => {
      if (source) {
        const protocol = endpoint.endpoint_stack === 'ws' ? 'WebSocket' : 'HTTP';
        const edgeKey = `${source}-${targetComponent}-${protocol}`;
        
        if (!edgeMap.has(edgeKey)) {
          edgeMap.set(edgeKey, {
            source,
            target: targetComponent,
            protocol,
            endpoints: []
          });
        }
        
        edgeMap.get(edgeKey)!.endpoints.push(endpoint);
      }
    });
  });

  return Array.from(edgeMap.values());
}

// Get component statistics
export function getComponentStats() {
  const stats = {
    clients: { websocket: 0, http: 0 },
    agents: new Set<string>(),
    containers: new Set<string>(),
    objectServices: new Set<string>()
  };

  endpointsData.forEach(endpoint => {
    endpoint.endpoint_caller.forEach(caller => {
      if (caller === 'client') {
        if (endpoint.endpoint_stack === 'ws') {
          stats.clients.websocket++;
        } else {
          stats.clients.http++;
        }
      } else if (caller === 'agent') {
        stats.agents.add('agent');
      } else if (caller === 'container') {
        stats.containers.add('container');
      } else if (caller === 'object_service') {
        stats.objectServices.add('object_service');
      }
    });
  });

  return stats;
}