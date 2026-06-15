"""
Step 1a: Quality Gate Node for Memory Processing Graph

This module handles the quality gate step of the memory processing workflow:
1. Clean up language issues (spelling, grammar)  
2. Resolve references and make sentences self-contained
3. Complete logical connections
4. Prepare conversations for downstream processing
"""

import os
import sys
import json
import uuid
import asyncio
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime

# Add project root to path for absolute imports
sys.path.append(os.path.join(os.path.dirname(__file__), '../..'))

from utils.llm_client import send_llm_request

# Import Google GenAI types for schema definition
try:
    from google.genai import types as google_genai_types
except ImportError:
    google_genai_types = None


# Define Gemini JSON Schema for quality gate structure
def get_gemini_quality_gate_schema():
    """
    Get the JSON schema for Gemini quality gate output
    
    Returns:
        Schema object for Gemini API or None if not available
    """
    if not google_genai_types:
        return None

    return google_genai_types.Schema(
        type=google_genai_types.Type.OBJECT,
        properties={
            "cleaned_conversations": google_genai_types.Schema(
                type=google_genai_types.Type.ARRAY,
                items=google_genai_types.Schema(
                    type=google_genai_types.Type.OBJECT,
                    properties={
                        "id": google_genai_types.Schema(type=google_genai_types.Type.INTEGER),  # Simple ID as integer
                        "cleaned_content": google_genai_types.Schema(type=google_genai_types.Type.STRING)
                    },
                    required=["id", "cleaned_content"]
                )
            )
        },
        required=["cleaned_conversations"]
    )


