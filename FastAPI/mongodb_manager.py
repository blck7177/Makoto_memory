"""
MongoDB Manager for Task Storage
Manages user-specific collections for task data
"""

import os
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from pymongo.errors import DuplicateKeyError, ConnectionFailure
import asyncio

logger = logging.getLogger(__name__)


class MongoDBManager:
    """Manages MongoDB connections and operations for task storage"""
    
    def __init__(self):
        self.client: Optional[AsyncIOMotorClient] = None
        self.db: Optional[AsyncIOMotorDatabase] = None
        self.is_connected = False
        
        # Connection parameters from environment
        self.host = os.getenv('MONGODB_HOST', 'mongodb')
        self.port = int(os.getenv('MONGODB_PORT', 27017))
        self.username = os.getenv('MONGODB_USERNAME', 'admin')
        self.password = os.getenv('MONGODB_PASSWORD', 'mongodb_password')
        self.database = os.getenv('MONGODB_DATABASE', 'memory_db')
        
    async def connect(self) -> bool:
        """Establish connection to MongoDB"""
        try:
            # Build connection string - MongoDB is running without authentication
            connection_string = f"mongodb://{self.host}:{self.port}/{self.database}"
            
            # Create client
            self.client = AsyncIOMotorClient(
                connection_string,
                serverSelectionTimeoutMS=5000,
                connectTimeoutMS=10000,
                maxPoolSize=50,
                minPoolSize=10
            )
            
            # Get database
            self.db = self.client[self.database]
            
            # Test connection
            await self.client.admin.command('ping')
            
            self.is_connected = True
            logger.info(f"Successfully connected to MongoDB at {self.host}:{self.port}/{self.database}")
            return True
            
        except ConnectionFailure as e:
            logger.error(f"Failed to connect to MongoDB: {e}")
            self.is_connected = False
            return False
        except Exception as e:
            logger.error(f"Unexpected error connecting to MongoDB: {e}")
            self.is_connected = False
            return False
    
    async def disconnect(self):
        """Close MongoDB connection"""
        if self.client:
            self.client.close()
            self.is_connected = False
            logger.info("Disconnected from MongoDB")
    
    def _get_user_collection_name(self, user_id: str) -> str:
        """Get collection name for a specific user"""
        # Keep hyphens in UUID, only convert to lowercase for consistency
        safe_user_id = user_id.lower()
        return f"{safe_user_id}_tasks"
    
    async def _ensure_user_collection(self, user_id: str) -> str:
        """Ensure user collection exists with proper indexes"""
        collection_name = self._get_user_collection_name(user_id)
        
        # Check if collection exists
        existing_collections = await self.db.list_collection_names()
        
        if collection_name not in existing_collections:
            # Create collection
            collection = self.db[collection_name]
            
            # Create indexes
            await collection.create_index([("service", 1), ("execution_id", 1)], unique=True)
            await collection.create_index("execution_id")
            await collection.create_index("status.state")
            await collection.create_index([("status.created_at", -1)])
            await collection.create_index([("service", 1), ("status.state", 1)])
            
            logger.info(f"Created collection '{collection_name}' with indexes for user '{user_id}'")
            
            # Update metadata
            await self.db._metadata.update_one(
                {"user_id": user_id},
                {
                    "$set": {
                        "user_id": user_id,
                        "collection_name": collection_name,
                        "created_at": datetime.utcnow(),
                        "updated_at": datetime.utcnow()
                    }
                },
                upsert=True
            )
        
        return collection_name
    
    async def create_task(
        self,
        user_id: str,
        service: str,
        execution_id: str,
        request_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Create a new task record"""
        try:
            collection_name = await self._ensure_user_collection(user_id)
            collection = self.db[collection_name]
            
            task_document = {
                "service": service,
                "execution_id": execution_id,
                "request_data": request_data,
                "status": {
                    "state": "pending",
                    "progress": 0.0,
                    "current_step": "initialized",
                    "created_at": datetime.utcnow(),
                    "updated_at": datetime.utcnow(),
                    "completed_at": None
                },
                "results": None,
                "error": None,
                "metadata": {
                    "user_id": user_id,
                    "agent_id": request_data.get("agent_id"),
                    "broker_task_id": request_data.get("broker_task_id"),
                    "celery_task_id": request_data.get("celery_task_id")
                }
            }
            
            result = await collection.insert_one(task_document)
            task_document["_id"] = str(result.inserted_id)
            
            logger.info(f"Created task {execution_id} for user {user_id} in service {service}")
            return task_document
            
        except DuplicateKeyError:
            logger.warning(f"Task {execution_id} already exists for user {user_id}")
            return await self.get_task(user_id, execution_id)
        except Exception as e:
            logger.error(f"Error creating task: {e}")
            raise
    
    async def update_task_status(
        self,
        user_id: str,
        execution_id: str,
        state: str,
        progress: float = None,
        current_step: str = None
    ) -> bool:
        """Update task status"""
        try:
            collection_name = self._get_user_collection_name(user_id)
            collection = self.db[collection_name]
            
            update_doc = {
                "status.state": state,
                "status.updated_at": datetime.utcnow()
            }
            
            if progress is not None:
                update_doc["status.progress"] = progress
            if current_step:
                update_doc["status.current_step"] = current_step
            if state == "completed":
                update_doc["status.completed_at"] = datetime.utcnow()
            
            result = await collection.update_one(
                {"execution_id": execution_id},
                {"$set": update_doc}
            )
            
            if result.modified_count > 0:
                logger.info(f"Updated task {execution_id} status to {state}")
                return True
            else:
                logger.warning(f"Task {execution_id} not found for update")
                return False
                
        except Exception as e:
            logger.error(f"Error updating task status: {e}")
            return False
    
    async def update_task_results(
        self,
        user_id: str,
        execution_id: str,
        results: Dict[str, Any]
    ) -> bool:
        """Update task results"""
        try:
            collection_name = self._get_user_collection_name(user_id)
            collection = self.db[collection_name]
            
            result = await collection.update_one(
                {"execution_id": execution_id},
                {
                    "$set": {
                        "results": results,
                        "status.updated_at": datetime.utcnow()
                    }
                }
            )
            
            if result.modified_count > 0:
                logger.info(f"Updated task {execution_id} results")
                return True
            else:
                logger.warning(f"Task {execution_id} not found for results update")
                return False
                
        except Exception as e:
            logger.error(f"Error updating task results: {e}")
            return False
    
    async def update_task_error(
        self,
        user_id: str,
        execution_id: str,
        error: str
    ) -> bool:
        """Update task with error information"""
        try:
            collection_name = self._get_user_collection_name(user_id)
            collection = self.db[collection_name]
            
            result = await collection.update_one(
                {"execution_id": execution_id},
                {
                    "$set": {
                        "error": error,
                        "status.state": "failed",
                        "status.updated_at": datetime.utcnow()
                    }
                }
            )
            
            if result.modified_count > 0:
                logger.info(f"Updated task {execution_id} with error")
                return True
            else:
                logger.warning(f"Task {execution_id} not found for error update")
                return False
                
        except Exception as e:
            logger.error(f"Error updating task error: {e}")
            return False
    
    async def get_task(
        self,
        user_id: str,
        execution_id: str
    ) -> Optional[Dict[str, Any]]:
        """Get a specific task by execution_id"""
        try:
            collection_name = self._get_user_collection_name(user_id)
            collection = self.db[collection_name]
            
            task = await collection.find_one({"execution_id": execution_id})
            if task:
                task["_id"] = str(task["_id"])
            return task
            
        except Exception as e:
            logger.error(f"Error getting task: {e}")
            return None
    
    async def get_user_tasks(
        self,
        user_id: str,
        service: str = None,
        state: str = None,
        limit: int = 100,
        skip: int = 0
    ) -> List[Dict[str, Any]]:
        """Get tasks for a user with optional filters"""
        try:
            collection_name = self._get_user_collection_name(user_id)
            collection = self.db[collection_name]
            
            # Build query
            query = {}
            if service:
                query["service"] = service
            if state:
                query["status.state"] = state
            
            # Execute query
            cursor = collection.find(query).sort("status.created_at", -1).skip(skip).limit(limit)
            
            tasks = []
            async for task in cursor:
                task["_id"] = str(task["_id"])
                tasks.append(task)
            
            return tasks
            
        except Exception as e:
            logger.error(f"Error getting user tasks: {e}")
            return []
    
    async def delete_task(
        self,
        user_id: str,
        execution_id: str
    ) -> bool:
        """Delete a specific task"""
        try:
            collection_name = self._get_user_collection_name(user_id)
            collection = self.db[collection_name]
            
            result = await collection.delete_one({"execution_id": execution_id})
            
            if result.deleted_count > 0:
                logger.info(f"Deleted task {execution_id}")
                return True
            else:
                logger.warning(f"Task {execution_id} not found for deletion")
                return False
                
        except Exception as e:
            logger.error(f"Error deleting task: {e}")
            return False
    
    async def get_task_stats(self, user_id: str) -> Dict[str, Any]:
        """Get statistics about user's tasks"""
        try:
            collection_name = self._get_user_collection_name(user_id)
            collection = self.db[collection_name]
            
            # Aggregate statistics
            pipeline = [
                {
                    "$group": {
                        "_id": "$status.state",
                        "count": {"$sum": 1}
                    }
                }
            ]
            
            stats = {"total": 0}
            async for result in collection.aggregate(pipeline):
                stats[result["_id"]] = result["count"]
                stats["total"] += result["count"]
            
            return stats
            
        except Exception as e:
            logger.error(f"Error getting task stats: {e}")
            return {"total": 0, "error": str(e)}
    
    async def get_recent_completed_tasks(
        self,
        user_id: str,
        service: str = "podcast",
        limit: int = 5
    ) -> List[Dict[str, Any]]:
        """Get recent completed tasks for a user
        
        Args:
            user_id: User ID
            service: Service type (default: "podcast")
            limit: Maximum number of tasks to return (default: 5)
            
        Returns:
            List of completed tasks with metadata
        """
        try:
            collection_name = self._get_user_collection_name(user_id)
            collection = self.db[collection_name]
            
            # Query for completed tasks
            query = {
                "service": service,
                "status.state": "completed"
            }
            
            # Execute query - sort by created_at descending (newest first)
            cursor = collection.find(query).sort("created_at", -1).limit(limit)
            
            tasks = []
            async for task in cursor:
                # Format task for response
                task_data = {
                    "execution_id": task["execution_id"],
                    "service": task["service"],
                    "created_at": task["created_at"].isoformat() if task.get("created_at") else None,
                    "completed_at": task["completed_at"].isoformat() if task.get("completed_at") else None,
                    "keywords": task.get("keywords", []) if task.get("keywords") else task.get("request_data", {}).get("keywords", []),
                    "duration_ms": None,  # Will be populated from results if available
                    "has_audio": False,  # Will be checked from results
                    "summary": None  # Brief summary from results
                }
                
                # Extract additional info from results if available
                if task.get("results"):
                    results = task["results"]
                    
                    # Check for audio
                    if results.get("audio_metadata"):
                        task_data["duration_ms"] = results["audio_metadata"].get("duration_ms")
                        task_data["has_audio"] = True
                    
                    # Extract summary
                    if results.get("final_content"):
                        # Take first 200 characters as summary
                        task_data["summary"] = results["final_content"][:200] + "..." if len(results["final_content"]) > 200 else results["final_content"]
                
                tasks.append(task_data)
            
            logger.info(f"Retrieved {len(tasks)} completed tasks for user {user_id}")
            return tasks
            
        except Exception as e:
            logger.error(f"Error getting recent completed tasks: {e}")
            return []


# Global instance
mongodb_manager = MongoDBManager()


async def get_mongodb_manager() -> MongoDBManager:
    """Get MongoDB manager instance, ensuring it's connected"""
    if not mongodb_manager.is_connected:
        await mongodb_manager.connect()
    return mongodb_manager