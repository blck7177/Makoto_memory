#!/bin/bash

# =============================================================================
# Run Conversation API Test Script
# =============================================================================

echo "🚀 Starting Conversation API Test"
echo "=================================="

# Change to the project root directory
cd "$(dirname "$0")/../.."

# Check if the test file exists
if [ ! -f "FastAPI/tests/test_conversation_api.py" ]; then
    echo "❌ Test file not found: FastAPI/tests/test_conversation_api.py"
    exit 1
fi

# Check if the chat data file exists
if [ ! -f "data/input/chat_simu_1.json" ]; then
    echo "❌ Chat data file not found: data/input/chat_simu_1.json"
    exit 1
fi

# Check if Python virtual environment exists
if [ ! -d "venv" ]; then
    echo "❌ Virtual environment not found. Please create one first."
    exit 1
fi

# Activate virtual environment
echo "🔧 Activating virtual environment..."
source venv/bin/activate

# Install required dependencies if not already installed
echo "📦 Installing required dependencies..."
pip install requests > /dev/null 2>&1

# Run the test
echo "🧪 Running conversation API test..."
python FastAPI/tests/test_conversation_api.py

# Check exit code
if [ $? -eq 0 ]; then
    echo "✅ Test completed successfully!"
else
    echo "❌ Test failed!"
    exit 1
fi

echo "🎉 Done!" 