#!/usr/bin/env python3
"""
Embedding Connection Test Script
Tests embedding provider connectivity during container startup
If the test fails, the container will not start

This script is called by entrypoint.sh during container initialization
to ensure the embedding service is properly configured and reachable
before the main application starts.
"""

import os
import sys
import logging
import socket
from typing import Tuple

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def print_failure_banner(provider: str, error_message: str, troubleshooting_tips: list):
    """Print a prominent failure banner with ASCII art"""
    banner = """
╔═══════════════════════════════════════════════════════════════════════════╗
║                                                                             ║
║   ⚠️  ⚠️  ⚠️      EMBEDDING CONNECTION TEST FAILED      ⚠️  ⚠️  ⚠️        ║
║                                                                             ║
╠═══════════════════════════════════════════════════════════════════════════╣
║                                                                             ║
"""

    # Add provider and error
    banner += f"║   Provider: {provider:<63} ║\n"
    banner += f"║   Error: {error_message:<66} ║\n"
    banner += "║                                                                             ║\n"

    # Add troubleshooting tips
    if troubleshooting_tips:
        banner += "║   Please check:                                                             ║\n"
        for tip in troubleshooting_tips:
            banner += f"║   • {tip:<72} ║\n"
        banner += "║                                                                             ║\n"

    # Add disable instructions
    banner += "║   To disable this check, set:                                               ║\n"
    banner += "║   EMBEDDING_CONNECTION_TEST_ENABLED=false                                   ║\n"
    banner += "║                                                                             ║\n"
    banner += "╚═══════════════════════════════════════════════════════════════════════════╝"

    print(banner, file=sys.stderr)


def test_makoto_connection() -> Tuple[bool, str]:
    """Test Makoto Self-Provider connection"""
    logger.info("Testing MAKOTO provider connection...")

    # Check required configuration
    provider_url = os.getenv('MAKOTO_PROVIDER_URL')
    if not provider_url:
        return False, "MAKOTO_PROVIDER_URL not configured"

    logger.info(f"   Provider URL: {provider_url}")

    try:
        # Import here to avoid loading heavy dependencies if test is disabled
        from core.embedding_engine import embedding_engine

        logger.info("   Sending test embedding request...")

        # Perform actual embedding test with timeout
        import signal

        def timeout_handler(signum, frame):
            raise TimeoutError("Request timed out after 10 seconds")

        # Set 10-second timeout (Unix only)
        if hasattr(signal, 'SIGALRM'):
            signal.signal(signal.SIGALRM, timeout_handler)
            signal.alarm(10)

        try:
            result = embedding_engine("startup_connection_test")

            # Cancel alarm
            if hasattr(signal, 'SIGALRM'):
                signal.alarm(0)

            # Validate response
            if not isinstance(result, list):
                return False, "Invalid response format (expected list)"

            dimension = len(result)
            expected_dimension = int(os.getenv('EMBEDDING_DIMENSIONS', '1024'))

            if dimension != expected_dimension:
                return False, f"Invalid dimension: got {dimension}, expected {expected_dimension}"

            logger.info(f"   ✓ Response dimension: {dimension}")
            logger.info(f"   ✓ Connection successful")
            return True, "Connection test passed"

        except TimeoutError as e:
            return False, f"Connection timeout: {str(e)}"
        finally:
            # Ensure alarm is cancelled
            if hasattr(signal, 'SIGALRM'):
                signal.alarm(0)

    except ConnectionError as e:
        return False, f"Cannot connect to provider: {str(e)}"

    except Exception as e:
        logger.error(f"Unexpected error during connection test: {str(e)}", exc_info=True)
        return False, f"Test failed: {str(e)}"


def test_openai_connection() -> Tuple[bool, str]:
    """Test OpenAI connection"""
    logger.info("Testing OPENAI provider connection...")

    # Check API key exists
    api_key = os.getenv('OPENAI_API_KEY')
    if not api_key:
        return False, "OPENAI_API_KEY not configured"

    # Validate key format
    if not api_key.startswith('sk-'):
        return False, "OPENAI_API_KEY has invalid format (should start with 'sk-')"

    logger.info("   ✓ API key configured")
    logger.info("   ✓ API key format valid")

    # Optionally test actual connection (can be expensive)
    test_strict = os.getenv('EMBEDDING_CONNECTION_TEST_STRICT', 'false').lower() == 'true'

    if test_strict:
        logger.info("   Strict mode: Testing actual API connection...")
        try:
            from core.embedding_engine import embedding_engine
            result = embedding_engine("test")

            if not isinstance(result, list) or len(result) == 0:
                return False, "Invalid API response"

            logger.info(f"   ✓ API connection successful (dimension: {len(result)})")
        except Exception as e:
            return False, f"API connection failed: {str(e)}"

    return True, "Configuration valid"


