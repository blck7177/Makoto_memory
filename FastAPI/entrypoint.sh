#!/bin/bash

# =============================================================================
# Memory Management Container - Entrypoint Script
# =============================================================================

set -e

echo "🚀 Starting Memory Management Container..."

# =============================================================================
# Automatic Configuration Setup
# =============================================================================

# Function to auto-generate configuration
auto_setup_config() {
    echo "🔧 Auto-generating configuration..."
    
    # Check if setup_config.py exists
    if [ -f "/app/setup_config.py" ]; then
        echo "📝 Running automatic configuration setup..."
        
        # Run setup_config.py to generate configuration
        if python3 /app/setup_config.py; then
            echo "✅ Configuration setup completed successfully"
            
            # Source the generated .env file if it exists
            if [ -f "/app/.env" ]; then
                echo "📁 Loading generated configuration..."
                set -a  # Automatically export all variables
                source /app/.env
                set +a  # Stop auto-exporting
                echo "✅ Configuration loaded successfully"
            fi
        else
            echo "⚠️ Configuration setup encountered issues, but continuing with startup..."
            echo "   Container will use existing environment variables"
        fi
    else
        echo "⚠️ setup_config.py not found, skipping automatic configuration"
    fi
}

# Run automatic configuration setup
auto_setup_config

# =============================================================================
# Configuration Validation
# =============================================================================

