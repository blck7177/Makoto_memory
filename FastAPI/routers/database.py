from datetime import datetime
from fastapi import APIRouter, HTTPException, Query
from typing import Dict, Any, Optional, List, Union
import os
import logging
import psycopg2
import psycopg2.extras

try:
    # Relative imports for when used as a package
    from ...database import ConversationModel, QdrantLocalClient, QdrantModel
except ImportError:
    # Absolute imports for direct execution
    import sys
    sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from database import ConversationModel, QdrantLocalClient, QdrantModel

# Configure logging
logger = logging.getLogger(__name__)

router = APIRouter(tags=["database"], prefix="/database")

@router.get("/users")
async def get_all_users():
    """
    Get all unique users across all databases
    
    Returns:
        Dict containing all unique users from conversation and qdrant databases
        Note: Vector database (pgvector) has been deprecated and removed
    """
    try:
        result = {
            "users": [],
            "sources": {
                "conversation": [],
                "vector": [],
                "qdrant": []
            },
            "timestamp": datetime.now().isoformat()
        }
        
        all_users = set()
        
        # Get users from conversation database
        try:
            conversation_model = ConversationModel()
            with conversation_model._get_connection() as conn:
                with conn.cursor() as cursor:
                    cursor.execute("SELECT DISTINCT user_id FROM conversations WHERE user_id IS NOT NULL")
                    conversation_users = [str(row[0]) for row in cursor.fetchall()]
                    result["sources"]["conversation"] = conversation_users
                    all_users.update(conversation_users)
        except Exception as e:
            logger.warning(f"Failed to get users from conversation database: {e}")
            result["sources"]["conversation"] = []
        
        # Vector database has been removed (pgvector deprecated)
        result["sources"]["vector"] = []
        
        # Get users from qdrant database (collection names)
        try:
            qdrant_client = QdrantLocalClient(
                host=os.getenv("QDRANT_HOST", "qdrant"),
                port=int(os.getenv("QDRANT_GRPC_PORT", "6334"))
            )
            qdrant = qdrant_client.get_client()
            collections = qdrant.get_collections()
            qdrant_users = [col.name for col in collections.collections]
            result["sources"]["qdrant"] = qdrant_users
            all_users.update(qdrant_users)
        except Exception as e:
            logger.warning(f"Failed to get users from qdrant database: {e}")
            result["sources"]["qdrant"] = []
        
        # Convert to sorted list
        result["users"] = sorted(list(all_users))
        result["total_users"] = len(result["users"])
        
        return result
        
    except Exception as e:
        logger.error(f"Failed to get all users: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get all users: {str(e)}"
        )

@router.get("/extract/{database_type}")
async def extract_all_data(
    database_type: str,
    limit: Optional[int] = Query(None, description="Limit number of records (optional, default: all)"),
    user_id: Optional[str] = Query(None, description="User ID (required for qdrant and mongodb)"),
    table: Optional[str] = Query(None, description="Table name for vector database (schemas, topics, or subnodes)")
):
    """
    Extract all data from the specified database using existing model classes
    
    Args:
        database_type (str): Database type - 'conversation', 'vector', 'qdrant', or 'mongodb'
        limit (Optional[int]): Limit number of records (optional)
        user_id (Optional[str]): User ID (required for qdrant collections and mongodb)
        table (Optional[str]): Table name for vector database (schemas, topics, or subnodes)
        
    Returns:
        Dict containing data from the specified database/table
    """
    database_type = database_type.lower()
    
    # Validate database type
    if database_type not in ['conversation', 'vector', 'qdrant', 'mongodb']:
        raise HTTPException(
            status_code=400,
            detail="Invalid database type. Must be 'conversation', 'vector', 'qdrant', or 'mongodb'"
        )
    
    # Validate user_id for qdrant and mongodb
    if database_type in ['qdrant', 'mongodb'] and not user_id:
        raise HTTPException(
            status_code=400,
            detail=f"user_id parameter is required for {database_type} database"
        )
    
    try:
        if database_type == 'conversation':
            return await _extract_conversation_data_using_model(limit)
        elif database_type == 'vector':
            # Vector database has been removed - pgvector functionality migrated to Qdrant
            raise HTTPException(
                status_code=410, 
                detail="Vector database (pgvector) has been removed. Please use 'qdrant' for vector operations."
            )
        elif database_type == 'qdrant':
            return await _extract_qdrant_data_using_model(user_id, limit)
        elif database_type == 'mongodb':
            return await _extract_mongodb_data(user_id, limit)
            
    except Exception as e:
        logger.error(f"Failed to extract data from {database_type} database: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to extract data from {database_type} database: {str(e)}"
        )

