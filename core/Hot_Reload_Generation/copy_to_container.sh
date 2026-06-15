#!/bin/bash

# Copy updated files to memory-fastapi container
# This script copies all the modified V2 files to the running container

echo "📦 Copying Hot Reload Generation files to memory-fastapi container..."

# Base directory
BASE_DIR="/Users/jieye/Memory/container/core/Hot_Reload_Generation"
CONTAINER_NAME="memory-fastapi"
TARGET_DIR="/app/core/Hot_Reload_Generation"

# Check if container is running
if ! docker ps | grep -q $CONTAINER_NAME; then
    echo "❌ Container $CONTAINER_NAME is not running!"
    echo "Please start the container first with: docker-compose up -d"
    exit 1
fi

echo "✅ Container $CONTAINER_NAME is running"

# List of files to copy (all modified files)
FILES=(
    # Core graph files
    "hot_reload_graph_v2.py"
    "hot_reload_state_v2.py"
    
    # Step implementations
    "step1_conversation_extraction_v2.py"
    "step2_keyword_extraction_v2.py"
    "stepx_determination.py"  # NEW: StepX determination logic
    "step3_keyword_unification_v2.py"
    "step4_spread_collection_v2.py"
    "step5_summary_generation.py"  # Step 5 for summary
    
    # Test and utilities
    "test_hot_reload_pipeline.py"
    "jump_lookup_table_fixed.py"
    "generate_jump_lookup_fixed.py"
    
    # Test files for individual steps
    "test_qdrant_search.py"
    "test_qdrant_or_search.py"
    
    # Documentation
    "Core_Formulas.md"
    "hot_reload_build_plan.md"
)

# Copy each file
echo "📂 Copying files to $TARGET_DIR..."
for file in "${FILES[@]}"; do
    if [ -f "$BASE_DIR/$file" ]; then
        docker cp "$BASE_DIR/$file" "$CONTAINER_NAME:$TARGET_DIR/$file"
        if [ $? -eq 0 ]; then
            echo "  ✅ $file"
        else
            echo "  ❌ Failed to copy $file"
        fi
    else
        echo "  ⚠️  $file not found, skipping..."
    fi
done

# Create test_data directory in container if it doesn't exist
echo ""
echo "📁 Creating test_data directory..."
docker exec $CONTAINER_NAME mkdir -p "$TARGET_DIR/test_data"

# Copy test data if exists
if [ -d "$BASE_DIR/test_data" ]; then
    echo "📂 Copying test_data directory..."
    docker cp "$BASE_DIR/test_data" "$CONTAINER_NAME:$TARGET_DIR/"
    echo "  ✅ test_data directory copied"
fi

echo ""
echo "✨ File copy completed!"
echo ""
echo "To test the pipeline in the container, run:"
echo "  docker exec -it $CONTAINER_NAME bash"
echo "  cd /app/core/Hot_Reload_Generation"
echo "  python test_hot_reload_pipeline.py"