# Memory Container Database Documentation

## Overview

The Memory Container system uses three distinct databases to manage conversation data, structured memory, and vector search capabilities. This document provides comprehensive documentation of each database schema and their relationships.

## Database Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                          Memory Container System                         │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  ┌──────────────────┐    ┌──────────────────┐    ┌──────────────────┐ │
│  │  Conversation DB  │    │   Vector SQL DB   │    │   Qdrant Vector  │ │
│  │  (PostgreSQL)     │───▶│   (PostgreSQL)    │───▶│     Database     │ │
│  └──────────────────┘    └──────────────────┘    └──────────────────┘ │
│         Raw Data           Structured Memory        Vector Search       │
└─────────────────────────────────────────────────────────────────────────┘
```

## 1. Conversation Database (PostgreSQL)

**Purpose:** Stores raw conversation data between users and the AI system. This is the entry point for all conversation data before processing into structured memory.

**Connection:** `postgres-conversation:5432/conversation_db`

### Schema: conversations Table

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| `id` | UUID | PRIMARY KEY, DEFAULT uuid_generate_v4() | Unique identifier for each conversation |
| `user_id` | UUID | NOT NULL | Identifier for the user who had the conversation |
| `user_input` | TEXT | NOT NULL | The user's message/input |
| `response` | TEXT | NOT NULL | The AI system's response |
| `timestamp` | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | When the conversation occurred |
| `processed` | BOOLEAN | DEFAULT FALSE | Whether this conversation has been processed into memory |

### Indexes
- `idx_conversations_user_id` - Fast user-based queries
- `idx_conversations_timestamp` - Time-based sorting and filtering
- `idx_conversations_processed` - Efficient unprocessed conversation retrieval
- `idx_conversations_recent` - Optimized for last 30 days queries (partial index)
- `idx_conversations_unprocessed` - Partial index for unprocessed conversations

### Key Operations
- Store incoming conversations
- Track processing status
- Retrieve unprocessed conversations for memory generation
- Provide conversation history for users

## 2. Vector SQL Database (PostgreSQL with pgvector)

**Purpose:** Stores structured, hierarchical memory representations with vector embeddings for semantic search. Uses a three-tier hierarchy: Schemas → Topics → Subnodes.

**Connection:** `postgres-vector:5432/vector_db`

### Schema Tables

#### 2.1 schemas Table
Represents high-level life categories (e.g., "Education", "Work Experience", "Family")

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| `id` | UUID | PRIMARY KEY | Unique schema identifier |
| `user_id` | UUID | NOT NULL | User who owns this schema |
| `schema_label` | TEXT | NOT NULL | Human-readable schema name |
| `schema_vector` | vector(1536) | NULL | OpenAI embedding of the schema label |
| `n_points` | INTEGER | DEFAULT 0 | Number of memory nodes associated |
| `centroids` | vector(1536) | NULL | **LEGACY - Not used** (replaced by centroids table) |
| `created_at` | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | Creation timestamp |
| `updated_at` | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | Last update timestamp |

#### 2.2 topics Table
Represents specific topics within schemas (e.g., "University Experience" under "Education")

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| `id` | UUID | PRIMARY KEY | Unique topic identifier |
| `user_id` | UUID | NOT NULL | User who owns this topic |
| `topic_label` | TEXT | NOT NULL | Human-readable topic name |
| `topic_vector` | vector(1536) | NULL | OpenAI embedding of the topic label |
| `n_points` | INTEGER | DEFAULT 0 | Number of memory nodes associated |
| `centroids` | vector(1536) | NULL | **LEGACY - Not used** (replaced by centroids table) |
| `created_at` | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | Creation timestamp |
| `updated_at` | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | Last update timestamp |

#### 2.3 subnodes Table
Represents specific entities extracted from conversations (people, emotions, concepts, tools)

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| `id` | UUID | PRIMARY KEY | Unique subnode identifier |
| `user_id` | UUID | NOT NULL | User who owns this subnode |
| `subnode_label` | TEXT | NOT NULL | Entity name/description |
| `subnode_vector` | vector(1536) | NULL | OpenAI embedding of the label |
| `subnode_type` | VARCHAR(100) | NOT NULL | Type: 'person', 'emotion', 'concept', 'tool' |
| `parent` | UUID[] | NULL | **Not currently used** - Array of parent node references |
| `topic_uuid` | UUID[] | NULL | Array of associated topic UUIDs |
| `schema_uuid` | UUID[] | NULL | Array of associated schema UUIDs |
| `created_at` | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | Creation timestamp |
| `updated_at` | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | Last update timestamp |

**Note:** The `parent` column in subnodes is currently not utilized in the implementation.

#### 2.4 centroids Table (K-means System)
Stores multiple K-means cluster centroids for efficient vector search

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| `id` | UUID | PRIMARY KEY | Unique centroid identifier |
| `user_id` | UUID | NOT NULL | User who owns this centroid |
| `parent_id` | UUID | NOT NULL | References topic or schema ID |
| `parent_type` | VARCHAR(20) | NOT NULL, CHECK IN ('topic', 'schema') | Type of parent |
| `parent_label` | TEXT | NOT NULL | Denormalized parent label for fast queries |
| `cluster_id` | INTEGER | NOT NULL | Cluster identifier within parent (0, 1, 2...) |
| `centroid` | vector(1536) | NOT NULL | K-means cluster centroid vector |
| `n_points` | INTEGER | DEFAULT 0 | Number of points in this cluster |
| `inertia` | FLOAT | DEFAULT 0.0 | Within-cluster sum of squares |
| `silhouette_score` | FLOAT | DEFAULT 0.0 | Cluster quality metric |
| `is_active` | BOOLEAN | DEFAULT TRUE | Whether centroid is currently active |
| `algorithm_config` | JSONB | DEFAULT '{}' | K-means configuration used |
| `created_at` | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | Creation timestamp |
| `updated_at` | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | Last update timestamp |

### Vector Indexes (IVFFlat)
- All vector columns use IVFFlat indexes for efficient cosine similarity search
- Centroids table has optimized index with 100 lists for K-means searches

### Database Views
- `centroids_with_topics` - Joins centroids with parent topics
- `centroids_with_schemas` - Joins centroids with parent schemas
- `kmeans_statistics` - Aggregated K-means clustering statistics

## 3. Qdrant Vector Database

**Purpose:** High-performance vector database for storing and searching memory nodes with rich metadata. Each user has their own collection.

**Connection:** `qdrant:6333` (HTTP) / `qdrant:6334` (gRPC)

### Collection Structure

Each user gets a dedicated collection named by their `user_id`.

#### Vector Configuration
- **Size:** 1536 dimensions (OpenAI text-embedding-3-small)
- **Distance Metric:** Cosine similarity
- **Distance Formula:** `similarity = 1 - cosine_distance`

#### Payload Schema (Indexed Fields)

| Field | Type | Index Type | Description |
|-------|------|------------|-------------|
| `label` | String | TEXT | The memory node content |
| `type` | String | KEYWORD | Node type (event, action, etc.) |
| `log-time-stamp` | String | TEXT | When the memory was logged |
| `actual-time-stamp` | String | TEXT | When the event actually occurred |
| `Person` | Array[String] | KEYWORD | People mentioned in the memory |
| `Emotion` | Array[String] | KEYWORD | Emotions identified |
| `Concept` | Array[String] | KEYWORD | Concepts referenced |
| `Tool` | Array[String] | KEYWORD | Tools/technologies mentioned |
| `schema` | String | KEYWORD | Associated schema label |
| `topic` | String | KEYWORD | Associated topic label |
| `is_fact` | String | KEYWORD | Whether this is a factual memory ("true"/"false") |
| `start-time-stamp` | String | TEXT | Event start time |
| `end-time-stamp` | String | TEXT | Event end time |
| `time-series-note` | String | TEXT | Timeline annotations |
| `time-series-index` | String | TEXT | Position in timeline |
| `created_at` | String | TEXT | Creation timestamp |

### Memory Node Types
- `event` - Things that happened
- `action` - Actions taken
- `actor` - People involved
- `emotion` - Emotional states
- `tool_use` - Tool/technology usage
- `cognition` - Thoughts and reasoning

## Data Flow and Relationships

### 1. Conversation → Memory Processing Pipeline

```
[Conversation DB] 
    ↓ (unprocessed conversations)