async def _extract_conversation_data_using_model(limit: Optional[int] = None) -> Dict[str, Any]:
    """Extract all data from conversation database using ConversationModel"""
    try:
        # Initialize ConversationModel
        model = ConversationModel()
        
        result = {
            "database_type": "conversation",
            "timestamp": datetime.now().isoformat(),
            "data": [],
            "metadata": {}
        }
        
        # Get total count using direct SQL
        with model._get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute("SELECT COUNT(*) FROM conversations")
                total_count = cursor.fetchone()[0]
        
        # Get all conversations (or limited)
        query = "SELECT * FROM conversations ORDER BY timestamp DESC"
        if limit:
            query += f" LIMIT {limit}"
        
        with model._get_connection() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                cursor.execute(query)
                conversations = cursor.fetchall()
                
                # Convert to list and serialize timestamps
                for conv in conversations:
                    conv_dict = dict(conv)
                    if conv_dict.get('timestamp'):
                        conv_dict['timestamp'] = conv_dict['timestamp'].isoformat()
                    # Convert UUID objects to strings
                    for key in ['id', 'user_id']:
                        if conv_dict.get(key):
                            conv_dict[key] = str(conv_dict[key])
                    result["data"].append(conv_dict)
        
        result["metadata"] = {
            "total_records": total_count,
            "returned_records": len(result["data"]),
            "table_name": "conversations",  # ConversationModel doesn't have table_name attribute
            "database": model.database,
            "host": model.host,
            "limit_applied": limit is not None,
            "limit_value": limit
        }
        
        return result
        
    except Exception as e:
        logger.error(f"Error extracting conversation data: {e}")
        raise

