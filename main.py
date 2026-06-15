#!/usr/bin/env python3
"""
Memory System - Main Entry Point
=================================

This is the main entry point for the Memory System project.
It provides access to the core functionalities:
- Summary Generation: Generate structured summaries from conversation data
- Search Engine: Intelligent search across the memory database

Usage:
    python main.py --mode summary --input data/input/chat_simu_1.json
    python main.py --mode search --query "我的前女友今天突然联系我了，我应该怎么回复她？"
"""

import sys
import os
import argparse
import json
from datetime import datetime

# Add project root to path
sys.path.append(os.path.dirname(__file__))

from core.search_engine import test_search_functionality
from utils.logger import create_pipeline_logger

def main():
    """Main entry point for the Memory System."""
    parser = argparse.ArgumentParser(description="Memory System - AI-powered conversation analysis and search")
    
    parser.add_argument("--mode", choices=["summary", "search"], required=True,
                       help="Operation mode: summary generation or search")
    
    # Summary mode arguments
    parser.add_argument("--input", type=str,
                       help="Input JSON file for summary generation")
    parser.add_argument("--output", type=str,
                       help="Output file for summary results")
    
    # Search mode arguments  
    parser.add_argument("--query", type=str,
                       help="Search query string")
    parser.add_argument("--user-id", type=str, default="1cea5db3-0b1f-4f3d-97c9-10fc9763a051",
                       help="User ID for search (default: test user)")
    
    # Common arguments
    parser.add_argument("--api-key", type=str,
                       help="OpenAI API key (optional, will use environment variable if not provided)")
    parser.add_argument("--verbose", action="store_true",
                       help="Enable verbose logging")
    
    args = parser.parse_args()
    
    # Setup logging
    logger = create_pipeline_logger("Memory_System_Main")
    
    if args.verbose:
        logger.logger.setLevel("DEBUG")
    
    try:
        if args.mode == "summary":
            run_summary_mode(args, logger)
        elif args.mode == "search":
            run_search_mode(args, logger)
    except Exception as e:
        logger.log_error(f"Error in {args.mode} mode: {e}")
        sys.exit(1)

def run_summary_mode(args, logger):
    """Run summary generation mode."""
    if not args.input:
        raise ValueError("--input is required for summary mode")
    
    if not os.path.exists(args.input):
        raise FileNotFoundError(f"Input file not found: {args.input}")
    
    logger.log_info(f"Starting summary generation for file: {args.input}")
    
    # Load input data
    with open(args.input, 'r', encoding='utf-8') as f:
        input_data = json.load(f)
    
    # Summary generation functionality has been removed
    print("Summary generation mode is no longer available.")
    print("This functionality has been removed from the system.")

def run_search_mode(args, logger):
    """Run search mode."""
    if not args.query:
        raise ValueError("--query is required for search mode")
    
    logger.log_info(f"Starting search for query: {args.query}")
    
    # Set up environment variable if API key provided
    if args.api_key:
        os.environ["OPENAI_API_KEY"] = args.api_key
    
    # Run search functionality
    print(f"Searching for: {args.query}")
    print(f"User ID: {args.user_id}")
    
    # Use the existing test_search_functionality
    test_search_functionality(api_key=args.api_key, user_id=args.user_id)

if __name__ == "__main__":
    main() 