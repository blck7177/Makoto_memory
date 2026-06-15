// MongoDB Initialization Script for Makoto Tasks
// This script runs when MongoDB container starts for the first time

// Switch to the makoto_tasks database
db = db.getSiblingDB('makoto_tasks');

// Create a user with read/write permissions for the application
db.createUser({
  user: 'makoto_app',
  pwd: 'makoto_app_password',
  roles: [
    {
      role: 'readWrite',
      db: 'makoto_tasks'
    }
  ]
});

// Create indexes for common queries
// Note: Collections will be created dynamically for each user (e.g., user_001_tasks)
// This is just to ensure the database exists and has proper permissions

// Create a metadata collection to track all user collections
db.createCollection('_metadata');
db._metadata.createIndex({ 'user_id': 1 }, { unique: true });
db._metadata.createIndex({ 'created_at': -1 });

// Insert initial metadata document
db._metadata.insertOne({
  type: 'system',
  description: 'Makoto Tasks Database',
  version: '1.0.0',
  created_at: new Date(),
  collections_pattern: '{user_id}_tasks',
  index_strategy: {
    primary: ['service', 'execution_id'],
    secondary: ['execution_id', 'status.state', 'status.created_at']
  }
});

// Create a sample collection to demonstrate structure (will be removed in production)
db.createCollection('sample_user_tasks');

// Create indexes for the sample collection (template for actual user collections)
db.sample_user_tasks.createIndex({ 'service': 1, 'execution_id': 1 }, { unique: true });
db.sample_user_tasks.createIndex({ 'execution_id': 1 });
db.sample_user_tasks.createIndex({ 'status.state': 1 });
db.sample_user_tasks.createIndex({ 'status.created_at': -1 });
db.sample_user_tasks.createIndex({ 'service': 1, 'status.state': 1 });

// Insert a sample document to show structure
db.sample_user_tasks.insertOne({
  service: 'podcast',
  execution_id: 'sample_execution_001',
  request_data: {
    keywords: ['AI', 'Technology'],
    thread_id: 'podcast_sample_20240101_120000',
    voice_response: true
  },
  status: {
    state: 'completed',
    progress: 1.0,
    current_step: 'completed',
    created_at: new Date(),
    updated_at: new Date(),
    completed_at: new Date()
  },
  results: {
    search_results: [
      {
        title: 'Sample News',
        content: 'This is a sample news content',
        source: 'Sample Source',
        relevance: 0.95
      }
    ],
    final_content: 'Sample podcast content...',
    audio_segments: [
      {
        segment_id: 'seg_001',
        text: 'Sample audio text',
        duration: 10.5,
        minio_object: 'podcast/sample/sample_001.mp3'
      }
    ],
    audio_metadata: {
      total_duration: 120,
      format: 'mp3',
      bitrate: '128k',
      minio_bucket: 'podcasts',
      minio_path: 'sample/'
    }
  },
  error: null,
  metadata: {
    agent_id: 'sample_agent',
    broker_task_id: 'sample_broker_task',
    celery_task_id: 'sample_celery_task'
  }
});

print('MongoDB initialization completed successfully');
print('Database: makoto_tasks');
print('User: makoto_app created with readWrite permissions');
print('Sample collection created with indexes');