async def _extract_vector_data_using_model(limit: Optional[int] = None, table: Optional[str] = None) -> Dict[str, Any]:
    """Extract data from vector database using SubnodeModel, TopicModel, or SchemaModel"""
    try:
        result = {
            "database_type": "vector",
            "timestamp": datetime.now().isoformat(),
            "data": {},
            "metadata": {}
        }
        
        # Import all necessary models
        try:
            from ...database import CentroidsModel
        except ImportError:
            from database import CentroidsModel
        
        # Configuration for each table/model (pgvector models removed)
        all_models_config = [
            {
                "name": "centroids",
                "model_class": CentroidsModel,
                "extract_method": None  # Will use direct SQL query
            }
        ]
        
        # Validate table parameter
        if table:
            valid_tables = ["centroids"]
            if table not in valid_tables:
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid table name. Must be one of: {', '.join(valid_tables)}"
                )
            # Filter to only the requested table
            models_config = [config for config in all_models_config if config["name"] == table]
        else:
            # Extract all tables
            models_config = all_models_config
        
        total_records = 0
        tables_info = {}
        
        for config in models_config:
            table_name = config["name"]
            model_class = config["model_class"]
            
            try:
                model = model_class()
                
                # Get data based on table type
                if table_name == "centroids":
                    # Handle centroids table extraction
                    conn = psycopg2.connect(
                        host=model.host,
                        port=model.port,
                        database=model.database,
                        user=model.user,
                        connect_timeout=5
                    )
                    
                    # Get total count
                    with conn.cursor() as cursor:
                        cursor.execute(f"SELECT COUNT(*) FROM {model.table_name}")
                        count_result = cursor.fetchone()
                        table_count = count_result[0] if count_result else 0
                    
                    # Get data with RealDictCursor
                    with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cursor:
                        if limit:
                            cursor.execute(
                                f"SELECT * FROM {model.table_name} ORDER BY created_at DESC LIMIT %s",
                                (limit,)
                            )
                        else:
                            cursor.execute(f"SELECT * FROM {model.table_name} ORDER BY created_at DESC")
                        
                        rows = cursor.fetchall()
                        # Convert to list of dicts and handle UUID serialization
                        table_data = []
                        for row in rows:
                            row_dict = dict(row)
                            # Convert UUID and datetime objects to strings
                            for key, value in row_dict.items():
                                if hasattr(value, 'isoformat'):  # datetime
                                    row_dict[key] = value.isoformat()
                                elif hasattr(value, 'hex'):  # UUID
                                    row_dict[key] = str(value)
                                elif isinstance(value, dict):  # JSONB algorithm_config
                                    row_dict[key] = value  # Keep as dict for JSON serialization
                            table_data.append(row_dict)
                    
                    conn.close()
                    
                else:
                    # No other table types supported (pgvector tables removed)
                    table_data = []
                    table_count = 0
                
                result["data"][table_name] = table_data
                tables_info[table_name] = {
                    "total_count": table_count,
                    "returned_count": len(table_data),
                    "limited": limit is not None and table_count > limit
                }
                total_records += len(table_data)
                
            except Exception as e:
                logger.error(f"Error extracting data from {table_name}: {e}")
                result["data"][table_name] = []
                tables_info[table_name] = {
                    "error": str(e),
                    "total_count": 0,
                    "returned_count": 0
                }
        
        # Update metadata
        result["metadata"] = {
            "total_records": total_records,
            "tables": list(result["data"].keys()),
            "tables_info": tables_info,
            "limit_applied": limit is not None,
            "limit_value": limit,
            "table_filter": table,
            "table_name": table if table else None,
            "database": "vector_db",
            "host": os.getenv("POSTGRES_VECTOR_HOST", "postgres-vector")
        }
        
        return result
        
    except Exception as e:
        logger.error(f"Error extracting vector data: {e}")
        raise

async def _extract_qdrant_data_using_model(user_id: str, limit: Optional[int] = None) -> Dict[str, Any]:
    """Extract all data from Qdrant database using QdrantModel"""
    try:
        # Initialize Qdrant client
        qdrant_client = QdrantLocalClient(
            host=os.getenv("QDRANT_HOST", "qdrant"),
            port=int(os.getenv("QDRANT_GRPC_PORT", "6334"))
        )
        
        # Initialize QdrantModel for the specific user
        # No longer need to check for OpenAI API key since we use embedding_engine
        model = QdrantModel(qdrant_client, user_id)
        
        result = {
            "database_type": "qdrant",
            "timestamp": datetime.now().isoformat(),
            "data": {},
            "metadata": {}
        }
        
        # Get collection info
        collection_info = model.get_collection_info()
        
        # Get all chunks from the user's collection
        chunks = model.list_all_chunks(limit=limit if limit else 1000)
        
        result["data"][user_id] = {
            "points": chunks,
            "collection_info": collection_info
        }
        
        result["metadata"] = {
            "user_id": user_id,
            "collection_name": user_id,
            "total_points": collection_info.get('total_chunks', 0),
            "returned_points": len(chunks),
            "limit_applied": limit is not None,
            "limit_value": limit,
            "vector_size": collection_info.get('vector_size'),
            "distance_metric": collection_info.get('distance_metric')
        }
        
        return result
        
    except Exception as e:
        logger.error(f"Error extracting qdrant data: {e}")
        raise

