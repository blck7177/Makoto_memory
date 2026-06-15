# MongoDB Database Structure Documentation

## Database Overview
- **Database Name**: `makoto_tasks`
- **Purpose**: Centralized task management system for all Makoto services
- **Location**: Container service (port 27017)

## Authentication
- **Username**: `makoto_app`
- **Password**: `makoto_app_password`
- **Permissions**: `readWrite` on `makoto_tasks` database

## Collection Structure

### Collection Naming Convention
Collections are created dynamically per user:
- **Pattern**: `{user_id}_tasks`
- **Examples**: 
  - `user_001_tasks`
  - `default_user_tasks`
  - `test_user_123_tasks`

### Special Collections
1. **`_metadata`**: System metadata collection
   - Tracks all user collections
   - Stores system configuration and versioning

## Document Structure

### Task Document Schema
Each document in a user's collection represents a single task execution:

```javascript
{
  // Primary Keys
  "service": "podcast",              // Service type (podcast, tts, search, etc.)
  "execution_id": "exec_20240901_123456", // Unique execution identifier
  
  // Request Information
  "request_data": {
    "keywords": ["AI", "Technology"],  // Service-specific request parameters
    "thread_id": "thread_123",         // Conversation thread identifier
    "voice_response": true,            // Additional flags
    // ... other service-specific fields
  },
  
  // Status Tracking
  "status": {
    "state": "completed",              // States: pending, in_progress, completed, failed
    "progress": 1.0,                   // Progress percentage (0.0 - 1.0)
    "current_step": "completed",       // Current processing step
    "created_at": ISODate(),           // Task creation time
    "updated_at": ISODate(),           // Last update time
    "completed_at": ISODate()          // Completion time (if completed)
  },
  
  // Results Storage
  "results": {
    // Service-specific results
    "search_results": [...],           // For search services
    "final_content": "...",            // Generated content
    "audio_segments": [...],           // For audio services
    "audio_metadata": {
      "total_duration": 120,
      "format": "mp3",
      "bitrate": "128k",
      "minio_bucket": "podcasts",     // Object storage reference
      "minio_path": "path/to/file"
    },
    // ... other service-specific results
  },
  
  // Error Handling
  "error": null,                      // Error message if failed
  "error_details": {                  // Optional detailed error info
    "type": "APIError",
    "code": 500,
    "traceback": "..."
  },
  
  // Metadata
  "metadata": {
    "agent_id": "makoto_v5_001",      // Agent that processed the task
    "broker_task_id": "broker_123",   // External broker task ID
    "celery_task_id": "celery_456",   // Celery task ID if applicable
    "performance_metrics": {
      "total_tokens": 1500,
      "processing_time_ms": 3500,
      "llm_calls": 3
    }
  }
}
```

## Index Strategy

### Primary Indexes (Per User Collection)
1. **Compound Unique Index**: `{ service: 1, execution_id: 1 }`
   - Ensures unique task identification
   - Optimizes queries by service and execution

### Secondary Indexes
1. **Execution ID**: `{ execution_id: 1 }`
   - Fast lookup by execution ID alone

2. **Status State**: `{ status.state: 1 }`
   - Query tasks by current state (pending, in_progress, etc.)

3. **Creation Time**: `{ status.created_at: -1 }`
   - Sort tasks by creation time (descending)

4. **Service + State**: `{ service: 1, status.state: 1 }`
   - Filter by service and state combination

### Metadata Collection Indexes
1. **User ID**: `{ user_id: 1 }` (unique)
   - Fast lookup of user collection metadata

2. **Creation Time**: `{ created_at: -1 }`
   - Sort metadata by creation time

## Common Query Patterns

### 1. Get all tasks for a user
```javascript
db.user_123_tasks.find()
```

### 2. Get tasks by service
```javascript
db.user_123_tasks.find({ "service": "podcast" })
```

### 3. Get pending tasks
```javascript
db.user_123_tasks.find({ "status.state": "pending" })
```

### 4. Get recent tasks (last 24 hours)
```javascript
db.user_123_tasks.find({
  "status.created_at": {
    $gte: new Date(Date.now() - 24*60*60*1000)
  }
}).sort({ "status.created_at": -1 })
```

### 5. Get failed tasks for retry
```javascript
db.user_123_tasks.find({
  "status.state": "failed",
  "metadata.retry_count": { $lt: 3 }
})
```

## Service Types

Common service types stored in the database:
- `podcast`: Podcast generation service
- `tts`: Text-to-speech service
- `search`: Content search service
- `memory`: Memory retrieval service
- `profile`: User profile generation
- `summary`: Content summarization

## State Transitions

Valid state transitions for tasks:
```
pending → in_progress → completed
                     ↘ failed
```

## Data Retention

- Active tasks: Retained indefinitely
- Completed tasks: Retained for 30 days (configurable)
- Failed tasks: Retained for 7 days for debugging
- Metadata: Retained indefinitely

## Connection Example

### Python (PyMongo)
```python
from pymongo import MongoClient

# Connection
client = MongoClient('mongodb://makoto_app:makoto_app_password@localhost:27017/makoto_tasks')
db = client.makoto_tasks

# Get user collection
user_collection = db[f"{user_id}_tasks"]

# Insert task
task = {
    "service": "podcast",
    "execution_id": f"exec_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
    "request_data": {...},
    "status": {
        "state": "pending",
        "created_at": datetime.now()
    }
}
user_collection.insert_one(task)

# Query tasks
pending_tasks = user_collection.find({"status.state": "pending"})
```

## Best Practices

1. **Always use the compound index** for queries when possible
2. **Include execution_id** in all updates to ensure uniqueness
3. **Update status.updated_at** on every modification
4. **Store large results** in object storage (MinIO) and reference in MongoDB
5. **Use atomic operations** for status updates to prevent race conditions
6. **Implement retry logic** with exponential backoff for failed tasks
7. **Clean up old data** regularly to maintain performance

## Migration Notes

When migrating from JSON storage to MongoDB:
1. Map `bucket` field to collection name (extract user_id)
2. Extract service type from bucket pattern
3. Generate proper execution_id if missing
4. Convert timestamp strings to ISODate objects
5. Ensure all required indexes are created