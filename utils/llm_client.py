"""
LLM API Call Module
===================
A utility function for handling external LLM API calls across different providers.
Supports DeepSeek, OpenAI, and Claude.

Takes standardized payload and transforms it according to provider requirements.
"""

from typing import Dict, Any, Optional
import json
import os
import time
import threading
from datetime import datetime
from google import genai as google_genai
from google.genai import types as google_genai_types

# Try to import celery for task context
try:
    from celery import current_task
except ImportError:
    current_task = None

class LLMResponse:
    """Standardized response object for all LLM providers"""
    
    def __init__(self, content: str, provider: str, model: str, 
                 usage: Optional[Dict] = None, metadata: Optional[Dict] = None,
                 raw_response: Optional[Dict] = None):
        self.content = content
        self.provider = provider
        self.model = model
        self.usage = usage or {}
        self.metadata = metadata or {}
        self.raw_response = raw_response or {}
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert response to dictionary"""
        return {
            "content": self.content,
            "provider": self.provider,
            "model": self.model,
            "usage": self.usage,
            "metadata": self.metadata
        }


def transform_payload_for_deepseek(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Transform payload for DeepSeek API (OpenAI-compatible format)
    
    Args:
        payload: Standard payload dict
        
    Returns:
        DeepSeek-compatible payload
    """
    # DeepSeek uses OpenAI-compatible format, so minimal transformation needed
    deepseek_payload = payload.copy()
    
    # DeepSeek now supports response_format, so keep it
    # No transformation needed for DeepSeek - it's fully OpenAI compatible
    
    return deepseek_payload