async def _extract_qdrant_collections_info(client: QdrantLocalClient, user_id: str, limit: Optional[int] = None) -> Dict[str, Any]:
    """Extract Qdrant collections info (fallback function)"""
    try:
        qdrant = client.get_client()
        
        result = {
            "database_type": "qdrant",
            "timestamp": datetime.now().isoformat(),
            "data": {},
            "metadata": {
                "note": "Limited extraction mode - using collection info only"
            }
        }
        
        # Get all collections
        collections = qdrant.get_collections()
        collection_names = [collection.name for collection in collections.collections]
        
        # Check if user's collection exists
        if user_id in collection_names:
            collection_info = qdrant.get_collection(user_id)
            count_info = qdrant.count(user_id)
            
            result["data"][user_id] = {
                "collection_exists": True,
                "points_count": count_info.count,
                "config": {
                    "vector_size": collection_info.config.params.vectors.size if hasattr(collection_info.config.params, 'vectors') else None,
                    "distance": collection_info.config.params.vectors.distance.name if hasattr(collection_info.config.params, 'vectors') else None
                }
            }
        else:
            result["data"][user_id] = {
                "collection_exists": False,
                "message": f"No collection found for user_id: {user_id}"
            }
        
        result["metadata"]["all_collections"] = collection_names
        result["metadata"]["total_collections"] = len(collection_names)
        
        return result
        
    except Exception as e:
        logger.error(f"Error getting qdrant collections info: {e}")
        raise

