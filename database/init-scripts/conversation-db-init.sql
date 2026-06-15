-- =============================================================================
-- Conversation Database Initialization Script
-- =============================================================================
-- This script initializes the conversation_db database with all required tables
-- It creates the complete schema in one pass without migration logic
-- =============================================================================

-- Enable UUID extension for generating UUIDs
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- =============================================================================
-- Conversations Table
-- =============================================================================
CREATE TABLE conversations (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL,
    user_input TEXT NOT NULL,
    response TEXT NOT NULL,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    processed BOOLEAN DEFAULT FALSE,
    user_input_audio TEXT DEFAULT NULL,  -- Base64 encoded audio from user (future feature)
    response_audio TEXT DEFAULT NULL,     -- Base64 encoded TTS audio from agent
    audio_metadata JSONB DEFAULT NULL,    -- Metadata about audio files
    tag JSONB DEFAULT NULL,               -- Structured data tags for task categorization
    task_response TEXT DEFAULT NULL       -- Task completion response from followup
);

-- Create indexes for conversations table
CREATE INDEX idx_conversations_user_id ON conversations(user_id);
CREATE INDEX idx_conversations_timestamp ON conversations(timestamp);
CREATE INDEX idx_conversations_processed ON conversations(processed);

-- Create optimized index for recent conversations
CREATE INDEX idx_conversations_recent 
    ON conversations(user_id, timestamp DESC);

-- Create partial index for unprocessed conversations
CREATE INDEX idx_conversations_unprocessed 
    ON conversations(user_id, timestamp) 
    WHERE processed = FALSE;

-- Create indexes for audio queries
CREATE INDEX idx_conversations_has_audio 
    ON conversations ((response_audio IS NOT NULL));

CREATE INDEX idx_conversations_has_user_audio 
    ON conversations ((user_input_audio IS NOT NULL));

-- Create index on audio metadata for JSON queries
CREATE INDEX idx_conversations_audio_metadata
    ON conversations USING gin (audio_metadata);

-- Create index on tag for JSON queries
CREATE INDEX idx_conversations_tag
    ON conversations USING gin (tag);

-- Create partial index for task_response
CREATE INDEX idx_conversations_has_task_response
    ON conversations ((task_response IS NOT NULL));

-- =============================================================================
-- Centroids Table for K-means Clustering
-- =============================================================================
CREATE TABLE centroids (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id UUID NOT NULL,
    parent_id VARCHAR(255) NOT NULL,  -- Hash-based ID from label (label-as-ID principle)
    parent_type VARCHAR(20) NOT NULL CHECK (parent_type IN ('topic', 'schema')),
    parent_label TEXT NOT NULL,
    cluster_id INTEGER NOT NULL,
    centroid TEXT NOT NULL,  -- Stored as JSON array since conversation DB doesn't have vector type
    n_points INTEGER DEFAULT 0,
    inertia FLOAT DEFAULT 0.0,
    silhouette_score FLOAT DEFAULT 0.0,
    is_active BOOLEAN DEFAULT TRUE,
    algorithm_config JSONB DEFAULT '{}',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- Ensure one centroid per cluster per parent
    UNIQUE(parent_id, cluster_id)
);

-- Create indexes for centroids table
CREATE INDEX idx_centroids_user_id ON centroids(user_id);
CREATE INDEX idx_centroids_parent_id ON centroids(parent_id);
CREATE INDEX idx_centroids_parent_type ON centroids(parent_type);
CREATE INDEX idx_centroids_parent_label ON centroids(parent_label);
CREATE INDEX idx_centroids_cluster_id ON centroids(cluster_id);
CREATE INDEX idx_centroids_n_points ON centroids(n_points);
CREATE INDEX idx_centroids_is_active ON centroids(is_active);
CREATE INDEX idx_centroids_created_at ON centroids(created_at);
CREATE INDEX idx_centroids_updated_at ON centroids(updated_at);
CREATE INDEX idx_centroids_user_parent ON centroids(user_id, parent_id);
CREATE INDEX idx_centroids_user_type_label ON centroids(user_id, parent_type, parent_label);
CREATE INDEX idx_centroids_active_user_type ON centroids(user_id, parent_type, is_active);
CREATE INDEX idx_centroids_parent_cluster ON centroids(parent_id, cluster_id, is_active);

-- =============================================================================
-- Log successful initialization
-- =============================================================================
DO $$
BEGIN
    RAISE NOTICE 'Conversation database initialized successfully';
    RAISE NOTICE 'Tables created: conversations, centroids';
    RAISE NOTICE 'All indexes created successfully';
END $$;