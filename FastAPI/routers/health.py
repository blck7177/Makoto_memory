from datetime import datetime
from fastapi import APIRouter, HTTPException
from typing import Dict, Any, Optional, List
import os
import psycopg2
import psycopg2.extras

try:
    # Relative imports for when used as a package
    from ..tasks.monitoring_tasks import get_latest_health_check, get_health_check_history
except ImportError:
    # Absolute imports for direct execution
    import sys
    import os
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from tasks.monitoring_tasks import get_latest_health_check, get_health_check_history

router = APIRouter(tags=["health"])

@router.get("/health")
async def health_check():
    """Basic health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "message": "Health check API is running"
    }


@router.get("/health/databases")
async def get_database_health():
    """
    Get the latest database health check results
    
    Returns:
        Dict containing latest health check results for all databases
    """
    try:
        health_data = get_latest_health_check()
        
        if health_data is None:
            raise HTTPException(
                status_code=503,
                detail="No health check data available. Health checks may not be running yet."
            )
        
        return {
            "status": "success",
            "data": health_data,
            "message": "Latest database health check results retrieved successfully"
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve health check data: {str(e)}"
        )


@router.get("/health/databases/schema")
async def get_database_schema_and_sample_data():
    """
    Get database schema and first 2 rows of data from both databases
    
    Returns:
        Dict containing schema information and sample data for both databases
    """
    try:
        result = {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "databases": {}
        }
        
        # Database configurations (using same connection method as monitoring_tasks)
        # Note: postgres-vector removed, only conversation_db remains
        databases = {
            "conversation_db": {
                "host": os.getenv("POSTGRES_CONVERSATION_HOST", "postgres-conversation"),
                "port": 5432,
                "database": "conversation_db", 
                "user": "postgres",
                "tables": ["conversations"]
            }
        }
        
        # Add MongoDB check
        mongodb_info = {
            "connection_status": "disconnected",
            "collections": {},
            "task_stats": {}
        }
        
        try:
            from pymongo import MongoClient
            
            mongodb_host = os.getenv("MONGODB_HOST", "mongodb")
            mongodb_port = int(os.getenv("MONGODB_PORT", 27017))
            mongodb_database = os.getenv("MONGODB_DATABASE", "memory_db")
            
            # Connect to MongoDB
            client = MongoClient(
                host=mongodb_host,
                port=mongodb_port,
                serverSelectionTimeoutMS=5000,
                connectTimeoutMS=5000
            )
            
            # Test connection
            client.admin.command('ping')
            mongodb_info["connection_status"] = "connected"
            
            # Get database
            db = client[mongodb_database]
            
            # Get collections info
            collections = db.list_collection_names()
            for collection_name in collections:
                if collection_name.endswith('_tasks'):
                    collection = db[collection_name]
                    
                    # Get sample documents
                    sample_docs = list(collection.find().limit(2))
                    for doc in sample_docs:
                        if '_id' in doc:
                            doc['_id'] = str(doc['_id'])
                    
                    mongodb_info["collections"][collection_name] = {
                        "document_count": collection.count_documents({}),
                        "sample_data": sample_docs,
                        "indexes": [idx['name'] for idx in collection.list_indexes()]
                    }
            
            # Get overall task statistics
            total_pending = sum(
                db[col].count_documents({"status.state": "pending"})
                for col in collections if col.endswith('_tasks')
            )
            total_completed = sum(
                db[col].count_documents({"status.state": "completed"})
                for col in collections if col.endswith('_tasks')
            )
            total_failed = sum(
                db[col].count_documents({"status.state": "failed"})
                for col in collections if col.endswith('_tasks')
            )
            
            mongodb_info["task_stats"] = {
                "pending": total_pending,
                "completed": total_completed,
                "failed": total_failed,
                "total": total_pending + total_completed + total_failed
            }
            
            client.close()
            
        except Exception as e:
            error_msg = str(e) if str(e) else f"{type(e).__name__}: Unknown error"
            mongodb_info["connection_status"] = "failed"
            mongodb_info["error"] = error_msg
        
        result["databases"]["mongodb"] = mongodb_info
        
        for db_name, config in databases.items():
            try:
                # Connect to database using the same method as monitoring_tasks
                # Note: We don't pass password parameter when it's empty, just like the working health check
                conn = psycopg2.connect(
                    host=config["host"],
                    port=config["port"],
                    database=config["database"],
                    user=config["user"],
                    connect_timeout=5
                )
                
                db_info = {
                    "connection_status": "connected",
                    "tables": {}
                }
                
                with conn.cursor() as cursor:
                    for table_name in config["tables"]:
                        table_info = {
                            "exists": False,
                            "schema": [],
                            "sample_data": [],
                            "row_count": 0
                        }
                        
                        # Check if table exists
                        cursor.execute("""
                            SELECT EXISTS (
                                SELECT FROM information_schema.tables 
                                WHERE table_name = %s
                            );
                        """, (table_name,))
                        
                        result_row = cursor.fetchone()
                        table_exists = result_row[0] if result_row else False
                        table_info["exists"] = table_exists
                        
                        if table_exists:
                            # Get table schema
                            cursor.execute("""
                                SELECT 
                                    column_name,
                                    data_type,
                                    is_nullable,
                                    column_default
                                FROM information_schema.columns 
                                WHERE table_name = %s 
                                ORDER BY ordinal_position;
                            """, (table_name,))
                            
                            schema_rows = cursor.fetchall()
                            table_info["schema"] = [
                                {
                                    "column_name": row[0],
                                    "data_type": row[1],
                                    "is_nullable": row[2],
                                    "column_default": row[3]
                                }
                                for row in schema_rows
                            ]
                            
                            # Get row count
                            cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
                            count_result = cursor.fetchone()
                            table_info["row_count"] = count_result[0] if count_result else 0
                            
                            # Get first 2 rows of data
                            cursor.execute(f"SELECT * FROM {table_name} LIMIT 2")
                            sample_rows = cursor.fetchall()
                            
                            # Get column names for building dictionaries
                            column_names = [desc[0] for desc in cursor.description]
                            table_info["sample_data"] = [
                                dict(zip(column_names, row)) for row in sample_rows
                            ]
                        
                        db_info["tables"][table_name] = table_info
                
                conn.close()
                result["databases"][db_name] = db_info
                
            except Exception as e:
                error_msg = str(e) if str(e) else f"{type(e).__name__}: Unknown error"
                result["databases"][db_name] = {
                    "connection_status": "failed",
                    "error": error_msg,
                    "tables": {}
                }
        
        return result
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve database schema: {str(e)}"
        )


@router.get("/health/databases/history")
async def get_database_health_history(hours: int = 24):
    """
    Get database health check history
    
    Args:
        hours (int): Number of hours to look back (default: 24)
        
    Returns:
        List of historical health check results
    """
    try:
        if hours < 1 or hours > 168:  # Max 1 week
            raise HTTPException(
                status_code=400,
                detail="Hours parameter must be between 1 and 168 (1 week)"
            )
        
        history_data = get_health_check_history(hours)
        
        return {
            "status": "success",
            "data": history_data,
            "count": len(history_data),
            "hours_requested": hours,
            "message": f"Health check history for the last {hours} hours retrieved successfully"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve health check history: {str(e)}"
        )


@router.get("/health/databases/summary")
async def get_database_health_summary():
    """
    Get a summary of database health status
    
    Returns:
        Dict containing summary of current database health
    """
    try:
        health_data = get_latest_health_check()
        
        if health_data is None:
            raise HTTPException(
                status_code=503,
                detail="No health check data available"
            )
        
        services = health_data.get("services", {})
        
        summary = {
            "overall_healthy": health_data.get("overall_healthy", False),
            "last_check": health_data.get("timestamp"),
            "services_count": len(services),
            "healthy_services": sum(1 for svc in services.values() if svc.get("healthy", False)),
            "unhealthy_services": sum(1 for svc in services.values() if not svc.get("healthy", False)),
            "services_status": {
                name: {
                    "healthy": svc.get("healthy", False),
                    "response_time": svc.get("response_time"),
                    "error": svc.get("error")
                }
                for name, svc in services.items()
            }
        }
        
        return {
            "status": "success",
            "data": summary,
            "message": "Database health summary retrieved successfully"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve health check summary: {str(e)}"
        )

@router.get("/")
async def root():
    """Root endpoint with API information"""
    return {
        "message": "Memory Pipeline API",
        "version": "1.0.0",
        "endpoints": {
            "qdrant_data": "/docs#/Qdrant",
            "sql_data": "/docs#/SQL",
            "log_streaming": "/ws/logs",
            "latest_log_info": "/logs/latest"
        },
        "documentation": "/docs"
    } 