@router.get("/info")
async def get_database_info():
    """
    Get information about available databases and their structures dynamically
    """
    try:
        info = {
            "available_databases": {},
            "timestamp": datetime.now().isoformat()
        }
        
        # Get PostgreSQL databases info dynamically
        databases_config = {
            "conversation": {
                "model_class": "ConversationModel",
                "description": "Stores conversation data between users and AI",
                "host": os.getenv("POSTGRES_CONVERSATION_HOST", "postgres-conversation"),
                "port": 5432,
                "database": "conversation_db",
                "tables": ["conversations"]  # Changed to array for consistency
            }
            # Vector database removed - pgvector functionality migrated to Qdrant
        }
        
        # Get schema for PostgreSQL databases
        for db_name, config in databases_config.items():
            try:
                conn = psycopg2.connect(
                    host=config["host"],
                    port=config["port"],
                    database=config["database"],
                    user="postgres",
                    connect_timeout=5
                )
                
                all_fields = []
                table_info = {}
                total_records = 0
                distinct_users_set = set()
                
                with conn.cursor() as cursor:
                    # Process each table
                    for table_name in config["tables"]:
                        try:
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
                            fields = []
                            for row in schema_rows:
                                # Special handling for vector fields
                                if row[1] == 'USER-DEFINED':
                                    # Check if it's a vector type
                                    cursor.execute("""
                                        SELECT udt_name 
                                        FROM information_schema.columns 
                                        WHERE table_name = %s AND column_name = %s
                                    """, (table_name, row[0]))
                                    udt_result = cursor.fetchone()
                                    if udt_result and udt_result[0] == 'vector':
                                        fields.append(f"{row[0]} (VECTOR(1536)){' NOT NULL' if row[2] == 'NO' else ''}")
                                    else:
                                        fields.append(f"{row[0]} ({row[1].upper()}){' NOT NULL' if row[2] == 'NO' else ''}")
                                else:
                                    fields.append(f"{row[0]} ({row[1].upper()}){' NOT NULL' if row[2] == 'NO' else ''}")
                            
                            # Get record count for this table
                            cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
                            count_result = cursor.fetchone()
                            table_record_count = count_result[0] if count_result else 0
                            
                            # Get distinct users for this table
                            cursor.execute(f"SELECT DISTINCT user_id FROM {table_name}")
                            user_results = cursor.fetchall()
                            for user_row in user_results:
                                if user_row[0]:
                                    distinct_users_set.add(str(user_row[0]))
                            
                            # Store table-specific info
                            table_info[table_name] = {
                                "fields": fields,
                                "record_count": table_record_count
                            }
                            
                            # Add to all fields with table prefix
                            all_fields.extend([f"{table_name}.{field}" for field in fields])
                            total_records += table_record_count
                            
                        except Exception as e:
                            logger.warning(f"Error processing table {table_name}: {e}")
                            table_info[table_name] = {
                                "fields": [],
                                "record_count": 0,
                                "error": str(e)
                            }
                
                conn.close()
                
                # Build the database info
                db_info = {
                    "type": "PostgreSQL",
                    "model_class": config["model_class"],
                    "description": config["description"],
                    "connection": {
                        "host": config["host"],
                        "port": config["port"],
                        "database": config["database"]
                    },
                    "status": "available",
                    "total_records": total_records,
                    "distinct_users": len(distinct_users_set)
                }
                
                # Add table or tables info based on number of tables
                if len(config["tables"]) == 1:
                    # Single table - maintain backward compatibility
                    db_info["table"] = config["tables"][0]
                    db_info["fields"] = table_info[config["tables"][0]]["fields"]
                else:
                    # Multiple tables - new structure
                    db_info["tables"] = config["tables"]
                    db_info["tables_info"] = table_info
                    db_info["all_fields"] = all_fields
                
                info["available_databases"][db_name] = db_info
                
            except Exception as e:
                info["available_databases"][db_name] = {
                    "type": "PostgreSQL",
                    "model_class": config["model_class"],
                    "description": config["description"],
                    "status": "error",
                    "error": str(e),
                    "total_records": 0,
                    "distinct_users": 0,
                    "fields": [],
                    "tables": config["tables"]
                }
        
        # Add Qdrant info
        try:
            qdrant_client = QdrantLocalClient(
                host=os.getenv("QDRANT_HOST", "qdrant"),
                port=int(os.getenv("QDRANT_GRPC_PORT", "6334"))
            )
            qdrant = qdrant_client.get_client()
            collections = qdrant.get_collections()
            
            # Get total points across all collections
            total_points = 0
            collection_details = []
            for collection in collections.collections:
                try:
                    count_info = qdrant.count(collection.name)
                    points_count = count_info.count
                    total_points += points_count
                    collection_details.append({
                        "name": collection.name,
                        "points": points_count
                    })
                except Exception as e:
                    logger.warning(f"Could not count points in collection {collection.name}: {e}")
                    collection_details.append({
                        "name": collection.name,
                        "points": 0
                    })
            
            info["available_databases"]["qdrant"] = {
                "type": "Qdrant Vector Database",
                "model_class": "QdrantModel",
                "description": "Stores vector embeddings in per-user collections",
                "connection": {
                    "host": os.getenv("QDRANT_HOST", "qdrant"),
                    "port": int(os.getenv("QDRANT_GRPC_PORT", "6334"))
                },
                "structure": "Collections containing points with vectors and payloads",
                "total_collections": len(collections.collections),
                "total_records": total_points,
                "distinct_users": len(collections.collections),  # Each collection is a user
                "collection_names": [col.name for col in collections.collections][:10],  # First 10
                "collection_details": collection_details,
                "fields": [
                    "id (point identifier)",
                    "vector (dense vector embedding)",
                    "payload (metadata including label, type, etc.)"
                ],
                "status": "available",
                "note": "Each user_id corresponds to a separate collection"
            }
        except Exception as e:
            info["available_databases"]["qdrant"] = {
                "type": "Qdrant Vector Database",
                "model_class": "QdrantModel",
                "description": "Stores vector embeddings in collections",
                "status": "error",
                "error": str(e),
                "total_records": 0,
                "distinct_users": 0,
                "total_collections": 0,
                "collection_names": [],
                "collection_details": [],
                "fields": []
            }
        
        # Add MongoDB info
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
            
            db = client[mongodb_database]
            
            # Get collections info
            collections = db.list_collection_names()
            user_collections = [col for col in collections if col.endswith('_tasks')]
            
            # Get total documents and task statistics
            total_documents = 0
            total_pending = 0
            total_completed = 0
            total_failed = 0
            
            for collection_name in user_collections:
                collection = db[collection_name]
                total_documents += collection.count_documents({})
                total_pending += collection.count_documents({"status.state": "pending"})
                total_completed += collection.count_documents({"status.state": "completed"})
                total_failed += collection.count_documents({"status.state": "failed"})
            
            info["available_databases"]["mongodb"] = {
                "type": "MongoDB NoSQL Database",
                "model_class": "MongoDBManager",
                "description": "Stores task execution results and status",
                "connection": {
                    "host": mongodb_host,
                    "port": mongodb_port,
                    "database": mongodb_database
                },
                "total_records": total_documents,
                "distinct_users": len(user_collections),
                "total_collections": len(collections),
                "user_collections": user_collections[:10],  # First 10
                "task_stats": {
                    "pending": total_pending,
                    "completed": total_completed,
                    "failed": total_failed,
                    "total": total_documents
                },
                "fields": [
                    "service (service name)",
                    "execution_id (unique identifier)",
                    "request_data (original request)",
                    "status (state, progress, timestamps)",
                    "results (execution results)",
                    "error (error details if failed)",
                    "metadata (additional information)"
                ],
                "status": "available"
            }
            
            client.close()
            
        except Exception as e:
            info["available_databases"]["mongodb"] = {
                "type": "MongoDB NoSQL Database",
                "model_class": "MongoDBManager",
                "description": "Stores task execution results and status",
                "status": "error",
                "error": str(e),
                "total_records": 0,
                "distinct_users": 0,
                "total_collections": 0,
                "user_collections": [],
                "task_stats": {},
                "fields": []
            }
        
        # Add usage info
        info["usage"] = {
            "extract_endpoint": "/database/extract/{database_type}",
            "parameters": {
                "database_type": ["conversation", "vector", "qdrant", "mongodb"],
                "limit": "Optional integer to limit results",
                "user_id": "Required for qdrant and mongodb (specifies which collection)",
                "table": "Optional for vector database (schemas, topics, subnodes, or centroids)"
            },
            "examples": [
                "GET /database/extract/conversation?limit=10",
                "GET /database/extract/vector?limit=5",
                "GET /database/extract/mongodb?user_id=user123&limit=20", 
                "GET /database/extract/vector?table=schemas&limit=10",
                "GET /database/extract/vector?table=topics&limit=10",
                "GET /database/extract/vector?table=subnodes&limit=10",
                "GET /database/extract/vector?table=centroids&limit=10",
                "GET /database/extract/qdrant?user_id=user123&limit=20"
            ]
        }
        
        return info
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve database information: {str(e)}"
        )

