#!/usr/bin/env python3
# =============================================================================
# Memory Management Container - Simplified Configuration Setup Script
# =============================================================================

import os
import sys
import shutil
from pathlib import Path

# =============================================================================
# Default Configuration Values
# =============================================================================
DEFAULT_CONFIG = {
    # Core required configuration
    'SECRET_KEY': 'your-secret-key-here-change-this-in-production',
    'JWT_SECRET': 'your-jwt-secret-key-here-change-this-in-production',
    
    # LLM Configuration
    'OPENAI_API_KEY': '',  
    'OPENAI_API_TYPE': 'openai',
    'ANTHROPIC_API_KEY': '',
    'DEEPSEEK_API_KEY': '',
    'AZURE_OPENAI_API_KEY': '',
    'AZURE_OPENAI_ENDPOINT': '',
    'GEMINI_API_KEY': '',
    'QWEN_API_KEY': '',

    # LLM Provider Configuration (one-key switching)
    'LLM_PROVIDER': 'QWEN',  # Options: GEMINI, QWEN, OPENAI, DEEPSEEK, ANTHROPIC, AZURE_OPENAI
    'LLM_MODEL': 'qwen-flash',  # Default model, adjust based on provider

    # Embedding Configuration
    'EMBEDDING_PROVIDER': 'MAKOTO',  # Options: OPENAI, ALIBABA, OLLAMA, MAKOTO
    'EMBEDDING_MODEL': 'bge-m3',  # Changed to bge-m3 for Ollama
    'EMBEDDING_DIMENSIONS': '1024',  # Changed to 1024 for bge-m3

    # Ollama Configuration (for local embedding)
    'OLLAMA_HOST': 'localhost',  # Or specific IP address
    'OLLAMA_PORT': '11434',
    'OLLAMA_MODEL': 'bge-m3',

    # Makoto Self-Provider Configuration (for self-hosted embedding)
    'MAKOTO_PROVIDER_URL': 'http://192.168.0.109:9003',
    
    # Summary Generator Configuration
    'SUMMARY_PROVIDER': 'OPENAI',
    'SUMMARY_MODEL': 'gpt-4o-mini',
    'SUMMARY_MAX_TOKENS': '2000',
    'SUMMARY_TEMPERATURE': '0.2',
    'SUMMARY_TOP_P': '0.9',
    'SUMMARY_TIMEOUT': '60',
    'SUMMARY_RETRY_ATTEMPTS': '3',
    
    # Similarity Threshold Configuration
    'NODE_SIMILARITY_THRESHOLD': '0.85',
    'ENTITY_SIMILARITY_THRESHOLD': '0.85',
    'TOPIC_SIMILARITY_THRESHOLD': '0.85',
    'SCHEMA_SIMILARITY_THRESHOLD': '0.85',
    
    # Container Port Configuration
    'FASTAPI_PORT': '9000',
    'FASTAPI_HOST': '0.0.0.0',
    'POSTGRES_CONVERSATION_PORT': '5433',
    'QDRANT_HTTP_PORT': '6333',
    'QDRANT_GRPC_PORT': '6334',
    'REDIS_PORT': '6379',
    'METRICS_PORT': '9090',
    
    # Database Configuration
    'POSTGRES_CONVERSATION_HOST': 'postgres-conversation',
    'POSTGRES_CONVERSATION_USER': 'postgres',
    'POSTGRES_CONVERSATION_DB': 'conversation_db',
    'POSTGRES_CONVERSATION_PASSWORD': 'conversation123',
    'QDRANT_HOST': 'qdrant',
    'QDRANT_API_KEY': '',
    'REDIS_HOST': 'redis',
    'REDIS_PASSWORD': '',
    'REDIS_DB': '0',
    
    # Environment Configuration
    'ENVIRONMENT': 'development',
    'DEBUG': 'true',
    'LOG_LEVEL': 'INFO',
    'TZ': 'Asia/Shanghai',
    
    # Feature Toggles
    'ENABLE_METRICS': 'true',
    'ENABLE_LLM_MONITORING': 'true',  # Enable LLM usage monitoring and reporting
    'HEALTH_CHECK_ENABLED': 'true',
    'EMBEDDING_CONNECTION_TEST_ENABLED': 'true',  # Test embedding connectivity on startup
    'RATE_LIMIT_ENABLED': 'true',
    'RATE_LIMIT_REQUESTS_PER_MINUTE': '60',
    'CONVERSATION_POLLING_ENABLED': 'true',
    'MEMORY_GENERATION_ENABLED': 'true',
    'SEARCH_FUNCTIONALITY_ENABLED': 'true',
    
    # Memory Processing Configuration
    'MEMORY_BATCH_SIZE': '10',  # Number of conversations to process per batch
    
    # Celery Configuration
    'CELERY_BROKER_URL': 'redis://redis:6379/0',
    'CELERY_RESULT_BACKEND': 'redis://redis:6379/0',
    'CELERY_WORKER_CONCURRENCY': '4',
    
    # Broker Connection Configuration
    'CONTAINER_BROKER_URL': 'http://host.docker.internal:8080',
    'BROKER_REGISTRATION_ENABLED': 'true',
    'CONTAINER_IP': 'localhost',
    'CONTAINER_PORT': '9000',
    'CONTAINER_ID': 'memory-container-1',
    'CONTAINER_NAME': 'Memory Container Instance 1',
    'CONTAINER_DESCRIPTION': 'Integrating test container',
    'ECS_ID': 'ECS-Instance-1',
    'BROKER_REGISTRATION_TIMEOUT': '10',
    'BROKER_REGISTRATION_RETRIES': '3',
    'BROKER_REPORTING_INTERVAL': '60',
    'BROKER_REPORTING_ENABLED': 'true',
    
    # HMAC Authentication Configuration
    'ENABLE_HMAC_AUTH': 'true',  # Set to 'true' to enable HMAC authentication
    'CONTAINER_SERVICE_SECRET': 'makoto-memory-container-key-25-09-10-jieye',  # Must match broker's container secret
    # Security Configuration
    'CORS_ORIGINS': 'http://localhost:3000,http://localhost:8080',
    'API_KEY_1': '',
    'API_KEY_2': '',
}