class QualityGateNode:
    """
    Node responsible for cleaning and completing conversations semantically
    """

    def __init__(self):
        """
        Initialize the quality gate node
        """
        # Get configuration from environment variables
        self.provider = os.getenv('LLM_PROVIDER', 'GEMINI').upper()
        self.model = os.getenv('LLM_MODEL', 'gemini-2.5-flash')

        # Get API key based on provider
        if self.provider == 'OPENAI':
            self.api_key = os.getenv('OPENAI_API_KEY')
        elif self.provider == 'ANTHROPIC':
            self.api_key = os.getenv('ANTHROPIC_API_KEY')
        elif self.provider == 'DEEPSEEK':
            self.api_key = os.getenv('DEEPSEEK_API_KEY')
        elif self.provider == 'AZURE_OPENAI':
            self.api_key = os.getenv('AZURE_OPENAI_API_KEY')
        elif self.provider == 'GEMINI':
            self.api_key = os.getenv('GEMINI_API_KEY')
        elif self.provider == 'QWEN':
            self.api_key = os.getenv('QWEN_API_KEY')
        else:
            self.api_key = None

        if not self.api_key and self.provider != 'LOCAL_LLM':
            raise ValueError(
                f"API key not found for provider {self.provider}. Please set the appropriate environment variable.")

        # Get LLM parameters from environment
        self.max_tokens = 6000
        self.temperature = float(os.getenv('LLM_TEMPERATURE', '0.7'))
        self.top_p = float(os.getenv('LLM_TOP_P', '0.95'))
        self.timeout = int(os.getenv('LLM_TIMEOUT', '60'))
        self.retry_attempts = int(os.getenv('LLM_RETRY_ATTEMPTS', '3'))

    def create_id_mapping(self, conversations: List[Dict[str, Any]]) -> Tuple[Dict[str, str], List[Dict[str, Any]]]:
        """
        Create a mapping between simple IDs (1, 2, 3...) and actual UUIDs to save tokens.
        
        Args:
            conversations: List of conversation dictionaries with UUID IDs
            
        Returns:
            Tuple of:
                - id_mapping: Dict mapping simple ID (as string) to UUID
                - simplified_conversations: List of conversations with simple IDs
        """
        id_mapping = {}
        simplified_conversations = []
        
        for idx, conv in enumerate(conversations, 1):
            # Store the mapping with string key
            original_id = conv.get('id', '')
            id_mapping[str(idx)] = original_id
            
            # Create simplified conversation for prompt (now including response)
            simplified_conv = {
                'simple_id': idx,
                'user_input': conv.get('user_input', ''),
                'response': conv.get('response', ''),  # Include response for better context
                'time-stamp': conv.get('time-stamp', '')
            }
            simplified_conversations.append(simplified_conv)
            
        return id_mapping, simplified_conversations
    
    def add_timestamps_back(self, cleaned_data: Dict[str, Any], 
                           original_conversations: List[Dict[str, Any]],
                           id_mapping: Dict[int, str]) -> Dict[str, Any]:
        """
        Add timestamps and original conversation data back for debugging.
        Keep simple IDs, don't restore UUIDs yet (will be done in deduplication).
        
        Args:
            cleaned_data: Cleaned conversation data with simple IDs
            original_conversations: Original conversations with all fields
            id_mapping: Mapping from simple ID to UUID (for reference)
            
        Returns:
            Cleaned data with timestamps and original content added
        """
        if 'cleaned_conversations' not in cleaned_data:
            return cleaned_data
            
        enhanced_conversations = []
        for conv in cleaned_data['cleaned_conversations']:
            # Extract simple ID from the response
            simple_id = conv.get('id')
            if simple_id:
                # Try to parse as integer if it's a string
                if isinstance(simple_id, str) and simple_id.isdigit():
                    simple_id = int(simple_id)
                
                # Get original conversation data (simple_id - 1 for 0-based index)
                if 0 < simple_id <= len(original_conversations):
                    original_conv = original_conversations[simple_id - 1]
                    
                    # Add timestamp
                    conv['time-stamp'] = original_conv.get('time-stamp', '')
                    
                    # Add original UUID for reference (convert simple_id to string for mapping)
                    conv['original_id'] = id_mapping.get(str(simple_id), '')
                    
                    # Add original conversation content for debugging
                    conv['user_input'] = original_conv.get('user_input', '')
                    conv['response'] = original_conv.get('response', '')
            
            enhanced_conversations.append(conv)
            
        cleaned_data['cleaned_conversations'] = enhanced_conversations
        return cleaned_data

    def validate_conversations(self, conversations: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Validate that the conversation data contains required fields.
        
        Args:
            conversations (List[Dict[str, Any]]): The conversation data to validate
            
        Returns:
            List[Dict[str, Any]]: The validated list of conversation dictionaries
            
        Raises:
            ValueError: If validation fails
        """
        # Validate that data is a list
        if not isinstance(conversations, list):
            raise ValueError("Conversations data must be a list")

        # Validate that there are conversations to process
        if len(conversations) == 0:
            raise ValueError("Conversations data must contain at least 1 conversation entry")

        # Validate that all entries are dicts with required keys
        for i, entry in enumerate(conversations):
            if not isinstance(entry, dict):
                raise ValueError(f"Entry at index {i} is not a dict: {type(entry)}")

            required_keys = ['user_input']  # Only user_input is required for cleaning
            for key in required_keys:
                if key not in entry:
                    raise ValueError(f"Entry at index {i} missing required key '{key}'")

            # Validate that the required fields are not empty
            if not entry['user_input']:
                raise ValueError(f"Entry at index {i} has empty user_input")

        print(f"Quality Gate Node: Data validation passed for {len(conversations)} conversation entries")
        return conversations

    def build_prompt(self, simplified_conversations: List[Dict[str, Any]], state=None) -> str:
        """
        Build the user prompt for conversation cleaning.
        
        Args:
            simplified_conversations: Conversations with simple IDs
            state: ProcessingState object to save formatted data entries
            
        Returns:
            str: The constructed user prompt
        """
        # Format conversation data for the prompt (now including response context)
        data_entries_list = []
        for conv in simplified_conversations:
            entry_str = f"""ID: {conv['simple_id']}
时间: {conv['time-stamp']}
用户输入: {conv['user_input']}
助手回复: {conv['response']}
---"""
            data_entries_list.append(entry_str)
        
        # Save formatted conversations in state if provided
        if state:
            state['step1a_formatted_conversations'] = simplified_conversations

        data_entries = "\n".join(data_entries_list)

        # Build prompt
        user_prompt = f"""你是一个专业的对话清理和语义补全专家。你的任务是将用户的原始对话输入转换为清晰、完整、语义连贯的表述。

## 原始对话数据
以下是完整的对话上下文，包括用户输入和助手回复。你需要基于助手的回复来理解用户输入的完整语义，然后清理和补全用户的输入。

{data_entries}

### 1. 语言清理
- 修正拼写错误和语法问题
- 规范表达方式，保持自然流畅
- 修正明显的输入错误

### 2. 指代消解（重点要求）
- **必须**将所有指代词替换为具体内容：
  - "是的" / "对" → 说明具体同意什么观点
  - "这个" / "那个" → 替换为具体的事物
  - "那时候" / "那一会" → 替换为具体时间或事件
  - "这样" / "那样" → 替换为具体的方式或状态
- **每句话必须独立完整**，脱离上下文也能完全理解
- 补全省略的主语、宾语、背景信息
- 如果一句话是对前文的回应，必须在句子中包含被回应的具体内容

### 3. 逻辑补全
- 补充隐含的因果关系和逻辑连接
- 填补话语间的逻辑跳跃，使表述更连贯
- 保持原意的前提下，让每个表述完整独立
- 补全省略的背景信息，让语义完整

### 4. 处理原则
- 每个时间点输出一个完整的语义切片
- 每个切片应该是独立完整的表述，无需依赖其他句子理解
- 不要添加原对话中没有的事实信息
- 保持用户的原始意图和情感色彩
- **重要**：利用助手回复的上下文来理解用户输入的完整含义

## 输出要求
严格按照以下JSON格式输出，按照原始对话的顺序输出清理后的内容：

{{
  "cleaned_conversations": [
    {{
      "id": 对应的序号(数字),
      "cleaned_content": "清理和补全后的完整表述"
    }}
  ]
}}

## 注意事项
- **必须按照原始对话的顺序输出**，不要改变顺序
- **id必须使用数字**，对应原始输入的ID序号
- **严格要求**：每个cleaned_content必须是完全独立的句子，任何人读了都能理解，无需任何上下文
- **禁止**使用"是的"、"对"、"这个"、"那个"等指代词开头
- **必须**补全所有被省略的信息和背景
- 如果原句本身就很清晰完整且无指代问题，可以保持不变
- 输出纯JSON格式，不要包含任何其他文本"""

        return user_prompt

    def build_payload(self, prompt: str) -> Dict[str, Any]:
        """
        Build the payload for LLM API with system instructions.
        
        Args:
            prompt (str): The user prompt containing data to analyze
            
        Returns:
            Dict[str, Any]: The API payload
        """
        system_prompt = """你是一个专业的对话清理和语义补全专家。你的任务是将用户的原始对话输入转换为清晰、完整、语义连贯的表述。

CRITICAL: 你必须严格输出有效的JSON格式。不要添加任何解释、注释或其他文本。只返回纯JSON对象。
- 开头必须是 {
- 结尾必须是 }  
- 所有字符串必须用双引号包围
- 不要在JSON外添加任何文字

输出示例格式:
{"cleaned_conversations": [...]}
"""

        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": system_prompt
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
            "top_p": self.top_p,
            "response_format": {"type": "json_object"}  # Ensure JSON output
        }

        # Special handling for Gemini provider
        if self.provider == 'GEMINI':
            payload['thinking'] = True
            # Add Gemini-specific schema for structured output
            gemini_schema = get_gemini_quality_gate_schema()
            if gemini_schema:
                payload['gemini_response_schema'] = gemini_schema
                print("[Step 1a] Added Gemini response schema to payload")
        
        # Special handling for Qwen provider - no thinking for quality gate
        elif self.provider == 'QWEN':
            # Quality gate uses response_format without thinking mode
            # Keep response_format for structured JSON output
            print(f"[Step 1a] Qwen using response_format JSON mode (no thinking)")

        return payload

    async def call_llm_api_async(self, payload: Dict[str, Any], state: Dict[str, Any] = None) -> tuple[str, Dict[str, Any]]:
        """
        Make the actual async API call to LLM provider using the LLM utility function.
        
        Args:
            payload (Dict[str, Any]): The prepared payload
            state: ProcessingState object for error recording
            
        Returns:
            tuple: (API response content, token usage dict)
        """
        try:
            # Track request time
            request_start = datetime.now()

            # Run the synchronous utility function in a separate thread
            # Extract user_id from state if available
            user_id = state.get('user_id') if state else None
            
            response = await asyncio.to_thread(
                send_llm_request,
                payload=payload,
                provider=self.provider.lower(),
                api_key=self.api_key,
                user_id=user_id,
                request_type='memory-quality-check'
            )

            # Calculate response time
            response_time = (datetime.now() - request_start).total_seconds()

            # Record response time and token usage in state if available
            if state:
                # Store API response details in state for monitoring
                if 'step1a_api_response_details' not in state:
                    state['step1a_api_response_details'] = {}
                state['step1a_api_response_details'].update({
                    'response_time': response_time,
                    'provider': self.provider,
                    'model': self.model,
                    'usage': response.usage if hasattr(response, 'usage') else None
                })

                # Extract and store token usage for step 1a
                if hasattr(response, 'usage') and response.usage:
                    usage = response.usage
                    state['step1a_input_tokens'] = usage.get('input_tokens')
                    state['step1a_output_tokens'] = usage.get('output_tokens')
                    state['step1a_cached_tokens'] = usage.get('cached_tokens')
                    state['step1a_total_tokens'] = usage.get('total_tokens')

                    print(
                        f"[Step 1a] Token usage - Input: {state['step1a_input_tokens']}, Output: {state['step1a_output_tokens']}, Total: {state['step1a_total_tokens']}")

            # Extract token usage for return
            token_usage = {}
            if hasattr(response, 'usage') and response.usage:
                usage = response.usage
                token_usage = {
                    'input_tokens': usage.get('input_tokens', 0),
                    'output_tokens': usage.get('output_tokens', 0),
                    'cached_tokens': usage.get('cached_tokens', 0),
                    'total_tokens': usage.get('total_tokens', 0)
                }

            return response.content.strip(), token_usage

        except Exception as e:
            error_msg = f"{self.provider} API call failed: {e}"
            print(f"[Step 1a Error] {error_msg}")
            raise Exception(error_msg)

    async def generate_llm_response(self, simplified_conversations: List[Dict[str, Any]], state: Dict[str, Any] = None) -> tuple[str, Dict[str, Any]]:
        """
        Generate LLM response for conversation cleaning.
        
        Args:
            simplified_conversations: Simplified conversations for processing
            state: ProcessingState object for error recording
            
        Returns:
            tuple: (LLM response string, token usage dict)
        """
        try:
            # Build the prompt
            prompt = self.build_prompt(simplified_conversations, state)

            # Build the payload
            payload = self.build_payload(prompt)

            # Make the async API call and get both response and token usage
            response, token_usage = await self.call_llm_api_async(payload, state)

            return response, token_usage

        except Exception as e:
            error_msg = f"Error in generate_llm_response: {str(e)}"
            print(f"[Step 1a Error] {error_msg}")
            raise

    def extract_json_from_response(self, raw_response: str) -> Dict[str, Any]:
        """
        Robustly extract JSON from LLM response with multiple fallback strategies.
        
        Args:
            raw_response (str): Raw response from LLM
            
        Returns:
            Dict[str, Any]: Parsed JSON data
            
        Raises:
            ValueError: If JSON cannot be extracted
        """
        if not raw_response or not isinstance(raw_response, str):
            raise ValueError(f"Invalid response: {type(raw_response)} - {str(raw_response)[:100]}")

        # Clean the response
        response = raw_response.strip()

        # Strategy 1: Direct JSON parsing
        try:
            return json.loads(response)
        except json.JSONDecodeError:
            pass

        # Strategy 2: Extract from markdown code blocks
        import re
        json_blocks = re.findall(r'```(?:json)?\s*\n?(.*?)\n?```', response, re.DOTALL | re.IGNORECASE)
        for block in json_blocks:
            try:
                return json.loads(block.strip())
            except json.JSONDecodeError:
                continue

        # Strategy 3: Find JSON-like content (starts with { and ends with })
        json_match = re.search(r'\{.*\}', response, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group())
            except json.JSONDecodeError:
                pass

        # Strategy 4: Try to clean common JSON formatting issues
        cleaned_response = response
        # Remove common text before JSON
        start_patterns = [
            r'^.*?(?=\{)',  # Remove everything before first {
            r'^[^{]*',  # Remove non-{ characters at start
        ]
        for pattern in start_patterns:
            cleaned = re.sub(pattern, '', cleaned_response, flags=re.DOTALL)
            if cleaned != cleaned_response:
                try:
                    return json.loads(cleaned.strip())
                except json.JSONDecodeError:
                    pass

        # Strategy 5: Try to fix common JSON issues
        fixes = [
            (r',\s*}', '}'),  # Remove trailing commas before }
            (r',\s*]', ']'),  # Remove trailing commas before ]
            (r'"\s*:\s*"([^"]*)"', r'": "\1"'),  # Fix spacing in key-value pairs
        ]

        for pattern, replacement in fixes:
            fixed_response = re.sub(pattern, replacement, response)
            if fixed_response != response:
                try:
                    return json.loads(fixed_response)
                except json.JSONDecodeError:
                    pass

        # If all strategies fail, raise with details
        raise ValueError(f"Could not extract valid JSON. Response preview: {response[:200]}...")

    def parse_llm_response(self, llm_response: str, state=None) -> Dict[str, Any]:
        """
        Parse the LLM JSON response for cleaned conversations.
        
        Args:
            llm_response (str): The JSON string response from LLM
            state: ProcessingState object for error recording
            
        Returns:
            Dict[str, Any]: Parsed cleaned conversations
        """
        try:
            # Robust JSON extraction
            if isinstance(llm_response, dict):
                response_data = llm_response
            elif isinstance(llm_response, str):
                response_data = self.extract_json_from_response(llm_response)
            else:
                raise ValueError(f"Invalid response type: {type(llm_response)}. Expected str or dict.")

            # Validate structure
            if 'cleaned_conversations' not in response_data:
                raise ValueError("Response missing 'cleaned_conversations' field")
            
            if not isinstance(response_data['cleaned_conversations'], list):
                raise ValueError("'cleaned_conversations' must be a list")
            
            # Validate each conversation
            for idx, conv in enumerate(response_data['cleaned_conversations']):
                if not isinstance(conv, dict):
                    raise ValueError(f"Conversation at index {idx} is not a dictionary")
                
                # Only check for fields we expect in the response (no time-stamp)
                required_fields = ['id', 'cleaned_content']
                for field in required_fields:
                    if field not in conv:
                        raise ValueError(f"Conversation at index {idx} missing '{field}' field")

            return response_data

        except json.JSONDecodeError as e:
            error_msg = f"Invalid JSON format in LLM response: {e}"
            debug_msg = f"Raw response preview: {llm_response[:500]}..." if len(
                llm_response) > 500 else f"Full response: {llm_response}"
            print(f"[DEBUG] JSON Parse Error: {error_msg}")
            print(f"[DEBUG] {debug_msg}")
            print(f"[Step 1a Error] JSON parsing failed: {error_msg} | {debug_msg}")
            raise ValueError(error_msg)
        except ValueError as e:
            # This comes from our extract_json_from_response method
            error_msg = f"JSON extraction failed: {str(e)}"
            print(f"[DEBUG] JSON Extraction Error: {error_msg}")
            print(f"[Step 1a Error] JSON extraction failed: {error_msg}")
            raise
        except Exception as e:
            error_msg = f"Error parsing LLM response: {str(e)}"
            debug_msg = f"Response type: {type(llm_response)}, Length: {len(str(llm_response))}"
            print(f"[DEBUG] General Parse Error: {error_msg}")
            print(f"[DEBUG] {debug_msg}")
            print(f"[Step 1a Error] General parsing error: {error_msg} | {debug_msg}")
            raise

    async def execute(self, state) -> Dict[str, Any]:
        """
        Execute the quality gate step with detailed monitoring
        
        Args:
            state: Current state dictionary
            
        Returns:
            Dict[str, Any]: Step1a output with cleaned conversations and monitoring info
        """
        # Record step start time
        start_time = datetime.now()

        try:
            # Read conversations from the correct location in state
            conversations = state.get('conversations', [])
            if not conversations:
                raise ValueError("conversations is required in state")
            
            # Validate conversations
            validated_conversations = self.validate_conversations(conversations)
            
            # Create ID mapping to save tokens
            id_mapping, simplified_conversations = self.create_id_mapping(validated_conversations)

            # === LLM REQUEST PHASE ===
            llm_request_sent_time = datetime.now()

            # Generate LLM response and get token usage
            llm_response, token_usage = await self.generate_llm_response(simplified_conversations, state)

            # Record LLM response received
            llm_response_received_time = datetime.now()

            # === PARSING PHASE ===
            parsing_start_time = datetime.now()

            # Parse LLM response
            cleaned_data = self.parse_llm_response(llm_response, None)
            
            # Add timestamps back but keep simple IDs (don't restore UUIDs yet)
            cleaned_data = self.add_timestamps_back(cleaned_data, conversations, id_mapping)

            # Record parsing completion
            parsing_end_time = datetime.now()

            # Store cleaned conversations directly (with simple IDs)
            cleaned_conversations = cleaned_data.get('cleaned_conversations', [])

            # Calculate performance metrics
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()

            print(f"[Step 1a] Successfully cleaned {len(cleaned_conversations)} conversations")

            # Return step1a output according to new structure
            return {
                "cleaned_conversations": cleaned_conversations,
                "conversation_id_mapping": id_mapping,
                "usage": {
                    "input_tokens": token_usage.get('input_tokens', 0),
                    "output_tokens": token_usage.get('output_tokens', 0),
                    "total_tokens": token_usage.get('total_tokens', 0),
                    "cached_tokens": token_usage.get('cached_tokens', 0)
                },
                "performance": {
                    "duration": duration,
                    "llm_request_time": (llm_response_received_time - llm_request_sent_time).total_seconds(),
                    "parsing_time": (parsing_end_time - parsing_start_time).total_seconds()
                },
                "config": {
                    "model": self.model,
                    "temperature": self.temperature,
                    "max_tokens": self.max_tokens
                },
                "_debug": {
                    "llm_raw_response": llm_response,
                    "cleaned_count": len(cleaned_conversations)
                }
            }

        except Exception as e:
            # Record error and timing
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()
            
            print(f"[Step 1a Error] {str(e)}")
            
            # Return error state for step1a
            return {
                "cleaned_conversations": [],
                "conversation_id_mapping": {},
                "usage": {
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "total_tokens": 0,
                    "cached_tokens": 0
                },
                "performance": {
                    "duration": duration
                },
                "config": {
                    "model": self.model,
                    "temperature": self.temperature,
                    "max_tokens": self.max_tokens
                },
                "error": str(e)
            }


def create_quality_gate_node() -> QualityGateNode:
    """
    Factory function to create a quality gate node
        
    Returns:
        QualityGateNode: Configured quality gate node
    """
    return QualityGateNode()