@router.delete("/clear/{database_type}")
async def clear_database(
    database_type: str,
    user_id: Optional[str] = Query(None, description="User ID (required for qdrant)"),
    confirm: str = Query(..., description="Must be 'DELETE_ALL_DATA' to confirm"),
    force: bool = Query(False, description="Force delete without additional checks")
):
    """
    Clear all data from the specified database
    
    **⚠️ WARNING: This operation is irreversible and will permanently delete all data!**
    
    Args:
        database_type (str): Database type - 'conversation', 'vector', or 'qdrant'
        user_id (Optional[str]): User ID (required for qdrant collections)
        confirm (str): Must be exactly 'DELETE_ALL_DATA' to confirm the operation
        force (bool): Force delete without additional safety checks
        
    Returns:
        Dict containing confirmation of deletion and summary of deleted data
    """
    database_type = database_type.lower()
    
    # Validate database type
    if database_type not in ['conversation', 'vector', 'qdrant']:
        raise HTTPException(
            status_code=400,
            detail="Invalid database type. Must be 'conversation', 'vector', or 'qdrant'"
        )
    
    # Validate confirmation string
    if confirm != "DELETE_ALL_DATA":
        raise HTTPException(
            status_code=400,
            detail="Confirmation failed. Must provide confirm='DELETE_ALL_DATA' to proceed with deletion"
        )
    
    # Validate user_id for qdrant
    if database_type == 'qdrant' and not user_id:
        raise HTTPException(
            status_code=400,
            detail="user_id parameter is required for qdrant database"
        )
    
    try:
        if database_type == 'conversation':
            return await _clear_conversation_database(force)
        elif database_type == 'vector':
            return await _clear_vector_database(force)
        elif database_type == 'qdrant':
            return await _clear_qdrant_database(user_id, force)
            
    except Exception as e:
        logger.error(f"Failed to clear {database_type} database: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to clear {database_type} database: {str(e)}"
        )