def quote_value(value):
    """Add quotes to values containing spaces or special characters"""
    if not value:
        return ''
    value_str = str(value)
    # Only add quotes if value contains spaces
    if ' ' in value_str:
        return f'"{value_str}"'
    return value_str


def generate_env_file():
    """Generate .env file from default configuration"""
    env_file = ".env"
    backup_file = ".env.backup"
    
    print("🚀 Memory Management Container - Configuration Generator")
    print("=" * 70)
    
    # Load existing configuration if present
    existing_config = {}
    if os.path.exists(env_file):
        print(f"📁 Found existing {env_file} file")
        # Backup existing file
        shutil.copy2(env_file, backup_file)
        print(f"📋 Backed up existing configuration to {backup_file}")
        
        # Load existing values
        with open(env_file, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, value = line.split('=', 1)
                    # Remove outer quotes if present
                    if value.startswith('"') and value.endswith('"') and len(value) > 1:
                        value = value[1:-1]
                    existing_config[key] = value
    
    # Merge configurations (existing values take precedence)
    final_config = DEFAULT_CONFIG.copy()
    final_config.update(existing_config)
    
    # Generate .env file content
    lines = [
        "# =============================================================================",
        "# Memory Management Container - Configuration File",
        "# Generated automatically by setup_config.py",
        "# =============================================================================",
        "",
        "# 🔑 Core Required Configuration",
        f"SECRET_KEY={quote_value(final_config.get('SECRET_KEY', ''))}",
        f"JWT_SECRET={quote_value(final_config.get('JWT_SECRET', ''))}",
        "",
        "# 🤖 LLM Configuration",
        f"OPENAI_API_KEY={quote_value(final_config.get('OPENAI_API_KEY', ''))}",
        f"OPENAI_API_TYPE={quote_value(final_config.get('OPENAI_API_TYPE', ''))}",
        f"ANTHROPIC_API_KEY={quote_value(final_config.get('ANTHROPIC_API_KEY', ''))}",
        f"DEEPSEEK_API_KEY={quote_value(final_config.get('DEEPSEEK_API_KEY', ''))}",
        f"AZURE_OPENAI_API_KEY={quote_value(final_config.get('AZURE_OPENAI_API_KEY', ''))}",
        f"AZURE_OPENAI_ENDPOINT={quote_value(final_config.get('AZURE_OPENAI_ENDPOINT', ''))}",
        f"GEMINI_API_KEY={quote_value(final_config.get('GEMINI_API_KEY', ''))}",
        f"QWEN_API_KEY={quote_value(final_config.get('QWEN_API_KEY', ''))}",
        "",
        "# 🤖 LLM Provider Configuration (one-key switching)",
        f"LLM_PROVIDER={quote_value(final_config.get('LLM_PROVIDER', 'GEMINI'))}",
        f"LLM_MODEL={quote_value(final_config.get('LLM_MODEL', 'gemini-2.5-flash'))}",
        "",
        "# 🔤 Embedding Configuration",
        f"EMBEDDING_PROVIDER={quote_value(final_config.get('EMBEDDING_PROVIDER', ''))}",
        f"EMBEDDING_MODEL={quote_value(final_config.get('EMBEDDING_MODEL', ''))}",
        f"EMBEDDING_DIMENSIONS={quote_value(final_config.get('EMBEDDING_DIMENSIONS', ''))}",
        "",
        "# 🦙 Ollama Configuration (for local embedding)",
        f"OLLAMA_HOST={quote_value(final_config.get('OLLAMA_HOST', ''))}",
        f"OLLAMA_PORT={quote_value(final_config.get('OLLAMA_PORT', ''))}",
        f"OLLAMA_MODEL={quote_value(final_config.get('OLLAMA_MODEL', ''))}",
        "",
        "# 🎯 Makoto Self-Provider Configuration (for self-hosted embedding)",
        f"MAKOTO_PROVIDER_URL={quote_value(final_config.get('MAKOTO_PROVIDER_URL', ''))}",
        "",
        "# 📝 Summary Generator Configuration",
        f"SUMMARY_PROVIDER={quote_value(final_config.get('SUMMARY_PROVIDER', ''))}",
        f"SUMMARY_MODEL={quote_value(final_config.get('SUMMARY_MODEL', ''))}",
        f"SUMMARY_MAX_TOKENS={quote_value(final_config.get('SUMMARY_MAX_TOKENS', ''))}",
        f"SUMMARY_TEMPERATURE={quote_value(final_config.get('SUMMARY_TEMPERATURE', ''))}",
        f"SUMMARY_TOP_P={quote_value(final_config.get('SUMMARY_TOP_P', ''))}",
        f"SUMMARY_TIMEOUT={quote_value(final_config.get('SUMMARY_TIMEOUT', ''))}",
        f"SUMMARY_RETRY_ATTEMPTS={quote_value(final_config.get('SUMMARY_RETRY_ATTEMPTS', ''))}",
        "",
        "# 🔍 Similarity Threshold Configuration",
        f"NODE_SIMILARITY_THRESHOLD={quote_value(final_config.get('NODE_SIMILARITY_THRESHOLD', ''))}",
        f"ENTITY_SIMILARITY_THRESHOLD={quote_value(final_config.get('ENTITY_SIMILARITY_THRESHOLD', ''))}",
        f"TOPIC_SIMILARITY_THRESHOLD={quote_value(final_config.get('TOPIC_SIMILARITY_THRESHOLD', ''))}",
        f"SCHEMA_SIMILARITY_THRESHOLD={quote_value(final_config.get('SCHEMA_SIMILARITY_THRESHOLD', ''))}",
        "",
        "# 🌐 Container Port Configuration",
        f"FASTAPI_PORT={quote_value(final_config.get('FASTAPI_PORT', ''))}",
        f"FASTAPI_HOST={quote_value(final_config.get('FASTAPI_HOST', ''))}",
        f"POSTGRES_CONVERSATION_PORT={quote_value(final_config.get('POSTGRES_CONVERSATION_PORT', ''))}",
        f"QDRANT_HTTP_PORT={quote_value(final_config.get('QDRANT_HTTP_PORT', ''))}",
        f"QDRANT_GRPC_PORT={quote_value(final_config.get('QDRANT_GRPC_PORT', ''))}",
        f"REDIS_PORT={quote_value(final_config.get('REDIS_PORT', ''))}",
        f"METRICS_PORT={quote_value(final_config.get('METRICS_PORT', ''))}",
        "",
        "# 🗄️ Database Configuration",
        f"POSTGRES_CONVERSATION_HOST={quote_value(final_config.get('POSTGRES_CONVERSATION_HOST', ''))}",
        f"POSTGRES_CONVERSATION_USER={quote_value(final_config.get('POSTGRES_CONVERSATION_USER', ''))}",
        f"POSTGRES_CONVERSATION_DB={quote_value(final_config.get('POSTGRES_CONVERSATION_DB', ''))}",
        f"POSTGRES_CONVERSATION_PASSWORD={quote_value(final_config.get('POSTGRES_CONVERSATION_PASSWORD', ''))}",
        f"QDRANT_HOST={quote_value(final_config.get('QDRANT_HOST', ''))}",
        f"QDRANT_API_KEY={quote_value(final_config.get('QDRANT_API_KEY', ''))}",
        f"REDIS_HOST={quote_value(final_config.get('REDIS_HOST', ''))}",
        f"REDIS_PASSWORD={quote_value(final_config.get('REDIS_PASSWORD', ''))}",
        f"REDIS_DB={quote_value(final_config.get('REDIS_DB', ''))}",
        "",
        "# 🌍 Environment Configuration",
        f"ENVIRONMENT={quote_value(final_config.get('ENVIRONMENT', ''))}",
        f"DEBUG={quote_value(final_config.get('DEBUG', ''))}",
        f"LOG_LEVEL={quote_value(final_config.get('LOG_LEVEL', ''))}",
        f"TZ={quote_value(final_config.get('TZ', ''))}",
        "",
        "# 🔧 Feature Toggles",
        f"ENABLE_METRICS={quote_value(final_config.get('ENABLE_METRICS', ''))}",
        f"ENABLE_LLM_MONITORING={quote_value(final_config.get('ENABLE_LLM_MONITORING', ''))}",
        f"HEALTH_CHECK_ENABLED={quote_value(final_config.get('HEALTH_CHECK_ENABLED', ''))}",
        f"EMBEDDING_CONNECTION_TEST_ENABLED={quote_value(final_config.get('EMBEDDING_CONNECTION_TEST_ENABLED', ''))}",
        f"RATE_LIMIT_ENABLED={quote_value(final_config.get('RATE_LIMIT_ENABLED', ''))}",
        f"RATE_LIMIT_REQUESTS_PER_MINUTE={quote_value(final_config.get('RATE_LIMIT_REQUESTS_PER_MINUTE', ''))}",
        f"CONVERSATION_POLLING_ENABLED={quote_value(final_config.get('CONVERSATION_POLLING_ENABLED', ''))}",
        f"MEMORY_GENERATION_ENABLED={quote_value(final_config.get('MEMORY_GENERATION_ENABLED', ''))}",
        f"SEARCH_FUNCTIONALITY_ENABLED={quote_value(final_config.get('SEARCH_FUNCTIONALITY_ENABLED', ''))}",
        "",
        "# 🧠 Memory Processing Configuration",
        f"MEMORY_BATCH_SIZE={quote_value(final_config.get('MEMORY_BATCH_SIZE', ''))}",
        "",
        "# 🔄 Celery Configuration",
        f"CELERY_BROKER_URL={quote_value(final_config.get('CELERY_BROKER_URL', ''))}",
        f"CELERY_RESULT_BACKEND={quote_value(final_config.get('CELERY_RESULT_BACKEND', ''))}",
        f"CELERY_WORKER_CONCURRENCY={quote_value(final_config.get('CELERY_WORKER_CONCURRENCY', ''))}",
        "",
        "# 🔗 Broker Connection Configuration",
        f"CONTAINER_BROKER_URL={quote_value(final_config.get('CONTAINER_BROKER_URL', ''))}",
        f"BROKER_REGISTRATION_ENABLED={quote_value(final_config.get('BROKER_REGISTRATION_ENABLED', ''))}",
        f"CONTAINER_IP={quote_value(final_config.get('CONTAINER_IP', ''))}",
        f"CONTAINER_PORT={quote_value(final_config.get('CONTAINER_PORT', ''))}",
        f"CONTAINER_ID={quote_value(final_config.get('CONTAINER_ID', ''))}",
        f"CONTAINER_NAME={quote_value(final_config.get('CONTAINER_NAME', ''))}",
        f"CONTAINER_DESCRIPTION={quote_value(final_config.get('CONTAINER_DESCRIPTION', ''))}",
        f"ECS_ID={quote_value(final_config.get('ECS_ID', ''))}",
        f"BROKER_REGISTRATION_TIMEOUT={quote_value(final_config.get('BROKER_REGISTRATION_TIMEOUT', ''))}",
        f"BROKER_REGISTRATION_RETRIES={quote_value(final_config.get('BROKER_REGISTRATION_RETRIES', ''))}",
        f"BROKER_REPORTING_INTERVAL={quote_value(final_config.get('BROKER_REPORTING_INTERVAL', ''))}",
        f"BROKER_REPORTING_ENABLED={quote_value(final_config.get('BROKER_REPORTING_ENABLED', ''))}",
        "",
        "# 🔐 HMAC Authentication Configuration",
        f"ENABLE_HMAC_AUTH={quote_value(final_config.get('ENABLE_HMAC_AUTH', ''))}",
        f"CONTAINER_SERVICE_SECRET={quote_value(final_config.get('CONTAINER_SERVICE_SECRET', ''))}",
        "",
        "# 🔒 Security Configuration",
        f"CORS_ORIGINS={quote_value(final_config.get('CORS_ORIGINS', ''))}",
        f"API_KEY_1={quote_value(final_config.get('API_KEY_1', ''))}",
        f"API_KEY_2={quote_value(final_config.get('API_KEY_2', ''))}",
        ""
    ]
    
    # Write to file
    with open(env_file, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    
    print(f"✅ Generated {env_file} successfully")
    
    # Display summary
    print("\n📋 Configuration Summary:")
    print("-" * 40)
    print(f"🌐 Environment: {final_config.get('ENVIRONMENT', 'development')}")
    print(f"🚀 FastAPI Port: {final_config.get('FASTAPI_PORT', '8000')}")
    print(f"🐛 Debug Mode: {final_config.get('DEBUG', 'true')}")
    print(f"🕐 Timezone: {final_config.get('TZ', 'Asia/Shanghai')}")
    print(f"🤖 LLM Provider: {final_config.get('LLM_PROVIDER', 'GEMINI')}")
    print(f"📝 LLM Model: {final_config.get('LLM_MODEL', 'gemini-2.5-flash')}")
    print(f"🔤 Embedding Provider: {final_config.get('EMBEDDING_PROVIDER', 'OPENAI')}")
    print(f"📊 Embedding Model: {final_config.get('EMBEDDING_MODEL', 'text-embedding-3-small')}")
    print(f"📐 Embedding Dimensions: {final_config.get('EMBEDDING_DIMENSIONS', '1536')}")
    if final_config.get('EMBEDDING_PROVIDER') == 'OLLAMA':
        print(f"🦙 Ollama Host: {final_config.get('OLLAMA_HOST', 'localhost')}:{final_config.get('OLLAMA_PORT', '11434')}")
    elif final_config.get('EMBEDDING_PROVIDER') == 'MAKOTO':
        print(f"🎯 Makoto Provider URL: {final_config.get('MAKOTO_PROVIDER_URL', 'http://192.168.0.109:9003')}")
    print("=" * 70)
    
    return True


def main():
    """Main function"""
    try:
        success = generate_env_file()
        sys.exit(0 if success else 1)
    except Exception as e:
        print(f"❌ Error generating configuration: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()