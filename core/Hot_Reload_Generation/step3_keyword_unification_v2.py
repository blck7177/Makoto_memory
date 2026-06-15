"""
Step 3: Keyword Unification V2
Returns independent result without modifying state

Changes:
- Implements StepInterface pattern
- Returns Step3Result dict with unified keywords and jump allocations
- Doesn't modify input state
"""

import asyncio
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime
import json
import sys
import os
import numpy as np

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

# Try to import dependencies
try:
    from database.qdrant_model import QdrantModel
    from database.qdrant_client import QdrantLocalClient
    QDRANT_AVAILABLE = True
except ImportError:
    QDRANT_AVAILABLE = False
    # Mock for testing
    class QdrantModel:
        def __init__(self, *args, **kwargs):
            pass
        def similarity_search_node(self, embedding, threshold, limit):
            return []
        def search_by_payload(self, payload_key, payload_value, limit):
            return []
        def search_by_filter(self, filter_conditions, limit, with_vectors):
            return []
    class QdrantLocalClient:
        def __init__(self, *args, **kwargs):
            pass
        def get_client(self):
            return None

# We need to generate embeddings directly, not use cache from another graph
async def get_embedding(text: str) -> List[float]:
    """Generate embedding for text using unified embedding engine"""
    try:
        from core.embedding_engine import embedding_engine
        import os
        dimension = int(os.getenv('EMBEDDING_DIMENSIONS', '768'))
        return embedding_engine(text, dimension=dimension)
    except Exception as e:
        logger.error(f"Failed to generate embedding: {e}")
        # Return a mock embedding as fallback
        import hashlib
        hash_val = int(hashlib.md5(text.encode()).hexdigest()[:8], 16)
        import random
        random.seed(hash_val)
        import os
        dimension = int(os.getenv('EMBEDDING_DIMENSIONS', '768'))
        return [random.random() for _ in range(dimension)]

async def get_embeddings_batch(texts: List[str]) -> List[List[float]]:
    """Generate embeddings for multiple texts using unified embedding engine"""
    try:
        from core.embedding_engine import embedding_engine
        
        # Let the embedding engine handle batching internally
        # It knows the limits for each provider
        logger.info(f"  Generating embeddings for {len(texts)} texts")
        import os
        dimension = int(os.getenv('EMBEDDING_DIMENSIONS', '768'))
        all_embeddings = embedding_engine(texts, dimension=dimension)
        
        return all_embeddings
    except Exception as e:
        logger.error(f"Failed to generate batch embeddings: {e}")
        # Return mock embeddings as fallback
        embeddings = []
        for text in texts:
            import hashlib
            hash_val = int(hashlib.md5(text.encode()).hexdigest()[:8], 16)
            import random
            random.seed(hash_val)
            embeddings.append([random.random() for _ in range(1536)])
        return embeddings

# Import the jump lookup table
try:
    from jump_lookup_table_fixed import JUMP_LOOKUP_FIXED