async def _clear_conversation_database(force: bool = False) -> Dict[str, Any]:
    """Clear all data from conversation database"""
    try:
        model = ConversationModel()
        
        # Get count before deletion
        with model._get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute("SELECT COUNT(*) FROM conversations")
                total_before = cursor.fetchone()[0]
                
                if total_before == 0:
                    return {
                        "database_type": "conversation",
                        "status": "no_data",
                        "message": "No data found to delete",
                        "deleted_records": 0,
                        "timestamp": datetime.now().isoformat()
                    }
                
                # Safety check - require force for large datasets
                if total_before > 1000 and not force:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Database contains {total_before} records. Add force=true to proceed with deletion."
                    )
                
                # Perform deletion
                cursor.execute("DELETE FROM conversations")
                deleted_count = cursor.rowcount
                conn.commit()
                
                logger.warning(f"CONVERSATION DATABASE CLEARED: {deleted_count} records deleted")
                
                return {
                    "database_type": "conversation",
                    "status": "cleared",
                    "message": f"Successfully deleted all data from conversation database",
                    "deleted_records": deleted_count,
                    "total_before": total_before,
                    "timestamp": datetime.now().isoformat()
                }
                
    except Exception as e:
        logger.error(f"Error clearing conversation database: {e}")
        raise

async def _clear_vector_database(force: bool = False) -> Dict[str, Any]:
    """Clear all data from vector database"""
    try:
        model = SubnodeModel()
        
        # Get count before deletion
        with model._get_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute("SELECT COUNT(*) FROM subnodes")
                total_before = cursor.fetchone()[0]
                
                if total_before == 0:
                    return {
                        "database_type": "vector",
                        "status": "no_data",
                        "message": "No data found to delete",
                        "deleted_records": 0,
                        "timestamp": datetime.now().isoformat()
                    }
                
                # Safety check - require force for large datasets
                if total_before > 1000 and not force:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Database contains {total_before} records. Add force=true to proceed with deletion."
                    )
                
                # Perform deletion
                cursor.execute("DELETE FROM subnodes")
                deleted_count = cursor.rowcount
                conn.commit()
                
                logger.warning(f"VECTOR DATABASE CLEARED: {deleted_count} records deleted")
                
                return {
                    "database_type": "vector",
                    "status": "cleared", 
                    "message": f"Successfully deleted all data from vector database",
                    "deleted_records": deleted_count,
                    "total_before": total_before,
                    "timestamp": datetime.now().isoformat()
                }
                
    except Exception as e:
        logger.error(f"Error clearing vector database: {e}")
        raise

