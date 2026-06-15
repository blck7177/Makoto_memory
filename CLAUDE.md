# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Memory Management Container - A sophisticated system for processing conversations into persistent, hierarchical memory structures using vector databases and LLMs. The container processes conversations asynchronously, generates embeddings, performs deduplication, and stores memories in both PostgreSQL and Qdrant for efficient retrieval.

## Common Commands

### Development Workflow

```bash
# Quick start development environment
make dev                    # Sets up env, builds images, starts services

# Individual service management
make build                  # Build all Docker images
make up                     # Start all services
make down                   # Stop all services
make restart                # Restart all services
make logs                   # View all service logs
make status                 # Check service status

# Database operations
make db-status              # Check database connections and status
make db-verify-init         # Verify database initialization
make db-reset-complete      # Completely reset databases (removes volumes)
make db-backup-manual       # Create manual database backup
make db-restore-manual BACKUP_DIR=manual_20240101_120000  # Restore from backup

# Code quality
make test                   # Run pytest tests
make lint                   # Run flake8 linting
make format                 # Format code with black

# Development tools
make dev-tools              # Start pgAdmin (port 5050) and Redis Commander (port 8081)
make shell-api              # Enter FastAPI container shell
make shell-db               # Connect to PostgreSQL
make shell-redis            # Connect to Redis CLI
```

### Testing Specific Components

```bash
# Test conversation processing
python test_client_data_send.py

# Test profile generation
python test_profile_generation.py
python test_profile_standalone.py

# Test database extraction
cd FastAPI && python test_database_extraction.py

# Run API tests
docker-compose exec fastapi python -m pytest tests/ -v
```

## Architecture

### Service Components

```
FastAPI (Port 9000)
├── Main API server for external communication
├── Handles conversation ingestion
├── Manages search requests
└── Provides health monitoring

Celery Workers
├── celery-worker: General task processing (4 workers)
├── celery-search-worker: Search operations (2 workers)
└── celery-beat: Scheduled task orchestration

Databases
├── PostgreSQL Vector DB: Structured memory storage with pgvector
├── PostgreSQL Conversation DB: Raw conversation records
├── Qdrant (Port 6333): Vector search engine
└── Redis (Port 6379): Task queue and caching

K-means Centroid System
├── Optimizes vector search performance
├── Manages cluster centroids for efficient retrieval
└── Integrated with Qdrant for similarity search
```

### Core Processing Pipeline

1. **Conversation Ingestion** (`/conversation/send`)
   - Receives conversation data
   - Stores in conversation DB
   - Triggers async processing

2. **Memory Generation** (`core/Memory_Generation/`)
   - Step 1: Data pulling from conversation DB
   - Step 2: LLM schema/topic/event extraction
   - Step 3: Fact filtering and validation
   - Step 4: Timeline generation
   - Step 5: Deduplication check
   - Step 6: SQL storage (PostgreSQL)
   - Step 7: Qdrant vector storage
   - Step 8: Analytics update

3. **Search Operations** (`/search/`)
   - Query vector generation
   - K-means centroid selection
   - Qdrant similarity search
   - Result ranking and filtering

## Key APIs

### Conversation Management
- `POST /conversation/send` - Submit new conversation
- `GET /conversation/status/{user_id}` - Check processing status
- `GET /conversation/fetch/{user_id}` - Retrieve conversations

### Search
- `POST /search/query` - Semantic search across memories
- `GET /search/filter` - Filter-based search
- `GET /search/timeline` - Timeline-based retrieval

### Database Operations
- `GET /database/extract/all/{user_id}` - Extract all user data
- `GET /database/statistics/{user_id}` - User memory statistics
- `POST /database/cleanup` - Trigger cleanup operations

### Monitoring
- `GET /health` - Service health check
- `GET /task-monitoring/status` - Celery task status
- `GET /logs/recent` - Recent processing logs

## Environment Variables

Critical environment variables (set in `.env`):

```bash
# LLM Configuration
OPENAI_API_KEY=                  # Required for embeddings and memory generation
EMBEDDING_MODEL=text-embedding-3-small
SUMMARY_MODEL=gpt-4o-mini

# Database Credentials
POSTGRES_VECTOR_PASSWORD=         # Vector DB password
POSTGRES_CONVERSATION_PASSWORD=   # Conversation DB password
QDRANT_API_KEY=                  # Optional Qdrant authentication

# Redis Configuration
REDIS_PASSWORD=                  # Optional Redis password
CELERY_BROKER_URL=redis://redis:6379/0

# API Keys
API_KEY_1=                       # API authentication keys
API_KEY_2=

# Broker Integration (optional)
CONTAINER_BROKER_URL=http://host.docker.internal:8080
BROKER_REGISTRATION_ENABLED=true
```

## Development Tips

1. **Database Management**: Always use Makefile commands for database operations to ensure consistency
2. **Testing**: Run `make db-verify-init` after database resets to confirm proper initialization
3. **Monitoring**: Use `make dev-tools` to access pgAdmin and Redis Commander for debugging
4. **Logs**: Check `shared_logs` volume for detailed processing logs
5. **Performance**: K-means centroid system significantly improves search speed for large datasets

## Troubleshooting

### Database Issues
```bash
make db-status              # Check connection status
make db-verify-init         # Verify schema initialization
make db-reset-complete      # Full reset if corrupted
```

### Service Issues
```bash
make logs-api               # Check FastAPI logs
make logs-celery            # Check worker logs
make health                 # Verify service health
```

### Search Performance
- Monitor centroid distribution in `database/centroids_model.py`
- Adjust similarity thresholds in environment variables
- Check Qdrant dashboard at http://localhost:6333/dashboard

## Testing Strategy

- Unit tests: `pytest` in FastAPI/tests/
- Integration tests: Test scripts in root directory
- Database verification: `make db-verify-schema`
- API testing: Use FastAPI's built-in `/docs` endpoint