#!/usr/bin/env python3
"""
Generate Qdrant backup for agent memory nodes
This script creates embeddings for all nodes in s4_uuid_nodes.json
and saves them as a backup for quick restoration in Qdrant
"""

import json
import os
import sys
from datetime import datetime
from typing import Dict, List, Any
import logging

# Set OpenAI API key before importing embedding engine
os.environ.setdefault('OPENAI_API_KEY', os.getenv('OPENAI_API_KEY', ''))

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.embedding_engine import embedding_engine, get_embedding_dimension, get_embedding_provider

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def load_uuid_nodes(file_path: str) -> Dict[str, Any]:
    """Load UUID nodes from JSON file"""
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Failed to load UUID nodes: {e}")
        raise


def generate_embeddings_for_nodes(nodes: List[Dict[str, Any]], batch_size: int = 20) -> List[Dict[str, Any]]:
    """
    Generate embeddings for all nodes based on their 'question' field
    Uses batch processing for efficiency
    
    Args:
        nodes: List of node dictionaries
        batch_size: Number of texts to process in each batch
    
    Returns:
        List of nodes with embeddings added
    """
    nodes_with_embeddings = []
    total_nodes = len(nodes)
    
    logger.info(f"Starting embedding generation for {total_nodes} nodes")
    logger.info(f"Using provider: {get_embedding_provider()}, dimension: {get_embedding_dimension()}")
    logger.info(f"Batch size: {batch_size}")
    
    # Prepare all texts and track their indices
    texts_to_embed = []
    node_indices = []
    
    for i, node in enumerate(nodes):
        # Get the question field for embedding
        question = node.get('question', '')
        if not question:
            # Fallback to name if question is empty
            question = node.get('name', '')
        
        if not question:
            logger.warning(f"Node {node.get('id')} has no question or name, skipping")
            continue
        
        texts_to_embed.append(question)
        node_indices.append(i)
    
    if not texts_to_embed:
        logger.error("No texts to embed found")
        return []
    
    logger.info(f"Prepared {len(texts_to_embed)} texts for embedding")
    
    # Process in batches
    all_embeddings = []
    for batch_start in range(0, len(texts_to_embed), batch_size):
        batch_end = min(batch_start + batch_size, len(texts_to_embed))
        batch_texts = texts_to_embed[batch_start:batch_end]
        
        try:
            logger.info(f"Processing batch {batch_start//batch_size + 1}/{(len(texts_to_embed) + batch_size - 1)//batch_size} (texts {batch_start+1}-{batch_end})")
            
            # Generate embeddings for the batch
            batch_embeddings = embedding_engine(batch_texts, dimension=get_embedding_dimension())
            
            # If single text was passed, ensure it's wrapped in a list
            if isinstance(batch_embeddings[0], float):
                batch_embeddings = [batch_embeddings]
            
            all_embeddings.extend(batch_embeddings)
            
        except Exception as e:
            logger.error(f"Failed to generate embeddings for batch {batch_start//batch_size + 1}: {e}")
            # Add None for failed embeddings
            all_embeddings.extend([None] * len(batch_texts))
    
    # Combine nodes with their embeddings
    for idx, (node_idx, embedding) in enumerate(zip(node_indices, all_embeddings)):
        if embedding is None:
            logger.warning(f"Skipping node {nodes[node_idx].get('id')} due to embedding failure")
            continue
        
        node = nodes[node_idx]
        node_with_embedding = {
            **node,
            'embedding': embedding,
            'embedding_text': texts_to_embed[idx]  # Store the text used for embedding
        }
        nodes_with_embeddings.append(node_with_embedding)
    
    logger.info(f"Successfully generated embeddings for {len(nodes_with_embeddings)}/{total_nodes} nodes")
    return nodes_with_embeddings


def create_qdrant_backup(nodes_with_embeddings: List[Dict[str, Any]], metadata: Dict[str, Any]) -> Dict[str, Any]:
    """
    Create a Qdrant backup structure with nodes and their embeddings
    
    Args:
        nodes_with_embeddings: List of nodes with embeddings
        metadata: Original metadata from the nodes file
    
    Returns:
        Complete backup dictionary
    """
    backup = {
        'metadata': {
            **metadata,
            'backup_created_at': datetime.now().isoformat(),
            'embedding_provider': get_embedding_provider(),
            'embedding_model': os.getenv('EMBEDDING_MODEL', 'text-embedding-3-small'),
            'embedding_dimension': get_embedding_dimension(),
            'total_nodes_with_embeddings': len(nodes_with_embeddings)
        },
        'collection_config': {
            'name': 'user_id_agent',
            'vector_size': get_embedding_dimension(),
            'distance': 'COSINE'
        },
        'nodes': []
    }
    
    # Format nodes for Qdrant storage
    for node in nodes_with_embeddings:
        qdrant_node = {
            'id': node['id'],
            'vector': node['embedding'],
            'payload': {
                'record_type': 'agent_node',
                'label': node.get('name', ''),
                'question': node.get('question', ''),
                'explanation': node.get('explanation', ''),
                'type': node.get('type', ''),
                'level': node.get('level', ''),
                'children': node.get('children', []),
                'parent': node.get('parent'),
                'created_at': node.get('created_at', datetime.now().isoformat()),
                'embedding_text': node.get('embedding_text', '')
            }
        }
        backup['nodes'].append(qdrant_node)
    
    return backup


def save_backup(backup: Dict[str, Any], output_path: str):
    """Save backup to JSON file"""
    try:
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(backup, f, ensure_ascii=False, indent=2)
        logger.info(f"Backup saved to {output_path}")
    except Exception as e:
        logger.error(f"Failed to save backup: {e}")
        raise


def main():
    """Main function to generate Qdrant backup"""
    # File paths
    input_file = 's4_uuid_nodes.json'
    output_file = 'agent_qdrant_backup.json'
    
    # Check if input file exists
    if not os.path.exists(input_file):
        logger.error(f"Input file {input_file} not found")
        sys.exit(1)
    
    try:
        # Load nodes
        logger.info(f"Loading nodes from {input_file}")
        data = load_uuid_nodes(input_file)
        nodes = data.get('nodes', [])
        metadata = data.get('metadata', {})
        
        if not nodes:
            logger.error("No nodes found in the input file")
            sys.exit(1)
        
        # Generate embeddings
        nodes_with_embeddings = generate_embeddings_for_nodes(nodes)
        
        if not nodes_with_embeddings:
            logger.error("No embeddings were generated")
            sys.exit(1)
        
        # Create backup
        logger.info("Creating Qdrant backup structure")
        backup = create_qdrant_backup(nodes_with_embeddings, metadata)
        
        # Save backup
        save_backup(backup, output_file)
        
        # Print summary
        print("\n" + "="*50)
        print("BACKUP GENERATION COMPLETE")
        print("="*50)
        print(f"Total nodes processed: {len(nodes)}")
        print(f"Nodes with embeddings: {len(nodes_with_embeddings)}")
        print(f"Backup saved to: {output_file}")
        print(f"Embedding provider: {get_embedding_provider()}")
        print(f"Embedding dimension: {get_embedding_dimension()}")
        print(f"File size: {os.path.getsize(output_file) / (1024*1024):.2f} MB")
        print("="*50)
        
    except Exception as e:
        logger.error(f"Backup generation failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()