"""
Agent Query Router
Simple endpoint for querying agent collection in Qdrant
"""

import logging
import sys
import os
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

# Add parent directory to path
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))

from database.qdrant_client import initialize_qdrant_client
from database.qdrant_model import QdrantModel

# Setup logging
logger = logging.getLogger(__name__)

# Create router
router = APIRouter(
    prefix="/agent",
    tags=["agent"],
    responses={404: {"description": "Not found"}},
)

# =============================================================================
# Request/Response Models
# =============================================================================

class AgentQueryRequest(BaseModel):
    """Request model for agent query"""
    query: str = Field(..., description="Query text (e.g., '什么是家庭成员')")
    user_id: str = Field(..., description="User ID for agent collection")

class AgentQueryResult(BaseModel):
    """Single query result"""
    score: float = Field(..., description="Similarity score")
    question: str = Field(..., description="The question field from the node")
    explanation: str = Field(..., description="The explanation field from the node")
    node_id: str = Field(..., description="The node ID")
    node_type: Optional[str] = Field(None, description="Type of node (category/entity)")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")

class AgentQueryResponse(BaseModel):
    """Response model for agent query"""
    query: str = Field(..., description="Original query")
    user_id: str = Field(..., description="User ID")
    results: List[AgentQueryResult] = Field(..., description="Query results")
    count: int = Field(..., description="Number of results")
    message: str = Field(..., description="Status message")

# =============================================================================
# Endpoints
# =============================================================================

@router.post("/query", response_model=AgentQueryResponse)
async def query_agent_collection(request: AgentQueryRequest):
    """
    Query the agent collection with a text query.
    
    - Performs embedding on the query text
    - Searches in the user's agent collection
    - Returns top 2 results with threshold 0.85
    - Returns empty list if no matches found
    """
    try:
        logger.info(f"Agent query request - User: {request.user_id}, Query: {request.query}")
        
        # Initialize Qdrant client and model
        try:
            # Check if we're running in Docker (use 'qdrant' host) or locally (use 'localhost')
            import socket
            try:
                socket.gethostbyname('qdrant')
                qdrant_host = 'qdrant'
            except socket.gaierror:
                qdrant_host = 'localhost'
            
            client = initialize_qdrant_client(host=qdrant_host, port=6334)
            
            # Create model for agent collection
            # Check if user_id already has _agent suffix (from broker)
            if request.user_id.endswith('_agent'):
                agent_collection_name = request.user_id
                # Remove _agent suffix for QdrantModel initialization
                base_user_id = request.user_id[:-6]  # Remove '_agent' suffix
            else:
                agent_collection_name = f"{request.user_id}_agent"
                base_user_id = request.user_id
            
            model = QdrantModel(client, base_user_id)
            
            # Override collection name to use agent collection
            model.collection_name = agent_collection_name
            
            logger.info(f"Searching in collection: {agent_collection_name}")
            
        except Exception as e:
            logger.error(f"Failed to initialize Qdrant client: {e}")
            raise HTTPException(status_code=500, detail=f"Database connection failed: {str(e)}")
        
        # Perform search
        try:
            # Search with threshold 0.85 and limit 2
            # search_chunks expects text, not vector - it will generate embedding internally
            results = model.search_chunks(
                request.query,
                limit=2,
                score_threshold=0.85
            )
            
            logger.info(f"Search completed, found {len(results)} results")
            
        except Exception as e:
            logger.error(f"Search failed: {e}")
            # If collection doesn't exist, return empty results
            if "not found" in str(e).lower() or "does not exist" in str(e).lower():
                return AgentQueryResponse(
                    query=request.query,
                    user_id=request.user_id,
                    results=[],
                    count=0,
                    message=f"No agent collection found for user {request.user_id}"
                )
            raise HTTPException(status_code=500, detail=f"Search failed: {str(e)}")
        
        # Format results
        formatted_results = []
        for result in results:
            payload = result.get('payload', {})
            formatted_result = AgentQueryResult(
                score=result.get('score', 0.0),
                question=payload.get('question', ''),
                explanation=payload.get('explanation', ''),
                node_id=result.get('id', ''),
                node_type=payload.get('type', None),
                metadata={
                    'name': payload.get('name', ''),
                    'level': payload.get('level', ''),
                    'children': payload.get('children', []),
                    'parent': payload.get('parent', None)
                }
            )
            formatted_results.append(formatted_result)
        
        # Return response
        return AgentQueryResponse(
            query=request.query,
            user_id=request.user_id,
            results=formatted_results,
            count=len(formatted_results),
            message="Query successful" if formatted_results else "No results found above threshold"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error in agent query: {e}")
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

@router.get("/health")
async def agent_health_check():
    """
    Health check endpoint for agent query service
    """
    return {
        "status": "healthy",
        "service": "agent_query",
        "message": "Agent query service is running"
    }