async def _clear_qdrant_database(user_id: str, force: bool = False) -> Dict[str, Any]:
    """Clear all data from qdrant database for a specific user"""
    try:
        qdrant_client = QdrantLocalClient(
            host=os.getenv("QDRANT_HOST", "qdrant"),
            port=int(os.getenv("QDRANT_GRPC_PORT", "6334"))
        )
        
        qdrant = qdrant_client.get_client()
        
        # Check if collection exists
        collections = qdrant.get_collections()
        collection_names = [col.name for col in collections.collections]
        
        if user_id not in collection_names:
            return {
                "database_type": "qdrant",
                "status": "no_collection",
                "message": f"No collection found for user_id: {user_id}",
                "deleted_points": 0,
                "timestamp": datetime.now().isoformat()
            }
        
        # Get count before deletion
        count_info = qdrant.count(user_id)
        total_before = count_info.count
        
        if total_before == 0:
            return {
                "database_type": "qdrant",
                "status": "no_data",
                "message": f"No points found in collection {user_id}",
                "deleted_points": 0,
                "timestamp": datetime.now().isoformat()
            }
        
        # Safety check - require force for large datasets
        if total_before > 1000 and not force:
            raise HTTPException(
                status_code=400,
                detail=f"Collection contains {total_before} points. Add force=true to proceed with deletion."
            )
        
        # Delete the entire collection (this is more efficient than deleting individual points)
        qdrant.delete_collection(user_id)
        
        logger.warning(f"QDRANT COLLECTION CLEARED: Collection '{user_id}' with {total_before} points deleted")
        
        return {
            "database_type": "qdrant",
            "status": "cleared",
            "message": f"Successfully deleted collection {user_id} and all its data",
            "deleted_points": total_before,
            "total_before": total_before,
            "collection_name": user_id,
            "timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error clearing qdrant database: {e}")
        raise

async def _extract_mongodb_data(user_id: str, limit: Optional[int] = None) -> Dict[str, Any]:
    """Extract task data from MongoDB for a specific user"""
    try:
        from pymongo import MongoClient
        
        # MongoDB connection parameters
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
        
        db = client[mongodb_database]
        
        result = {
            "database_type": "mongodb",
            "timestamp": datetime.now().isoformat(),
            "data": [],
            "metadata": {}
        }
        
        # Get user's collection name
        # Keep hyphens in UUID, only convert to lowercase for consistency
        safe_user_id = user_id.lower()
        collection_name = f"{safe_user_id}_tasks"
        
        # Check if collection exists
        if collection_name not in db.list_collection_names():
            result["metadata"] = {
                "user_id": user_id,
                "collection_name": collection_name,
                "collection_exists": False,
                "message": f"No tasks found for user {user_id}",
                "total_records": 0,
                "returned_records": 0
            }
            client.close()
            return result
        
        # Get collection
        collection = db[collection_name]
        
        # Get total count
        total_count = collection.count_documents({})
        
        # Build query
        query = {}
        sort_order = [("status.created_at", -1)]
        
        # Apply limit if specified
        if limit:
            cursor = collection.find(query).sort(sort_order).limit(limit)
        else:
            cursor = collection.find(query).sort(sort_order)
        
        # Convert documents to list
        tasks = []
        for doc in cursor:
            # Convert ObjectId to string
            if '_id' in doc:
                doc['_id'] = str(doc['_id'])
            # Convert datetime objects to ISO format strings
            if 'status' in doc:
                for key in ['created_at', 'updated_at', 'completed_at']:
                    if key in doc['status'] and doc['status'][key]:
                        doc['status'][key] = doc['status'][key].isoformat()
            tasks.append(doc)
        
        result["data"] = tasks
        result["metadata"] = {
            "user_id": user_id,
            "collection_name": collection_name,
            "collection_exists": True,
            "total_records": total_count,
            "returned_records": len(tasks),
            "limit_applied": limit is not None,
            "limit_value": limit,
            "task_stats": {
                "pending": collection.count_documents({"status.state": "pending"}),
                "completed": collection.count_documents({"status.state": "completed"}),
                "failed": collection.count_documents({"status.state": "failed"})
            }
        }
        
        client.close()
        return result
        
    except Exception as e:
        logger.error(f"Error extracting MongoDB data: {e}")
        raise 