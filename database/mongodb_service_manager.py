"""
MongoDB Service Manager
Handles service result storage and retrieval in MongoDB
"""

from pymongo import MongoClient, DESCENDING
from pymongo.errors import ConnectionFailure, OperationFailure
from typing import Dict, Any, List, Optional
from datetime import datetime
import logging
import os

logger = logging.getLogger(__name__)

# MongoDB Configuration
MONGODB_HOST = os.getenv("MONGODB_HOST", "mongodb")
MONGODB_PORT = int(os.getenv("MONGODB_PORT", 27017))
MONGODB_DATABASE = os.getenv("MONGODB_DATABASE", "makoto_tasks")
MONGODB_USERNAME = os.getenv("MONGODB_USERNAME", "")  # Empty for no auth
MONGODB_PASSWORD = os.getenv("MONGODB_PASSWORD", "")  # Empty for no auth


class MongoDBServiceManager:
    """
    Manager for service result storage and retrieval in MongoDB
    """
    
    def __init__(self):
        """Initialize MongoDB connection"""
        self.client = None
        self.db = None
        self._connect()
    
    def _connect(self):
        """Establish connection to MongoDB"""
        try:
            # Build connection string (no auth for simplicity)
            connection_string = f"mongodb://{MONGODB_HOST}:{MONGODB_PORT}/"
            
            # Connect to MongoDB
            self.client = MongoClient(connection_string, serverSelectionTimeoutMS=5000)
            self.db = self.client[MONGODB_DATABASE]
            
            # Test connection
            self.client.server_info()
            logger.info(f"✅ Connected to MongoDB at {MONGODB_HOST}:{MONGODB_PORT} (no auth)")
            
        except ConnectionFailure as e:
            logger.error(f"❌ Failed to connect to MongoDB: {str(e)}")
            raise
        except Exception as e:
            logger.error(f"❌ MongoDB connection error: {str(e)}")
            raise
    
    def _get_user_collection(self, user_id: str):
        """
        Get the collection for a specific user
        
        Args:
            user_id: User identifier
            
        Returns:
            MongoDB collection object
        """
        collection_name = f"{user_id}_tasks"
        return self.db[collection_name]
    
    def save_service_result(self, user_id: str, service_data: Dict[str, Any]) -> bool:
        """
        Save service execution result to MongoDB
        
        Args:
            user_id: User identifier
            service_data: Service execution data including results
            
        Returns:
            bool: Success status
        """
        try:
            collection = self._get_user_collection(user_id)
            
            # Ensure required fields
            document = {
                "service": service_data.get("service"),
                "execution_id": service_data.get("execution_id"),
                "user_id": user_id,
                "created_at": datetime.fromisoformat(service_data.get("created_at", datetime.now().isoformat())),
                "completed_at": datetime.fromisoformat(service_data.get("completed_at", datetime.now().isoformat())),
                "status": service_data.get("status", {"state": "completed"}),
                "request_data": service_data.get("request_data", {}),
                "results": service_data.get("results", {}),
                "metrics": service_data.get("metrics", {})
            }
            
            # Create indexes if they don't exist
            collection.create_index([("service", 1), ("execution_id", 1)], unique=True)
            collection.create_index("execution_id")
            collection.create_index("status.state")
            collection.create_index([("status.created_at", DESCENDING)])
            collection.create_index([("service", 1), ("status.state", 1)])
            
            # Insert or update document
            result = collection.replace_one(
                {"service": document["service"], "execution_id": document["execution_id"]},
                document,
                upsert=True
            )
            
            if result.modified_count > 0 or result.upserted_id:
                logger.info(f"✅ Service result saved: {document['execution_id']}")
                return True
            else:
                logger.warning(f"⚠️ No changes made for: {document['execution_id']}")
                return True
                
        except Exception as e:
            logger.error(f"❌ Error saving service result: {str(e)}")
            return False
    
    def save_service_error(self, user_id: str, service_data: Dict[str, Any]) -> bool:
        """
        Save service execution error to MongoDB
        
        Args:
            user_id: User identifier
            service_data: Service execution data including error
            
        Returns:
            bool: Success status
        """
        try:
            collection = self._get_user_collection(user_id)
            
            # Ensure required fields
            document = {
                "service": service_data.get("service"),
                "execution_id": service_data.get("execution_id"),
                "user_id": user_id,
                "created_at": datetime.fromisoformat(service_data.get("created_at", datetime.now().isoformat())),
                "completed_at": datetime.fromisoformat(service_data.get("completed_at", datetime.now().isoformat())),
                "status": service_data.get("status", {"state": "failed"}),
                "request_data": service_data.get("request_data", {}),
                "results": {},  # No results for failed execution
                "error": service_data.get("status", {}).get("error"),
                "error_details": service_data.get("status", {}).get("error_details", {}),
                "metrics": service_data.get("metrics", {})
            }
            
            # Create indexes if they don't exist
            collection.create_index([("service", 1), ("execution_id", 1)], unique=True)
            collection.create_index("execution_id")
            collection.create_index("status.state")
            collection.create_index([("status.created_at", DESCENDING)])
            
            # Insert or update document
            result = collection.replace_one(
                {"service": document["service"], "execution_id": document["execution_id"]},
                document,
                upsert=True
            )
            
            if result.modified_count > 0 or result.upserted_id:
                logger.info(f"✅ Service error saved: {document['execution_id']}")
                return True
            else:
                logger.warning(f"⚠️ No changes made for: {document['execution_id']}")
                return True
                
        except Exception as e:
            logger.error(f"❌ Error saving service error: {str(e)}")
            return False
    
    def get_service_execution(self, user_id: str, service: str, execution_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve specific service execution from MongoDB
        
        Args:
            user_id: User identifier
            service: Service name
            execution_id: Execution identifier
            
        Returns:
            Service execution document or None
        """
        try:
            collection = self._get_user_collection(user_id)
            
            # Query for specific execution
            document = collection.find_one({
                "service": service,
                "execution_id": execution_id
            })
            
            if document:
                # Convert ObjectId to string for JSON serialization
                document["_id"] = str(document["_id"])
                # Convert datetime objects to ISO format strings
                if isinstance(document.get("created_at"), datetime):
                    document["created_at"] = document["created_at"].isoformat()
                if isinstance(document.get("completed_at"), datetime):
                    document["completed_at"] = document["completed_at"].isoformat()
                logger.info(f"✅ Found service execution: {execution_id}")
                return document
            else:
                logger.warning(f"⚠️ Service execution not found: {execution_id}")
                return None
                
        except Exception as e:
            logger.error(f"❌ Error retrieving service execution: {str(e)}")
            return None
    
    def get_user_service_history(self, user_id: str, service: str, limit: int = 20, offset: int = 0) -> Dict[str, Any]:
        """
        Get historical service executions for a user/service
        
        Args:
            user_id: User identifier
            service: Service name
            limit: Maximum number of results
            offset: Number of results to skip
            
        Returns:
            Dictionary with executions and pagination info
        """
        try:
            collection = self._get_user_collection(user_id)
            
            # Query for service executions
            query = {"service": service}
            
            # Get total count
            total_count = collection.count_documents(query)
            
            # Get paginated results
            cursor = collection.find(query).sort("created_at", DESCENDING).skip(offset).limit(limit)
            
            executions = []
            for doc in cursor:
                # Convert ObjectId to string
                doc["_id"] = str(doc["_id"])
                # Convert datetime objects to ISO format strings
                if isinstance(doc.get("created_at"), datetime):
                    doc["created_at"] = doc["created_at"].isoformat()
                if isinstance(doc.get("completed_at"), datetime):
                    doc["completed_at"] = doc["completed_at"].isoformat()
                executions.append(doc)
            
            logger.info(f"✅ Retrieved {len(executions)} service executions for {user_id}/{service}")
            
            return {
                "status": "success",
                "user_id": user_id,
                "service": service,
                "executions": executions,
                "pagination": {
                    "total": total_count,
                    "limit": limit,
                    "offset": offset,
                    "has_more": (offset + limit) < total_count
                }
            }
            
        except Exception as e:
            logger.error(f"❌ Error retrieving service history: {str(e)}")
            return {
                "status": "error",
                "user_id": user_id,
                "service": service,
                "executions": [],
                "pagination": {
                    "total": 0,
                    "limit": limit,
                    "offset": offset,
                    "has_more": False
                },
                "error": str(e)
            }
    
    def get_recent_titles(self, user_id: str, service: str, count: int = 3) -> Dict[str, Any]:
        """
        Get unique titles from recent service executions
        Optimized for podcast deduplication
        
        Args:
            user_id: User identifier
            service: Service name (e.g., 'podcast')
            count: Number of recent executions to scan (default: 3)
            
        Returns:
            Dictionary with unique titles and metadata
        """
        try:
            collection = self._get_user_collection(user_id)
            
            # Query for recent successful executions
            query = {
                "service": service,
                "status.state": "completed"
            }
            
            # Get recent executions (sorted by created_at descending)
            cursor = collection.find(query).sort("created_at", DESCENDING).limit(count)
            
            # Collect all titles
            all_titles = []
            executions_scanned = 0
            execution_dates = []
            
            for doc in cursor:
                executions_scanned += 1
                
                # Extract news_titles from results
                news_titles = doc.get("results", {}).get("news_titles", [])
                all_titles.extend(news_titles)
                
                # Track execution dates
                if doc.get("created_at"):
                    execution_dates.append(doc["created_at"])
                
                logger.debug(f"📝 Execution {doc['execution_id']}: {len(news_titles)} titles")
            
            # Remove duplicates while preserving order
            seen = set()
            unique_titles = []
            for title in all_titles:
                if title and title not in seen:
                    seen.add(title)
                    unique_titles.append(title)
            
            # Determine date range
            period_info = {}
            if execution_dates:
                execution_dates.sort()
                period_info = {
                    "start_date": execution_dates[0].isoformat(),
                    "end_date": execution_dates[-1].isoformat(),
                    "executions_count": executions_scanned
                }
            
            logger.info(f"✅ Retrieved {len(unique_titles)} unique titles from {executions_scanned} executions for {user_id}/{service}")
            
            return {
                "status": "success",
                "titles": unique_titles,
                "count": len(unique_titles),
                "period": period_info,
                "executions_scanned": executions_scanned,
                "total_before_dedup": len(all_titles)
            }
            
        except Exception as e:
            logger.error(f"❌ Error retrieving recent titles: {str(e)}")
            return {
                "status": "error",
                "titles": [],
                "count": 0,
                "error": str(e)
            }
    
    def cleanup_old_executions(self, user_id: str, days_to_keep: int = 30) -> int:
        """
        Clean up old service executions
        
        Args:
            user_id: User identifier
            days_to_keep: Number of days to keep executions
            
        Returns:
            Number of documents deleted
        """
        try:
            collection = self._get_user_collection(user_id)
            
            # Calculate cutoff date
            cutoff_date = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
            cutoff_date = cutoff_date.replace(day=cutoff_date.day - days_to_keep)
            
            # Delete old documents
            result = collection.delete_many({
                "created_at": {"$lt": cutoff_date}
            })
            
            logger.info(f"✅ Cleaned up {result.deleted_count} old executions for user {user_id}")
            return result.deleted_count
            
        except Exception as e:
            logger.error(f"❌ Error cleaning up old executions: {str(e)}")
            return 0
    
    def close(self):
        """Close MongoDB connection"""
        if self.client:
            self.client.close()
            logger.info("MongoDB connection closed")


# Global instance
mongodb_service_manager = MongoDBServiceManager()