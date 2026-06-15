"""
Embedding Cache for Memory Processing Pipeline

This module provides a simple cache for embeddings to avoid duplicate API calls
between Step 5 (Duplication Check) and Step 6 (Qdrant Storage).
"""

from typing import Dict, List, Optional
import hashlib


class EmbeddingCache:
    """
    Simple in-memory cache for embeddings during a single processing session.
    This avoids duplicate OpenAI API calls between steps.
    """
    
    def __init__(self):
        """Initialize empty cache"""
        self._cache: Dict[str, List[float]] = {}
        self._hits = 0
        self._misses = 0
    
    def _get_cache_key(self, text: str) -> str:
        """
        Generate a cache key for the given text.
        Uses MD5 hash for consistent keys.
        """
        return hashlib.md5(text.encode('utf-8')).hexdigest()
    
    def get(self, text: str) -> Optional[List[float]]:
        """
        Get embedding from cache if it exists.
        
        Args:
            text: The text to look up
            
        Returns:
            Embedding vector if cached, None otherwise
        """
        key = self._get_cache_key(text)
        embedding = self._cache.get(key)
        
        if embedding is not None:
            self._hits += 1
        else:
            self._misses += 1
            
        return embedding
    
    def set(self, text: str, embedding: List[float]) -> None:
        """
        Store an embedding in the cache.
        
        Args:
            text: The text that was embedded
            embedding: The embedding vector
        """
        key = self._get_cache_key(text)
        self._cache[key] = embedding
    
    def clear(self) -> None:
        """Clear all cached embeddings"""
        self._cache.clear()
        self._hits = 0
        self._misses = 0
    
    def get_stats(self) -> Dict[str, int]:
        """
        Get cache statistics.
        
        Returns:
            Dict with cache stats
        """
        total_requests = self._hits + self._misses
        hit_rate = (self._hits / total_requests * 100) if total_requests > 0 else 0
        
        return {
            "hits": self._hits,
            "misses": self._misses,
            "total_requests": total_requests,
            "hit_rate": hit_rate,
            "cached_items": len(self._cache)
        }
    
    def print_stats(self) -> None:
        """Print cache statistics"""
        stats = self.get_stats()
        print(f"\n[Embedding Cache Stats]")
        print(f"  - Cache hits: {stats['hits']}")
        print(f"  - Cache misses: {stats['misses']}")
        print(f"  - Hit rate: {stats['hit_rate']:.1f}%")
        print(f"  - Cached items: {stats['cached_items']}")


# Global cache instance to be shared across steps
_global_cache: Optional[EmbeddingCache] = None


def get_embedding_cache() -> EmbeddingCache:
    """
    Get or create the global embedding cache.
    
    Returns:
        The global EmbeddingCache instance
    """
    global _global_cache
    if _global_cache is None:
        _global_cache = EmbeddingCache()
    return _global_cache


def clear_embedding_cache() -> None:
    """Clear the global embedding cache"""
    global _global_cache
    if _global_cache is not None:
        _global_cache.clear()