[Memory Generation Pipeline]
    ↓ (LLM extraction)
[Vector SQL DB] (schemas, topics, subnodes)
    ↓ (with embeddings)
[Qdrant Vector DB] (searchable memory nodes)
```

### 2. Hierarchical Memory Structure

```
Schema (e.g., "Education")
    ├── Topic (e.g., "University Experience")
    │   ├── Memory Node 1 (in Qdrant)
    │   ├── Memory Node 2 (in Qdrant)
    │   └── K-means Centroids (multiple clusters)
    └── Topic (e.g., "Professional Training")
        ├── Memory Nodes (in Qdrant)
        └── K-means Centroids
```

### 3. Cross-Database References

1. **Conversation → Vector SQL:**
   - Conversations are processed in batches
   - Each conversation can generate multiple schemas/topics/subnodes
   - Processing status tracked via `processed` flag

2. **Vector SQL → Qdrant:**
   - Schema and topic UUIDs are stored in Qdrant payloads
   - Enables filtering by schema/topic in vector searches
   - Subnodes (entities) are referenced but stored separately

3. **K-means Centroids System:**
   - Centroids reference parent topics/schemas via `parent_id`
   - Multiple centroids per parent enable efficient clustering
   - Used for similarity search optimization (centroids gate)

## Search Operations

### 1. Semantic Search Flow
```
Query → Embedding → Centroids Gate → Qdrant Search → Results
```

### 2. Search Types

#### Vector Similarity Search
- **Vector SQL:** Uses pgvector's `<=>` operator for cosine distance
- **Qdrant:** Uses optimized vector similarity with score thresholds
- **Centroids:** Pre-filters using K-means clusters for efficiency

#### Metadata Filtering
- **Qdrant:** Payload field filtering (e.g., by person, emotion, time range)
- **Vector SQL:** SQL queries on structured fields

#### Hybrid Search
- Combines vector similarity with metadata filters
- Uses centroids gate for initial filtering
- Applies threshold-based similarity scoring

## Performance Optimizations

### 1. K-means Centroids System
- Reduces search space by clustering similar memories
- Each topic/schema can have multiple centroids (clusters)
- Enables fast approximate nearest neighbor search

### 2. Indexing Strategy
- **PostgreSQL:** B-tree indexes on UUIDs, timestamps
- **pgvector:** IVFFlat indexes for vector columns
- **Qdrant:** Payload indexes for all searchable fields

### 3. Partial Indexes
- Recent conversations (last 30 days)
- Unprocessed conversations
- Active centroids only

## Data Integrity

### 1. Constraints
- UUID primary keys prevent duplicates
- Foreign key relationships via triggers (centroids → topics/schemas)
- Check constraints on enum fields (parent_type, subnode_type)

### 2. Triggers
- Auto-update `updated_at` timestamps
- Validate centroid parent references
- Ensure referential integrity

### 3. Transactions
- Batch operations use transactions for atomicity
- Rollback on partial failures
- Processing status tracking prevents double-processing

## Migration Support

The system maintains backward compatibility with legacy single-centroid design while supporting the new K-means multi-centroid system:

1. **Legacy Fields:** `centroids` column in schemas/topics tables (deprecated)
2. **Migration Function:** `migrate_single_centroids_to_kmeans()` 
3. **Dual Support:** Both systems can coexist during transition

## Best Practices

### 1. User Isolation
- Each user's data is isolated by `user_id`
- Qdrant collections are per-user
- No cross-user data access

### 2. Embedding Management
- Embeddings generated once and reused
- Consistent model (text-embedding-3-small)
- 1536-dimensional vectors throughout

### 3. Batch Operations
- Process conversations in batches (configurable via MEMORY_BATCH_SIZE, default: 20)
- Batch insert for efficiency
- Bulk embedding generation

### 4. Error Handling
- Failed operations logged but don't stop batch
- Partial success tracking
- Retry mechanisms for transient failures

## Monitoring and Maintenance

### 1. Key Metrics
- Unprocessed conversation count
- Memory nodes per user
- Centroid cluster quality (silhouette scores)
- Search response times

### 2. Database Maintenance
- Regular VACUUM for PostgreSQL
- Index rebuilding for optimal performance
- Qdrant collection optimization

### 3. Data Cleanup
- Archive old processed conversations
- Deactivate outdated centroids
- Compact Qdrant collections