def test_alibaba_connection() -> Tuple[bool, str]:
    """Test Alibaba/Qwen connection"""
    logger.info("Testing ALIBABA provider connection...")

    # Check API key exists
    api_key = os.getenv('QWEN_API_KEY')
    if not api_key:
        return False, "QWEN_API_KEY not configured"

    logger.info("   ✓ API key configured")

    # Optionally test actual connection
    test_strict = os.getenv('EMBEDDING_CONNECTION_TEST_STRICT', 'false').lower() == 'true'

    if test_strict:
        logger.info("   Strict mode: Testing actual API connection...")
        try:
            from core.embedding_engine import embedding_engine
            result = embedding_engine("test")

            if not isinstance(result, list) or len(result) == 0:
                return False, "Invalid API response"

            logger.info(f"   ✓ API connection successful (dimension: {len(result)})")
        except Exception as e:
            return False, f"API connection failed: {str(e)}"

    return True, "Configuration valid"


def test_ollama_connection() -> Tuple[bool, str]:
    """Test Ollama connection"""
    logger.info("Testing OLLAMA provider connection...")

    # Check required configuration
    host = os.getenv('OLLAMA_HOST', 'localhost')
    port = os.getenv('OLLAMA_PORT', '11434')

    # Handle Docker environment
    if host == 'localhost' and os.path.exists('/.dockerenv'):
        host = 'host.docker.internal'

    logger.info(f"   Testing connection to {host}:{port}...")

    try:
        # Test TCP connection
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(5)
        result = sock.connect_ex((host, int(port)))
        sock.close()

        if result != 0:
            return False, f"Cannot connect to {host}:{port}"

        logger.info(f"   ✓ TCP connection successful")

        # Optionally test actual embedding
        test_strict = os.getenv('EMBEDDING_CONNECTION_TEST_STRICT', 'false').lower() == 'true'

        if test_strict:
            logger.info("   Strict mode: Testing actual embedding...")
            try:
                from core.embedding_engine import embedding_engine
                result = embedding_engine("test")

                if not isinstance(result, list) or len(result) == 0:
                    return False, "Invalid embedding response"

                logger.info(f"   ✓ Embedding test successful (dimension: {len(result)})")
            except Exception as e:
                return False, f"Embedding test failed: {str(e)}"

        return True, "Connection test passed"

    except socket.timeout:
        return False, f"Connection to {host}:{port} timed out"

    except Exception as e:
        return False, f"Connection test failed: {str(e)}"


def is_test_enabled() -> bool:
    """Check if embedding connection test is enabled"""
    enabled = os.getenv('EMBEDDING_CONNECTION_TEST_ENABLED', 'true').lower()
    return enabled in ('true', '1', 'yes', 'on')


def main() -> bool:
    """Main function: Test embedding provider connection"""

    # Check if test is enabled
    if not is_test_enabled():
        logger.info("✅ Embedding connection test is disabled, skipping...")
        return True

    logger.info("🔌 Testing embedding provider connection...")

    # Get current provider
    provider = os.getenv('EMBEDDING_PROVIDER', 'OPENAI').upper()
    logger.info(f"   Current provider: {provider}")

    # Test based on provider
    success = False
    message = ""
    troubleshooting_tips = []

    try:
        if provider == 'MAKOTO':
            success, message = test_makoto_connection()
            if not success:
                troubleshooting_tips = [
                    "Check MAKOTO_PROVIDER_URL is correct",
                    "Verify Makoto Provider service is running",
                    "Test connectivity: curl {url}/api/v1/embeddings".format(
                        url=os.getenv('MAKOTO_PROVIDER_URL', 'http://192.168.0.109:9003')
                    ),
                    "Check network connectivity from container to provider"
                ]

        elif provider == 'OPENAI':
            success, message = test_openai_connection()
            if not success:
                troubleshooting_tips = [
                    "Check OPENAI_API_KEY is set correctly",
                    "Verify API key is valid and not expired",
                    "Check OpenAI service status"
                ]

        elif provider == 'ALIBABA':
            success, message = test_alibaba_connection()
            if not success:
                troubleshooting_tips = [
                    "Check QWEN_API_KEY is set correctly",
                    "Verify API key is valid",
                    "Check Alibaba Cloud service status"
                ]

        elif provider == 'OLLAMA':
            success, message = test_ollama_connection()
            if not success:
                troubleshooting_tips = [
                    f"Check Ollama is running on {os.getenv('OLLAMA_HOST', 'localhost')}:{os.getenv('OLLAMA_PORT', '11434')}",
                    "Verify OLLAMA_HOST and OLLAMA_PORT are correct",
                    "Check Ollama model is pulled: ollama pull bge-m3",
                    "Test connection: curl http://{host}:{port}/api/version".format(
                        host=os.getenv('OLLAMA_HOST', 'localhost'),
                        port=os.getenv('OLLAMA_PORT', '11434')
                    )
                ]

        else:
            logger.warning(f"⚠️  Unknown provider '{provider}', skipping connection test")
            return True

        # Report results
        if success:
            logger.info(f"✅ Embedding connection test passed: {message}")
            return True
        else:
            logger.error(f"❌ Embedding connection test failed: {message}")
            print_failure_banner(provider, message, troubleshooting_tips)
            return False

    except Exception as e:
        logger.error(f"❌ Unexpected error during connection test: {str(e)}", exc_info=True)
        print_failure_banner(
            provider,
            f"Unexpected error: {str(e)}",
            ["Check container logs for detailed error traceback"]
        )
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)