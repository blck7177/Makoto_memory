"""
Async Database Manager Module
异步数据库管理模块 - 使用asyncpg处理PostgreSQL操作
"""

import os
import json
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from contextlib import asynccontextmanager
import asyncpg
from asyncpg import Connection, Pool

# 配置日志
logger = logging.getLogger(__name__)

class AsyncDatabaseManager:
    """异步数据库管理器 - 处理PostgreSQL操作"""
    
    def __init__(self, database_url: str = None):
        self.database_url = database_url or os.getenv(
            "DATABASE_URL", 
            "postgresql://postgres:postgres@localhost:5432/broker_db"
        )
        self.pool: Optional[Pool] = None
    
    async def init_pool(self):
        """初始化连接池"""
        if self.pool is None:
            try:
                self.pool = await asyncpg.create_pool(
                    self.database_url,
                    min_size=5,
                    max_size=20,
                    command_timeout=30
                )
                logger.info("Database connection pool initialized")
                await self.init_database()
            except Exception as e:
                logger.error(f"Error initializing database pool: {str(e)}")
                raise
    
    async def close_pool(self):
        """关闭连接池"""
        if self.pool:
            await self.pool.close()
            logger.info("Database connection pool closed")
    
    async def init_database(self):
        """初始化数据库表结构"""
        try:
            async with self.pool.acquire() as conn:
                # 使用事务来确保原子性
                async with conn.transaction():
                    # 创建容器注册表
                    await conn.execute("""
                        CREATE TABLE IF NOT EXISTS registered_containers (
                            container_id TEXT PRIMARY KEY,
                            internal_ip TEXT NOT NULL,
                            port INTEGER NOT NULL,
                            container_name TEXT,
                            container_description TEXT,
                            ecs_id TEXT,
                            registered_at TIMESTAMP NOT NULL,
                            last_seen TIMESTAMP NOT NULL,
                            status TEXT NOT NULL,
                            confirmed BOOLEAN DEFAULT FALSE,
                            confirmed_at TIMESTAMP
                        )
                    """)
                    
                    # 创建容器汇报表
                    await conn.execute("""
                        CREATE TABLE IF NOT EXISTS container_reports (
                            container_id TEXT PRIMARY KEY,
                            uptime_seconds INTEGER NOT NULL,
                            user_count INTEGER NOT NULL,
                            conversation_database INTEGER NOT NULL,
                            vector_database JSONB NOT NULL,
                            qdrant_database INTEGER NOT NULL,
                            reported_at TIMESTAMP NOT NULL,
                            FOREIGN KEY (container_id) REFERENCES registered_containers (container_id)
                        )
                    """)
                    
                    # 创建用户容器映射表
                    await conn.execute("""
                        CREATE TABLE IF NOT EXISTS user_container_mapping (
                            user_id TEXT PRIMARY KEY,
                            container_id TEXT NOT NULL,
                            assigned_at TIMESTAMP NOT NULL,
                            FOREIGN KEY (container_id) REFERENCES registered_containers (container_id)
                        )
                    """)
                    
                    # 创建Agent相关表
                    # Agent注册表
                    await conn.execute("""
                        CREATE TABLE IF NOT EXISTS registered_agents (
                            agent_id TEXT PRIMARY KEY,
                            agent_name TEXT NOT NULL,
                            agent_type TEXT NOT NULL,
                            agent_version TEXT,
                            internal_ip TEXT NOT NULL,
                            port INTEGER NOT NULL,
                            agent_description TEXT,
                            capabilities JSONB,
                            host_info JSONB,
                            registered_at TIMESTAMP NOT NULL,
                            last_seen TIMESTAMP NOT NULL,
                            status TEXT NOT NULL,
                            confirmed BOOLEAN DEFAULT FALSE,
                            confirmed_at TIMESTAMP
                        )
                    """)
                    
                    # Agent健康报告表
                    await conn.execute("""
                        CREATE TABLE IF NOT EXISTS agent_reports (
                            agent_id TEXT PRIMARY KEY,
                            uptime_seconds INTEGER NOT NULL,
                            active_sessions INTEGER NOT NULL,
                            total_sessions INTEGER NOT NULL,
                            memory_usage JSONB,
                            performance_metrics JSONB,
                            reported_at TIMESTAMP NOT NULL,
                            FOREIGN KEY (agent_id) REFERENCES registered_agents (agent_id)
                        )
                    """)
                    
                    # 用户-Agent会话映射表
                    await conn.execute("""
                        CREATE TABLE IF NOT EXISTS user_agent_sessions (
                            session_id TEXT PRIMARY KEY,
                            user_id TEXT NOT NULL,
                            agent_id TEXT NOT NULL,
                            started_at TIMESTAMP NOT NULL,
                            ended_at TIMESTAMP,
                            session_metadata JSONB,
                            FOREIGN KEY (agent_id) REFERENCES registered_agents (agent_id)
                        )
                    """)
                    
                    # 创建Object Service相关表
                    # Object Service注册表
                    await conn.execute("""
                        CREATE TABLE IF NOT EXISTS registered_object_services (
                            object_service_id TEXT PRIMARY KEY,
                            service_name TEXT NOT NULL,
                            internal_ip TEXT NOT NULL,
                            port INTEGER NOT NULL,
                            service_description TEXT,
                            storage_type TEXT,
                            minio_endpoint TEXT,
                            capabilities JSONB,
                            registered_at TIMESTAMP NOT NULL,
                            last_seen TIMESTAMP NOT NULL,
                            status TEXT NOT NULL,
                            confirmed BOOLEAN DEFAULT FALSE,
                            confirmed_at TIMESTAMP
                        )
                    """)
                    
                    # Object Service报告表
                    await conn.execute("""
                        CREATE TABLE IF NOT EXISTS object_service_reports (
                            object_service_id TEXT PRIMARY KEY,
                            uptime_seconds INTEGER NOT NULL,
                            total_objects INTEGER NOT NULL,
                            total_users INTEGER NOT NULL,
                            total_conversations INTEGER NOT NULL,
                            total_size_bytes BIGINT NOT NULL,
                            storage_stats JSONB,
                            reported_at TIMESTAMP NOT NULL,
                            FOREIGN KEY (object_service_id) REFERENCES registered_object_services (object_service_id)
                        )
                    """)

                    # Provider Service相关表
                    # Provider Service注册表
                    await conn.execute("""
                        CREATE TABLE IF NOT EXISTS registered_providers (
                            provider_id TEXT PRIMARY KEY,
                            provider_name TEXT NOT NULL,
                            internal_ip TEXT NOT NULL,
                            port INTEGER NOT NULL,
                            provider_description TEXT,
                            capabilities JSONB,
                            models JSONB,
                            registered_at TIMESTAMP NOT NULL,
                            last_seen TIMESTAMP NOT NULL,
                            status TEXT NOT NULL,
                            confirmed BOOLEAN DEFAULT FALSE,
                            confirmed_at TIMESTAMP
                        )
                    """)

                    # Provider Service报告表（保留最新状态）
                    await conn.execute("""
                        CREATE TABLE IF NOT EXISTS provider_reports (
                            provider_id TEXT PRIMARY KEY,
                            uptime_seconds INTEGER NOT NULL,
                            cpu_usage FLOAT,
                            memory_usage FLOAT,
                            service_stats JSONB,
                            reported_at TIMESTAMP NOT NULL,
                            FOREIGN KEY (provider_id) REFERENCES registered_providers (provider_id)
                        )
                    """)

                    # Provider历史报告表（时序数据）
                    await conn.execute("""
                        CREATE TABLE IF NOT EXISTS provider_reports_history (
                            id SERIAL PRIMARY KEY,
                            provider_id TEXT NOT NULL,
                            container_id TEXT,
                            container_type TEXT,
                            reported_at TIMESTAMP NOT NULL,
                            request_count INTEGER,
                            error_count INTEGER,
                            latency_avg FLOAT,
                            latency_p95 FLOAT,
                            latency_p99 FLOAT,
                            success_rate FLOAT,
                            cpu_percent FLOAT,
                            memory_mb FLOAT,
                            gpu_percent FLOAT,
                            gpu_memory_mb FLOAT,
                            state TEXT,
                            queue_size INTEGER,
                            active_requests INTEGER,
                            capacity FLOAT,
                            model_info JSONB,
                            FOREIGN KEY (provider_id) REFERENCES registered_providers(provider_id)
                        )
                    """)

                    # 创建索引以优化查询
                    await conn.execute("""
                        CREATE INDEX IF NOT EXISTS idx_provider_history_time
                        ON provider_reports_history (provider_id, reported_at DESC)
                    """)

                    # Provider容器信息表
                    await conn.execute("""
                        CREATE TABLE IF NOT EXISTS provider_containers (
                            container_id TEXT PRIMARY KEY,
                            provider_id TEXT NOT NULL,
                            container_type TEXT,
                            container_name TEXT,
                            container_port INTEGER,
                            model_name TEXT,
                            first_seen TIMESTAMP,
                            last_seen TIMESTAMP,
                            total_requests BIGINT DEFAULT 0,
                            total_errors BIGINT DEFAULT 0,
                            status TEXT,
                            FOREIGN KEY (provider_id) REFERENCES registered_providers(provider_id)
                        )
                    """)

                    # Provider性能聚合表（小时级）
                    await conn.execute("""
                        CREATE TABLE IF NOT EXISTS provider_metrics_hourly (
                            provider_id TEXT,
                            container_id TEXT,
                            hour TIMESTAMP,
                            avg_latency FLOAT,
                            total_requests BIGINT,
                            total_errors BIGINT,
                            error_rate FLOAT,
                            avg_cpu FLOAT,
                            avg_memory FLOAT,
                            PRIMARY KEY (provider_id, container_id, hour)
                        )
                    """)

                    # 创建用户表
                    await conn.execute("""
                        CREATE TABLE IF NOT EXISTS users (
                            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                            username VARCHAR(255) UNIQUE NOT NULL,
                            password_hash VARCHAR(255),
                            email VARCHAR(255) UNIQUE,
                            invite_code_used VARCHAR(16),
                            failed_login_attempts INTEGER DEFAULT 0,
                            locked_until TIMESTAMP,
                            privacy_consent_accepted BOOLEAN DEFAULT FALSE,
                            privacy_consent_date TIMESTAMP,
                            created_at TIMESTAMP NOT NULL DEFAULT NOW(),
                            last_seen TIMESTAMP NOT NULL DEFAULT NOW()
                        )
                    """)
                    
                    # 创建邀请码表
                    await conn.execute("""
                        CREATE TABLE IF NOT EXISTS invite_codes (
                            code VARCHAR(16) PRIMARY KEY,
                            created_at TIMESTAMP NOT NULL DEFAULT NOW(),
                            created_by VARCHAR(255) DEFAULT 'admin',
                            used_at TIMESTAMP,
                            used_by_user_id UUID REFERENCES users(id),
                            is_active BOOLEAN DEFAULT TRUE,
                            metadata JSONB DEFAULT '{}'
                        )
                    """)
                    
                    # 创建会话表
                    await conn.execute("""
                        CREATE TABLE IF NOT EXISTS user_sessions (
                            session_token VARCHAR(255) PRIMARY KEY,
                            user_id UUID REFERENCES users(id),
                            created_at TIMESTAMP NOT NULL DEFAULT NOW(),
                            expires_at TIMESTAMP NOT NULL,
                            last_activity TIMESTAMP,
                            ip_address VARCHAR(45),
                            user_agent TEXT,
                            is_active BOOLEAN DEFAULT TRUE
                        )
                    """)
                    
                    # 创建索引提高查询性能
                    try:
                        await conn.execute("CREATE INDEX IF NOT EXISTS idx_container_status ON registered_containers(status)")
                        await conn.execute("CREATE INDEX IF NOT EXISTS idx_report_time ON container_reports(reported_at)")
                        await conn.execute("CREATE INDEX IF NOT EXISTS idx_user_container ON user_container_mapping(user_id)")
                        await conn.execute("CREATE INDEX IF NOT EXISTS idx_container_users ON user_container_mapping(container_id)")
                        # Agent相关索引
                        await conn.execute("CREATE INDEX IF NOT EXISTS idx_agent_status ON registered_agents(status)")
                        await conn.execute("CREATE INDEX IF NOT EXISTS idx_agent_report_time ON agent_reports(reported_at)")
                        await conn.execute("CREATE INDEX IF NOT EXISTS idx_user_sessions ON user_agent_sessions(user_id)")
                        await conn.execute("CREATE INDEX IF NOT EXISTS idx_agent_sessions ON user_agent_sessions(agent_id)")
                        await conn.execute("CREATE INDEX IF NOT EXISTS idx_session_time ON user_agent_sessions(started_at)")
                        # Object Service相关索引
                        await conn.execute("CREATE INDEX IF NOT EXISTS idx_object_service_status ON registered_object_services(status)")
                        await conn.execute("CREATE INDEX IF NOT EXISTS idx_object_service_report_time ON object_service_reports(reported_at)")
                        await conn.execute("CREATE INDEX IF NOT EXISTS idx_object_service_confirmed ON registered_object_services(confirmed)")
                        # Provider Service相关索引
                        await conn.execute("CREATE INDEX IF NOT EXISTS idx_provider_status ON registered_providers(status)")
                        await conn.execute("CREATE INDEX IF NOT EXISTS idx_provider_report_time ON provider_reports(reported_at)")
                        await conn.execute("CREATE INDEX IF NOT EXISTS idx_provider_confirmed ON registered_providers(confirmed)")
                        # 用户表索引
                        await conn.execute("CREATE INDEX IF NOT EXISTS idx_username ON users(username)")
                        await conn.execute("CREATE INDEX IF NOT EXISTS idx_user_created ON users(created_at)")
                        await conn.execute("CREATE INDEX IF NOT EXISTS idx_users_email ON users(email)")
                        await conn.execute("CREATE INDEX IF NOT EXISTS idx_users_username_lower ON users(LOWER(username))")
                        # 邀请码索引
                        await conn.execute("CREATE INDEX IF NOT EXISTS idx_invite_codes_active ON invite_codes(is_active) WHERE is_active = TRUE")
                        # 会话索引
                        await conn.execute("CREATE INDEX IF NOT EXISTS idx_sessions_user ON user_sessions(user_id, is_active)")
                        await conn.execute("CREATE INDEX IF NOT EXISTS idx_sessions_expiry ON user_sessions(expires_at) WHERE is_active = TRUE")
                    except Exception as idx_error:
                        # 索引创建失败不是致命错误
                        logger.warning(f"Index creation warning: {str(idx_error)}")
                    
                    # 创建流量监控表
                    await conn.execute("""
                        CREATE TABLE IF NOT EXISTS request_metrics (
                            id BIGSERIAL PRIMARY KEY,
                            
                            -- 请求基础信息
                            request_id UUID DEFAULT gen_random_uuid(),
                            method VARCHAR(10) NOT NULL,
                            path TEXT NOT NULL,
                            full_path TEXT NOT NULL,
                            query_params JSONB,
                            
                            -- 客户端信息
                            client_ip INET,
                            user_agent TEXT,
                            referer TEXT,
                            
                            -- 认证信息
                            user_id TEXT,
                            agent_id TEXT,
                            container_id TEXT,
                            auth_type VARCHAR(50),
                            
                            -- 性能指标
                            request_size_bytes INTEGER,
                            response_size_bytes INTEGER,
                            response_time_ms NUMERIC(10,3),
                            status_code INTEGER,
                            
                            -- 错误信息
                            error_type VARCHAR(100),
                            error_message TEXT,
                            
                            -- 时间戳
                            requested_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                            responded_at TIMESTAMP WITH TIME ZONE,
                            
                            -- 额外元数据
                            headers JSONB,
                            response_headers JSONB,
                            extra_metadata JSONB
                        )
                    """)
                    
                    # 创建流量监控表的索引
                    await conn.execute("CREATE INDEX IF NOT EXISTS idx_metrics_requested_at ON request_metrics(requested_at DESC)")
                    await conn.execute("CREATE INDEX IF NOT EXISTS idx_metrics_path_method ON request_metrics(path, method)")
                    await conn.execute("CREATE INDEX IF NOT EXISTS idx_metrics_status_code ON request_metrics(status_code)")
                    await conn.execute("CREATE INDEX IF NOT EXISTS idx_metrics_user_id ON request_metrics(user_id) WHERE user_id IS NOT NULL")
                    await conn.execute("CREATE INDEX IF NOT EXISTS idx_metrics_agent_id ON request_metrics(agent_id) WHERE agent_id IS NOT NULL")
                    await conn.execute("CREATE INDEX IF NOT EXISTS idx_metrics_request_id ON request_metrics(request_id)")
                    
                    # 创建Token使用跟踪表
                    await conn.execute("""
                        CREATE TABLE IF NOT EXISTS token_usage (
                            id BIGSERIAL PRIMARY KEY,
                            task_id TEXT NOT NULL,
                            worker_id TEXT NOT NULL,
                            timestamp TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                            provider TEXT NOT NULL,
                            model TEXT NOT NULL,
                            input_tokens INTEGER NOT NULL,
                            output_tokens INTEGER NOT NULL,
                            total_tokens INTEGER GENERATED ALWAYS AS (input_tokens + output_tokens) STORED,
                            success BOOLEAN NOT NULL DEFAULT TRUE,
                            key_used TEXT,
                            user_id TEXT,
                            request_type TEXT,
                            response_time_ms NUMERIC(10,3),
                            error_message TEXT,
                            metadata JSONB
                        )
                    """)
                    
                    # 创建Token使用表的索引
                    await conn.execute("CREATE INDEX IF NOT EXISTS idx_token_usage_task_id ON token_usage(task_id)")
                    await conn.execute("CREATE INDEX IF NOT EXISTS idx_token_usage_user_id ON token_usage(user_id) WHERE user_id IS NOT NULL")
                    await conn.execute("CREATE INDEX IF NOT EXISTS idx_token_usage_timestamp ON token_usage(timestamp DESC)")
                    await conn.execute("CREATE INDEX IF NOT EXISTS idx_token_usage_user_timestamp ON token_usage(user_id, timestamp DESC) WHERE user_id IS NOT NULL")
                    await conn.execute("CREATE INDEX IF NOT EXISTS idx_token_usage_provider_model ON token_usage(provider, model)")
                    await conn.execute("CREATE INDEX IF NOT EXISTS idx_token_usage_success ON token_usage(success)")
                    await conn.execute("CREATE INDEX IF NOT EXISTS idx_token_usage_worker_id ON token_usage(worker_id)")

                    # 创建广播表
                    await conn.execute("""
                        CREATE TABLE IF NOT EXISTS broadcasts (
                            broadcast_id TEXT PRIMARY KEY,
                            title TEXT NOT NULL,
                            content TEXT NOT NULL,
                            priority TEXT CHECK (priority IN ('low', 'normal', 'high', 'urgent')),
                            status TEXT CHECK (status IN ('draft', 'active', 'expired', 'cancelled')),
                            target_audience TEXT CHECK (target_audience IN ('all', 'agents', 'users', 'containers')),
                            target_ids TEXT[],
                            created_by TEXT NOT NULL,
                            created_at TIMESTAMP NOT NULL,
                            scheduled_at TIMESTAMP,
                            expires_at TIMESTAMP,
                            delivered_count INTEGER DEFAULT 0,
                            read_count INTEGER DEFAULT 0,
                            metadata JSONB
                        )
                    """)

                    # 创建广播投递记录表
                    await conn.execute("""
                        CREATE TABLE IF NOT EXISTS broadcast_deliveries (
                            delivery_id TEXT PRIMARY KEY,
                            broadcast_id TEXT NOT NULL,
                            recipient_id TEXT NOT NULL,
                            recipient_type TEXT NOT NULL,
                            delivered_at TIMESTAMP NOT NULL,
                            read_at TIMESTAMP,
                            status TEXT CHECK (status IN ('pending', 'delivered', 'read', 'failed')),
                            error_message TEXT,
                            FOREIGN KEY (broadcast_id) REFERENCES broadcasts (broadcast_id) ON DELETE CASCADE
                        )
                    """)

                    # 创建广播相关索引
                    await conn.execute("CREATE INDEX IF NOT EXISTS idx_broadcasts_status ON broadcasts(status)")
                    await conn.execute("CREATE INDEX IF NOT EXISTS idx_broadcasts_target_audience ON broadcasts(target_audience)")
                    await conn.execute("CREATE INDEX IF NOT EXISTS idx_broadcasts_created_at ON broadcasts(created_at DESC)")
                    await conn.execute("CREATE INDEX IF NOT EXISTS idx_broadcasts_expires_at ON broadcasts(expires_at) WHERE expires_at IS NOT NULL")
                    await conn.execute("CREATE INDEX IF NOT EXISTS idx_deliveries_broadcast_id ON broadcast_deliveries(broadcast_id)")
                    await conn.execute("CREATE INDEX IF NOT EXISTS idx_deliveries_recipient ON broadcast_deliveries(recipient_id, recipient_type)")
                    await conn.execute("CREATE INDEX IF NOT EXISTS idx_deliveries_status ON broadcast_deliveries(status)")

                    # 创建对话反馈表
                    await conn.execute("""
                        CREATE TABLE IF NOT EXISTS conversation_feedback (
                            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                            conversation_id UUID NOT NULL,
                            user_id UUID NOT NULL,
                            rating INTEGER CHECK (rating >= 1 AND rating <= 5),
                            feedback_type VARCHAR(50),
                            feedback_text TEXT,
                            metadata JSONB,
                            created_at TIMESTAMP DEFAULT NOW(),
                            updated_at TIMESTAMP DEFAULT NOW(),
                            UNIQUE(conversation_id, user_id)
                        )
                    """)

                    # 创建反馈表索引
                    await conn.execute("CREATE INDEX IF NOT EXISTS idx_feedback_user_id ON conversation_feedback(user_id)")
                    await conn.execute("CREATE INDEX IF NOT EXISTS idx_feedback_conversation_id ON conversation_feedback(conversation_id)")
                    await conn.execute("CREATE INDEX IF NOT EXISTS idx_feedback_created_at ON conversation_feedback(created_at)")

                    logger.info("Database initialized successfully")
                
        except Exception as e:
            # 检查是否是并发创建导致的错误
            if "already exists" in str(e) or "duplicate key" in str(e):
                logger.warning(f"Database tables already exist (this is normal in multi-worker setup): {str(e)}")
            else:
                logger.error(f"Error initializing database: {str(e)}")
                raise
    
    @asynccontextmanager
    async def get_connection(self):
        """获取数据库连接的上下文管理器"""
        if not self.pool:
            await self.init_pool()
        
        async with self.pool.acquire() as conn:
            try:
                yield conn
            except Exception as e:
                logger.error(f"Database connection error: {str(e)}")
                raise
    
    # ===== 容器注册相关操作 =====
    
    async def register_container(self, container_id: str, internal_ip: str, port: int, 
                               container_name: str = None, container_description: str = None,
                               ecs_id: str = None) -> Dict[str, Any]:
        """注册新容器或更新已有容器信息"""
        try:
            current_time = datetime.now()
            
            async with self.get_connection() as conn:
                # 先检查是否已存在
                existing = await conn.fetchrow(
                    "SELECT * FROM registered_containers WHERE container_id = $1", 
                    container_id
                )
                
                is_new_registration = existing is None
                
                if is_new_registration:
                    # 新注册
                    await conn.execute("""
                        INSERT INTO registered_containers 
                        (container_id, internal_ip, port, container_name, container_description, 
                         ecs_id, registered_at, last_seen, status, confirmed)
                        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
                    """, container_id, internal_ip, port, container_name, container_description,
                         ecs_id, current_time, current_time, "registered", False)
                    logger.info(f"New container registered: {container_id}")
                else:
                    # 重新注册/更新信息
                    await conn.execute("""
                        UPDATE registered_containers 
                        SET internal_ip = $1, port = $2, container_name = $3, container_description = $4, 
                            ecs_id = $5, last_seen = $6, status = 'registered'
                        WHERE container_id = $7
                    """, internal_ip, port, container_name, container_description, 
                         ecs_id, current_time, container_id)
                    logger.info(f"Container re-registered: {container_id}")
                
                return {
                    "container_id": container_id,
                    "internal_ip": internal_ip,
                    "port": port,
                    "container_name": container_name,
                    "container_description": container_description,
                    "ecs_id": ecs_id,
                    "registered_at": existing["registered_at"].isoformat() if existing else current_time.isoformat(),
                    "last_seen": current_time.isoformat(),
                    "status": "registered",
                    "confirmed": existing["confirmed"] if existing else False,
                    "is_new_registration": is_new_registration,
                    "was_confirmed": existing["confirmed"] if existing else False
                }
                
        except Exception as e:
            logger.error(f"Error registering container {container_id}: {str(e)}")
            raise
    
    async def confirm_registration(self, container_id: str) -> bool:
        """确认容器注册"""
        try:
            current_time = datetime.now()
            
            async with self.get_connection() as conn:
                result = await conn.execute("""
                    UPDATE registered_containers 
                    SET confirmed = TRUE, confirmed_at = $1, status = 'confirmed', last_seen = $2
                    WHERE container_id = $3
                """, current_time, current_time, container_id)
                
                return result.endswith(" 1")  # PostgreSQL returns "UPDATE 1" on success
                
        except Exception as e:
            logger.error(f"Error confirming registration for container {container_id}: {str(e)}")
            raise
    
    async def get_container_registration(self, container_id: str) -> Optional[Dict[str, Any]]:
        """获取容器注册信息"""
        try:
            async with self.get_connection() as conn:
                row = await conn.fetchrow(
                    "SELECT * FROM registered_containers WHERE container_id = $1", 
                    container_id
                )
                
                if row:
                    return dict(row)
                return None
                
        except Exception as e:
            logger.error(f"Error getting container registration {container_id}: {str(e)}")
            raise
    
    async def get_all_registered_containers(self) -> List[Dict[str, Any]]:
        """获取所有注册的容器"""
        try:
            async with self.get_connection() as conn:
                rows = await conn.fetch(
                    "SELECT * FROM registered_containers ORDER BY registered_at DESC"
                )
                
                return [dict(row) for row in rows]
                
        except Exception as e:
            logger.error(f"Error getting all registered containers: {str(e)}")
            raise
    
    async def update_container_last_seen(self, container_id: str) -> bool:
        """更新容器最后见到时间"""
        try:
            current_time = datetime.now()
            
            async with self.get_connection() as conn:
                result = await conn.execute("""
                    UPDATE registered_containers 
                    SET last_seen = $1, status = 'active'
                    WHERE container_id = $2
                """, current_time, container_id)
                
                return result.endswith(" 1")
                
        except Exception as e:
            logger.error(f"Error updating last seen for container {container_id}: {str(e)}")
            raise
    
    # ===== 容器汇报相关操作 =====
    
    async def save_container_report(self, container_id: str, uptime_seconds: int, user_count: int, 
                                  database_stats: Dict[str, Any]) -> Dict[str, Any]:
        """保存容器汇报数据"""
        try:
            current_time = datetime.now()
            
            async with self.get_connection() as conn:
                await conn.execute("""
                    INSERT INTO container_reports 
                    (container_id, uptime_seconds, user_count, conversation_database, 
                     vector_database, qdrant_database, reported_at)
                    VALUES ($1, $2, $3, $4, $5, $6, $7)
                    ON CONFLICT (container_id) DO UPDATE SET
                    uptime_seconds = EXCLUDED.uptime_seconds,
                    user_count = EXCLUDED.user_count,
                    conversation_database = EXCLUDED.conversation_database,
                    vector_database = EXCLUDED.vector_database,
                    qdrant_database = EXCLUDED.qdrant_database,
                    reported_at = EXCLUDED.reported_at
                """, container_id, uptime_seconds, user_count, 
                     database_stats["conversation_database"],
                     json.dumps(database_stats["vector_database"]),
                     database_stats["qdrant_database"],
                     current_time)
                
                return {
                    "container_id": container_id,
                    "uptime_seconds": uptime_seconds,
                    "user_count": user_count,
                    "database_stats": database_stats,
                    "reported_at": current_time.isoformat()
                }
                
        except Exception as e:
            logger.error(f"Error saving container report for {container_id}: {str(e)}")
            raise
    
    async def get_container_report(self, container_id: str) -> Optional[Dict[str, Any]]:
        """获取容器汇报数据"""
        try:
            async with self.get_connection() as conn:
                row = await conn.fetchrow(
                    "SELECT * FROM container_reports WHERE container_id = $1", 
                    container_id
                )
                
                if row:
                    row_dict = dict(row)
                    # 解析JSON格式的vector_database
                    vector_database = json.loads(row_dict["vector_database"])
                    
                    # 重构数据格式以匹配API响应
                    return {
                        "container_id": row_dict["container_id"],
                        "uptime_seconds": row_dict["uptime_seconds"],
                        "user_count": row_dict["user_count"],
                        "database_stats": {
                            "conversation_database": row_dict["conversation_database"],
                            "vector_database": vector_database,
                            "qdrant_database": row_dict["qdrant_database"]
                        },
                        "reported_at": row_dict["reported_at"].isoformat()
                    }
                    
                return None
                
        except Exception as e:
            logger.error(f"Error getting container report {container_id}: {str(e)}")
            raise
    
    async def get_all_container_reports(self) -> List[Dict[str, Any]]:
        """获取所有容器汇报数据"""
        try:
            async with self.get_connection() as conn:
                rows = await conn.fetch(
                    "SELECT * FROM container_reports ORDER BY reported_at DESC"
                )
                
                reports = []
                for row in rows:
                    row_dict = dict(row)
                    vector_database = json.loads(row_dict["vector_database"])
                    
                    reports.append({
                        "container_id": row_dict["container_id"],
                        "uptime_seconds": row_dict["uptime_seconds"],
                        "user_count": row_dict["user_count"],
                        "database_stats": {
                            "conversation_database": row_dict["conversation_database"],
                            "vector_database": vector_database,
                            "qdrant_database": row_dict["qdrant_database"]
                        },
                        "reported_at": row_dict["reported_at"].isoformat()
                    })
                
                return reports
                
        except Exception as e:
            logger.error(f"Error getting all container reports: {str(e)}")
            raise
    
    # ===== 用户容器映射相关操作 =====
    
    async def get_user_container(self, user_id: str) -> Optional[str]:
        """获取用户分配的容器ID"""
        try:
            async with self.get_connection() as conn:
                row = await conn.fetchrow(
                    "SELECT container_id FROM user_container_mapping WHERE user_id = $1", 
                    user_id
                )
                
                if row:
                    logger.info(f"🔍 DB: Found container {row['container_id']} for user {user_id}")
                    return row["container_id"]
                else:
                    logger.info(f"🔍 DB: No container mapping found for user {user_id}")
                return None
                
        except Exception as e:
            logger.error(f"Error getting user container for {user_id}: {str(e)}")
            raise
    
    async def assign_user_to_container(self, user_id: str, container_id: str) -> bool:
        """将用户分配给容器"""
        try:
            current_time = datetime.now()
            
            async with self.get_connection() as conn:
                await conn.execute("""
                    INSERT INTO user_container_mapping 
                    (user_id, container_id, assigned_at)
                    VALUES ($1, $2, $3)
                    ON CONFLICT (user_id) DO UPDATE SET
                    container_id = EXCLUDED.container_id,
                    assigned_at = EXCLUDED.assigned_at
                """, user_id, container_id, current_time)
                
                logger.info(f"User {user_id} assigned to container {container_id}")
                return True
                
        except Exception as e:
            logger.error(f"Error assigning user {user_id} to container {container_id}: {str(e)}")
            raise
    
    async def get_container_user_counts(self) -> Dict[str, int]:
        """获取每个容器的用户数量"""
        try:
            async with self.get_connection() as conn:
                rows = await conn.fetch("""
                    SELECT container_id, COUNT(*) as user_count 
                    FROM user_container_mapping 
                    GROUP BY container_id
                """)
                
                return {row["container_id"]: row["user_count"] for row in rows}
                
        except Exception as e:
            logger.error(f"Error getting container user counts: {str(e)}")
            raise
    
    async def get_available_containers(self, max_users_per_container: int = 5) -> List[Dict[str, Any]]:
        """获取可用的容器列表（未满的已确认容器）"""
        try:
            async with self.get_connection() as conn:
                # Debug: Show all registered containers and their status
                all_containers = await conn.fetch("""
                    SELECT container_id, confirmed, status, internal_ip, port 
                    FROM registered_containers
                """)
                logger.info(f"🔍 DB: All registered containers ({len(all_containers)} total):")
                for container in all_containers:
                    logger.info(f"  - {container['container_id']}: confirmed={container['confirmed']}, status={container['status']}, ip={container['internal_ip']}:{container['port']}")
                
                rows = await conn.fetch("""
                    SELECT rc.container_id, rc.internal_ip, rc.port, 
                           COALESCE(user_counts.user_count, 0) as current_users
                    FROM registered_containers rc
                    LEFT JOIN (
                        SELECT container_id, COUNT(*) as user_count
                        FROM user_container_mapping
                        GROUP BY container_id
                    ) user_counts ON rc.container_id = user_counts.container_id
                    WHERE rc.confirmed = TRUE AND rc.status IN ('confirmed', 'active')
                    AND COALESCE(user_counts.user_count, 0) < $1
                    ORDER BY COALESCE(user_counts.user_count, 0) ASC
                """, max_users_per_container)
                
                containers = [dict(row) for row in rows]
                logger.info(f"🔍 DB: Found {len(containers)} available containers")
                for container in containers:
                    logger.info(f"  - Container {container['container_id']}: {container['current_users']} users")
                return containers
                
        except Exception as e:
            logger.error(f"Error getting available containers: {str(e)}")
            raise
    
    async def find_best_container_for_assignment(self, max_users_per_container: int = 5) -> Optional[str]:
        """找到最适合分配的容器（用户数最少的可用容器）"""
        try:
            logger.info(f"🔍 DB: Finding best container for assignment (max users: {max_users_per_container})")
            available_containers = await self.get_available_containers(max_users_per_container)
            
            if not available_containers:
                logger.warning("⚠️ DB: No available containers found!")
                return None
            
            # 返回用户数最少的容器ID（已按用户数升序排列）
            best_container = available_containers[0]["container_id"]
            logger.info(f"✅ DB: Selected container {best_container} for assignment")
            return best_container
            
        except Exception as e:
            logger.error(f"Error finding best container for assignment: {str(e)}")
            raise
    
    # ===== 统计和清理相关操作 =====
    
    async def get_containers_summary(self) -> Dict[str, Any]:
        """获取容器状态汇总"""
        try:
            async with self.get_connection() as conn:
                # 统计注册容器
                total_registered = await conn.fetchval("SELECT COUNT(*) FROM registered_containers")
                total_confirmed = await conn.fetchval("SELECT COUNT(*) FROM registered_containers WHERE confirmed = TRUE")
                total_active = await conn.fetchval("SELECT COUNT(*) FROM registered_containers WHERE status = 'active'")
                
                # 统计汇报数据
                total_reporting = await conn.fetchval("SELECT COUNT(*) FROM container_reports")
                
                return {
                    "registered_containers": {
                        "total": total_registered,
                        "confirmed": total_confirmed,
                        "active": total_active
                    },
                    "reporting_containers": total_reporting,
                    "timestamp": datetime.now().isoformat()
                }
                
        except Exception as e:
            logger.error(f"Error getting containers summary: {str(e)}")
            raise
    
    # ===== Agent相关操作 =====
    
    async def register_agent(self, agent_id: str, agent_name: str, agent_type: str,
                           internal_ip: str, port: int, agent_version: str = None,
                           agent_description: str = None, capabilities: Dict[str, Any] = None,
                           host_info: Dict[str, Any] = None) -> Dict[str, Any]:
        """注册新Agent或更新已有Agent信息"""
        try:
            current_time = datetime.now()
            
            async with self.get_connection() as conn:
                # 先检查是否已存在
                existing = await conn.fetchrow(
                    "SELECT * FROM registered_agents WHERE agent_id = $1", 
                    agent_id
                )
                
                is_new_registration = existing is None
                
                if is_new_registration:
                    # 新注册
                    await conn.execute("""
                        INSERT INTO registered_agents 
                        (agent_id, agent_name, agent_type, agent_version, internal_ip, port,
                         agent_description, capabilities, host_info, registered_at, last_seen, 
                         status, confirmed)
                        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13)
                    """, agent_id, agent_name, agent_type, agent_version, internal_ip, port,
                         agent_description, json.dumps(capabilities) if capabilities else None,
                         json.dumps(host_info) if host_info else None,
                         current_time, current_time, "registered", False)
                    logger.info(f"New agent registered: {agent_id}")
                else:
                    # 重新注册/更新信息
                    await conn.execute("""
                        UPDATE registered_agents 
                        SET agent_name = $1, agent_type = $2, agent_version = $3, 
                            internal_ip = $4, port = $5, agent_description = $6,
                            capabilities = $7, host_info = $8, last_seen = $9, status = 'registered'
                        WHERE agent_id = $10
                    """, agent_name, agent_type, agent_version, internal_ip, port,
                         agent_description, json.dumps(capabilities) if capabilities else None,
                         json.dumps(host_info) if host_info else None,
                         current_time, agent_id)
                    logger.info(f"Agent re-registered: {agent_id}")
                
                return {
                    "agent_id": agent_id,
                    "agent_name": agent_name,
                    "agent_type": agent_type,
                    "internal_ip": internal_ip,
                    "port": port,
                    "registered_at": existing["registered_at"].isoformat() if existing else current_time.isoformat(),
                    "last_seen": current_time.isoformat(),
                    "status": "registered",
                    "confirmed": existing["confirmed"] if existing else False,
                    "is_new_registration": is_new_registration,
                    "was_confirmed": existing["confirmed"] if existing else False
                }
                
        except Exception as e:
            logger.error(f"Error registering agent {agent_id}: {str(e)}")
            raise
    
    async def confirm_agent_registration(self, agent_id: str) -> bool:
        """确认Agent注册"""
        try:
            current_time = datetime.now()
            
            async with self.get_connection() as conn:
                result = await conn.execute("""
                    UPDATE registered_agents 
                    SET confirmed = TRUE, confirmed_at = $1, status = 'confirmed', last_seen = $2
                    WHERE agent_id = $3
                """, current_time, current_time, agent_id)
                
                return result.endswith(" 1")
                
        except Exception as e:
            logger.error(f"Error confirming agent registration {agent_id}: {str(e)}")
            raise
    
    async def get_agent_registration(self, agent_id: str) -> Optional[Dict[str, Any]]:
        """获取Agent注册信息"""
        try:
            async with self.get_connection() as conn:
                row = await conn.fetchrow(
                    "SELECT * FROM registered_agents WHERE agent_id = $1", 
                    agent_id
                )
                
                if row:
                    row_dict = dict(row)
                    # 解析JSON字段
                    if row_dict.get("capabilities"):
                        row_dict["capabilities"] = json.loads(row_dict["capabilities"])
                    if row_dict.get("host_info"):
                        row_dict["host_info"] = json.loads(row_dict["host_info"])
                    # 转换时间戳
                    for time_field in ["registered_at", "last_seen", "confirmed_at"]:
                        if row_dict.get(time_field):
                            row_dict[time_field] = row_dict[time_field].isoformat()
                    return row_dict
                
                return None
                
        except Exception as e:
            logger.error(f"Error getting agent registration {agent_id}: {str(e)}")
            raise
    
    async def save_agent_report(self, agent_id: str, uptime_seconds: int,
                              active_sessions: int, total_sessions: int,
                              memory_usage: Dict[str, Any] = None,
                              performance_metrics: Dict[str, Any] = None) -> Dict[str, Any]:
        """保存Agent健康报告"""
        try:
            current_time = datetime.now()
            
            async with self.get_connection() as conn:
                # 使用UPSERT操作
                await conn.execute("""
                    INSERT INTO agent_reports 
                    (agent_id, uptime_seconds, active_sessions, total_sessions,
                     memory_usage, performance_metrics, reported_at)
                    VALUES ($1, $2, $3, $4, $5, $6, $7)
                    ON CONFLICT (agent_id) DO UPDATE SET
                    uptime_seconds = EXCLUDED.uptime_seconds,
                    active_sessions = EXCLUDED.active_sessions,
                    total_sessions = EXCLUDED.total_sessions,
                    memory_usage = EXCLUDED.memory_usage,
                    performance_metrics = EXCLUDED.performance_metrics,
                    reported_at = EXCLUDED.reported_at
                """, agent_id, uptime_seconds, active_sessions, total_sessions,
                     json.dumps(memory_usage) if memory_usage else None,
                     json.dumps(performance_metrics) if performance_metrics else None,
                     current_time)
                
                return {
                    "agent_id": agent_id,
                    "uptime_seconds": uptime_seconds,
                    "active_sessions": active_sessions,
                    "total_sessions": total_sessions,
                    "reported_at": current_time.isoformat()
                }
                
        except Exception as e:
            logger.error(f"Error saving agent report for {agent_id}: {str(e)}")
            raise
    
    async def get_agent_report(self, agent_id: str) -> Optional[Dict[str, Any]]:
        """获取Agent健康报告"""
        try:
            async with self.get_connection() as conn:
                row = await conn.fetchrow(
                    "SELECT * FROM agent_reports WHERE agent_id = $1", 
                    agent_id
                )
                
                if row:
                    row_dict = dict(row)
                    # 解析JSON字段
                    if row_dict.get("memory_usage"):
                        row_dict["memory_usage"] = json.loads(row_dict["memory_usage"])
                    if row_dict.get("performance_metrics"):
                        row_dict["performance_metrics"] = json.loads(row_dict["performance_metrics"])
                    # 转换时间戳
                    row_dict["reported_at"] = row_dict["reported_at"].isoformat()
                    
                    return row_dict
                    
                return None
                
        except Exception as e:
            logger.error(f"Error getting agent report {agent_id}: {str(e)}")
            raise
    
    async def update_agent_last_seen(self, agent_id: str):
        """更新Agent最后见到时间和状态"""
        try:
            current_time = datetime.now()
            
            async with self.get_connection() as conn:
                await conn.execute(
                    "UPDATE registered_agents SET last_seen = $1, status = 'active' WHERE agent_id = $2",
                    current_time, agent_id
                )
                
        except Exception as e:
            logger.error(f"Error updating agent last seen {agent_id}: {str(e)}")
            raise
    
    async def get_all_registered_agents(self) -> List[Dict[str, Any]]:
        """获取所有注册的Agent"""
        try:
            async with self.get_connection() as conn:
                rows = await conn.fetch(
                    "SELECT * FROM registered_agents ORDER BY registered_at DESC"
                )
                
                agents = []
                for row in rows:
                    row_dict = dict(row)
                    # 解析JSON字段
                    if row_dict.get("capabilities"):
                        row_dict["capabilities"] = json.loads(row_dict["capabilities"])
                    if row_dict.get("host_info"):
                        row_dict["host_info"] = json.loads(row_dict["host_info"])
                    # 转换时间戳
                    for time_field in ["registered_at", "last_seen", "confirmed_at"]:
                        if row_dict.get(time_field):
                            row_dict[time_field] = row_dict[time_field].isoformat()
                    agents.append(row_dict)
                
                return agents
                
        except Exception as e:
            logger.error(f"Error getting all registered agents: {str(e)}")
            raise
    
    async def create_agent_session(self, session_id: str, user_id: str, 
                                 agent_id: str, metadata: Dict[str, Any] = None) -> bool:
        """创建Agent会话记录 - 如果已存在则忽略"""
        print(f"\n[DEBUG-DB] create_agent_session called")
        print(f"  - session_id: {session_id}")
        print(f"  - user_id: {user_id}")
        print(f"  - agent_id: {agent_id}")
        print(f"  - metadata: {metadata}")
        
        try:
            current_time = datetime.now()
            print(f"[DEBUG-DB] Getting database connection...")
            
            async with self.get_connection() as conn:
                print(f"[DEBUG-DB] Got connection: {type(conn)}")
                print(f"[DEBUG-DB] Executing INSERT query...")
                
                # 使用 fetchrow 来获取 RETURNING 的结果
                inserted = await conn.fetchrow("""
                    INSERT INTO user_agent_sessions 
                    (session_id, user_id, agent_id, started_at, session_metadata)
                    VALUES ($1, $2, $3, $4, $5)
                    ON CONFLICT (session_id) DO NOTHING
                    RETURNING session_id
                """, session_id, user_id, agent_id, current_time,
                     json.dumps(metadata) if metadata else None)
                
                print(f"[DEBUG-DB] Fetchrow result type: {type(inserted)}")
                print(f"[DEBUG-DB] Fetchrow result value: {inserted}")
                
                if inserted:
                    logger.info(f"Session {session_id} created for user {user_id} on agent {agent_id}")
                    print(f"[DEBUG-DB] Session created successfully")
                else:
                    logger.debug(f"Session {session_id} already exists, skipping insert")
                    print(f"[DEBUG-DB] Session already exists")
                
                return True
                
        except Exception as e:
            print(f"[DEBUG-DB] ERROR in create_agent_session:")
            print(f"  - Exception type: {type(e)}")
            print(f"  - Exception message: {str(e)}")
            print(f"  - Full exception: {repr(e)}")
            import traceback
            print(f"[DEBUG-DB] Traceback:")
            traceback.print_exc()
            logger.error(f"Error creating agent session: {str(e)}")
            raise
    
    async def end_agent_session(self, session_id: str) -> bool:
        """结束Agent会话"""
        try:
            current_time = datetime.now()
            
            async with self.get_connection() as conn:
                result = await conn.execute("""
                    UPDATE user_agent_sessions 
                    SET ended_at = $1
                    WHERE session_id = $2 AND ended_at IS NULL
                """, current_time, session_id)
                
                return result.endswith(" 1")
                
        except Exception as e:
            logger.error(f"Error ending agent session {session_id}: {str(e)}")
            raise
    
    async def get_agent_active_sessions(self, agent_id: str) -> int:
        """获取Agent活跃会话数"""
        try:
            async with self.get_connection() as conn:
                count = await conn.fetchval("""
                    SELECT COUNT(*) FROM user_agent_sessions 
                    WHERE agent_id = $1 AND ended_at IS NULL
                """, agent_id)
                
                return count or 0
                
        except Exception as e:
            logger.error(f"Error getting active sessions for agent {agent_id}: {str(e)}")
            raise
    
    async def get_agents_summary(self) -> Dict[str, Any]:
        """获取Agent状态汇总"""
        try:
            async with self.get_connection() as conn:
                total_registered = await conn.fetchval("SELECT COUNT(*) FROM registered_agents")
                total_confirmed = await conn.fetchval("SELECT COUNT(*) FROM registered_agents WHERE confirmed = TRUE")
                total_active = await conn.fetchval("SELECT COUNT(*) FROM registered_agents WHERE status = 'active'")
                total_reporting = await conn.fetchval("SELECT COUNT(*) FROM agent_reports")
                total_active_sessions = await conn.fetchval("SELECT COUNT(*) FROM user_agent_sessions WHERE ended_at IS NULL")
                
                return {
                    "registered_agents": {
                        "total": total_registered,
                        "confirmed": total_confirmed,
                        "active": total_active
                    },
                    "reporting_agents": total_reporting,
                    "active_sessions": total_active_sessions,
                    "timestamp": datetime.now().isoformat()
                }
                
        except Exception as e:
            logger.error(f"Error getting agents summary: {str(e)}")
            raise
    
    async def delete_agent(self, agent_id: str) -> bool:
        """删除Agent及其所有相关数据"""
        try:
            async with self.get_connection() as conn:
                # 使用事务确保数据一致性
                async with conn.transaction():
                    # 删除会话记录
                    await conn.execute("DELETE FROM user_agent_sessions WHERE agent_id = $1", agent_id)
                    
                    # 删除健康报告
                    await conn.execute("DELETE FROM agent_reports WHERE agent_id = $1", agent_id)
                    
                    # 删除Agent注册信息
                    result = await conn.execute("DELETE FROM registered_agents WHERE agent_id = $1", agent_id)
                    
                    # 检查是否删除成功
                    deleted_count = int(result.split()[-1])
                    
                    if deleted_count > 0:
                        logger.info(f"Agent {agent_id} and all related data deleted successfully")
                        return True
                    else:
                        logger.warning(f"Agent {agent_id} not found for deletion")
                        return False
                        
        except Exception as e:
            logger.error(f"Error deleting agent {agent_id}: {str(e)}")
            raise
    
    # ===== Object Service相关操作 =====
    
    async def register_object_service(self, object_service_id: str, service_name: str,
                                     internal_ip: str, port: int, service_description: str = None,
                                     storage_type: str = None, minio_endpoint: str = None,
                                     capabilities: Dict[str, Any] = None) -> Dict[str, Any]:
        """注册新的Object Service或更新已有的服务信息"""
        try:
            current_time = datetime.now()
            
            async with self.get_connection() as conn:
                # 先检查是否已存在
                existing = await conn.fetchrow(
                    "SELECT * FROM registered_object_services WHERE object_service_id = $1", 
                    object_service_id
                )
                
                is_new_registration = existing is None
                
                if is_new_registration:
                    # 新注册
                    await conn.execute("""
                        INSERT INTO registered_object_services 
                        (object_service_id, service_name, internal_ip, port, service_description,
                         storage_type, minio_endpoint, capabilities, registered_at, last_seen, 
                         status, confirmed)
                        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
                    """, object_service_id, service_name, internal_ip, port, service_description,
                         storage_type, minio_endpoint, json.dumps(capabilities) if capabilities else None,
                         current_time, current_time, "registered", False)
                    logger.info(f"New object service registered: {object_service_id}")
                else:
                    # 重新注册/更新信息
                    await conn.execute("""
                        UPDATE registered_object_services 
                        SET service_name = $1, internal_ip = $2, port = $3, 
                            service_description = $4, storage_type = $5, minio_endpoint = $6,
                            capabilities = $7, last_seen = $8, status = 'registered'
                        WHERE object_service_id = $9
                    """, service_name, internal_ip, port, service_description, storage_type,
                         minio_endpoint, json.dumps(capabilities) if capabilities else None,
                         current_time, object_service_id)
                    logger.info(f"Object service re-registered: {object_service_id}")
                
                return {
                    "object_service_id": object_service_id,
                    "service_name": service_name,
                    "internal_ip": internal_ip,
                    "port": port,
                    "registered_at": existing["registered_at"].isoformat() if existing else current_time.isoformat(),
                    "last_seen": current_time.isoformat(),
                    "status": "registered",
                    "confirmed": existing["confirmed"] if existing else False,
                    "is_new_registration": is_new_registration,
                    "was_confirmed": existing["confirmed"] if existing else False
                }
                
        except Exception as e:
            logger.error(f"Error registering object service {object_service_id}: {str(e)}")
            raise
    
    async def confirm_object_service_registration(self, object_service_id: str) -> bool:
        """确认Object Service注册"""
        try:
            current_time = datetime.now()
            
            async with self.get_connection() as conn:
                result = await conn.execute("""
                    UPDATE registered_object_services 
                    SET confirmed = TRUE, confirmed_at = $1, status = 'confirmed', last_seen = $2
                    WHERE object_service_id = $3
                """, current_time, current_time, object_service_id)
                
                return result.endswith(" 1")
                
        except Exception as e:
            logger.error(f"Error confirming object service registration {object_service_id}: {str(e)}")
            raise
    
    async def get_object_service_registration(self, object_service_id: str) -> Optional[Dict[str, Any]]:
        """获取Object Service注册信息"""
        try:
            async with self.get_connection() as conn:
                row = await conn.fetchrow(
                    "SELECT * FROM registered_object_services WHERE object_service_id = $1", 
                    object_service_id
                )
                
                if row:
                    row_dict = dict(row)
                    # 解析JSON字段
                    if row_dict.get("capabilities"):
                        row_dict["capabilities"] = json.loads(row_dict["capabilities"])
                    # 转换时间戳
                    for time_field in ["registered_at", "last_seen", "confirmed_at"]:
                        if row_dict.get(time_field):
                            row_dict[time_field] = row_dict[time_field].isoformat()
                    return row_dict
                
                return None
                
        except Exception as e:
            logger.error(f"Error getting object service registration {object_service_id}: {str(e)}")
            raise
    
    async def save_object_service_report(self, object_service_id: str, uptime_seconds: int,
                                        total_objects: int, total_users: int, total_conversations: int,
                                        total_size_bytes: int, storage_stats: Dict[str, Any] = None) -> Dict[str, Any]:
        """保存Object Service报告"""
        try:
            current_time = datetime.now()
            
            async with self.get_connection() as conn:
                # 使用UPSERT操作
                await conn.execute("""
                    INSERT INTO object_service_reports 
                    (object_service_id, uptime_seconds, total_objects, total_users,
                     total_conversations, total_size_bytes, storage_stats, reported_at)
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                    ON CONFLICT (object_service_id) DO UPDATE SET
                    uptime_seconds = EXCLUDED.uptime_seconds,
                    total_objects = EXCLUDED.total_objects,
                    total_users = EXCLUDED.total_users,
                    total_conversations = EXCLUDED.total_conversations,
                    total_size_bytes = EXCLUDED.total_size_bytes,
                    storage_stats = EXCLUDED.storage_stats,
                    reported_at = EXCLUDED.reported_at
                """, object_service_id, uptime_seconds, total_objects, total_users,
                     total_conversations, total_size_bytes,
                     json.dumps(storage_stats) if storage_stats else None,
                     current_time)
                
                # 更新最后见到时间
                await conn.execute("""
                    UPDATE registered_object_services 
                    SET last_seen = $1, status = 'active'
                    WHERE object_service_id = $2
                """, current_time, object_service_id)
                
                return {
                    "object_service_id": object_service_id,
                    "uptime_seconds": uptime_seconds,
                    "total_objects": total_objects,
                    "total_users": total_users,
                    "total_conversations": total_conversations,
                    "total_size_bytes": total_size_bytes,
                    "reported_at": current_time.isoformat()
                }
                
        except Exception as e:
            logger.error(f"Error saving object service report for {object_service_id}: {str(e)}")
            raise
    
    async def get_object_service_report(self, object_service_id: str) -> Optional[Dict[str, Any]]:
        """获取Object Service报告"""
        try:
            async with self.get_connection() as conn:
                row = await conn.fetchrow(
                    "SELECT * FROM object_service_reports WHERE object_service_id = $1", 
                    object_service_id
                )
                
                if row:
                    row_dict = dict(row)
                    # 解析JSON字段
                    if row_dict.get("storage_stats"):
                        row_dict["storage_stats"] = json.loads(row_dict["storage_stats"])
                    # 转换时间戳
                    row_dict["reported_at"] = row_dict["reported_at"].isoformat()
                    
                    return row_dict
                    
                return None
                
        except Exception as e:
            logger.error(f"Error getting object service report {object_service_id}: {str(e)}")
            raise
    
    async def get_all_registered_object_services(self) -> List[Dict[str, Any]]:
        """获取所有注册的Object Service"""
        try:
            async with self.get_connection() as conn:
                rows = await conn.fetch(
                    "SELECT * FROM registered_object_services ORDER BY registered_at DESC"
                )

                services = []
                for row in rows:
                    row_dict = dict(row)
                    # 解析JSON字段
                    if row_dict.get("capabilities"):
                        row_dict["capabilities"] = json.loads(row_dict["capabilities"])
                    # 转换时间戳
                    for time_field in ["registered_at", "last_seen", "confirmed_at"]:
                        if row_dict.get(time_field):
                            row_dict[time_field] = row_dict[time_field].isoformat()
                    services.append(row_dict)

                return services

        except Exception as e:
            logger.error(f"Error getting all registered object services: {str(e)}")
            raise

    # ===== Provider Service相关操作 =====

    async def register_provider(self, provider_id: str, provider_name: str,
                                internal_ip: str, port: int, provider_description: str = None,
                                capabilities: Dict[str, Any] = None, models: Dict[str, Any] = None) -> Dict[str, Any]:
        """注册新的Provider Service或更新已有的服务信息"""
        try:
            current_time = datetime.now()

            async with self.get_connection() as conn:
                # 先检查是否已存在
                existing = await conn.fetchrow(
                    "SELECT * FROM registered_providers WHERE provider_id = $1",
                    provider_id
                )

                is_new_registration = existing is None

                if is_new_registration:
                    # 新注册
                    await conn.execute("""
                        INSERT INTO registered_providers
                        (provider_id, provider_name, internal_ip, port, provider_description,
                         capabilities, models, registered_at, last_seen,
                         status, confirmed)
                        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
                    """, provider_id, provider_name, internal_ip, port, provider_description,
                         json.dumps(capabilities) if capabilities else None,
                         json.dumps(models) if models else None,
                         current_time, current_time, "registered", False)
                    logger.info(f"New provider service registered: {provider_id}")
                else:
                    # 重新注册/更新信息
                    await conn.execute("""
                        UPDATE registered_providers
                        SET provider_name = $1, internal_ip = $2, port = $3,
                            provider_description = $4, capabilities = $5, models = $6,
                            last_seen = $7, status = 'registered'
                        WHERE provider_id = $8
                    """, provider_name, internal_ip, port, provider_description,
                         json.dumps(capabilities) if capabilities else None,
                         json.dumps(models) if models else None,
                         current_time, provider_id)
                    logger.info(f"Provider service re-registered: {provider_id}")

                return {
                    "provider_id": provider_id,
                    "provider_name": provider_name,
                    "internal_ip": internal_ip,
                    "port": port,
                    "registered_at": existing["registered_at"].isoformat() if existing else current_time.isoformat(),
                    "last_seen": current_time.isoformat(),
                    "status": "registered",
                    "confirmed": existing["confirmed"] if existing else False,
                    "is_new_registration": is_new_registration,
                    "was_confirmed": existing["confirmed"] if existing else False
                }

        except Exception as e:
            logger.error(f"Error registering provider service {provider_id}: {str(e)}")
            raise

    async def confirm_provider_registration(self, provider_id: str) -> Dict[str, Any]:
        """确认Provider Service注册"""
        try:
            current_time = datetime.now()

            async with self.get_connection() as conn:
                # 检查服务是否存在
                service = await conn.fetchrow(
                    "SELECT * FROM registered_providers WHERE provider_id = $1",
                    provider_id
                )

                if not service:
                    raise ValueError(f"Provider service {provider_id} not found")

                # 更新确认状态
                await conn.execute("""
                    UPDATE registered_providers
                    SET confirmed = TRUE, confirmed_at = $1, status = 'active'
                    WHERE provider_id = $2
                """, current_time, provider_id)

                logger.info(f"Provider service {provider_id} registration confirmed")
                return {
                    "provider_id": provider_id,
                    "status": "active",
                    "confirmed": True,
                    "confirmed_at": current_time.isoformat()
                }

        except Exception as e:
            logger.error(f"Error confirming provider service {provider_id}: {str(e)}")
            raise

    async def save_provider_report(self, provider_id: str, uptime_seconds: int,
                                  cpu_usage: float = None, memory_usage: float = None,
                                  service_stats: Dict[str, Any] = None) -> Dict[str, Any]:
        """保存Provider Service的健康报告"""
        try:
            current_time = datetime.now()

            async with self.get_connection() as conn:
                # 检查服务是否已注册
                service = await conn.fetchrow(
                    "SELECT * FROM registered_providers WHERE provider_id = $1",
                    provider_id
                )

                if not service:
                    raise ValueError(f"Provider service {provider_id} not registered")

                # 更新或插入报告
                await conn.execute("""
                    INSERT INTO provider_reports
                    (provider_id, uptime_seconds, cpu_usage, memory_usage,
                     service_stats, reported_at)
                    VALUES ($1, $2, $3, $4, $5, $6)
                    ON CONFLICT (provider_id)
                    DO UPDATE SET
                        uptime_seconds = $2, cpu_usage = $3, memory_usage = $4,
                        service_stats = $5, reported_at = $6
                """, provider_id, uptime_seconds, cpu_usage, memory_usage,
                     json.dumps(service_stats) if service_stats else None, current_time)

                # 更新服务的最后活跃时间
                await conn.execute("""
                    UPDATE registered_providers
                    SET last_seen = $1, status = 'active'
                    WHERE provider_id = $2
                """, current_time, provider_id)

                logger.debug(f"Provider service {provider_id} report saved")
                return {
                    "provider_id": provider_id,
                    "reported_at": current_time.isoformat(),
                    "status": "reported"
                }

        except Exception as e:
            logger.error(f"Error saving provider report for {provider_id}: {str(e)}")
            raise

    async def save_enhanced_provider_report(self, provider_id: str, containers: List[Dict[str, Any]]) -> Dict[str, Any]:
        """保存增强的Provider Service健康报告（包含容器级别详细信息）"""
        try:
            current_time = datetime.now()

            async with self.get_connection() as conn:
                # 检查服务是否已注册
                service = await conn.fetchrow(
                    "SELECT * FROM registered_providers WHERE provider_id = $1",
                    provider_id
                )

                if not service:
                    raise ValueError(f"Provider service {provider_id} not registered")

                # 开始事务
                async with conn.transaction():
                    # 保存每个容器的详细报告到历史表
                    for container in containers:
                        await conn.execute("""
                            INSERT INTO provider_reports_history
                            (provider_id, container_id, container_type, reported_at,
                             request_count, error_count, latency_avg, latency_p95, latency_p99, success_rate,
                             cpu_percent, memory_mb, gpu_percent, gpu_memory_mb,
                             state, queue_size, active_requests, capacity, model_info)
                            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19)
                        """, provider_id,
                            container.get("container_id"),
                            container.get("container_type"),
                            current_time,
                            container.get("request_count", 0),
                            container.get("error_count", 0),
                            container.get("latency_avg"),
                            container.get("latency_p95"),
                            container.get("latency_p99"),
                            container.get("success_rate"),
                            container.get("cpu_percent"),
                            container.get("memory_mb"),
                            container.get("gpu_percent"),
                            container.get("gpu_memory_mb"),
                            container.get("state"),
                            container.get("queue_size"),
                            container.get("active_requests"),
                            container.get("capacity"),
                            json.dumps(container.get("model_info")) if container.get("model_info") else None)

                        # 更新或插入容器信息
                        await conn.execute("""
                            INSERT INTO provider_containers
                            (container_id, provider_id, container_type, container_name,
                             container_port, model_name, first_seen, last_seen,
                             total_requests, total_errors, status)
                            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)
                            ON CONFLICT (container_id)
                            DO UPDATE SET
                                last_seen = $8,
                                total_requests = $9,
                                total_errors = $10,
                                status = $11
                        """, container.get("container_id"),
                            provider_id,
                            container.get("container_type"),
                            container.get("container_name"),
                            container.get("container_port"),
                            container.get("model_name"),
                            current_time,
                            current_time,
                            container.get("request_count", 0),
                            container.get("error_count", 0),
                            container.get("state", "active"))

                    # 更新provider的最后活跃时间
                    await conn.execute("""
                        UPDATE registered_providers
                        SET last_seen = $1, status = 'active'
                        WHERE provider_id = $2
                    """, current_time, provider_id)

                    # 汇总统计数据保存到provider_reports表
                    total_requests = sum(c.get("request_count", 0) for c in containers)
                    avg_cpu = sum(c.get("cpu_percent", 0) for c in containers if c.get("cpu_percent")) / len(containers) if containers else 0
                    avg_memory = sum(c.get("memory_mb", 0) for c in containers if c.get("memory_mb")) / len(containers) if containers else 0

                    await conn.execute("""
                        INSERT INTO provider_reports
                        (provider_id, uptime_seconds, cpu_usage, memory_usage, service_stats, reported_at)
                        VALUES ($1, $2, $3, $4, $5, $6)
                        ON CONFLICT (provider_id)
                        DO UPDATE SET
                            uptime_seconds = $2, cpu_usage = $3, memory_usage = $4,
                            service_stats = $5, reported_at = $6
                    """, provider_id, 0, avg_cpu, avg_memory,
                         json.dumps({"total_containers": len(containers), "total_requests": total_requests}),
                         current_time)

                logger.info(f"Enhanced report saved for provider {provider_id} with {len(containers)} containers")
                return {
                    "provider_id": provider_id,
                    "containers_reported": len(containers),
                    "reported_at": current_time.isoformat(),
                    "status": "success"
                }

        except Exception as e:
            logger.error(f"Error saving enhanced provider report for {provider_id}: {str(e)}")
            raise

    async def get_provider_containers(self, provider_id: str) -> List[Dict[str, Any]]:
        """获取Provider的所有容器信息"""
        try:
            async with self.get_connection() as conn:
                containers = await conn.fetch("""
                    SELECT * FROM provider_containers
                    WHERE provider_id = $1
                    ORDER BY last_seen DESC
                """, provider_id)

                return [dict(row) for row in containers] if containers else []

        except Exception as e:
            logger.error(f"Error getting containers for provider {provider_id}: {str(e)}")
            raise

    async def get_provider_metrics(self, provider_id: str, time_range_hours: int = 1) -> List[Dict[str, Any]]:
        """获取Provider的性能指标历史数据"""
        try:
            cutoff_time = datetime.now() - timedelta(hours=time_range_hours)

            async with self.get_connection() as conn:
                metrics = await conn.fetch("""
                    SELECT * FROM provider_reports_history
                    WHERE provider_id = $1 AND reported_at >= $2
                    ORDER BY reported_at DESC
                """, provider_id, cutoff_time)

                return [dict(row) for row in metrics] if metrics else []

        except Exception as e:
            logger.error(f"Error getting metrics for provider {provider_id}: {str(e)}")
            raise

    async def aggregate_hourly_metrics(self) -> int:
        """聚合小时级性能指标"""
        try:
            current_hour = datetime.now().replace(minute=0, second=0, microsecond=0)
            last_hour = current_hour - timedelta(hours=1)

            async with self.get_connection() as conn:
                # 聚合上一小时的数据
                result = await conn.fetch("""
                    INSERT INTO provider_metrics_hourly (provider_id, container_id, hour,
                        avg_latency, total_requests, total_errors, error_rate, avg_cpu, avg_memory)
                    SELECT
                        provider_id,
                        container_id,
                        $1 as hour,
                        AVG(latency_avg) as avg_latency,
                        SUM(request_count) as total_requests,
                        SUM(error_count) as total_errors,
                        CASE WHEN SUM(request_count) > 0
                             THEN SUM(error_count)::FLOAT / SUM(request_count)
                             ELSE 0 END as error_rate,
                        AVG(cpu_percent) as avg_cpu,
                        AVG(memory_mb) as avg_memory
                    FROM provider_reports_history
                    WHERE reported_at >= $2 AND reported_at < $1
                    GROUP BY provider_id, container_id
                    ON CONFLICT (provider_id, container_id, hour) DO NOTHING
                    RETURNING *
                """, last_hour, last_hour - timedelta(hours=1))

                count = len(result) if result else 0
                logger.info(f"Aggregated {count} hourly metrics for hour {last_hour}")
                return count

        except Exception as e:
            logger.error(f"Error aggregating hourly metrics: {str(e)}")
            raise

    async def cleanup_old_reports(self, days_to_keep: int = 30) -> int:
        """清理旧的历史报告数据"""
        try:
            cutoff_date = datetime.now() - timedelta(days=days_to_keep)

            async with self.get_connection() as conn:
                result = await conn.execute("""
                    DELETE FROM provider_reports_history
                    WHERE reported_at < $1
                """, cutoff_date)

                # 解析受影响的行数
                rows_deleted = int(result.split()[-1]) if result else 0
                logger.info(f"Cleaned up {rows_deleted} old reports older than {cutoff_date}")
                return rows_deleted

        except Exception as e:
            logger.error(f"Error cleaning up old reports: {str(e)}")
            raise

    async def get_provider_info(self, provider_id: str) -> Optional[Dict[str, Any]]:
        """获取Provider Service的详细信息"""
        try:
            async with self.get_connection() as conn:
                # 获取服务注册信息
                service = await conn.fetchrow("""
                    SELECT p.*, r.uptime_seconds, r.cpu_usage, r.memory_usage,
                           r.service_stats, r.reported_at as last_report
                    FROM registered_providers p
                    LEFT JOIN provider_reports r ON p.provider_id = r.provider_id
                    WHERE p.provider_id = $1
                """, provider_id)

                if not service:
                    return None

                return {
                    "provider_id": service["provider_id"],
                    "provider_name": service["provider_name"],
                    "internal_ip": service["internal_ip"],
                    "port": service["port"],
                    "provider_description": service["provider_description"],
                    "capabilities": json.loads(service["capabilities"]) if service["capabilities"] else None,
                    "models": json.loads(service["models"]) if service["models"] else None,
                    "registered_at": service["registered_at"].isoformat(),
                    "last_seen": service["last_seen"].isoformat(),
                    "status": service["status"],
                    "confirmed": service["confirmed"],
                    "confirmed_at": service["confirmed_at"].isoformat() if service["confirmed_at"] else None,
                    "uptime_seconds": service["uptime_seconds"],
                    "cpu_usage": service["cpu_usage"],
                    "memory_usage": service["memory_usage"],
                    "service_stats": json.loads(service["service_stats"]) if service["service_stats"] else None,
                    "last_report": service["last_report"].isoformat() if service["last_report"] else None
                }

        except Exception as e:
            logger.error(f"Error getting provider info for {provider_id}: {str(e)}")
            return None

    async def list_all_providers(self) -> List[Dict[str, Any]]:
        """列出所有Provider Services"""
        try:
            async with self.get_connection() as conn:
                services = await conn.fetch("""
                    SELECT p.*, r.uptime_seconds, r.service_stats, r.reported_at as last_report
                    FROM registered_providers p
                    LEFT JOIN provider_reports r ON p.provider_id = r.provider_id
                    ORDER BY p.registered_at DESC
                """)

                result = []
                for service in services:
                    result.append({
                        "provider_id": service["provider_id"],
                        "provider_name": service["provider_name"],
                        "internal_ip": service["internal_ip"],
                        "port": service["port"],
                        "provider_description": service["provider_description"],
                        "capabilities": json.loads(service["capabilities"]) if service["capabilities"] else None,
                        "models": json.loads(service["models"]) if service["models"] else None,
                        "status": service["status"],
                        "confirmed": service["confirmed"],
                        "last_seen": service["last_seen"].isoformat(),
                        "uptime_seconds": service["uptime_seconds"],
                        "service_stats": json.loads(service["service_stats"]) if service["service_stats"] else None,
                        "last_report": service["last_report"].isoformat() if service["last_report"] else None
                    })

                return result

        except Exception as e:
            logger.error(f"Error listing provider services: {str(e)}")
            return []

    async def get_provider_dashboard_data(self) -> List[Dict[str, Any]]:
        """获取Provider仪表板数据"""
        try:
            async with self.get_connection() as conn:
                # 获取所有provider及其最新状态
                providers = await conn.fetch("""
                    SELECT
                        p.*,
                        pr.cpu_usage,
                        pr.memory_usage,
                        pr.service_stats,
                        pr.reported_at as last_report_time,
                        COUNT(DISTINCT pc.container_id) as container_count,
                        COUNT(DISTINCT CASE WHEN pc.status = 'active' THEN pc.container_id END) as active_containers
                    FROM registered_providers p
                    LEFT JOIN provider_reports pr ON p.provider_id = pr.provider_id
                    LEFT JOIN provider_containers pc ON p.provider_id = pc.provider_id
                    GROUP BY p.provider_id, pr.cpu_usage, pr.memory_usage, pr.service_stats, pr.reported_at
                    ORDER BY p.provider_name
                """)

                result = []
                for provider in providers:
                    # 获取累计总数从provider_containers表
                    cumulative_stats = await conn.fetchrow("""
                        SELECT
                            COALESCE(SUM(total_requests), 0) as cumulative_total_requests,
                            COALESCE(SUM(total_errors), 0) as cumulative_total_errors
                        FROM provider_containers
                        WHERE provider_id = $1
                    """, provider['provider_id'])

                    # 获取最近1小时的指标用于速率计算
                    recent_metrics = await conn.fetchrow("""
                        SELECT
                            COALESCE(SUM(request_count), 0) as recent_requests,
                            COALESCE(SUM(error_count), 0) as recent_errors,
                            COALESCE(AVG(latency_avg), 0) as avg_latency,
                            COALESCE(AVG(latency_p95), 0) as p95_latency,
                            COALESCE(AVG(latency_p99), 0) as p99_latency,
                            COALESCE(AVG(cpu_percent), 0) as avg_cpu,
                            COALESCE(AVG(memory_mb), 0) as avg_memory
                        FROM provider_reports_history
                        WHERE provider_id = $1 AND reported_at >= NOW() - INTERVAL '1 hour'
                    """, provider['provider_id'])

                    # 获取所有时间的平均延迟
                    all_time_latency = await conn.fetchrow("""
                        SELECT
                            COALESCE(AVG(latency_avg), 0) as all_time_avg_latency
                        FROM provider_reports_history
                        WHERE provider_id = $1
                    """, provider['provider_id'])

                    # 合并指标 - 确保转换为Python类型
                    metrics = {
                        'cumulative_total_requests': int(cumulative_stats['cumulative_total_requests']) if cumulative_stats else 0,
                        'cumulative_total_errors': int(cumulative_stats['cumulative_total_errors']) if cumulative_stats else 0,
                        'total_requests': int(recent_metrics['recent_requests']) if recent_metrics else 0,
                        'total_errors': int(recent_metrics['recent_errors']) if recent_metrics else 0,
                        'avg_latency': float(recent_metrics['avg_latency']) if recent_metrics else 0.0,
                        'all_time_avg_latency': float(all_time_latency['all_time_avg_latency']) if all_time_latency else 0.0,
                        'p95_latency': float(recent_metrics['p95_latency']) if recent_metrics else 0.0,
                        'p99_latency': float(recent_metrics['p99_latency']) if recent_metrics else 0.0,
                        'avg_cpu': float(recent_metrics['avg_cpu']) if recent_metrics else 0.0,
                        'avg_memory': float(recent_metrics['avg_memory']) if recent_metrics else 0.0
                    }

                    # 计算健康分数
                    health_score = await self._calculate_health_score(
                        provider['provider_id'],
                        metrics['total_errors'],
                        metrics['total_requests'],
                        metrics['avg_latency']
                    )

                    # 获取活跃警报
                    alerts = await self._get_provider_alerts(provider['provider_id'])

                    provider_data = dict(provider)
                    provider_data['health_score'] = health_score
                    provider_data['metrics'] = metrics
                    provider_data['alerts'] = alerts
                    result.append(provider_data)

                return result

        except Exception as e:
            logger.error(f"Error getting provider dashboard data: {e}")
            raise

    async def get_provider_detailed_status(self, provider_id: str) -> Dict[str, Any]:
        """获取Provider详细状态"""
        try:
            async with self.get_connection() as conn:
                # 获取provider基本信息
                provider = await conn.fetchrow("""
                    SELECT * FROM registered_providers WHERE provider_id = $1
                """, provider_id)

                if not provider:
                    return None

                # 获取所有容器详细信息
                containers = await conn.fetch("""
                    SELECT
                        c.*,
                        h.latency_avg,
                        h.latency_p95,
                        h.latency_p99,
                        h.cpu_percent,
                        h.memory_mb,
                        h.gpu_percent,
                        h.gpu_memory_mb,
                        h.state,
                        h.queue_size,
                        h.active_requests,
                        h.capacity
                    FROM provider_containers c
                    LEFT JOIN LATERAL (
                        SELECT * FROM provider_reports_history
                        WHERE container_id = c.container_id
                        ORDER BY reported_at DESC
                        LIMIT 1
                    ) h ON true
                    WHERE c.provider_id = $1
                """, provider_id)

                # 获取24小时趋势
                trend = await conn.fetchrow("""
                    SELECT
                        COUNT(*) as data_points,
                        AVG(success_rate) as avg_success_rate,
                        CASE
                            WHEN AVG(success_rate) > LAG(AVG(success_rate), 1) OVER (ORDER BY DATE_TRUNC('hour', reported_at))
                            THEN 'improving'
                            WHEN AVG(success_rate) < LAG(AVG(success_rate), 1) OVER (ORDER BY DATE_TRUNC('hour', reported_at))
                            THEN 'degrading'
                            ELSE 'stable'
                        END as trend
                    FROM provider_reports_history
                    WHERE provider_id = $1 AND reported_at >= NOW() - INTERVAL '24 hours'
                    GROUP BY DATE_TRUNC('hour', reported_at)
                    ORDER BY DATE_TRUNC('hour', reported_at) DESC
                    LIMIT 1
                """, provider_id)

                return {
                    'provider': dict(provider),
                    'containers': [dict(c) for c in containers],
                    'performance_trend': trend['trend'] if trend else 'unknown',
                    'detailed_metrics': await self._get_detailed_metrics(provider_id)
                }

        except Exception as e:
            logger.error(f"Error getting provider detailed status: {e}")
            raise

    async def get_system_health_overview(self) -> Dict[str, Any]:
        """获取系统健康概览"""
        try:
            async with self.get_connection() as conn:
                # 系统级统计
                stats = await conn.fetchrow("""
                    SELECT
                        COUNT(DISTINCT p.provider_id) as total_providers,
                        COUNT(DISTINCT CASE WHEN p.status = 'active' THEN p.provider_id END) as active_providers,
                        COUNT(DISTINCT c.container_id) as total_containers,
                        COUNT(DISTINCT CASE WHEN c.status = 'active' THEN c.container_id END) as active_containers
                    FROM registered_providers p
                    LEFT JOIN provider_containers c ON p.provider_id = c.provider_id
                """)

                # 24小时指标
                metrics_24h = await conn.fetchrow("""
                    SELECT
                        COALESCE(SUM(request_count), 0) as total_requests,
                        COALESCE(SUM(error_count), 0) as total_errors,
                        COALESCE(AVG(latency_avg), 0) as avg_latency,
                        COALESCE(AVG(success_rate), 0) as avg_success_rate
                    FROM provider_reports_history
                    WHERE reported_at >= NOW() - INTERVAL '24 hours'
                """)

                # 确定系统健康状态
                system_health = self._determine_system_health(
                    stats['active_providers'] if stats else 0,
                    stats['total_providers'] if stats else 0,
                    metrics_24h['avg_success_rate'] if metrics_24h else 0
                )

                return {
                    'overall_health': system_health,
                    'statistics': dict(stats) if stats else {},
                    'metrics_24h': dict(metrics_24h) if metrics_24h else {},
                    'timestamp': datetime.now().isoformat()
                }

        except Exception as e:
            logger.error(f"Error getting system health overview: {e}")
            raise

    async def get_provider_timeseries_metrics(self, provider_id: str, metric_name: str,
                                             time_range: str = "1h", interval: str = "5m") -> List[Dict[str, Any]]:
        """获取Provider时序指标数据"""
        try:
            # Log input parameters for debugging
            logger.info(f"Getting timeseries metrics - provider: {provider_id}, metric: {metric_name}, range: {time_range}, interval: {interval}")

            # 时间范围映射
            time_ranges = {
                "1h": "1 hour",
                "6h": "6 hours",
                "24h": "24 hours",
                "7d": "7 days"
            }

            # 间隔映射 - PostgreSQL DATE_TRUNC expects specific interval types
            intervals = {
                "1m": "minute",    # Changed from "1 minute" to just "minute"
                "5m": "minute",    # 5 minute intervals still use 'minute' truncation
                "1h": "hour",      # Changed from "1 hour" to just "hour"
                "1d": "day"        # Changed from "1 day" to just "day"
            }

            time_clause = time_ranges.get(time_range, "1 hour")
            interval_clause = intervals.get(interval, "minute")

            # 指标字段映射
            metric_fields = {
                "requests": "request_count",
                "errors": "error_count",
                "latency": "latency_avg",
                "cpu": "cpu_percent",
                "memory": "memory_mb"
            }

            field = metric_fields.get(metric_name, "request_count")

            logger.info(f"Query params - time_clause: '{time_clause}', interval_clause: '{interval_clause}', field: '{field}'")

            async with self.get_connection() as conn:
                # Build the SQL query safely
                # DATE_TRUNC expects format like 'hour', 'minute', 'day', not '1 hour', '5 minutes'
                sql = f"""
                    SELECT
                        DATE_TRUNC('{interval_clause}', reported_at) as timestamp,
                        container_id,
                        AVG({field}) as value
                    FROM provider_reports_history
                    WHERE provider_id = $1
                    AND reported_at >= NOW() - INTERVAL '{time_clause}'
                    GROUP BY DATE_TRUNC('{interval_clause}', reported_at), container_id
                    ORDER BY timestamp DESC
                """

                logger.debug(f"Executing SQL: {sql}")
                logger.debug(f"With parameter: {provider_id}")

                data = await conn.fetch(sql, provider_id)

                result = [dict(row) for row in data]
                logger.info(f"Timeseries query returned {len(result)} rows")
                return result

        except Exception as e:
            logger.error(f"Error getting timeseries metrics: {e}")
            logger.error(f"Parameters were: provider_id={provider_id}, metric_name={metric_name}, time_range={time_range}, interval={interval}")
            raise

    async def get_realtime_statistics(self) -> Dict[str, Any]:
        """获取实时统计数据"""
        try:
            async with self.get_connection() as conn:
                # 最近5分钟的数据
                recent_stats = await conn.fetchrow("""
                    SELECT
                        COUNT(DISTINCT provider_id) as active_providers,
                        COUNT(DISTINCT container_id) as active_containers,
                        SUM(request_count) as total_requests,
                        SUM(error_count) as total_errors,
                        AVG(latency_avg) as avg_latency,
                        SUM(active_requests) as total_active_requests,
                        SUM(queue_size) as total_queued_requests
                    FROM provider_reports_history
                    WHERE reported_at >= NOW() - INTERVAL '5 minutes'
                """)

                # 计算每秒请求率
                if recent_stats and recent_stats['total_requests']:
                    rps = recent_stats['total_requests'] / 300.0  # 5 minutes = 300 seconds
                    eps = recent_stats['total_errors'] / 300.0 if recent_stats['total_errors'] else 0
                else:
                    rps = 0
                    eps = 0

                # 获取趋势（对比前5分钟）
                prev_stats = await conn.fetchrow("""
                    SELECT
                        SUM(request_count) as total_requests
                    FROM provider_reports_history
                    WHERE reported_at >= NOW() - INTERVAL '10 minutes'
                    AND reported_at < NOW() - INTERVAL '5 minutes'
                """)

                if prev_stats and prev_stats['total_requests'] and recent_stats and recent_stats['total_requests']:
                    if recent_stats['total_requests'] > prev_stats['total_requests'] * 1.1:
                        trending = "increasing"
                    elif recent_stats['total_requests'] < prev_stats['total_requests'] * 0.9:
                        trending = "decreasing"
                    else:
                        trending = "stable"
                else:
                    trending = "stable"

                return {
                    'requests_per_second': rps,
                    'errors_per_second': eps,
                    'avg_latency_ms': recent_stats['avg_latency'] if recent_stats else 0,
                    'active_requests': recent_stats['total_active_requests'] if recent_stats else 0,
                    'queued_requests': recent_stats['total_queued_requests'] if recent_stats else 0,
                    'active_providers': recent_stats['active_providers'] if recent_stats else 0,
                    'active_containers': recent_stats['active_containers'] if recent_stats else 0,
                    'trending': trending,
                    'timestamp': datetime.now().isoformat()
                }

        except Exception as e:
            logger.error(f"Error getting realtime statistics: {e}")
            raise

    async def get_resource_utilization_summary(self) -> Dict[str, Any]:
        """获取资源利用率摘要"""
        try:
            async with self.get_connection() as conn:
                # 按provider聚合资源使用
                resources = await conn.fetch("""
                    SELECT
                        p.provider_id,
                        p.provider_name,
                        COALESCE(AVG(h.cpu_percent), 0) as avg_cpu,
                        COALESCE(SUM(h.memory_mb), 0) as total_memory,
                        COALESCE(AVG(h.gpu_percent), 0) as avg_gpu,
                        COALESCE(SUM(h.gpu_memory_mb), 0) as total_gpu_memory,
                        COUNT(DISTINCT h.container_id) as container_count
                    FROM registered_providers p
                    LEFT JOIN provider_reports_history h ON p.provider_id = h.provider_id
                    WHERE h.reported_at >= NOW() - INTERVAL '1 hour'
                    GROUP BY p.provider_id, p.provider_name
                    ORDER BY total_memory DESC
                """)

                # 计算总体资源使用
                total_cpu = sum(r['avg_cpu'] for r in resources if r['avg_cpu'])
                total_memory_gb = sum(r['total_memory'] for r in resources if r['total_memory']) / 1024
                total_gpu_memory_gb = sum(r['total_gpu_memory'] for r in resources if r['total_gpu_memory']) / 1024

                return {
                    'providers': [dict(r) for r in resources],
                    'total_cpu_cores_used': total_cpu / 100,  # 转换为核心数
                    'total_memory_gb_used': total_memory_gb,
                    'total_gpu_memory_gb_used': total_gpu_memory_gb,
                    'timestamp': datetime.now().isoformat()
                }

        except Exception as e:
            logger.error(f"Error getting resource utilization: {e}")
            raise

    async def get_all_containers_with_performance(self) -> List[Dict[str, Any]]:
        """获取所有容器及其性能数据"""
        try:
            async with self.get_connection() as conn:
                containers = await conn.fetch("""
                    SELECT
                        c.*,
                        p.provider_name,
                        h.request_count,
                        h.error_count,
                        h.latency_avg,
                        h.latency_p95,
                        h.cpu_percent,
                        h.memory_mb,
                        h.state,
                        h.capacity,
                        CASE
                            WHEN h.error_count > 0 AND h.request_count > 0
                            THEN 1.0 - (h.error_count::FLOAT / h.request_count)
                            ELSE 1.0
                        END as success_rate
                    FROM provider_containers c
                    JOIN registered_providers p ON c.provider_id = p.provider_id
                    LEFT JOIN LATERAL (
                        SELECT * FROM provider_reports_history
                        WHERE container_id = c.container_id
                        ORDER BY reported_at DESC
                        LIMIT 1
                    ) h ON true
                    ORDER BY h.request_count DESC NULLS LAST
                """)

                return [dict(c) for c in containers]

        except Exception as e:
            logger.error(f"Error getting all containers with performance: {e}")
            raise

    # 辅助方法
    async def _calculate_health_score(self, provider_id: str, errors: int, requests: int, latency: float) -> float:
        """计算健康分数"""
        score = 100.0

        # 错误率影响 (最多扣40分)
        if requests > 0:
            error_rate = errors / requests
            score -= min(40, error_rate * 400)

        # 延迟影响 (最多扣30分)
        if latency > 1000:  # > 1秒
            score -= 30
        elif latency > 500:  # > 500ms
            score -= 20
        elif latency > 200:  # > 200ms
            score -= 10

        # 离线惩罚
        try:
            async with self.get_connection() as conn:
                last_seen = await conn.fetchval("""
                    SELECT last_seen FROM registered_providers WHERE provider_id = $1
                """, provider_id)

                if last_seen:
                    minutes_ago = (datetime.now() - last_seen).total_seconds() / 60
                    if minutes_ago > 5:
                        score -= min(30, minutes_ago * 2)
        except:
            pass

        return max(0, score)

    def _determine_system_health(self, active_providers: int, total_providers: int, avg_success_rate: float) -> str:
        """确定系统健康状态"""
        if total_providers == 0:
            return "unknown"

        availability = active_providers / total_providers

        if availability >= 0.9 and avg_success_rate >= 0.95:
            return "healthy"
        elif availability >= 0.7 and avg_success_rate >= 0.9:
            return "degraded"
        else:
            return "critical"

    async def _get_provider_alerts(self, provider_id: str) -> List[Dict[str, Any]]:
        """获取provider的活跃警报"""
        alerts = []

        try:
            async with self.get_connection() as conn:
                # 检查离线
                provider = await conn.fetchrow("""
                    SELECT last_seen, status FROM registered_providers WHERE provider_id = $1
                """, provider_id)

                if provider:
                    minutes_ago = (datetime.now() - provider['last_seen']).total_seconds() / 60
                    if minutes_ago > 5:
                        alerts.append({
                            'alert_type': 'offline',
                            'severity': 'critical' if minutes_ago > 30 else 'warning',
                            'message': f'Provider offline for {int(minutes_ago)} minutes'
                        })

                # 检查高错误率
                metrics = await conn.fetchrow("""
                    SELECT
                        SUM(error_count) as errors,
                        SUM(request_count) as requests
                    FROM provider_reports_history
                    WHERE provider_id = $1 AND reported_at >= NOW() - INTERVAL '1 hour'
                """, provider_id)

                if metrics and metrics['requests'] > 0:
                    error_rate = metrics['errors'] / metrics['requests']
                    if error_rate > 0.1:
                        alerts.append({
                            'alert_type': 'high_error_rate',
                            'severity': 'critical' if error_rate > 0.2 else 'warning',
                            'message': f'High error rate: {error_rate:.1%}'
                        })
        except:
            pass

        return alerts

    async def _get_detailed_metrics(self, provider_id: str) -> Dict[str, Any]:
        """获取详细指标"""
        try:
            async with self.get_connection() as conn:
                metrics = await conn.fetchrow("""
                    SELECT
                        COUNT(*) as report_count,
                        SUM(request_count) as total_requests,
                        SUM(error_count) as total_errors,
                        AVG(latency_avg) as avg_latency,
                        MAX(latency_p99) as max_p99_latency,
                        AVG(cpu_percent) as avg_cpu,
                        AVG(memory_mb) as avg_memory
                    FROM provider_reports_history
                    WHERE provider_id = $1 AND reported_at >= NOW() - INTERVAL '24 hours'
                """, provider_id)
                return dict(metrics) if metrics else {}
        except:
            return {}

    async def get_object_services_summary(self) -> Dict[str, Any]:
        """获取Object Service状态汇总"""
        try:
            async with self.get_connection() as conn:
                total_registered = await conn.fetchval("SELECT COUNT(*) FROM registered_object_services")
                total_confirmed = await conn.fetchval("SELECT COUNT(*) FROM registered_object_services WHERE confirmed = TRUE")
                total_active = await conn.fetchval("SELECT COUNT(*) FROM registered_object_services WHERE status = 'active'")
                total_reporting = await conn.fetchval("SELECT COUNT(*) FROM object_service_reports")
                
                # 获取存储统计
                storage_stats = await conn.fetchrow("""
                    SELECT 
                        COALESCE(SUM(total_objects), 0) as total_objects,
                        COALESCE(SUM(total_users), 0) as total_users,
                        COALESCE(SUM(total_size_bytes), 0) as total_size_bytes
                    FROM object_service_reports
                """)
                
                return {
                    "registered_services": {
                        "total": total_registered,
                        "confirmed": total_confirmed,
                        "active": total_active
                    },
                    "reporting_services": total_reporting,
                    "storage_totals": {
                        "objects": storage_stats["total_objects"] if storage_stats else 0,
                        "users": storage_stats["total_users"] if storage_stats else 0,
                        "size_bytes": storage_stats["total_size_bytes"] if storage_stats else 0
                    },
                    "timestamp": datetime.now().isoformat()
                }
                
        except Exception as e:
            logger.error(f"Error getting object services summary: {str(e)}")
            raise
    
    # ===== 认证相关操作 =====
    
    async def check_user_exists(self, identifier: str) -> bool:
        """检查用户是否存在（通过用户名或邮箱）"""
        try:
            async with self.get_connection() as conn:
                # 检查用户名或邮箱
                row = await conn.fetchrow("""
                    SELECT id FROM users 
                    WHERE LOWER(username) = LOWER($1) 
                       OR (email IS NOT NULL AND LOWER(email) = LOWER($1))
                """, identifier)
                
                return row is not None
                
        except Exception as e:
            logger.error(f"Error checking user existence: {e}")
            return False
    
    async def get_user_for_login(self, identifier: str) -> Optional[Dict[str, Any]]:
        """获取用户登录信息"""
        try:
            async with self.get_connection() as conn:
                row = await conn.fetchrow("""
                    SELECT id, username, email, password_hash, 
                           failed_login_attempts, locked_until
                    FROM users 
                    WHERE LOWER(username) = LOWER($1) 
                       OR (email IS NOT NULL AND LOWER(email) = LOWER($1))
                """, identifier)
                
                if row:
                    return dict(row)
                return None
                
        except Exception as e:
            logger.error(f"Error getting user for login: {e}")
            raise
    
    async def create_user_with_password(self, identifier: str, identifier_type: str, 
                                       password_hash: str, invite_code: str, 
                                       privacy_consent: bool = False) -> Optional[Dict[str, Any]]:
        """创建新用户（带密码和邀请码）"""
        try:
            async with self.get_connection() as conn:
                # 使用事务确保原子性
                async with conn.transaction():
                    # 再次检查邀请码是否有效
                    invite_valid = await conn.fetchrow("""
                        SELECT code FROM invite_codes 
                        WHERE code = $1 AND is_active = TRUE AND used_at IS NULL
                    """, invite_code)
                    
                    if not invite_valid:
                        return None
                    
                    # 创建用户
                    privacy_consent_date = "NOW()" if privacy_consent else "NULL"
                    
                    if identifier_type == "email":
                        # 邮箱注册，自动生成用户名
                        username = identifier.split("@")[0] + "_" + invite_code[-4:]
                        new_user = await conn.fetchrow(f"""
                            INSERT INTO users (username, email, password_hash, invite_code_used, 
                                             privacy_consent_accepted, privacy_consent_date, created_at, last_seen)
                            VALUES ($1, $2, $3, $4, $5, {privacy_consent_date}, NOW(), NOW())
                            RETURNING id, username, email, created_at
                        """, username, identifier, password_hash, invite_code, privacy_consent)
                    else:
                        # 用户名注册
                        new_user = await conn.fetchrow(f"""
                            INSERT INTO users (username, password_hash, invite_code_used, 
                                             privacy_consent_accepted, privacy_consent_date, created_at, last_seen)
                            VALUES ($1, $2, $3, $4, {privacy_consent_date}, NOW(), NOW())
                            RETURNING id, username, email, created_at
                        """, identifier, password_hash, invite_code, privacy_consent)
                    
                    if new_user:
                        # 标记邀请码为已使用
                        await conn.execute("""
                            UPDATE invite_codes 
                            SET used_at = NOW(), used_by_user_id = $1
                            WHERE code = $2
                        """, new_user['id'], invite_code)
                        
                        return dict(new_user)
                    
                    return None
                    
        except Exception as e:
            logger.error(f"Error creating user with password: {e}")
            raise
    
    async def increment_failed_login_attempts(self, user_id: str) -> None:
        """增加失败登录次数"""
        try:
            async with self.get_connection() as conn:
                # 增加失败次数
                await conn.execute("""
                    UPDATE users 
                    SET failed_login_attempts = failed_login_attempts + 1,
                        locked_until = CASE 
                            WHEN failed_login_attempts >= 4 THEN NOW() + INTERVAL '15 minutes'
                            ELSE locked_until
                        END
                    WHERE id = $1
                """, user_id)
                
        except Exception as e:
            logger.error(f"Error incrementing failed login attempts: {e}")
    
    async def reset_failed_login_attempts(self, user_id: str) -> None:
        """重置失败登录次数"""
        try:
            async with self.get_connection() as conn:
                await conn.execute("""
                    UPDATE users 
                    SET failed_login_attempts = 0, locked_until = NULL
                    WHERE id = $1
                """, user_id)
                
        except Exception as e:
            logger.error(f"Error resetting failed login attempts: {e}")
    
    # ===== 会话管理相关操作 =====
    
    async def create_session(self, user_id: str, token: str, expires_at: datetime,
                           ip_address: str, user_agent: str) -> bool:
        """创建新会话"""
        try:
            async with self.get_connection() as conn:
                await conn.execute("""
                    INSERT INTO user_sessions 
                    (session_token, user_id, created_at, expires_at, last_activity, 
                     ip_address, user_agent, is_active)
                    VALUES ($1, $2, NOW(), $3, NOW(), $4, $5, TRUE)
                """, token, user_id, expires_at, ip_address, user_agent)
                
                return True
                
        except Exception as e:
            logger.error(f"Error creating session: {e}")
            return False
    
    async def get_session(self, token: str) -> Optional[Dict[str, Any]]:
        """获取会话信息"""
        try:
            async with self.get_connection() as conn:
                row = await conn.fetchrow("""
                    SELECT user_id, expires_at, is_active
                    FROM user_sessions 
                    WHERE session_token = $1 AND is_active = TRUE
                """, token)
                
                if row:
                    return dict(row)
                return None
                
        except Exception as e:
            logger.error(f"Error getting session: {e}")
            return None
    
    async def update_session_activity(self, token: str) -> bool:
        """更新会话活动时间"""
        try:
            async with self.get_connection() as conn:
                result = await conn.execute("""
                    UPDATE user_sessions 
                    SET last_activity = NOW()
                    WHERE session_token = $1 AND is_active = TRUE
                """, token)
                
                return result.endswith(" 1")
                
        except Exception as e:
            logger.error(f"Error updating session activity: {e}")
            return False
    
    async def invalidate_session(self, token: str) -> bool:
        """使会话失效"""
        try:
            async with self.get_connection() as conn:
                result = await conn.execute("""
                    UPDATE user_sessions 
                    SET is_active = FALSE
                    WHERE session_token = $1
                """, token)
                
                return result.endswith(" 1")
                
        except Exception as e:
            logger.error(f"Error invalidating session: {e}")
            return False
    
    # ===== 邀请码管理相关操作 =====
    
    async def validate_invite_code(self, code: str) -> bool:
        """验证邀请码是否有效"""
        try:
            async with self.get_connection() as conn:
                row = await conn.fetchrow("""
                    SELECT code FROM invite_codes 
                    WHERE code = $1 AND is_active = TRUE AND used_at IS NULL
                """, code)
                
                return row is not None
                
        except Exception as e:
            logger.error(f"Error validating invite code: {e}")
            return False
    
    async def check_invite_code_exists(self, code: str) -> bool:
        """检查邀请码是否已存在"""
        try:
            async with self.get_connection() as conn:
                row = await conn.fetchrow(
                    "SELECT code FROM invite_codes WHERE code = $1", 
                    code
                )
                return row is not None
                
        except Exception as e:
            logger.error(f"Error checking invite code existence: {e}")
            return True  # 安全起见，返回True避免重复
    
    async def create_invite_code(self, code: str, created_by: str, metadata: dict) -> bool:
        """创建新邀请码"""
        try:
            async with self.get_connection() as conn:
                await conn.execute("""
                    INSERT INTO invite_codes (code, created_by, created_at, is_active, metadata)
                    VALUES ($1, $2, NOW(), TRUE, $3)
                """, code, created_by, json.dumps(metadata))
                
                return True
                
        except Exception as e:
            logger.error(f"Error creating invite code: {e}")
            return False
    
    async def list_invite_codes(self, only_active: bool = False, only_unused: bool = False,
                               limit: int = 100, offset: int = 0) -> List[Dict[str, Any]]:
        """列出邀请码"""
        try:
            async with self.get_connection() as conn:
                query = """
                    SELECT ic.*, u.username as used_by_username
                    FROM invite_codes ic
                    LEFT JOIN users u ON ic.used_by_user_id = u.id
                    WHERE 1=1
                """
                
                if only_active:
                    query += " AND ic.is_active = TRUE"
                if only_unused:
                    query += " AND ic.used_at IS NULL"
                
                query += " ORDER BY ic.created_at DESC LIMIT $1 OFFSET $2"
                
                rows = await conn.fetch(query, limit, offset)
                
                return [dict(row) for row in rows]
                
        except Exception as e:
            logger.error(f"Error listing invite codes: {e}")
            return []
    
    async def get_invite_code(self, code: str) -> Optional[Dict[str, Any]]:
        """获取特定邀请码信息"""
        try:
            async with self.get_connection() as conn:
                row = await conn.fetchrow("""
                    SELECT ic.*, u.username as used_by_username
                    FROM invite_codes ic
                    LEFT JOIN users u ON ic.used_by_user_id = u.id
                    WHERE ic.code = $1
                """, code)
                
                if row:
                    return dict(row)
                return None
                
        except Exception as e:
            logger.error(f"Error getting invite code: {e}")
            return None
    
    async def deactivate_invite_code(self, code: str) -> bool:
        """停用邀请码"""
        try:
            async with self.get_connection() as conn:
                result = await conn.execute("""
                    UPDATE invite_codes 
                    SET is_active = FALSE
                    WHERE code = $1 AND used_at IS NULL
                """, code)
                
                return result.endswith(" 1")
                
        except Exception as e:
            logger.error(f"Error deactivating invite code: {e}")
            return False
    
    async def activate_invite_code(self, code: str) -> bool:
        """激活邀请码"""
        try:
            async with self.get_connection() as conn:
                result = await conn.execute("""
                    UPDATE invite_codes 
                    SET is_active = TRUE
                    WHERE code = $1 AND used_at IS NULL
                """, code)
                
                return result.endswith(" 1")
                
        except Exception as e:
            logger.error(f"Error activating invite code: {e}")
            return False
    
    async def get_invite_code_stats(self) -> Dict[str, int]:
        """获取邀请码统计"""
        try:
            async with self.get_connection() as conn:
                row = await conn.fetchrow("""
                    SELECT 
                        COUNT(*) as total,
                        COUNT(CASE WHEN is_active = TRUE AND used_at IS NULL THEN 1 END) as active,
                        COUNT(CASE WHEN used_at IS NOT NULL THEN 1 END) as used,
                        COUNT(CASE WHEN is_active = FALSE THEN 1 END) as deactivated
                    FROM invite_codes
                """)
                
                return dict(row) if row else {'total': 0, 'active': 0, 'used': 0, 'deactivated': 0}
                
        except Exception as e:
            logger.error(f"Error getting invite code stats: {e}")
            return {'total': 0, 'active': 0, 'used': 0, 'deactivated': 0}
    
    # ===== 用户管理相关操作 =====
    
    async def create_or_get_user(self, username: str) -> Dict[str, Any]:
        """创建新用户或获取已存在的用户"""
        try:
            current_time = datetime.now()
            
            async with self.get_connection() as conn:
                # 先尝试获取已存在的用户
                existing = await conn.fetchrow(
                    "SELECT * FROM users WHERE username = $1", 
                    username
                )
                
                if existing:
                    # 更新最后访问时间
                    await conn.execute(
                        "UPDATE users SET last_seen = $1 WHERE id = $2",
                        current_time, existing["id"]
                    )
                    
                    return {
                        "id": str(existing["id"]),
                        "username": existing["username"],
                        "created_at": existing["created_at"].isoformat(),
                        "last_seen": current_time.isoformat(),
                        "is_new": False
                    }
                else:
                    # 创建新用户
                    new_user = await conn.fetchrow("""
                        INSERT INTO users (username, created_at, last_seen)
                        VALUES ($1, $2, $3)
                        RETURNING id, username, created_at, last_seen
                    """, username, current_time, current_time)
                    
                    logger.info(f"New user created: {username} (ID: {new_user['id']})")
                    
                    return {
                        "id": str(new_user["id"]),
                        "username": new_user["username"],
                        "created_at": new_user["created_at"].isoformat(),
                        "last_seen": new_user["last_seen"].isoformat(),
                        "is_new": True
                    }
                    
        except Exception as e:
            logger.error(f"Error creating/getting user {username}: {str(e)}")
            raise
    
    async def get_user_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        """通过ID获取用户信息"""
        try:
            async with self.get_connection() as conn:
                row = await conn.fetchrow(
                    "SELECT * FROM users WHERE id = $1", 
                    user_id
                )
                
                if row:
                    return {
                        "id": str(row["id"]),
                        "username": row["username"],
                        "created_at": row["created_at"].isoformat(),
                        "last_seen": row["last_seen"].isoformat()
                    }
                    
                return None
                
        except Exception as e:
            logger.error(f"Error getting user by id {user_id}: {str(e)}")
            raise
    
    async def get_all_users(self, limit: int = 10000) -> List[Dict[str, Any]]:
        """获取所有用户"""
        try:
            async with self.get_connection() as conn:
                rows = await conn.fetch("""
                    SELECT * FROM users
                    ORDER BY created_at DESC
                    LIMIT $1
                """, limit)

                results = []
                for row in rows:
                    user_dict = dict(row)
                    if user_dict.get("created_at"):
                        user_dict["created_at"] = user_dict["created_at"].isoformat()
                    if user_dict.get("last_seen"):
                        user_dict["last_seen"] = user_dict["last_seen"].isoformat()
                    results.append(user_dict)

                return results

        except Exception as e:
            logger.error(f"Error getting all users: {str(e)}")
            raise

    async def get_user_by_username(self, username: str) -> Optional[Dict[str, Any]]:
        """通过用户名获取用户信息"""
        try:
            async with self.get_connection() as conn:
                row = await conn.fetchrow(
                    "SELECT * FROM users WHERE username = $1", 
                    username
                )
                
                if row:
                    return {
                        "id": str(row["id"]),
                        "username": row["username"],
                        "created_at": row["created_at"].isoformat(),
                        "last_seen": row["last_seen"].isoformat()
                    }
                    
                return None
                
        except Exception as e:
            logger.error(f"Error getting user by username {username}: {str(e)}")
            raise
    
    async def update_user_last_seen(self, user_id: str) -> bool:
        """更新用户最后访问时间"""
        try:
            current_time = datetime.now()
            
            async with self.get_connection() as conn:
                result = await conn.execute(
                    "UPDATE users SET last_seen = $1 WHERE id = $2",
                    current_time, user_id
                )
                
                return result.endswith(" 1")
                
        except Exception as e:
            logger.error(f"Error updating user last seen {user_id}: {str(e)}")
            raise
    
    async def get_all_users(self, limit: int = 100, offset: int = 0) -> List[Dict[str, Any]]:
        """获取所有用户列表"""
        try:
            async with self.get_connection() as conn:
                rows = await conn.fetch("""
                    SELECT * FROM users 
                    ORDER BY created_at DESC 
                    LIMIT $1 OFFSET $2
                """, limit, offset)
                
                return [
                    {
                        "id": str(row["id"]),
                        "username": row["username"],
                        "created_at": row["created_at"].isoformat(),
                        "last_seen": row["last_seen"].isoformat()
                    }
                    for row in rows
                ]
                
        except Exception as e:
            logger.error(f"Error getting all users: {str(e)}")
            raise
    
    async def get_users_count(self) -> int:
        """获取用户总数"""
        try:
            async with self.get_connection() as conn:
                count = await conn.fetchval("SELECT COUNT(*) FROM users")
                return count or 0
                
        except Exception as e:
            logger.error(f"Error getting users count: {str(e)}")
            raise
    
    # ===== Token使用跟踪相关操作 =====
    
    async def save_token_usage(self, task_id: str, worker_id: str, provider: str, model: str,
                              input_tokens: int, output_tokens: int, success: bool = True,
                              key_used: str = None, user_id: str = None, request_type: str = None,
                              response_time_ms: float = None, error_message: str = None,
                              metadata: Dict[str, Any] = None) -> Dict[str, Any]:
        """保存Token使用记录"""
        try:
            async with self.get_connection() as conn:
                row = await conn.fetchrow("""
                    INSERT INTO token_usage 
                    (task_id, worker_id, provider, model, input_tokens, output_tokens,
                     success, key_used, user_id, request_type, response_time_ms,
                     error_message, metadata)
                    VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13)
                    RETURNING id, timestamp, total_tokens
                """, task_id, worker_id, provider, model, input_tokens, output_tokens,
                     success, key_used, user_id, request_type, response_time_ms,
                     error_message, json.dumps(metadata) if metadata else None)
                
                logger.info(f"Token usage saved: task={task_id}, total={row['total_tokens']} tokens")
                
                return {
                    "id": row["id"],
                    "task_id": task_id,
                    "timestamp": row["timestamp"].isoformat(),
                    "total_tokens": row["total_tokens"],
                    "success": success
                }
                
        except Exception as e:
            logger.error(f"Error saving token usage for task {task_id}: {str(e)}")
            raise
    
    async def get_token_usage_by_task(self, task_id: str) -> Optional[Dict[str, Any]]:
        """获取特定任务的Token使用记录"""
        try:
            async with self.get_connection() as conn:
                row = await conn.fetchrow("""
                    SELECT * FROM token_usage WHERE task_id = $1
                """, task_id)
                
                if row:
                    row_dict = dict(row)
                    if row_dict.get("metadata"):
                        row_dict["metadata"] = json.loads(row_dict["metadata"])
                    if row_dict.get("timestamp"):
                        row_dict["timestamp"] = row_dict["timestamp"].isoformat()
                    return row_dict
                    
                return None
                
        except Exception as e:
            logger.error(f"Error getting token usage for task {task_id}: {str(e)}")
            raise
    
    async def get_token_usage_by_user(self, user_id: str, limit: int = 100, 
                                     offset: int = 0) -> List[Dict[str, Any]]:
        """获取用户的Token使用记录"""
        try:
            async with self.get_connection() as conn:
                rows = await conn.fetch("""
                    SELECT * FROM token_usage 
                    WHERE user_id = $1
                    ORDER BY timestamp DESC
                    LIMIT $2 OFFSET $3
                """, user_id, limit, offset)
                
                results = []
                for row in rows:
                    row_dict = dict(row)
                    if row_dict.get("metadata"):
                        row_dict["metadata"] = json.loads(row_dict["metadata"])
                    if row_dict.get("timestamp"):
                        row_dict["timestamp"] = row_dict["timestamp"].isoformat()
                    results.append(row_dict)
                
                return results
                
        except Exception as e:
            logger.error(f"Error getting token usage for user {user_id}: {str(e)}")
            raise
    
    async def get_token_usage_summary(self, user_id: str = None, 
                                     start_date: datetime = None,
                                     end_date: datetime = None) -> Dict[str, Any]:
        """获取Token使用汇总统计"""
        try:
            async with self.get_connection() as conn:
                # 构建查询条件
                conditions = []
                params = []
                param_count = 0
                
                if user_id:
                    param_count += 1
                    conditions.append(f"user_id = ${param_count}")
                    params.append(user_id)
                
                if start_date:
                    param_count += 1
                    conditions.append(f"timestamp >= ${param_count}")
                    params.append(start_date)
                
                if end_date:
                    param_count += 1
                    conditions.append(f"timestamp <= ${param_count}")
                    params.append(end_date)
                
                where_clause = " WHERE " + " AND ".join(conditions) if conditions else ""
                
                # 获取汇总统计
                query = f"""
                    SELECT 
                        COUNT(*) as total_requests,
                        SUM(input_tokens) as total_input_tokens,
                        SUM(output_tokens) as total_output_tokens,
                        SUM(total_tokens) as total_tokens,
                        AVG(total_tokens) as avg_tokens_per_request,
                        COUNT(DISTINCT user_id) as unique_users,
                        COUNT(DISTINCT task_id) as unique_tasks,
                        COUNT(CASE WHEN success = TRUE THEN 1 END) as successful_requests,
                        COUNT(CASE WHEN success = FALSE THEN 1 END) as failed_requests,
                        AVG(response_time_ms) as avg_response_time_ms,
                        MIN(timestamp) as first_request,
                        MAX(timestamp) as last_request
                    FROM token_usage
                    {where_clause}
                """
                
                row = await conn.fetchrow(query, *params)
                
                # 按provider和model分组统计
                provider_query = f"""
                    SELECT 
                        provider,
                        model,
                        COUNT(*) as request_count,
                        SUM(total_tokens) as total_tokens
                    FROM token_usage
                    {where_clause}
                    GROUP BY provider, model
                    ORDER BY total_tokens DESC
                """
                
                provider_rows = await conn.fetch(provider_query, *params)
                
                return {
                    "summary": {
                        "total_requests": row["total_requests"] or 0,
                        "total_input_tokens": row["total_input_tokens"] or 0,
                        "total_output_tokens": row["total_output_tokens"] or 0,
                        "total_tokens": row["total_tokens"] or 0,
                        "avg_tokens_per_request": float(row["avg_tokens_per_request"] or 0),
                        "unique_users": row["unique_users"] or 0,
                        "unique_tasks": row["unique_tasks"] or 0,
                        "successful_requests": row["successful_requests"] or 0,
                        "failed_requests": row["failed_requests"] or 0,
                        "avg_response_time_ms": float(row["avg_response_time_ms"] or 0),
                        "first_request": row["first_request"].isoformat() if row["first_request"] else None,
                        "last_request": row["last_request"].isoformat() if row["last_request"] else None
                    },
                    "by_provider": [
                        {
                            "provider": p["provider"],
                            "model": p["model"],
                            "request_count": p["request_count"],
                            "total_tokens": p["total_tokens"]
                        }
                        for p in provider_rows
                    ]
                }
                
        except Exception as e:
            logger.error(f"Error getting token usage summary: {str(e)}")
            raise
    
    async def get_token_usage_by_date_range(self, start_date: datetime, end_date: datetime,
                                           user_id: str = None, provider: str = None,
                                           limit: int = 1000) -> List[Dict[str, Any]]:
        """获取指定时间范围内的Token使用记录"""
        try:
            async with self.get_connection() as conn:
                # 构建查询条件
                conditions = ["timestamp >= $1", "timestamp <= $2"]
                params = [start_date, end_date]
                param_count = 2
                
                if user_id:
                    param_count += 1
                    conditions.append(f"user_id = ${param_count}")
                    params.append(user_id)
                
                if provider:
                    param_count += 1
                    conditions.append(f"provider = ${param_count}")
                    params.append(provider)
                
                param_count += 1
                params.append(limit)
                
                where_clause = " WHERE " + " AND ".join(conditions)
                
                rows = await conn.fetch(f"""
                    SELECT * FROM token_usage
                    {where_clause}
                    ORDER BY timestamp DESC
                    LIMIT ${param_count}
                """, *params)
                
                results = []
                for row in rows:
                    row_dict = dict(row)
                    if row_dict.get("metadata"):
                        row_dict["metadata"] = json.loads(row_dict["metadata"])
                    if row_dict.get("timestamp"):
                        row_dict["timestamp"] = row_dict["timestamp"].isoformat()
                    results.append(row_dict)
                
                return results
                
        except Exception as e:
            logger.error(f"Error getting token usage by date range: {str(e)}")
            raise
    
    async def delete_old_token_usage(self, days_to_keep: int = 90) -> int:
        """删除旧的Token使用记录"""
        try:
            cutoff_date = datetime.now() - timedelta(days=days_to_keep)
            
            async with self.get_connection() as conn:
                result = await conn.execute("""
                    DELETE FROM token_usage
                    WHERE timestamp < $1
                """, cutoff_date)
                
                deleted_count = int(result.split()[-1])
                logger.info(f"Deleted {deleted_count} old token usage records older than {cutoff_date}")
                
                return deleted_count
                
        except Exception as e:
            logger.error(f"Error deleting old token usage records: {str(e)}")
            raise

    # ==================== Broadcast Methods ====================

    async def create_broadcast(self, broadcast_data: Dict[str, Any]) -> Dict[str, Any]:
        """创建新广播"""
        try:
            async with self.get_connection() as conn:
                row = await conn.fetchrow("""
                    INSERT INTO broadcasts (
                        broadcast_id, title, content, priority, status,
                        target_audience, target_ids, created_by, created_at,
                        scheduled_at, expires_at, metadata
                    ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
                    RETURNING *
                """,
                    broadcast_data["broadcast_id"],
                    broadcast_data["title"],
                    broadcast_data["content"],
                    broadcast_data.get("priority", "normal"),
                    broadcast_data.get("status", "draft"),
                    broadcast_data.get("target_audience", "all"),
                    broadcast_data.get("target_ids", []),
                    broadcast_data["created_by"],
                    datetime.now(),
                    broadcast_data.get("scheduled_at"),
                    broadcast_data.get("expires_at"),
                    json.dumps(broadcast_data.get("metadata", {}))
                )

                result = dict(row)
                if result.get("metadata"):
                    result["metadata"] = json.loads(result["metadata"])
                for key in ["created_at", "scheduled_at", "expires_at"]:
                    if result.get(key):
                        result[key] = result[key].isoformat()

                logger.info(f"Created broadcast {result['broadcast_id']}")
                return result

        except Exception as e:
            logger.error(f"Error creating broadcast: {str(e)}")
            raise

    async def get_broadcast(self, broadcast_id: str) -> Optional[Dict[str, Any]]:
        """获取单个广播"""
        try:
            async with self.get_connection() as conn:
                row = await conn.fetchrow("""
                    SELECT * FROM broadcasts WHERE broadcast_id = $1
                """, broadcast_id)

                if not row:
                    return None

                result = dict(row)
                if result.get("metadata"):
                    result["metadata"] = json.loads(result["metadata"])
                for key in ["created_at", "scheduled_at", "expires_at"]:
                    if result.get(key):
                        result[key] = result[key].isoformat()

                return result

        except Exception as e:
            logger.error(f"Error getting broadcast {broadcast_id}: {str(e)}")
            raise

    async def get_broadcasts(self, status: Optional[str] = None,
                           target_audience: Optional[str] = None,
                           limit: int = 100) -> List[Dict[str, Any]]:
        """获取广播列表"""
        try:
            async with self.get_connection() as conn:
                conditions = []
                params = []
                param_count = 0

                if status:
                    param_count += 1
                    conditions.append(f"status = ${param_count}")
                    params.append(status)

                if target_audience:
                    param_count += 1
                    conditions.append(f"target_audience = ${param_count}")
                    params.append(target_audience)

                where_clause = " WHERE " + " AND ".join(conditions) if conditions else ""
                param_count += 1
                params.append(limit)

                rows = await conn.fetch(f"""
                    SELECT * FROM broadcasts
                    {where_clause}
                    ORDER BY created_at DESC
                    LIMIT ${param_count}
                """, *params)

                results = []
                for row in rows:
                    result = dict(row)
                    if result.get("metadata"):
                        result["metadata"] = json.loads(result["metadata"])
                    for key in ["created_at", "scheduled_at", "expires_at"]:
                        if result.get(key):
                            result[key] = result[key].isoformat()
                    results.append(result)

                return results

        except Exception as e:
            logger.error(f"Error getting broadcasts: {str(e)}")
            raise

    async def update_broadcast(self, broadcast_id: str, update_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """更新广播"""
        try:
            async with self.get_connection() as conn:
                # 构建更新语句
                update_fields = []
                params = []
                param_count = 0

                allowed_fields = ["title", "content", "priority", "status",
                                "target_audience", "target_ids", "scheduled_at",
                                "expires_at", "metadata"]

                for field in allowed_fields:
                    if field in update_data:
                        param_count += 1
                        update_fields.append(f"{field} = ${param_count}")
                        if field == "metadata":
                            params.append(json.dumps(update_data[field]))
                        else:
                            params.append(update_data[field])

                if not update_fields:
                    return await self.get_broadcast(broadcast_id)

                param_count += 1
                params.append(broadcast_id)

                row = await conn.fetchrow(f"""
                    UPDATE broadcasts
                    SET {', '.join(update_fields)}
                    WHERE broadcast_id = ${param_count}
                    RETURNING *
                """, *params)

                if not row:
                    return None

                result = dict(row)
                if result.get("metadata"):
                    result["metadata"] = json.loads(result["metadata"])
                for key in ["created_at", "scheduled_at", "expires_at"]:
                    if result.get(key):
                        result[key] = result[key].isoformat()

                logger.info(f"Updated broadcast {broadcast_id}")
                return result

        except Exception as e:
            logger.error(f"Error updating broadcast {broadcast_id}: {str(e)}")
            raise

    async def delete_broadcast(self, broadcast_id: str) -> bool:
        """删除广播"""
        try:
            async with self.get_connection() as conn:
                result = await conn.execute("""
                    DELETE FROM broadcasts WHERE broadcast_id = $1
                """, broadcast_id)

                deleted = result.split()[-1] != "0"
                if deleted:
                    logger.info(f"Deleted broadcast {broadcast_id}")
                return deleted

        except Exception as e:
            logger.error(f"Error deleting broadcast {broadcast_id}: {str(e)}")
            raise

    async def record_broadcast_delivery(self, delivery_data: Dict[str, Any]) -> Dict[str, Any]:
        """记录广播投递"""
        try:
            async with self.get_connection() as conn:
                row = await conn.fetchrow("""
                    INSERT INTO broadcast_deliveries (
                        delivery_id, broadcast_id, recipient_id, recipient_type,
                        delivered_at, status
                    ) VALUES ($1, $2, $3, $4, $5, $6)
                    ON CONFLICT (delivery_id) DO UPDATE
                    SET status = EXCLUDED.status,
                        delivered_at = EXCLUDED.delivered_at
                    RETURNING *
                """,
                    delivery_data["delivery_id"],
                    delivery_data["broadcast_id"],
                    delivery_data["recipient_id"],
                    delivery_data["recipient_type"],
                    datetime.now(),
                    delivery_data.get("status", "delivered")
                )

                # 更新广播的投递计数
                await conn.execute("""
                    UPDATE broadcasts
                    SET delivered_count = delivered_count + 1
                    WHERE broadcast_id = $1
                """, delivery_data["broadcast_id"])

                result = dict(row)
                for key in ["delivered_at", "read_at"]:
                    if result.get(key):
                        result[key] = result[key].isoformat()

                return result

        except Exception as e:
            logger.error(f"Error recording broadcast delivery: {str(e)}")
            raise

    async def mark_broadcast_read(self, broadcast_id: str, recipient_id: str) -> bool:
        """标记广播已读"""
        try:
            async with self.get_connection() as conn:
                result = await conn.execute("""
                    UPDATE broadcast_deliveries
                    SET status = 'read', read_at = $1
                    WHERE broadcast_id = $2 AND recipient_id = $3 AND status != 'read'
                """, datetime.now(), broadcast_id, recipient_id)

                if result.split()[-1] != "0":
                    # 更新广播的已读计数
                    await conn.execute("""
                        UPDATE broadcasts
                        SET read_count = read_count + 1
                        WHERE broadcast_id = $1
                    """, broadcast_id)

                    logger.info(f"Marked broadcast {broadcast_id} as read by {recipient_id}")
                    return True

                return False

        except Exception as e:
            logger.error(f"Error marking broadcast as read: {str(e)}")
            raise

    async def get_user_broadcasts(self, user_id: str, status: Optional[str] = None) -> List[Dict[str, Any]]:
        """获取用户的广播"""
        try:
            async with self.get_connection() as conn:
                status_condition = "AND d.status = $2" if status else ""
                params = [user_id]
                if status:
                    params.append(status)

                rows = await conn.fetch(f"""
                    SELECT b.*, d.status as delivery_status, d.delivered_at, d.read_at
                    FROM broadcasts b
                    JOIN broadcast_deliveries d ON b.broadcast_id = d.broadcast_id
                    WHERE d.recipient_id = $1
                    AND d.recipient_type = 'user'
                    AND b.status = 'active'
                    AND (b.expires_at IS NULL OR b.expires_at > NOW())
                    {status_condition}
                    ORDER BY b.priority = 'urgent' DESC,
                             b.priority = 'high' DESC,
                             b.created_at DESC
                """, *params)

                results = []
                for row in rows:
                    result = dict(row)
                    if result.get("metadata"):
                        result["metadata"] = json.loads(result["metadata"])
                    for key in ["created_at", "scheduled_at", "expires_at", "delivered_at", "read_at"]:
                        if result.get(key):
                            result[key] = result[key].isoformat()
                    results.append(result)

                return results

        except Exception as e:
            logger.error(f"Error getting user broadcasts: {str(e)}")
            raise

    async def get_broadcast_stats(self, broadcast_id: str) -> Dict[str, Any]:
        """获取广播统计信息"""
        try:
            async with self.get_connection() as conn:
                # 获取基本统计
                broadcast = await self.get_broadcast(broadcast_id)
                if not broadcast:
                    return None

                # 获取投递详情
                delivery_stats = await conn.fetchrow("""
                    SELECT
                        COUNT(*) as total_deliveries,
                        COUNT(CASE WHEN status = 'delivered' THEN 1 END) as delivered,
                        COUNT(CASE WHEN status = 'read' THEN 1 END) as read,
                        COUNT(CASE WHEN status = 'failed' THEN 1 END) as failed
                    FROM broadcast_deliveries
                    WHERE broadcast_id = $1
                """, broadcast_id)

                return {
                    "broadcast": broadcast,
                    "statistics": {
                        "total_deliveries": delivery_stats["total_deliveries"],
                        "delivered": delivery_stats["delivered"],
                        "read": delivery_stats["read"],
                        "failed": delivery_stats["failed"],
                        "read_rate": (delivery_stats["read"] / delivery_stats["total_deliveries"] * 100)
                                    if delivery_stats["total_deliveries"] > 0 else 0
                    }
                }

        except Exception as e:
            logger.error(f"Error getting broadcast stats: {str(e)}")
            raise

    # ==================== 对话反馈相关方法 ====================

    async def save_feedback(self, user_id: str, conversation_id: str, rating: int,
                           feedback_type: Optional[str] = None,
                           feedback_text: Optional[str] = None,
                           metadata: Optional[dict] = None) -> dict:
        """
        保存或更新用户反馈
        如果已存在则更新，否则创建新反馈
        """
        try:
            async with self.get_connection() as conn:
                # 尝试插入或更新
                result = await conn.fetchrow("""
                    INSERT INTO conversation_feedback
                    (conversation_id, user_id, rating, feedback_type, feedback_text, metadata)
                    VALUES ($1, $2, $3, $4, $5, $6)
                    ON CONFLICT (conversation_id, user_id)
                    DO UPDATE SET
                        rating = EXCLUDED.rating,
                        feedback_type = EXCLUDED.feedback_type,
                        feedback_text = EXCLUDED.feedback_text,
                        metadata = EXCLUDED.metadata,
                        updated_at = NOW()
                    RETURNING id, created_at, updated_at
                """, conversation_id, user_id, rating, feedback_type, feedback_text,
                    Json(metadata) if metadata else None)

                return {
                    "id": str(result["id"]),
                    "conversation_id": conversation_id,
                    "user_id": user_id,
                    "rating": rating,
                    "feedback_type": feedback_type,
                    "feedback_text": feedback_text,
                    "metadata": metadata,
                    "created_at": result["created_at"],
                    "updated_at": result["updated_at"]
                }

        except Exception as e:
            logger.error(f"Error saving feedback: {str(e)}")
            raise

    async def get_user_feedbacks(self, user_id: str, limit: int = 20, offset: int = 0) -> dict:
        """
        获取用户的反馈历史
        """
        try:
            async with self.get_connection() as conn:
                # 获取总数
                total = await conn.fetchval("""
                    SELECT COUNT(*) FROM conversation_feedback
                    WHERE user_id = $1
                """, user_id)

                # 获取反馈列表
                rows = await conn.fetch("""
                    SELECT
                        id, conversation_id, user_id, rating,
                        feedback_type, feedback_text, metadata,
                        created_at, updated_at
                    FROM conversation_feedback
                    WHERE user_id = $1
                    ORDER BY created_at DESC
                    LIMIT $2 OFFSET $3
                """, user_id, limit, offset)

                feedbacks = []
                for row in rows:
                    feedbacks.append({
                        "id": str(row["id"]),
                        "conversation_id": str(row["conversation_id"]),
                        "user_id": str(row["user_id"]),
                        "rating": row["rating"],
                        "feedback_type": row["feedback_type"],
                        "feedback_text": row["feedback_text"],
                        "metadata": dict(row["metadata"]) if row["metadata"] else None,
                        "created_at": row["created_at"],
                        "updated_at": row["updated_at"]
                    })

                return {
                    "feedbacks": feedbacks,
                    "total": total,
                    "limit": limit,
                    "offset": offset,
                    "has_more": (offset + limit) < total
                }

        except Exception as e:
            logger.error(f"Error getting user feedbacks: {str(e)}")
            raise

    async def get_feedback_by_conversation(self, user_id: str, conversation_id: str) -> Optional[dict]:
        """
        获取特定对话的反馈
        """
        try:
            async with self.get_connection() as conn:
                row = await conn.fetchrow("""
                    SELECT
                        id, conversation_id, user_id, rating,
                        feedback_type, feedback_text, metadata,
                        created_at, updated_at
                    FROM conversation_feedback
                    WHERE user_id = $1 AND conversation_id = $2
                """, user_id, conversation_id)

                if row:
                    return {
                        "id": str(row["id"]),
                        "conversation_id": str(row["conversation_id"]),
                        "user_id": str(row["user_id"]),
                        "rating": row["rating"],
                        "feedback_type": row["feedback_type"],
                        "feedback_text": row["feedback_text"],
                        "metadata": dict(row["metadata"]) if row["metadata"] else None,
                        "created_at": row["created_at"],
                        "updated_at": row["updated_at"]
                    }
                return None

        except Exception as e:
            logger.error(f"Error getting feedback by conversation: {str(e)}")
            raise

    async def get_feedback_stats(self, user_id: str) -> dict:
        """
        获取用户反馈统计信息
        """
        try:
            async with self.get_connection() as conn:
                # 获取统计数据
                stats = await conn.fetchrow("""
                    SELECT
                        COUNT(*) as total_feedbacks,
                        AVG(rating)::numeric(3,2) as average_rating,
                        MAX(created_at) as last_feedback_date
                    FROM conversation_feedback
                    WHERE user_id = $1
                """, user_id)

                # 获取评分分布
                rating_dist = await conn.fetch("""
                    SELECT rating, COUNT(*) as count
                    FROM conversation_feedback
                    WHERE user_id = $1
                    GROUP BY rating
                    ORDER BY rating
                """, user_id)

                # 获取反馈类型分布
                type_dist = await conn.fetch("""
                    SELECT feedback_type, COUNT(*) as count
                    FROM conversation_feedback
                    WHERE user_id = $1 AND feedback_type IS NOT NULL
                    GROUP BY feedback_type
                    ORDER BY count DESC
                """, user_id)

                return {
                    "user_id": user_id,
                    "total_feedbacks": stats["total_feedbacks"] or 0,
                    "average_rating": float(stats["average_rating"]) if stats["average_rating"] else None,
                    "rating_distribution": {str(r["rating"]): r["count"] for r in rating_dist},
                    "feedback_types": {r["feedback_type"]: r["count"] for r in type_dist},
                    "last_feedback_date": stats["last_feedback_date"]
                }

        except Exception as e:
            logger.error(f"Error getting feedback stats: {str(e)}")
            raise

    async def delete_feedback(self, user_id: str, feedback_id: str) -> bool:
        """
        删除用户的反馈
        """
        try:
            async with self.get_connection() as conn:
                result = await conn.execute("""
                    DELETE FROM conversation_feedback
                    WHERE id = $1 AND user_id = $2
                """, feedback_id, user_id)

                return result.split()[-1] != "0"

        except Exception as e:
            logger.error(f"Error deleting feedback: {str(e)}")
            raise


# 创建全局异步数据库管理器实例
async_db_manager = AsyncDatabaseManager() 