def transform_payload_for_openai(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Transform payload for OpenAI API (client format)
    
    Args:
        payload: Standard payload dict
        
    Returns:
        OpenAI client-compatible payload
    """
    # OpenAI format is our standard, so just return as-is
    return payload.copy()


def transform_payload_for_claude(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Transform payload for Claude API format
    
    Args:
        payload: Standard payload dict
        
    Returns:
        Claude-compatible payload
    """
    claude_payload = {
        "model": payload.get("model", "claude-3-haiku-20240307"),
        "messages": [],
        "max_tokens": payload.get("max_tokens", 1024),  # Required for Claude
        "temperature": payload.get("temperature", 0.7)
    }
    
    # Handle system prompt - Claude uses separate 'system' parameter
    system_prompt = None
    messages = payload.get("messages", [])
    
    for message in messages:
        if message.get("role") == "system":
            system_prompt = message.get("content", "")
        else:
            claude_payload["messages"].append(message)
    
    if system_prompt:
        claude_payload["system"] = system_prompt
    
    # Add other parameters
    for key in ["stream", "top_p", "top_k"]:
        if key in payload:
            claude_payload[key] = payload[key]
    
    # Remove response_format as Claude doesn't use it
    # Claude returns structured content differently
    
    return claude_payload


def transform_payload_for_qwen(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Transform payload for Qwen API (OpenAI-compatible with special parameters)
    
    Args:
        payload: Standard payload dict
        
    Returns:
        Qwen-compatible payload with extra_body for thinking parameters
    """
    # Start with OpenAI-compatible format
    qwen_payload = payload.copy()
    
    # Models that support JSON output (only these 4 models)
    json_supported_models = {
        'qwen-max-latest',
        'qwen-plus', 
        'qwen-turbo',
        'qwen-flash'
    }
    
    model = payload.get('model', '')
    
    # Handle mutual exclusion for qwen-plus and qwen-flash
    if model in ['qwen-plus', 'qwen-flash']:
        enable_thinking = payload.get('thinking', payload.get('enable_thinking', False))
        has_json_format = payload.get('response_format', {}).get('type') == 'json_object'
        
        if enable_thinking and has_json_format:
            # If thinking is enabled, remove response_format
            print(f"[INFO] Model {model}: Thinking enabled, removing response_format")
            if 'response_format' in qwen_payload:
                del qwen_payload['response_format']
        elif has_json_format:
            # If JSON format is requested, disable thinking
            print(f"[INFO] Model {model}: JSON format requested, disabling thinking")
            qwen_payload['thinking'] = False
            qwen_payload['enable_thinking'] = False
    
    # Remove response_format if model doesn't support JSON output
    if 'response_format' in qwen_payload:
        if model not in json_supported_models:
            print(f"[WARNING] Model {model} does not support JSON output, removing response_format")
            del qwen_payload['response_format']
    
    # Handle thinking parameters via extra_body
    extra_body = {}
    
    # Check for thinking-related parameters
    if 'thinking' in payload or 'enable_thinking' in payload:
        enable_thinking = payload.get('thinking', payload.get('enable_thinking', False))
        extra_body['enable_thinking'] = enable_thinking
        
        # Add thinking_budget if thinking is enabled
        if enable_thinking and 'thinking_budget' in payload:
            extra_body['thinking_budget'] = payload['thinking_budget']
    
    # Add extra_body if we have thinking parameters
    if extra_body:
        qwen_payload['extra_body'] = extra_body
    
    # Remove our custom parameters from the main payload
    for key in ['thinking', 'enable_thinking', 'thinking_budget']:
        qwen_payload.pop(key, None)
    
    return qwen_payload


def transform_payload_for_gemini(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Transform payload for Google Gemini API format
    
    Args:
        payload: Standard payload dict
        
    Returns:
        Gemini-compatible payload
    """
    gemini_payload = {
        "contents": [],
        "generation_config": {}
    }

    system_instruction = None
    user_messages = []
    for message in payload.get("messages", []):
        if message["role"] == "system":
            system_instruction = message["content"]
        else:
            user_messages.append(message)

    # Map messages to contents
    for message in user_messages:
        gemini_payload["contents"].append({
            "role": "user" if message["role"] == "user" else "model",
            "parts": [{"text": message["content"]}]
        })

    if system_instruction:
        gemini_payload["generation_config"]["system_instruction"] = system_instruction
        
    # Map other parameters
    if "max_tokens" in payload:
        gemini_payload["generation_config"]["max_output_tokens"] = payload["max_tokens"]
    if "temperature" in payload:
        gemini_payload["generation_config"]["temperature"] = payload["temperature"]
    if "top_p" in payload:
        gemini_payload["generation_config"]["top_p"] = payload["top_p"]
    # 'top_k' is directly supported
    if "top_k" in payload:
        gemini_payload["generation_config"]["top_k"] = payload["top_k"]

    # Gemini uses 'tools' for function calling, which can be added here if needed
    if "tools" in payload:
        gemini_payload["tools"] = payload["tools"]
        
    # Handle response_format for JSON mode
    if payload.get("response_format", {}).get("type") == "json_object":
        gemini_payload["generation_config"]["response_mime_type"] = "application/json"
        
    # Handle Gemini-specific response schema
    if "gemini_response_schema" in payload:
        gemini_payload["generation_config"]["response_schema"] = payload["gemini_response_schema"]
        print("[DEBUG] Gemini response schema added to generation_config")

    if payload.get("thinking"):
        gemini_payload["generation_config"]["thinking"] = True

    return gemini_payload


def make_openai_request(payload: Dict[str, Any], api_key: str, base_url: Optional[str] = None) -> Dict[str, Any]:
    """
    Make request using OpenAI client (v1.0+).
    Can be used for any OpenAI-compatible API by setting the base_url.
    
    Args:
        payload: OpenAI-compatible payload.
        api_key: The API key.
        base_url: The base URL for the API endpoint.
        
    Returns:
        Raw API response as a dictionary.
    """
    try:
        from openai import OpenAI
    except ImportError:
        raise ImportError("OpenAI library not installed. Please install with: pip install openai")
    
    # Initialize OpenAI client
    client = OpenAI(api_key=api_key, base_url=base_url)
    
    model = payload.get('model', 'unknown model')
    provider_name = "DeepSeek" if "deepseek" in (base_url or "") else "OpenAI"

    print(f"{provider_name} Client Call - Model: {model}")
    print(f"Messages: {len(payload.get('messages', []))} messages")
    if base_url:
        print(f"Base URL: {base_url}")
    
    try:
        # Make the actual API call using the client
        response = client.chat.completions.create(**payload)
        
        # Convert the Pydantic response object to a dictionary
        response_dict = response.model_dump()

        
        return response_dict
        
    except Exception as e:
        print(f"{provider_name} API call failed: {e}")
        raise Exception(f"{provider_name} API call failed: {e}")


def make_claude_request(payload: Dict[str, Any], api_key: str) -> Dict[str, Any]:
    """
    Make request using Claude client
    
    Args:
        payload: Claude-compatible payload
        api_key: Claude API key
        
    Returns:
        Raw API response
    """
    # Placeholder for actual client call
    print(f"Claude Client Call - Model: {payload['model']}")
    print(f"Messages: {len(payload['messages'])} messages")
    if "system" in payload:
        print(f"System prompt: {payload['system'][:50]}...")
    
    # Mock response structure based on Claude API response format
    mock_response = {
        "id": "msg_mock_claude",
        "type": "message",
        "role": "assistant",
        "content": [{
            "type": "text",
            "text": "[Claude API Response - Replace with actual API call]"
        }],
        "model": payload["model"],
        "stop_reason": "end_turn",
        "stop_sequence": None,
        "usage": {
            "input_tokens": 30,
            "output_tokens": 18
        }
    }
    return mock_response


def make_qwen_request(payload: Dict[str, Any], api_key: str) -> Dict[str, Any]:
    """
    Make request using Qwen API (OpenAI-compatible)
    
    Args:
        payload: Qwen-compatible payload
        api_key: Qwen API key
        
    Returns:
        Raw API response as a dictionary
    """
    try:
        from openai import OpenAI
    except ImportError:
        raise ImportError("OpenAI library not installed. Please install with: pip install openai")
    
    # Initialize client with Qwen's base URL
    client = OpenAI(
        api_key=api_key,
        base_url="https://dashscope.aliyuncs.com/compatible-mode/v1"
    )
    
    model = payload.get('model', 'unknown model')
    
    print(f"Qwen Client Call - Model: {model}")
    print(f"Messages: {len(payload.get('messages', []))} messages")
    print(f"Base URL: https://dashscope.aliyuncs.com/compatible-mode/v1")
    
    # Check for thinking parameters in extra_body
    if 'extra_body' in payload:
        extra_body = payload['extra_body']
        if extra_body.get('enable_thinking'):
            print(f"Thinking enabled with budget: {extra_body.get('thinking_budget', 'default')}")
    
    try:
        # Make the actual API call using the OpenAI client
        response = client.chat.completions.create(**payload)
        
        # Convert the Pydantic response object to a dictionary
        response_dict = response.model_dump()
        
        return response_dict
        
    except Exception as e:
        print(f"Qwen API call failed: {e}")
        raise Exception(f"Qwen API call failed: {e}")


def make_gemini_request(payload: Dict[str, Any], api_key: str, model_name: str) -> any:
    """
    Make request using Google Gemini client.
    
    Args:
        payload: Gemini-compatible payload.
        api_key: The Google AI API key.
        model_name: The name of the Gemini model to use.
        
    Returns:
        Raw API response object.
    """
    if not google_genai or not google_genai_types:
        raise ImportError("Google GenAI library not installed. Please install with: pip install google-genai")
        
    client = google_genai.Client(api_key=api_key)
    
    print(f"Gemini Client Call - Model: {model_name}")
    print(f"Contents: {len(payload.get('contents', []))} parts")

    request_kwargs = {
        "contents": payload.get("contents"),
    }
    if payload.get("tools"):
        request_kwargs["tools"] = payload.get("tools")
    
    generation_config_dict = payload.get("generation_config", {}).copy()
    
    if generation_config_dict:
        # Handle thinking parameter separately to avoid conflicts
        if generation_config_dict.pop("thinking", False):
            generation_config_dict["thinking_config"] = google_genai_types.ThinkingConfig(thinking_budget=1024)
        
        # Debug output for schema
        if "response_schema" in generation_config_dict:
            print("[DEBUG] Gemini request includes response_schema")
        
        request_kwargs["config"] = google_genai_types.GenerateContentConfig(**generation_config_dict)

    try:
        response = client.models.generate_content(
            model=model_name,
            **request_kwargs
        )
        return response
        
    except Exception as e:
        print(f"Gemini API call failed: {e}")
        raise Exception(f"Gemini API call failed: {e}")


def parse_openai_response(raw_response: Dict[str, Any]) -> LLMResponse:
    """Parse OpenAI/DeepSeek response to standardized format"""
    content = raw_response["choices"][0]["message"]["content"]
    usage = {
        "input_tokens": raw_response["usage"]["prompt_tokens"],
        "output_tokens": raw_response["usage"]["completion_tokens"],
        "total_tokens": raw_response["usage"]["total_tokens"]
    }
    
    provider = "deepseek" if "deepseek" in raw_response["model"] else "openai"
    
    return LLMResponse(
        content=content,
        provider=provider,
        model=raw_response["model"],
        usage=usage,
        metadata={"finish_reason": raw_response["choices"][0]["finish_reason"]},
        raw_response=raw_response
    )


def parse_claude_response(raw_response: Dict[str, Any]) -> LLMResponse:
    """Parse Claude response to standardized format"""
    content = raw_response["content"][0]["text"]
    usage = {
        "input_tokens": raw_response["usage"]["input_tokens"],
        "output_tokens": raw_response["usage"]["output_tokens"],
        "total_tokens": raw_response["usage"]["input_tokens"] + raw_response["usage"]["output_tokens"]
    }
    
    return LLMResponse(
        content=content,
        provider="claude",
        model=raw_response["model"],
        usage=usage,
        metadata={"stop_reason": raw_response["stop_reason"]},
        raw_response=raw_response
    )


def parse_qwen_response(raw_response: Dict[str, Any]) -> LLMResponse:
    """Parse Qwen response to standardized format"""
    content = raw_response["choices"][0]["message"]["content"]
    usage = {
        "input_tokens": raw_response["usage"]["prompt_tokens"],
        "output_tokens": raw_response["usage"]["completion_tokens"],
        "total_tokens": raw_response["usage"]["total_tokens"]
    }
    
    return LLMResponse(
        content=content,
        provider="qwen",
        model=raw_response["model"],
        usage=usage,
        metadata={"finish_reason": raw_response["choices"][0]["finish_reason"]},
        raw_response=raw_response
    )


def parse_gemini_response(raw_response: any, model_name: str) -> LLMResponse:
    """Parse Gemini response to standardized format"""
    usage_metadata = raw_response.usage_metadata
    
    usage = {}
    if usage_metadata:
        usage = {
            "input_tokens": usage_metadata.prompt_token_count,
            "output_tokens": usage_metadata.candidates_token_count,
            "total_tokens": usage_metadata.total_token_count
        }

    return LLMResponse(
        content=raw_response.text,
        provider="gemini",
        model=model_name,
        usage=usage,
        metadata={}, 
        raw_response=raw_response
    )


def send_llm_request(payload: Dict[str, Any], provider: str, api_key: str, **kwargs) -> LLMResponse:
    """
    Main utility function: Send payload to specified LLM provider
    
    Args:
        payload: Standard payload dict (like the one in Step_1_Summary.py)
        provider: Provider name ("deepseek", "openai", "claude")
        api_key: API key for the provider
        **kwargs: Additional provider-specific parameters (e.g., base_url for DeepSeek)
                 Can also include monitoring parameters: user_id, request_type
        
    Returns:
        LLMResponse object with standardized response format
        
    Example:
        payload = {
            "model": "gpt-3.5-turbo",
            "messages": [
                {"role": "system", "content": "You are a helpful assistant."},
                {"role": "user", "content": "Hello!"}
            ],
            "max_tokens": 1000,
            "temperature": 0.3
        }
        
        response = send_llm_request(payload, "openai", "your-api-key")
        print(response.content)
    """
    provider = provider.lower()
    
    # Record start time for monitoring
    start_time = time.time()
    success = False
    raw_response = None
    parsed_response = None
    
    provider_configs = {
        "openai": {
            "transform": transform_payload_for_openai,
            "request": make_openai_request,
            "parse": parse_openai_response,
            "params": {}
        },
        "deepseek": {
            "transform": transform_payload_for_deepseek,
            "request": make_openai_request,
            "parse": parse_openai_response,
            "params": {"base_url": kwargs.get("base_url", "https://api.deepseek.com")}
        },
        "claude": {
            "transform": transform_payload_for_claude,
            "request": make_claude_request,
            "parse": parse_claude_response,
            "params": {}
        },
        "gemini": {
            "transform": transform_payload_for_gemini,
            "request": make_gemini_request,
            "parse": parse_gemini_response,
            "params": {"model_name": payload.get("model", "gemini-1.5-flash-latest")}
        },
        "qwen": {
            "transform": transform_payload_for_qwen,
            "request": make_qwen_request,
            "parse": parse_qwen_response,
            "params": {}
        }
    }

    if provider not in provider_configs:
        raise ValueError(f"Unsupported provider: {provider}. Supported: {', '.join(provider_configs.keys())}")

    try:
        config = provider_configs[provider]
        
        # 1. Transform payload
        transformed_payload = config["transform"](payload)

        # 2. Make request
        request_func = config["request"]
        request_params = {"api_key": api_key, **config["params"]}
        raw_response = request_func(transformed_payload, **request_params)

        # 3. Parse response
        parse_func = config["parse"]
        if provider == "gemini":
            parsed_response = parse_func(raw_response, model_name=request_params["model_name"])
        else:
            parsed_response = parse_func(raw_response)
        
        success = True
        
        # 4. Send monitoring data asynchronously (if enabled)
        if os.getenv('ENABLE_LLM_MONITORING', 'true').lower() == 'true':
            _send_monitoring_data_async(
                payload=payload,
                provider=provider,
                api_key=api_key,
                response=parsed_response,
                start_time=start_time,
                success=success,
                **kwargs
            )
        
        return parsed_response
        
    except Exception as e:
        # Send failure monitoring data
        if os.getenv('ENABLE_LLM_MONITORING', 'true').lower() == 'true':
            _send_monitoring_data_async(
                payload=payload,
                provider=provider,
                api_key=api_key,
                response=None,
                start_time=start_time,
                success=False,
                error=str(e),
                **kwargs
            )
        raise


def _send_monitoring_data_async(payload: Dict[str, Any], provider: str, api_key: str, 
                                response: Optional[LLMResponse], start_time: float, 
                                success: bool, **kwargs):
    """
    Asynchronously send monitoring data to broker service
    
    Args:
        payload: Original request payload
        provider: LLM provider name
        api_key: API key (will be masked)
        response: LLMResponse object if successful
        start_time: Request start timestamp
        success: Whether the request was successful
        **kwargs: Additional parameters including user_id, request_type, error
    """
    def _send():
        try:
            # Calculate response time
            response_time_ms = (time.time() - start_time) * 1000
            
            # Build monitoring data
            monitoring_data = {
                "task_id": current_task.request.id if current_task else kwargs.get('task_id', 'direct_call'),
                "worker_id": os.getenv('CONTAINER_ID', 'unknown'),
                "provider": provider,
                "model": payload.get('model', 'unknown'),
                "input_tokens": 0,
                "output_tokens": 0,
                "success": success,
                "key_used": f"...{api_key[-6:]}",  # Mask API key
                "user_id": kwargs.get('user_id', 'unknown'),
                "request_type": kwargs.get('request_type', 'chat_completion'),
                "response_time_ms": response_time_ms,
                "metadata": {
                    "temperature": payload.get('temperature'),
                    "max_tokens": payload.get('max_tokens'),
                    "top_p": payload.get('top_p')
                }
            }
            
            # Extract token usage from response if available
            if response and hasattr(response, 'usage') and response.usage:
                monitoring_data['input_tokens'] = response.usage.get('input_tokens', 0)
                monitoring_data['output_tokens'] = response.usage.get('output_tokens', 0)
            
            # Add error information if request failed
            if not success and 'error' in kwargs:
                monitoring_data['metadata']['error'] = kwargs['error']
            
            # Send to broker
            _send_to_broker(monitoring_data)
            
        except Exception as e:
            # Monitoring failures should not affect main flow
            print(f"[WARNING] Failed to send monitoring data: {e}")
    
    # Use thread to send asynchronously
    thread = threading.Thread(target=_send, daemon=True)
    thread.start()


def _send_to_broker(data: Dict[str, Any]):
    """
    Send monitoring data to broker service
    
    Args:
        data: Monitoring data dictionary
    """
    broker_url = os.getenv('CONTAINER_BROKER_URL')
    if not broker_url:
        return
    
    # Try to use existing broker client if available
    try:
        from utils.broker_client import BrokerClient
        client = BrokerClient()
        success, response, error = client.report_token_usage(data)
        if success:
            return
        else:
            print(f"[WARNING] BrokerClient report_token_usage failed: {error}")
            # Fall through to fallback method
    except (ImportError, AttributeError) as e:
        print(f"[WARNING] BrokerClient not available or missing method: {e}")
        # Fall through to fallback method
    
    # Fallback to direct HTTP request
    try:
        import requests
        import hmac
        import hashlib
        
        url = f"{broker_url}/report/token-usage"
        
        # Prepare headers
        headers = {
            "Content-Type": "application/json",
            "X-Service-ID": os.getenv('SERVICE_ID', 'memory-container'),
            "X-Service-Timestamp": str(int(time.time()))
        }
        
        # Calculate HMAC signature if secret is configured
        secret = os.getenv('CONTAINER_SERVICE_SECRET', '')
        if secret:
            message = f"{headers['X-Service-ID']}:{headers['X-Service-Timestamp']}:{json.dumps(data, sort_keys=True)}"
            signature = hmac.new(
                secret.encode(),
                message.encode(),
                hashlib.sha256
            ).hexdigest()
            headers['X-Service-Signature'] = signature
        
        # Send request with 1 second timeout
        requests.post(url, json=data, headers=headers, timeout=1)
        
    except Exception as e:
        print(f"[WARNING] Failed to send data to broker: {e}")

