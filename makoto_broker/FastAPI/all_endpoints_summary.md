# FastAPI 所有 Endpoints 统计

## 总计: 93 个 endpoints

## 按文件分类

### 1. main.py (3 endpoints)
- GET `/`
- GET `/broker/health`
- GET `/health`

### 2. agent_query_related/agent_query_routes.py (2 endpoints)
- POST `/agent-query/route`
- GET `/agent-query/user/{user_id}/container`

### 3. agent_related/agent_routes.py (7 endpoints)
- POST `/agents/register`
- POST `/agents/registration_confirmation`
- POST `/agents/session`
- GET `/agents/status`
- GET `/agents/{agent_id}/status`
- GET `/agents/available`
- DELETE `/agents/{agent_id}`

### 4. auth_related/auth_routes.py (6 endpoints)
- POST `/auth/check-user`
- POST `/auth/login`
- POST `/auth/register`
- POST `/auth/logout`
- POST `/auth/refresh`
- POST `/auth/validate`

### 5. auth_related/invite_routes.py (5 endpoints)
- POST `/invite/generate`
- GET `/invite/{code}`
- DELETE `/invite/{code}`
- POST `/invite/{code}/activate`
- GET `/invite/stats/summary`

### 6. container_related/container_routes.py (5 endpoints)
- POST `/container/register`
- POST `/container/registration_confirmation`
- POST `/container/report`
- GET `/container/containers/status`
- GET `/container/containers/{container_id}/status`

### 7. conversation_related/conversation_routes.py (5 endpoints)
- POST `/conversation/route`
- GET `/conversation/user/{user_id}/container`
- GET `/conversation/history/{user_id}`
- GET `/conversation/containers/load`

### 8. entity_search_related/entity_search_routes.py (1 endpoint)
- POST `/entity-search/entities`

### 9. frontend_routes.py (6 endpoints)
- GET `/frontend/containers`
- GET `/frontend/object-services`
- GET `/frontend/object-service-reports/{object_service_id}`
- GET `/frontend/database-users`
- DELETE `/frontend/reset-container-mappings`
- DELETE `/frontend/reset-users`
- DELETE `/frontend/reset-agent-sessions`

### 10. hot_reload_related/hot_reload_routes.py (2 endpoints)
- GET `/hot-reload/pull/{user_id}`
- POST `/hot-reload/push/{user_id}`

### 11. memory_related/memory_routes.py (2 endpoints)
- POST `/memory/check`
- GET `/memory/user/{user_id}/container`

### 12. object_related/object_service_routes.py (6 endpoints)
- POST `/object-service/register`
- POST `/object-service/confirm`
- POST `/object-service/report`
- GET `/object-service/status`
- GET `/object-service/{object_service_id}/status`
- GET `/object-service/summary`

### 13. object_related/object_proxy_routes.py (5 endpoints)
- GET `/object/service/select`
- GET `/object/service/stats`
- POST `/object/upload/auto/audio`
- POST `/object/upload/auto/image`
- POST `/object/upload/auto/file`

### 14. podcast_routes.py (6 endpoints)
- POST `/podcast/generate`
- POST `/podcast/progress`
- GET `/podcast/recent`
- GET `/podcast/task/{execution_id}`
- GET `/podcast/status/{task_id}`
- GET `/podcast/audio/{object_id}`

### 15. profile_related/profile_routes.py (2 endpoints)
- POST `/profile/generate`
- POST `/profile/retrieve`

### 16. redis_monitoring_routes.py (6 endpoints)
- GET `/monitoring/agents`
- GET `/monitoring/agents/{agent_id}/users`
- GET `/monitoring/agents/{agent_id}/users/{user_id}/executions`
- GET `/monitoring/agents/{agent_id}/users/{user_id}/executions/{execution_id}`
- GET `/monitoring/agents/{agent_id}/users/{user_id}/latest`
- GET `/monitoring/agents/{agent_id}/storage-info`

### 17. service_routes.py (6 endpoints)
- POST `/service/result`
- POST `/service/error`
- GET `/service/podcast/titles/{user_id}`
- GET `/service/podcast/{user_id}/keywords`
- GET `/service/{user_id}/{service}/{execution_id}`
- GET `/service/history/{user_id}/{service}`

### 18. user_related/user_routes.py (7 endpoints)
- POST `/user/register`
- GET `/user/{user_id}`
- GET `/user/username/{username}`
- POST `/user/{user_id}/touch`
- GET `/user/`
- GET `/user/stats/summary`
- GET `/user/health`

### 19. websocket_routes.py (5 endpoints)
- WEBSOCKET `/ws/client/{user_id}`
- WEBSOCKET `/ws/agent/{agent_id}`
- GET `/ws/stats`
- GET `/ws/debug`
- POST `/ws/sessions/{session_id}/end`

### 20. websocket_routes_redis.py (5 endpoints)
- WEBSOCKET `/ws-redis/client/{user_id}`
- WEBSOCKET `/ws-redis/agent/{agent_id}`
- GET `/ws-redis/stats`
- GET `/ws-redis/debug`
- POST `/ws-redis/sessions/{session_id}/end`

## 按类型分类

### GET endpoints (40个)
### POST endpoints (42个)
### DELETE endpoints (4个)
### WEBSOCKET endpoints (4个)
### PUT endpoints (0个)
### PATCH endpoints (0个)

## 主要功能模块

1. **用户管理** (user_related): 7 endpoints
2. **认证与邀请** (auth_related): 11 endpoints
3. **代理管理** (agent_related): 7 endpoints
4. **容器管理** (container_related): 5 endpoints
5. **对话管理** (conversation_related): 5 endpoints
6. **对象服务** (object_related): 11 endpoints
7. **播客服务** (podcast): 6 endpoints
8. **WebSocket通信**: 10 endpoints (包含两个版本)
9. **监控与统计** (monitoring): 6 endpoints
10. **服务管理** (service): 6 endpoints
11. **前端接口** (frontend): 7 endpoints
12. **其他功能**: 内存检查、实体搜索、热重载、用户画像等