import logging
import os
import sys
import asyncio
from contextlib import asynccontextmanager
from datetime import datetime
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Add parent directory to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

# Import routers
from .routers import health, conversation, database, user_statistics, task_monitoring, logs, search, profile, hot_reload, agent_query
# Import MongoDB and Podcast API
from .podcast_api import router as podcast_router
from .mongodb_manager import mongodb_manager
# Import Service Management API
from .service_management_routes import router as service_router
# Import broker client
from utils.broker_client import create_broker_client_from_env, is_broker_registration_enabled, is_broker_reporting_enabled, get_broker_reporting_interval

# Simple settings
class Settings:
    API_TITLE = "Memory Health Check API"
    API_DESCRIPTION = "Database health monitoring API"
    API_VERSION = "1.0.0"
    HOST = "0.0.0.0"
    PORT = 8000
    LOG_LEVEL = "INFO"
    LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    CORS_ORIGINS = ["*"]

settings = Settings()

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL),
    format=settings.LOG_FORMAT
)
logger = logging.getLogger(__name__)

# Global variable to store the background task
health_report_task = None
container_start_time = datetime.now()

async def periodic_health_reporter():
    """Background task to send periodic health reports to broker"""
    if not is_broker_reporting_enabled():
        logger.info("Broker reporting is disabled")
        return
    
    interval = get_broker_reporting_interval()
    logger.info(f"Starting periodic health reporter with interval: {interval} seconds")
    
    try:
        broker_client = create_broker_client_from_env()
    except Exception as e:
        logger.error(f"Failed to create broker client: {e}")
        return
    
    while True:
        try:
            # Calculate uptime
            uptime_seconds = int((datetime.now() - container_start_time).total_seconds())
            
            # Get user count from database (simplified - you may need to adjust based on your DB setup)
            user_count = 0
            try:
                from database.sql_model import ConversationModel
                conversation_model = ConversationModel()
                stats = conversation_model.get_user_conversation_statistics()
                user_count = stats.get('total_users', 0)
            except Exception as e:
                logger.warning(f"Failed to get user count: {e}")
            
            # Prepare database stats
            database_stats = {
                "conversation_database": 0,
                "vector_database": {},
                "qdrant_database": 0
            }
            
            # Try to get actual database stats
            try:
                # Get conversation database count
                from database.sql_model import ConversationModel
                conversation_model = ConversationModel()
                all_conversations = conversation_model.get_all_conversations()
                database_stats["conversation_database"] = len(all_conversations) if all_conversations else 0
                
                # Get vector database stats (placeholder - adjust based on your implementation)
                database_stats["vector_database"] = {
                    "subnodes": 0,
                    "schemas": 0,
                    "embeddings": 0
                }
                
                # Get Qdrant stats (placeholder - adjust based on your implementation)
                try:
                    from qdrant_client import QdrantClient
                    qdrant_client = QdrantClient(host="qdrant", port=6333, timeout=5.0)
                    collections = qdrant_client.get_collections()
                    database_stats["qdrant_database"] = len(collections.collections)
                except:
                    pass
                    
            except Exception as e:
                logger.warning(f"Failed to get database stats: {e}")
            
            # Send the report
            success, response_data, error_msg = broker_client.send_report(
                uptime_seconds=uptime_seconds,
                user_count=user_count,
                database_stats=database_stats
            )
            
            if success:
                logger.info(f"✅ Health report sent successfully. Status: {response_data.get('status', 'unknown')}")
            else:
                logger.error(f"❌ Failed to send health report: {error_msg}")
            
            # Wait for the next interval
            await asyncio.sleep(interval)
            
        except Exception as e:
            logger.error(f"Error in periodic health reporter: {e}")
            await asyncio.sleep(interval)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifecycle"""
    # Startup
    global health_report_task
    
    # Initialize MongoDB connection
    logger.info("Initializing MongoDB connection...")
    try:
        connected = await mongodb_manager.connect()
        if connected:
            logger.info("MongoDB connected successfully")
        else:
            logger.error("Failed to connect to MongoDB - podcast API will not be available")
    except Exception as e:
        logger.error(f"Error connecting to MongoDB: {e}")
    
    # Start health reporter if enabled
    if is_broker_reporting_enabled():
        logger.info("Starting periodic health reporter background task")
        health_report_task = asyncio.create_task(periodic_health_reporter())
    
    yield
    
    # Shutdown
    # Disconnect from MongoDB
    logger.info("Disconnecting from MongoDB...")
    await mongodb_manager.disconnect()
    
    # Cancel health reporter task
    if health_report_task and not health_report_task.done():
        logger.info("Cancelling periodic health reporter task")
        health_report_task.cancel()
        try:
            await health_report_task
        except asyncio.CancelledError:
            pass

# Create FastAPI application
app = FastAPI(
    title=settings.API_TITLE,
    description=settings.API_DESCRIPTION,
    version=settings.API_VERSION,
    lifespan=lifespan
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(health.router)
app.include_router(conversation.router)
app.include_router(database.router)
app.include_router(user_statistics.router)
app.include_router(task_monitoring.router)
app.include_router(logs.router)
app.include_router(search.router)
app.include_router(profile.router)
app.include_router(hot_reload.router)
app.include_router(agent_query.router)
app.include_router(podcast_router)
app.include_router(service_router)

@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "Memory Health Check API",
        "version": settings.API_VERSION,
        "health_endpoints": [
            "/health",
            "/health/databases", 
            "/health/databases/summary",
            "/health/databases/history"
        ],
        "conversation_endpoints": [
            "/conversation/add",
            "/conversation/task/{task_id}",
            "/conversation/health"
        ],
        "database_endpoints": [
            "/database/users",
            "/database/extract/{database_type}",
            "/database/info",
            "/database/clear/{database_type}"
        ],
        "user_statistics_endpoints": [
            "/user-statistics/",
            "/user-statistics/history",
            "/user-statistics/summary",
            "/user-statistics/health"
        ],
        "task_monitoring_endpoints": [
            "/task-monitoring/",
            "/task-monitoring/summary",
            "/task-monitoring/workers",
            "/task-monitoring/tasks/active",
            "/task-monitoring/tasks/scheduled",
            "/task-monitoring/tasks/registered",
            "/task-monitoring/queues",
            "/task-monitoring/beat",
            "/task-monitoring/history",
            "/task-monitoring/health"
        ],
        "logs_endpoints": [
            "/logs/health",
            "/logs/memory-processing",
            "/logs/memory-processing/{user_id}",
            "/logs/search/centroids-gate/{search_id}",
            "/logs/search/nodes/{search_id}",
            "/logs/search/query-based"
        ],
        "search_endpoints": [
            "/search/centroids-gate",
            "/search/nodes",
            "/search/entities",
            "/search/topics",
            "/search/schemas",
            "/search/task/{task_id}",
            "/search/health"
        ],
        "profile_endpoints": [
            "/profile/generate",
            "/profile/generate/async",
            "/profile/retrieve",
            "/profile/status/{task_id}",
            "/profile/health"
        ],
        "hot_reload_endpoints": [
            "/hot-reload/pull/{user_id}",
            "/hot-reload/force-update/{user_id}",
            "/hot-reload/logs/{user_id}",
            "/hot-reload/status/{user_id}",
            "/hot-reload/clear/{user_id}"
        ]
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=settings.HOST, port=settings.PORT) 