except ImportError:
    try:
        from .jump_lookup_table_fixed import JUMP_LOOKUP_FIXED
    except ImportError:
        # Fallback to empty lookup table
        JUMP_LOOKUP_FIXED = {}

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class Step3KeywordUnification:
    """
    Step 3: Unify keywords with existing entities and allocate jumps
    Returns independent result dict
    
    Quality scoring:
    - Quality 3: similarity >= 0.85 (excellent match)
    - Quality 2: 0.7 <= similarity < 0.85 (good match)
    - Quality 1: 0.5 <= similarity < 0.7 (acceptable match)
    - Dropped: similarity < 0.5 (poor match)
    """
    
    def __init__(self, similarity_threshold: float = 0.5):
        """
        Args:
            similarity_threshold: Minimum similarity for entity matching (lowered to 0.5)
        """
        self.similarity_threshold = similarity_threshold
        self.qdrant_model = None  # Will be initialized per user in execute()
    
    def _calculate_keyword_quality(self, similarity_score: float) -> int:
        """
        Calculate keyword quality based on similarity score
        
        Returns:
            3: similarity >= 0.85 (excellent)
            2: 0.7 <= similarity < 0.85 (good)
            1: 0.5 <= similarity < 0.7 (acceptable)
            0: similarity < 0.5 (dropped)
        """
        if similarity_score >= 0.85:
            return 3
        elif similarity_score >= 0.7:
            return 2
        elif similarity_score >= 0.5:
            return 1
        else:
            return 0  # Will be dropped
    
    async def execute(self, user_id: str, dependencies: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute step 3: Unify keywords and allocate jumps
        
        Args:
            user_id: User identifier
            dependencies: Should contain 'keywords' from step 2
            
        Returns:
            Step3Result dict with unified keywords and jump allocations
        """
        logger.info(f"Unifying keywords for user: {user_id}")
        
        # Get keywords from dependencies
        keywords = dependencies.get("keywords", [])
        
        if not keywords:
            logger.warning("No keywords provided")
            return {
                "keywords": [],
                "jump_allocations": [],
                "unified_count": 0,
                "unmatched_count": 0,
                "similarity_threshold": self.similarity_threshold,
                "error": "No keywords to process"
            }
        
        logger.info(f"Processing {len(keywords)} keywords")
        
        try:
            # Initialize QdrantModel for this user if available
            if QDRANT_AVAILABLE:
                try:
                    qdrant_client = QdrantLocalClient(host="qdrant", port=6333)  # Use Docker service name
                    self.qdrant_model = QdrantModel(
                        client=qdrant_client,
                        user_id=user_id,
                        openai_api_key=os.getenv('OPENAI_API_KEY')
                    )
                except Exception as e:
                    logger.warning(f"Failed to initialize Qdrant: {e}")
                    self.qdrant_model = None
            
            # Step 1: Unify keywords with entities
            unified_keywords = await self._unify_keywords(keywords, user_id)
            
            # Step 2: Filter keywords based on quality (drop those below 0.5 similarity)
            cleaned_keywords = []
            dropped_keywords = []
            
            for kw in unified_keywords:
                similarity = kw.get("similarity_score", 0.0)
                quality = self._calculate_keyword_quality(similarity)
                
                if quality > 0:  # Keep if quality is 1, 2, or 3
                    kw["keyword_quality"] = quality
                    cleaned_keywords.append(kw)
                    logger.info(f"  ✅ Kept: {kw.get('keyword')} -> {kw.get('entity_label')} (quality={quality}, sim={similarity:.3f})")
                else:
                    dropped_keywords.append(kw)
                    logger.info(f"  ❌ Dropped: {kw.get('keyword')} (similarity={similarity:.3f} < 0.5)")
            
            # Step 3: Get jump allocations from lookup table (only for cleaned keywords)
            # Handle both numeric score and score_num fields
            scores = []
            for kw in cleaned_keywords:
                # Try score_num first (from new Step2), then score (legacy), default to 4
                score = kw.get("score_num") or kw.get("score", 4)
                # If score is string, try to convert or use default
                if isinstance(score, str):
                    score = 4  # Default for string scores
                scores.append(score)
            logger.info(f"Original scores for jump allocation: {scores}")
            jump_allocations = self._get_jump_allocations(scores) if cleaned_keywords else []
            
            # Calculate statistics
            unified_count = sum(1 for kw in cleaned_keywords if kw.get("unified", False))
            unmatched_count = 0  # All cleaned keywords are matched (unmatched ones are dropped)
            dropped_count = len(dropped_keywords)
            
            # Prepare result
            result = {
                "keywords": cleaned_keywords,  # Only return cleaned keywords
                "all_keywords": unified_keywords,  # Keep all for reference
                "dropped_keywords": dropped_keywords,
                "jump_allocations": jump_allocations,
                "unified_count": unified_count,
                "unmatched_count": unmatched_count,
                "dropped_count": dropped_count,
                "similarity_threshold": self.similarity_threshold,
                "total_jumps_allocated": sum(jump_allocations) if jump_allocations else 0,
                "keyword_quality_distribution": {
                    "quality_3": sum(1 for kw in cleaned_keywords if kw.get("keyword_quality") == 3),
                    "quality_2": sum(1 for kw in cleaned_keywords if kw.get("keyword_quality") == 2),
                    "quality_1": sum(1 for kw in cleaned_keywords if kw.get("keyword_quality") == 1),
                    "dropped": dropped_count
                }
            }
            
            logger.info(f"✅ Kept {len(cleaned_keywords)}/{len(keywords)} keywords after quality filtering")
            logger.info(f"❌ Dropped {dropped_count} low-quality keywords")
            logger.info(f"Quality distribution: Q3={result['keyword_quality_distribution']['quality_3']}, Q2={result['keyword_quality_distribution']['quality_2']}, Q1={result['keyword_quality_distribution']['quality_1']}")
            logger.info(f"Jump allocations: {jump_allocations}")
            logger.info(f"Total jumps: {sum(jump_allocations) if jump_allocations else 0}")
            
            return result
            
        except Exception as e:
            logger.error(f"Error in keyword unification: {e}")
            
            # Return error result with original keywords
            return {
                "keywords": keywords,
                "jump_allocations": [1] * len(keywords),  # Default 1 jump each
                "unified_count": 0,
                "unmatched_count": len(keywords),
                "similarity_threshold": self.similarity_threshold,
                "error": str(e)
            }
    
    async def _unify_keywords(self, keywords: List[Dict[str, Any]], user_id: str) -> List[Dict[str, Any]]:
        """
        Unify keywords with existing entities in Qdrant
        Optimized to use batch embedding generation
        """
        # Step 1: Extract all keyword texts for batch embedding
        keyword_texts = [kw.get("keyword", "") for kw in keywords]
        
        logger.info(f"Generating embeddings for {len(keyword_texts)} keywords in batch...")
        
        # Step 2: Generate all embeddings in batch
        try:
            embeddings = await get_embeddings_batch(keyword_texts)
        except Exception as e:
            logger.error(f"Failed to generate batch embeddings: {e}")
            # Fallback to individual processing if batch fails
            embeddings = []
            for text in keyword_texts:
                try:
                    emb = await get_embedding(text)
                    embeddings.append(emb)
                except:
                    embeddings.append(None)
        
        # Step 3: Process each keyword with its embedding
        unified_keywords = []
        
        for i, kw in enumerate(keywords):
            keyword = kw.get("keyword", "")
            entity_type = kw.get("entity_type", "Other")
            embedding = embeddings[i] if i < len(embeddings) else None
            
            logger.info(f"Processing keyword: {keyword} (type: {entity_type})")
            
            if embedding is None:
                # Failed to get embedding
                unified_keywords.append({
                    **kw,
                    "unified": False,
                    "entity_label": None,
                    "similarity_score": 0.0
                })
                logger.info(f"  No embedding available")
                continue
            
            # Search for similar entities in Qdrant
            matched_entity = await self._find_matching_entity(
                embedding=embedding,
                entity_type=entity_type,
                user_id=user_id
            )
            
            if matched_entity:
                # Keyword unified with existing entity
                similarity = matched_entity.get("similarity", 0.0)
                unified_keywords.append({
                    **kw,
                    "unified": True,
                    "entity_label": matched_entity["label"],
                    "entity_uuid": matched_entity.get("uuid"),
                    "similarity_score": similarity
                })
                logger.info(f"  Found match: {matched_entity['label']} (sim: {similarity:.3f})")
            else:
                # No matching entity found - will be dropped
                unified_keywords.append({
                    **kw,
                    "unified": False,
                    "entity_label": None,
                    "similarity_score": 0.0
                })
                logger.info(f"  No match found (will be dropped)")
        
        return unified_keywords
    
    async def _find_matching_entity(
        self, 
        embedding: List[float], 
        entity_type: str,
        user_id: str
    ) -> Optional[Dict[str, Any]]:
        """
        Find matching entity in Qdrant
        """
        if not self.qdrant_model:
            return None
            
        try:
            # Build filter for entity search
            filter_conditions = {
                "must": [
                    {"key": "record_type", "match": {"value": "entity"}},
                    {"key": "user_id", "match": {"value": user_id}}
                ]
            }
            
            # Add entity type filter if not "Other"
            if entity_type != "Other":
                filter_conditions["must"].append({
                    "key": "entity_type", 
                    "match": {"value": entity_type}
                })
            
            # Build filter for entity search
            filter_conditions = {
                "must": [
                    {"key": "record_type", "match": {"value": "entity"}}
                ]
            }
            
            # Add entity type filter if specified and not "Other"
            if entity_type and entity_type != "Other":
                filter_conditions["must"].append({
                    "key": "entity_type",
                    "match": {"value": entity_type}
                })
            
            # Search for similar entities with filter
            results = await asyncio.to_thread(
                self.qdrant_model.similarity_search_node,
                embedding=embedding,
                threshold=0.3,  # Use low threshold to get matches
                limit=5,  # Only need top 5 entities
                filter_conditions=filter_conditions  # Filter for entities only
            )
            
            if results and len(results) > 0:
                # Return the most similar entity (already sorted by Qdrant)
                best_match = results[0]
                payload = best_match.get("payload", {})
                return {
                    "label": payload.get("label", ""),
                    "uuid": payload.get("original_uuid", ""),
                    "similarity": best_match.get("similarity", 0.0),
                    "entity_type": payload.get("entity_type", "")
                }
            
            return None
            
        except Exception as e:
            logger.error(f"Error searching for entity: {e}")
            return None
    
    def _get_jump_allocations(self, scores: List[int]) -> List[int]:
        """
        Get jump allocations from the lookup table
        """
        # Ensure scores are in valid range [1, 7]
        scores = [max(1, min(7, s)) for s in scores]
        
        # Sort scores in descending order (required by lookup table)
        scores_sorted = sorted(scores, reverse=True)
        
        # Adjust scores to match lookup table format
        # Rules: size 1 = [7], size >= 2 = exactly 2 sevens
        adjusted_scores = self._adjust_scores_for_lookup(scores_sorted)
        
        if scores_sorted != adjusted_scores:
            logger.info(f"📊 Adjusted scores for lookup table matching:")
            logger.info(f"   Original sorted: {scores_sorted}")
            logger.info(f"   Adjusted:        {adjusted_scores}")
        
        # Create lookup key
        lookup_key = json.dumps(adjusted_scores)
        
        # Get jump allocation from table
        if lookup_key in JUMP_LOOKUP_FIXED:
            jumps_json = JUMP_LOOKUP_FIXED[lookup_key]
            jumps = json.loads(jumps_json)
            
            # Map back to original order
            # First map adjusted to original sorted
            if len(adjusted_scores) != len(scores_sorted):
                # We modified the list, need to handle mapping
                jumps = jumps[:len(scores)]  # Take only what we need
            
            # Then map sorted to original order
            sorted_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
            original_jumps = [0] * len(scores)
            for i, idx in enumerate(sorted_indices):
                if i < len(jumps):
                    original_jumps[idx] = jumps[i]
            
            return original_jumps
        else:
            # Should not happen with adjustment
            logger.error(f"Still no match after adjustment: {adjusted_scores}")
            # Fallback: allocate based on score thresholds
            jumps = []
            for score in scores:
                if score >= 6:
                    jumps.append(3)
                elif score >= 4:
                    jumps.append(2)
                else:
                    jumps.append(1)
            return jumps
    
    def _adjust_scores_for_lookup(self, scores: List[int]) -> List[int]:
        """
        Adjust scores to match lookup table format
        Rules:
        - Size 1: must be [7]
        - Size >= 2: must have exactly 2 sevens at the beginning
        """
        n = len(scores)
        
        if n == 0:
            return []
        elif n == 1:
            return [7]  # Single keyword always becomes [7]
        else:
            # Size >= 2: need exactly 2 sevens
            # Count existing sevens
            num_sevens = sum(1 for s in scores if s == 7)
            
            if num_sevens == 2:
                # Already correct
                return scores
            elif num_sevens < 2:
                # Need to add sevens at the beginning
                # Add sevens and drop from the end to maintain size
                sevens_to_add = 2 - num_sevens
                adjusted = [7] * 2 + [s for s in scores if s != 7]
                # Keep only n elements (drop from end)
                return adjusted[:n]
            else:
                # Too many sevens, keep only first 2
                adjusted = [7, 7]
                for s in scores:
                    if s != 7:
                        adjusted.append(s)
                    elif len([x for x in adjusted if x == 7]) < 2:
                        adjusted.append(7)
                # Keep only n elements
                return adjusted[:n]


async def test_step3():
    """Test Step 3 independently"""
    
    step3 = Step3KeywordUnification(similarity_threshold=0.85)
    
    # Mock keywords from step 2
    mock_keywords = [
        {"keyword": "Makoto项目", "score": 7, "entity_type": "Concept"},
        {"keyword": "Claude", "score": 7, "entity_type": "Tool"},
        {"keyword": "困难", "score": 5, "entity_type": "Emotion"},
        {"keyword": "调试", "score": 4, "entity_type": "Concept"},
        {"keyword": "AI Agent", "score": 6, "entity_type": "Concept"},
        {"keyword": "进度", "score": 3, "entity_type": "Concept"},
        {"keyword": "Python", "score": 4, "entity_type": "Tool"}
    ]
    
    # Execute with dependencies
    result = await step3.execute(
        user_id="test_user",
        dependencies={"keywords": mock_keywords}
    )
    
    # Save result
    output_file = "test_data/step3_result_v2.json"
    os.makedirs("test_data", exist_ok=True)
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    
    print(f"✅ Step 3 result saved to {output_file}")
    
    # Print summary
    print("\n" + "=" * 60)
    print("STEP 3 RESULT SUMMARY")
    print("=" * 60)
    print(f"Keywords processed: {len(mock_keywords)}")
    print(f"Unified: {result['unified_count']}")
    print(f"Unmatched: {result['unmatched_count']}")
    print(f"Total jumps allocated: {result['total_jumps_allocated']}")
    
    print("\nKeyword -> Entity Mapping:")
    for kw, jumps in zip(result['keywords'], result['jump_allocations']):
        status = "✅" if kw.get('unified') else "❌"
        entity = kw.get('entity_label', 'N/A')
        print(f"  {status} {kw['keyword']} -> {entity} ({jumps} jumps)")


if __name__ == "__main__":
    asyncio.run(test_step3())