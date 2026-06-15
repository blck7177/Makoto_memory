"""
Script to generate embeddings for all predefined schemas
This generates embeddings that can be stored in SQL for fast schema matching
"""

import os
import json
import sys
from typing import List, Dict, Any
import numpy as np
from openai import OpenAI

# Add project root to path
sys.path.append(os.path.join(os.path.dirname(__file__), '../..'))

# Import SCHEMA_POOL from schema_pool
from core.schema_pool import SCHEMA_POOL

def generate_embeddings(api_key: str) -> Dict[str, List[float]]:
    """
    Generate embeddings for all predefined schemas
    
    Args:
        api_key: OpenAI API key (kept for backward compatibility, not used)
        
    Returns:
        Dictionary mapping schema names to their embeddings
    """
    from core.embedding_engine import embedding_engine
    
    schema_embeddings = {}
    
    print("Generating embeddings for predefined schemas...")

    # Generate all embeddings in one batch for efficiency
    import os
    dimension = int(os.getenv('EMBEDDING_DIMENSIONS', '768'))
    embeddings = embedding_engine(SCHEMA_POOL, dimension=dimension)
    
    # Map embeddings back to schemas
    for i, schema in enumerate(SCHEMA_POOL):
        print(f"Processing: {schema}")
        schema_embeddings[schema] = embeddings[i]
        
    return schema_embeddings

def save_embeddings(embeddings: Dict[str, List[float]], output_file: str):
    """
    Save embeddings to a JSON file
    
    Args:
        embeddings: Dictionary of schema names to embeddings
        output_file: Path to output file
    """
    # Convert numpy arrays to lists if needed
    serializable_embeddings = {}
    for schema, embedding in embeddings.items():
        if isinstance(embedding, np.ndarray):
            serializable_embeddings[schema] = embedding.tolist()
        else:
            serializable_embeddings[schema] = embedding
    
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(serializable_embeddings, f, ensure_ascii=False, indent=2)
    
    print(f"Embeddings saved to: {output_file}")

def generate_sql_insert_statements(embeddings: Dict[str, List[float]], user_id: str = "system"):
    """
    Generate SQL insert statements for schema embeddings
    
    Args:
        embeddings: Dictionary of schema names to embeddings
        user_id: User ID to associate with schemas (default: "system")
        
    Returns:
        SQL insert statements as string
    """
    sql_statements = []
    
    # Create table if not exists
    sql_statements.append("""
-- Create schema embeddings table if not exists
CREATE TABLE IF NOT EXISTS schema_embeddings (
    id SERIAL PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL,
    schema_name VARCHAR(255) NOT NULL,
    embedding VECTOR(1536) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(user_id, schema_name)
);

-- Create index for faster similarity searches
CREATE INDEX IF NOT EXISTS idx_schema_embeddings_user_id ON schema_embeddings(user_id);
""")
    
    # Generate insert statements
    sql_statements.append("\n-- Insert predefined schema embeddings")
    for schema, embedding in embeddings.items():
        # Convert embedding to PostgreSQL array format
        embedding_str = '{' + ','.join(map(str, embedding)) + '}'
        
        sql = f"""
INSERT INTO schema_embeddings (user_id, schema_name, embedding)
VALUES ('{user_id}', '{schema}', '{embedding_str}')
ON CONFLICT (user_id, schema_name) DO UPDATE 
SET embedding = EXCLUDED.embedding, created_at = CURRENT_TIMESTAMP;"""
        
        sql_statements.append(sql)
    
    return '\n'.join(sql_statements)

def main():
    """Main function to generate embeddings and SQL statements"""
    
    # Get API key from environment
    api_key = os.getenv('OPENAI_API_KEY')
    if not api_key:
        print("Error: OPENAI_API_KEY not found in environment variables")
        sys.exit(1)
    
    # Generate embeddings
    embeddings = generate_embeddings(api_key)
    
    # Save embeddings to JSON file
    output_json = "schema_embeddings.json"
    save_embeddings(embeddings, output_json)
    
    # Generate SQL statements
    sql_statements = generate_sql_insert_statements(embeddings)
    
    # Save SQL statements
    output_sql = "schema_embeddings_init.sql"
    with open(output_sql, 'w', encoding='utf-8') as f:
        f.write(sql_statements)
    
    print(f"SQL statements saved to: {output_sql}")
    
    # Print summary
    print(f"\nGenerated embeddings for {len(embeddings)} schemas")
    print(f"Embedding dimension: {len(next(iter(embeddings.values())))}")

if __name__ == "__main__":
    main()