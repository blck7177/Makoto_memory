"""
Core Module
===========

This module contains the core functionalities of the Memory system:
- search_engine: Performs intelligent search across the memory database
- conversation_extractor: Extracts unprocessed conversations from database
- user_profile_generator: Generates comprehensive user profiles from memory nodes
- timeline_generator: Generates timeline data from conversation history
"""

# from .search_engine import SearchEngine  # Removed with pgvector
from .conversation_extractor import ConversationExtractor
from .user_profile_generator import UserProfileGenerator, UserProfile

__all__ = ['ConversationExtractor', 'UserProfileGenerator', 'UserProfile']