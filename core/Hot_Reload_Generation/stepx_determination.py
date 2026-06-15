"""
StepX: Determination Step
Decides whether to continue with the full pipeline based on keyword comparison

This step runs after Step 2 to compare new keywords with cached keywords.
If there are >= 6 new keywords, the pipeline continues.
Otherwise, it stops early.
"""

import logging
from typing import Dict, Any, List, Set, Optional
from datetime import datetime
import json
import redis

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class StepXDetermination:
    """
    StepX: Determine whether to continue pipeline execution
    by comparing new keywords with cached keywords
    """
    
    def __init__(self, new_keyword_threshold: int = 6):
        """
        Args:
            new_keyword_threshold: Minimum new keywords required to continue
        """
        self.new_keyword_threshold = new_keyword_threshold
        self.redis_client = None
        
    def _get_redis_client(self) -> redis.Redis:
        """Get or create Redis client"""
        if not self.redis_client:
            try:
                self.redis_client = redis.Redis(
                    host='redis',
                    port=6379,
                    db=0,
                    decode_responses=True
                )
                # Test connection
                self.redis_client.ping()
                logger.info("Connected to Redis successfully")
            except Exception as e:
                logger.warning(f"Failed to connect to Redis: {e}. Using mock mode.")
                self.redis_client = None
        return self.redis_client
    
    def _get_cached_keywords(self, user_id: str) -> List[str]:
        """
        Get cached keywords from Redis
        
        Returns:
            List of cached keyword strings
        """
        try:
            client = self._get_redis_client()
            if not client:
                logger.warning("No Redis connection, returning empty cache")
                return []
            
            # Get the main hot reload memory
            memory_key = f"hot_reload:memory:{user_id}"
            memory_data = client.hget(memory_key, "keywords")
            
            if memory_data:
                # Parse JSON string to get keyword list
                keywords = json.loads(memory_data)
                
                # Handle both string list and dict list formats
                keyword_strings = []
                for kw in keywords:
                    if isinstance(kw, str):
                        keyword_strings.append(kw)
                    elif isinstance(kw, dict) and "keyword" in kw:
                        keyword_strings.append(kw["keyword"])
                    else:
                        logger.warning(f"Unexpected keyword format: {kw}")
                
                logger.info(f"Found {len(keyword_strings)} cached keywords for user {user_id}")
                return keyword_strings
            else:
                logger.info(f"No cached keywords found for user {user_id} (initial run)")
                return []
                
        except Exception as e:
            logger.error(f"Error getting cached keywords: {e}")
            return []
    
    def _save_keyword_comparison(self, user_id: str, comparison_result: Dict[str, Any]):
        """
        Save comparison result to Redis for monitoring
        """
        try:
            client = self._get_redis_client()
            if not client:
                return
            
            # Save to step0 history
            history_key = f"hot_reload:stepx_history:{user_id}"
            client.hset(history_key, mapping={
                "last_check_time": datetime.now().isoformat(),
                "last_comparison": json.dumps(comparison_result),
                "decision": str(comparison_result.get("should_continue", False))  # Convert bool to string
            })
            
            # Update statistics
            stats = client.hgetall(history_key)
            total_checks = int(stats.get("total_checks", 0)) + 1
            total_executions = int(stats.get("total_executions", 0))
            if comparison_result.get("should_continue"):
                total_executions += 1
            else:
                skip_count = int(stats.get("skip_count", 0)) + 1
                client.hset(history_key, "skip_count", skip_count)
            
            client.hset(history_key, mapping={
                "total_checks": total_checks,
                "total_executions": total_executions
            })
            
            logger.info(f"Saved comparison result. Total checks: {total_checks}, Executions: {total_executions}")
            
        except Exception as e:
            logger.error(f"Error saving comparison result: {e}")
    
    async def execute(self, user_id: str, dependencies: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute StepX: Compare keywords and determine whether to continue
        
        Args:
            user_id: User identifier
            dependencies: Should contain 'last5_keywords' from step2
            
        Returns:
            StepXResult dict with determination decision
        """
        logger.info(f"Executing StepX determination for user: {user_id}")
        
        try:
            # Get last5_keywords from Step2 output
            step2_result = dependencies.get("step2", {})
            last5_keywords = step2_result.get("last5_keywords", [])
            
            if not last5_keywords:
                logger.warning("No last5_keywords found, continuing pipeline by default")
                return {
                    "should_continue": True,
                    "reason": "no_keywords_to_compare",
                    "new_keywords_count": 0,
                    "cached_keywords_count": 0,
                    "comparison_details": {}
                }
            
            # Extract keyword strings from last5_keywords
            new_keyword_strings = set()
            for kw in last5_keywords:
                keyword = kw.get("keyword", "").strip().lower()
                if keyword:
                    new_keyword_strings.add(keyword)
            
            logger.info(f"Extracted {len(new_keyword_strings)} unique keywords from last 5 conversations")
            
            # Get cached keywords
            cached_keywords = self._get_cached_keywords(user_id)
            # Now cached_keywords is guaranteed to be a list of strings
            cached_keyword_set = set(k.lower() for k in cached_keywords if k)
            
            # Calculate new unique keywords
            new_unique_keywords = new_keyword_strings - cached_keyword_set
            overlap_keywords = new_keyword_strings & cached_keyword_set
            
            # Make determination
            should_continue = len(new_unique_keywords) >= self.new_keyword_threshold
            
            # Initial condition: if no cached keywords, always continue
            if not cached_keywords:
                should_continue = True
                reason = "initial_run"
                logger.info("Initial run detected (no cached keywords), continuing pipeline")
            elif should_continue:
                reason = f"found_{len(new_unique_keywords)}_new_keywords"
                logger.info(f"Found {len(new_unique_keywords)} new keywords (>= {self.new_keyword_threshold}), continuing pipeline")
            else:
                reason = f"only_{len(new_unique_keywords)}_new_keywords"
                logger.info(f"Only {len(new_unique_keywords)} new keywords (< {self.new_keyword_threshold}), skipping pipeline")
            
            # Prepare comparison details
            comparison_details = {
                "new_keywords": list(new_keyword_strings),
                "cached_keywords": cached_keywords[:20],  # Limit for display
                "new_unique": list(new_unique_keywords),
                "overlap": list(overlap_keywords),
                "threshold": self.new_keyword_threshold
            }
            
            # Prepare result
            result = {
                "should_continue": should_continue,
                "reason": reason,
                "new_keywords_count": len(new_keyword_strings),
                "new_unique_count": len(new_unique_keywords),
                "cached_keywords_count": len(cached_keywords),
                "overlap_count": len(overlap_keywords),
                "comparison_details": comparison_details,
                "executed_at": datetime.now().isoformat()
            }
            
            # Save comparison result
            self._save_keyword_comparison(user_id, result)
            
            return result
            
        except Exception as e:
            logger.error(f"Error in StepX determination: {e}")
            # On error, continue pipeline by default
            return {
                "should_continue": True,
                "reason": f"error_occurred: {str(e)}",
                "new_keywords_count": 0,
                "cached_keywords_count": 0,
                "comparison_details": {},
                "error": str(e)
            }