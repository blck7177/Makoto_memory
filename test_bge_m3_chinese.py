#!/usr/bin/env python3
"""
Test BGE-M3 model with Chinese text to verify embedding generation
"""

import os
import sys
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Add project root to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from core.embedding_engine import embedding_engine

def test_chinese_embeddings():
    """Test BGE-M3 with Chinese text"""

    # Test words that were showing similarity 1.000
    test_words = [
        "难忘",
        "疯狂",
        "怀念",
        "记忆",
        "回忆",
        "思念"
    ]

    print("🔤 Testing BGE-M3 with Chinese text")
    print("=" * 50)
    print(f"Provider: {os.getenv('EMBEDDING_PROVIDER', 'OPENAI')}")
    print(f"Model: {os.getenv('OLLAMA_MODEL', 'bge-m3')}")
    print(f"Dimensions: {os.getenv('EMBEDDING_DIMENSIONS', '1024')}")
    print(f"Ollama Host: {os.getenv('OLLAMA_HOST', 'localhost')}:{os.getenv('OLLAMA_PORT', '11434')}")
    print()

    # Generate embeddings
    embeddings = {}
    for word in test_words:
        print(f"Generating embedding for: {word}")
        try:
            emb = embedding_engine(word)
            embeddings[word] = emb
            print(f"  ✓ Generated {len(emb)}-dimensional embedding")

            # Check if embedding is all zeros or has very low variance
            emb_array = np.array(emb)
            if np.all(emb_array == 0):
                print(f"  ⚠️ WARNING: Embedding is all zeros!")
            elif np.std(emb_array) < 0.01:
                print(f"  ⚠️ WARNING: Embedding has very low variance (std={np.std(emb_array):.6f})")

        except Exception as e:
            print(f"  ✗ Error: {e}")
            embeddings[word] = None

    print("\n📊 Similarity Matrix:")
    print("-" * 50)

    # Calculate similarity matrix
    words_with_embeddings = [w for w in test_words if embeddings[w] is not None]

    if len(words_with_embeddings) > 1:
        # Print header
        print("      ", end="")
        for word in words_with_embeddings:
            print(f"{word:8}", end="")
        print()

        # Calculate and print similarities
        for i, word1 in enumerate(words_with_embeddings):
            print(f"{word1:6}", end="")
            emb1 = np.array(embeddings[word1]).reshape(1, -1)

            for j, word2 in enumerate(words_with_embeddings):
                emb2 = np.array(embeddings[word2]).reshape(1, -1)
                sim = cosine_similarity(emb1, emb2)[0][0]

                # Highlight suspicious similarities
                if i != j and sim > 0.99:
                    print(f"\033[91m{sim:8.4f}\033[0m", end="")  # Red for very high similarity
                elif i != j and sim > 0.95:
                    print(f"\033[93m{sim:8.4f}\033[0m", end="")  # Yellow for high similarity
                else:
                    print(f"{sim:8.4f}", end="")
            print()

    # Additional diagnostics
    print("\n🔍 Diagnostics:")
    print("-" * 50)

    # Check if embeddings are identical
    if len(words_with_embeddings) > 1:
        for i in range(len(words_with_embeddings)):
            for j in range(i+1, len(words_with_embeddings)):
                word1, word2 = words_with_embeddings[i], words_with_embeddings[j]
                if embeddings[word1] == embeddings[word2]:
                    print(f"⚠️ IDENTICAL embeddings: '{word1}' and '{word2}'")

    # Check first few dimensions of each embedding
    print("\n📈 First 5 dimensions of each embedding:")
    for word in words_with_embeddings:
        emb = embeddings[word][:5]
        emb_str = ", ".join([f"{x:.4f}" for x in emb])
        print(f"{word}: [{emb_str}, ...]")

if __name__ == "__main__":
    test_chinese_embeddings()