# Function to validate required environment variables
validate_env() {
    local required_vars=(
        "SECRET_KEY"
        "JWT_SECRET"
        "POSTGRES_CONVERSATION_PASSWORD"
    )
    
    local missing_vars=()
    
    echo "🔍 Validating required environment variables..."
    
    # Check core required variables
    for var in "${required_vars[@]}"; do
        if [ -z "${!var}" ]; then
            missing_vars+=("$var")
        fi
    done
    
    # Check if at least one LLM provider is configured
    local has_llm=false
    if [ -n "$OPENAI_API_KEY" ] || [ -n "$ANTHROPIC_API_KEY" ] || [ -n "$DEEPSEEK_API_KEY" ] || [ -n "$AZURE_OPENAI_API_KEY" ] || [ -n "$LOCAL_LLM_BASE_URL" ]; then
        has_llm=true
    fi
    
    if [ "$has_llm" = false ]; then
        echo "❌ ERROR: At least one LLM provider must be configured:"
        echo "   - OPENAI_API_KEY"
        echo "   - ANTHROPIC_API_KEY"
        echo "   - DEEPSEEK_API_KEY"
        echo "   - AZURE_OPENAI_API_KEY"
        echo "   - LOCAL_LLM_BASE_URL"
        exit 1
    fi
    
    if [ ${#missing_vars[@]} -gt 0 ]; then
        echo "❌ ERROR: Missing required environment variables:"
        printf "   - %s\n" "${missing_vars[@]}"
        echo ""
        echo "Please run 'python3 setup_config.py' to configure the application"
        echo "Or set these variables in your .env file"
        exit 1
    fi
    
    # Display selected LLM provider
    echo "✅ All required environment variables are set"
    echo "🤖 LLM Provider: ${SELECTED_PROVIDER:-OPENAI}"
    echo "🎯 LLM Model: ${SELECTED_MODEL:-gpt-4o-mini}"
}

# Function to validate broker configuration
validate_broker_config() {
    echo "🔗 Validating broker configuration..."
    
    # Check if broker registration is enabled
    local broker_enabled="${BROKER_REGISTRATION_ENABLED:-true}"
    
    if [ "$broker_enabled" != "true" ]; then
        echo "⚠️ Broker registration is disabled, skipping validation"
        return 0
    fi
    
    local errors=()
    
    # Validate CONTAINER_BROKER_URL
    if [ -z "$CONTAINER_BROKER_URL" ]; then
        errors+=("CONTAINER_BROKER_URL is required when broker registration is enabled")
    elif ! [[ "$CONTAINER_BROKER_URL" =~ ^https?:// ]]; then
        errors+=("CONTAINER_BROKER_URL must start with http:// or https://")
    fi
    
    # Validate CONTAINER_IP
    if [ -z "$CONTAINER_IP" ]; then
        errors+=("CONTAINER_IP is required when broker registration is enabled")
    elif ! is_valid_ip_or_hostname "$CONTAINER_IP"; then
        errors+=("CONTAINER_IP format is invalid: $CONTAINER_IP")
    fi
    
    # Validate CONTAINER_PORT
    if [ -z "$CONTAINER_PORT" ]; then
        errors+=("CONTAINER_PORT is required when broker registration is enabled")
    elif ! [[ "$CONTAINER_PORT" =~ ^[0-9]+$ ]]; then
        errors+=("CONTAINER_PORT must be a number")
    elif [ "$CONTAINER_PORT" -lt 1 ] || [ "$CONTAINER_PORT" -gt 65535 ]; then
        errors+=("CONTAINER_PORT must be between 1 and 65535")
    fi
    
    # Validate CONTAINER_ID
    if [ -z "$CONTAINER_ID" ]; then
        errors+=("CONTAINER_ID is required when broker registration is enabled")
    elif [ ${#CONTAINER_ID} -lt 3 ]; then
        errors+=("CONTAINER_ID must be at least 3 characters long")
    elif ! [[ "$CONTAINER_ID" =~ ^[a-zA-Z0-9_-]+$ ]]; then
        errors+=("CONTAINER_ID can only contain letters, numbers, hyphens, and underscores")
    fi
    
    # Validate CONTAINER_NAME
    if [ -z "$CONTAINER_NAME" ]; then
        errors+=("CONTAINER_NAME is required when broker registration is enabled")
    elif [ ${#CONTAINER_NAME} -lt 3 ]; then
        errors+=("CONTAINER_NAME must be at least 3 characters long")
    fi
    
    # Validate timeout settings
    local timeout="${BROKER_REGISTRATION_TIMEOUT:-10}"
    if ! [[ "$timeout" =~ ^[0-9]+$ ]]; then
        errors+=("BROKER_REGISTRATION_TIMEOUT must be a number")
    elif [ "$timeout" -lt 1 ] || [ "$timeout" -gt 300 ]; then
        errors+=("BROKER_REGISTRATION_TIMEOUT must be between 1 and 300 seconds")
    fi
    
    local retries="${BROKER_REGISTRATION_RETRIES:-3}"
    if ! [[ "$retries" =~ ^[0-9]+$ ]]; then
        errors+=("BROKER_REGISTRATION_RETRIES must be a number")
    elif [ "$retries" -lt 1 ] || [ "$retries" -gt 10 ]; then
        errors+=("BROKER_REGISTRATION_RETRIES must be between 1 and 10")
    fi
    
    local interval="${BROKER_REPORTING_INTERVAL:-60}"
    if ! [[ "$interval" =~ ^[0-9]+$ ]]; then
        errors+=("BROKER_REPORTING_INTERVAL must be a number")
    elif [ "$interval" -lt 10 ] || [ "$interval" -gt 3600 ]; then
        errors+=("BROKER_REPORTING_INTERVAL must be between 10 and 3600 seconds")
    fi
    
    # Report errors
    if [ ${#errors[@]} -gt 0 ]; then
        echo "❌ ERROR: Broker configuration validation failed:"
        printf "   - %s\n" "${errors[@]}"
        echo ""
        echo "💡 To fix these issues:"
        echo "   1. Run 'python3 setup_config.py' to reconfigure broker settings"
        echo "   2. Or manually set the required environment variables in your .env file"
        echo "   3. Or disable broker registration by setting BROKER_REGISTRATION_ENABLED=false"
        echo ""
        exit 1
    fi
    
    echo "✅ Broker configuration is valid"
    return 0
}

# Helper function to validate IP address or hostname
is_valid_ip_or_hostname() {
    local value="$1"
    
    # Check if it's a valid IP address
    if [[ "$value" =~ ^([0-9]{1,3}\.){3}[0-9]{1,3}$ ]]; then
        # Validate IP address ranges
        IFS='.' read -ra ADDR <<< "$value"
        for i in "${ADDR[@]}"; do
            if [ "$i" -gt 255 ]; then
                return 1
            fi
        done
        return 0
    fi
    
    # Check if it's a valid hostname
    if [[ "$value" =~ ^[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?(\.[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)*$ ]]; then
        return 0
    fi
    
    # Allow special values
    if [ "$value" = "0.0.0.0" ] || [ "$value" = "localhost" ] || [ "$value" = "host.docker.internal" ]; then
        return 0
    fi
    
    return 1
}

# Function to create necessary directories
setup_directories() {
    echo "📁 Setting up directories..."
    
    local dirs=(
        "/app/data"
        "/app/logs"
        "/app/celerybeat-schedule"
    )
    
    for dir in "${dirs[@]}"; do
        if [ ! -d "$dir" ]; then
            mkdir -p "$dir"
            echo "✅ Created directory: $dir"
        fi
    done
    
    # Set permissions if running as root
    if [ "$(id -u)" = "0" ]; then
        chown -R app:app /app/data /app/logs /app/celerybeat-schedule 2>/dev/null || true
        chmod 755 /app/celerybeat-schedule 2>/dev/null || true
    fi
}

# Function to wait for services
wait_for_services() {
    echo "⏳ Waiting for dependent services..."
    
    # PostgreSQL Vector DB removed with pgvector
    
    # Wait for PostgreSQL Conversation DB
    if [ -n "$POSTGRES_CONVERSATION_HOST" ]; then
        echo "   Waiting for PostgreSQL Conversation DB on port ${POSTGRES_CONVERSATION_PORT:-5433}..."
        while ! nc -z "$POSTGRES_CONVERSATION_HOST" "${POSTGRES_CONVERSATION_PORT:-5433}"; do
            sleep 1
        done
        echo "✅ PostgreSQL Conversation DB is ready"
    fi
    
    # Wait for Qdrant
    if [ -n "$QDRANT_HOST" ]; then
        echo "   Waiting for Qdrant on port ${QDRANT_HTTP_PORT:-6333}..."
        while ! nc -z "$QDRANT_HOST" "${QDRANT_HTTP_PORT:-6333}"; do
            sleep 1
        done
        echo "✅ Qdrant is ready"
    fi
    
    # Wait for Redis
    if [ -n "$REDIS_HOST" ]; then
        echo "   Waiting for Redis on port ${REDIS_PORT:-6379}..."
        while ! nc -z "$REDIS_HOST" "${REDIS_PORT:-6379}"; do
            sleep 1
        done
        echo "✅ Redis is ready"
    fi
}

# Function to test embedding connection
test_embedding_connection() {
    # Check if embedding test is enabled
    local test_enabled="${EMBEDDING_CONNECTION_TEST_ENABLED:-true}"

    if [ "$test_enabled" != "true" ]; then
        echo "⏭️  Embedding connection test is disabled, skipping..."
        return 0
    fi

    echo "🔌 Testing embedding provider connection..."

    # Run the test script
    if python3 /app/test_embedding_connection.py; then
        echo "✅ Embedding connection test passed"
        return 0
    else
        echo ""
        echo "❌ CRITICAL: Embedding connection test failed"
        echo "   Container startup aborted to prevent runtime errors"
        echo ""
        exit 1
    fi
}

# Function to generate secure keys for development
generate_dev_keys() {
    if [ "$ENVIRONMENT" = "development" ] && [ "$SECRET_KEY" = "your-secret-key-here-change-this-in-production" ]; then
        echo "🔑 Generating secure development keys..."
        
        # Generate a random secret key
        export SECRET_KEY=$(python3 -c "import secrets; print(secrets.token_urlsafe(32))")
        echo "✅ Generated new SECRET_KEY for development"
        
        # Generate JWT secret if not set
        if [ "$JWT_SECRET" = "your-jwt-secret-key" ]; then
            export JWT_SECRET=$(python3 -c "import secrets; print(secrets.token_urlsafe(32))")
            echo "✅ Generated new JWT_SECRET for development"
        fi
        
        echo "⚠️  Note: These are temporary keys for development only!"
    fi
}

# Function to register with broker (only for FastAPI service)
register_with_broker() {
    # 只有FastAPI服务需要注册
    if [ "${SERVICE_NAME:-}" != "fastapi" ]; then
        return 0
    fi
    
    echo "🔗 Running broker registration..."
    
    # 运行简单的注册脚本
    if python3 /app/register_broker.py; then
        echo "✅ Broker registration completed successfully"
    else
        echo "❌ Broker registration failed, stopping container startup"
        exit 1
    fi
}

# =============================================================================
# Main Setup Process
# =============================================================================

echo "🔍 Validating environment configuration..."
validate_env

# Validate broker configuration
validate_broker_config

echo "📁 Setting up directories..."
setup_directories

# Only generate dev keys if in development and using defaults
if [ "$ENVIRONMENT" = "development" ]; then
    generate_dev_keys
fi

# Only wait for services if not in development or if explicitly requested
if [ "$ENVIRONMENT" != "development" ] || [ "$WAIT_FOR_SERVICES" = "true" ]; then
    wait_for_services
fi

# Test embedding connection before starting application
test_embedding_connection

# Register with broker after services are ready
register_with_broker

echo "🎉 Setup complete! Starting application..."
echo "📊 Environment: $ENVIRONMENT"
echo "🐛 Debug mode: ${DEBUG:-false}"
echo "🔗 Application will be available at: http://localhost:${FASTAPI_PORT:-8000}"

# =============================================================================
# Start Application
# =============================================================================

# Execute the main command
exec "$@" 