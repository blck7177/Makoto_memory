"""
Step 5: Summary Generation
Generates a concise summary from collected memory nodes
Based on step2_modified.py but simplified for summary generation

Key Features:
- Uses memory_content.nodes as input
- Removes unnecessary fields to save tokens
- Dynamic word count (35 Chinese characters per node)
- Tracks token usage and execution time
"""

import os
import sys
import json
import asyncio
from typing import List, Dict, Any, Optional
from datetime import datetime
import logging

# Add project root to path for absolute imports
sys.path.append(os.path.join(os.path.dirname(__file__), '../..'))

from utils.llm_client import send_llm_request

# Import Google GenAI types for schema definition
try:
    from google.genai import types as google_genai_types
except ImportError:
    google_genai_types = None

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# Define Gemini JSON Schema for summary output
def get_gemini_summary_schema():
    """
    Get the JSON schema for Gemini summary output
    
    Returns:
        Schema object for Gemini API or None if not available
    """
    if not google_genai_types:
        return None

    return google_genai_types.Schema(
        type=google_genai_types.Type.OBJECT,
        properties={
            "summary": google_genai_types.Schema(type=google_genai_types.Type.STRING)
        },
        required=["summary"]
    )


class Step5SummaryGeneration:
    """
    Step 5: Generate summary from memory nodes
    """

    def __init__(self, model: str = "gemini-2.5-flash", chars_per_node: int = 35, user_id: str = None):
        """
        Initialize the summary generation step
        
        Args:
            model: LLM model to use
            chars_per_node: Target Chinese characters per node
            user_id: User ID for monitoring
        """
        # Get configuration from environment variables
        self.provider = os.getenv('LLM_PROVIDER', 'GEMINI').upper()
        self.model = model
        self.chars_per_node = chars_per_node
        self.user_id = user_id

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
        self.max_tokens = int(os.getenv('LLM_MAX_TOKENS', '2000'))
        self.temperature = float(os.getenv('LLM_TEMPERATURE', '0.7'))
        self.top_p = float(os.getenv('LLM_TOP_P', '0.95'))
        
        self._token_usage = {}

    def _clean_nodes_for_input(self, nodes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Remove unnecessary fields from nodes to save tokens
        
        Fields to keep: label, schema, topic, node_type, Person, Emotion, Concept, Tool
        Fields to remove: source_conversation_id, time_series_note, original_uuid, 
                         processing_version, log_time_stamp, created_at, start_time_stamp,
                         end_time_stamp, has_time_value, is_fact, record_type, updated_at
        """
        cleaned_nodes = []
        for node in nodes:
            cleaned_node = {
                "label": node.get("label", ""),
                "schema": node.get("schema", ""),
                "topic": node.get("topic", ""),
                "node_type": node.get("node_type", ""),
                "Person": node.get("Person", []),
                "Emotion": node.get("Emotion", []),
                "Concept": node.get("Concept", []),
                "Tool": node.get("Tool", [])
            }
            cleaned_nodes.append(cleaned_node)
        return cleaned_nodes

    def build_prompt(self, nodes: List[Dict[str, Any]]) -> str:
        """
        Build the user prompt for summary generation
        
        Args:
            nodes: List of memory nodes
            
        Returns:
            str: The constructed user prompt
        """
        # Clean nodes to save tokens
        cleaned_nodes = self._clean_nodes_for_input(nodes)
        
        # Calculate target word count
        target_chars = len(nodes) * self.chars_per_node
        
        # Format nodes for prompt
        nodes_text = json.dumps(cleaned_nodes, ensure_ascii=False, indent=2)
        
        # Build base prompt without format section  
        base_prompt = f"""
你是一个记忆摘要生成专家。基于以下记忆节点，生成一个连贯的摘要。

## 记忆节点数据：
{nodes_text}

## 要求：
** 重要 ** 请确保在记忆节点中所有的 person，concept，tool 和 emotion 都在摘要中被提及。
1. 摘要长度：严格控制在 {target_chars} 个中文字符左右
2. 内容要求：
   - 涵盖所有重要的记忆点
   - 保持叙述的连贯性和逻辑性
   - 使用第三人称描述（"用户..."）
   - 重点突出用户的经历、情感、想法和行为
3. 结构要求：
   - 按照时间或逻辑顺序组织内容
   - 避免简单罗列，要形成连贯的叙述
   - 如果有多个主题，用自然的过渡连接
"""

        # Add format section only for non-Gemini providers
        if self.provider != 'GEMINI':
            prompt = base_prompt + f"""

## 输出格式：
返回JSON格式：
{{"summary": "生成的摘要内容"}}

注意：
- 摘要必须是 {target_chars} 个中文字符
- 只返回JSON，不要添加任何其他内容
"""
        else:
            # For Gemini, the format is handled by schema
            prompt = base_prompt + f"""

注意：
- 摘要必须是 {target_chars} 个中文字符
- 生成的摘要放在 summary 字段中
"""
        
        return prompt

    def build_payload(self, prompt: str) -> Dict[str, Any]:
        """
        Build the payload for LLM API
        
        Args:
            prompt: The user prompt
            
        Returns:
            Dict[str, Any]: The API payload
        """
        system_prompt = """
你是一个专业的记忆摘要生成助手。你的任务是基于结构化的记忆节点，生成连贯、自然的摘要。
你始终：
1. 严格遵守指定的字数要求
2. 生成流畅、连贯的叙述
3. 准确反映记忆节点中的信息
4. 输出标准的JSON格式

CRITICAL: 必须严格输出有效的JSON格式，格式为：{"summary": "内容"}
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
            gemini_schema = get_gemini_summary_schema()
            if gemini_schema:
                payload['gemini_response_schema'] = gemini_schema
                logger.info("Added Gemini response schema to payload")

        return payload

    async def call_llm_api_async(self, payload: Dict[str, Any]) -> tuple[str, Dict[str, Any]]:
        """
        Make the actual async API call to LLM provider
        
        Args:
            payload: The prepared payload
            
        Returns:
            tuple: (API response content, token usage dict)
        """
        try:
            # Track request time
            request_start = datetime.now()

            # Run the synchronous utility function in a separate thread
            # Use user_id from instance
            user_id = self.user_id if hasattr(self, 'user_id') and self.user_id else None
            
            response = await asyncio.to_thread(
                send_llm_request,
                payload=payload,
                provider=self.provider.lower(),
                api_key=self.api_key,
                user_id=user_id,
                request_type='hot_reload-summary_generation'
            )

            # Calculate response time
            response_time = (datetime.now() - request_start).total_seconds()

            # Extract token usage
            token_usage = {}
            if hasattr(response, 'usage') and response.usage:
                usage = response.usage
                token_usage = {
                    'input_tokens': usage.get('input_tokens', 0),
                    'output_tokens': usage.get('output_tokens', 0),
                    'cached_tokens': usage.get('cached_tokens', 0),
                    'total_tokens': usage.get('total_tokens', 0)
                }
                logger.info(
                    f"Token usage - Input: {token_usage['input_tokens']}, "
                    f"Output: {token_usage['output_tokens']}, Total: {token_usage['total_tokens']}"
                )
            
            # Store token usage for later access
            self._token_usage = token_usage

            return response.content.strip(), token_usage

        except Exception as e:
            error_msg = f"{self.provider} API call failed: {e}"
            raise Exception(error_msg)

    def extract_json_from_response(self, raw_response: str) -> Dict[str, Any]:
        """
        Extract JSON from LLM response
        
        Args:
            raw_response: Raw response from LLM
            
        Returns:
            Dict[str, Any]: Parsed JSON data
        """
        if not raw_response or not isinstance(raw_response, str):
            raise ValueError(f"Invalid response: {type(raw_response)} - {str(raw_response)[:100]}")

        # Clean the response
        response = raw_response.strip()

        # Try direct JSON parsing
        try:
            return json.loads(response)
        except json.JSONDecodeError:
            pass

        # Try to extract from markdown code blocks
        import re
        json_blocks = re.findall(r'```(?:json)?\s*\n?(.*?)\n?```', response, re.DOTALL | re.IGNORECASE)
        for block in json_blocks:
            try:
                return json.loads(block.strip())
            except json.JSONDecodeError:
                continue

        # Find JSON-like content
        json_match = re.search(r'\{.*\}', response, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group())
            except json.JSONDecodeError:
                pass

        raise ValueError(f"Could not extract valid JSON. Response preview: {response[:200]}...")

    async def execute(self, user_id: str, dependencies: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute step 5: Generate summary from memory nodes
        
        Args:
            user_id: User identifier
            dependencies: Should contain memory_content with nodes
            
        Returns:
            Step5Result dict with summary and metadata
        """
        # Record start time
        start_time = datetime.now()
        
        logger.info(f"Generating summary for user: {user_id}")
        
        # Store user_id for use in API calls
        self.user_id = user_id
        
        try:
            # Get nodes from dependencies
            memory_content = dependencies.get("memory_content", {})
            nodes = memory_content.get("nodes", [])
            
            if not nodes:
                logger.warning("No nodes provided for summary generation")
                return {
                    "summary": "",
                    "summary_length": 0,
                    "node_count": 0,
                    "target_chars": 0,
                    "token_usage": {},
                    "executed_at": datetime.now().isoformat(),
                    "execution_time_ms": 0,
                    "error": "No nodes to summarize"
                }
            
            logger.info(f"Generating summary for {len(nodes)} nodes")
            
            # Build prompt
            prompt = self.build_prompt(nodes)
            
            # Build payload
            payload = self.build_payload(prompt)
            
            # Make LLM API call
            llm_response, token_usage = await self.call_llm_api_async(payload)
            
            # Extract JSON from response
            response_data = self.extract_json_from_response(llm_response)
            
            # Get summary
            summary = response_data.get("summary", "")
            
            # Calculate execution time
            end_time = datetime.now()
            execution_time_ms = (end_time - start_time).total_seconds() * 1000
            
            # Prepare result
            result = {
                "summary": summary,
                "summary_length": len(summary),
                "node_count": len(nodes),
                "target_chars": len(nodes) * self.chars_per_node,
                "token_usage": token_usage,
                "executed_at": datetime.now().isoformat(),
                "execution_time_ms": execution_time_ms,
                "model_used": self.model,
                "provider": self.provider
            }
            
            logger.info(f"✅ Generated summary with {len(summary)} characters")
            logger.info(f"Token usage: {token_usage}")
            logger.info(f"Execution time: {execution_time_ms:.2f} ms")
            
            return result
            
        except Exception as e:
            logger.error(f"Error in summary generation: {e}")
            
            # Calculate execution time
            end_time = datetime.now()
            execution_time_ms = (end_time - start_time).total_seconds() * 1000
            
            return {
                "summary": "",
                "summary_length": 0,
                "node_count": len(nodes) if 'nodes' in locals() else 0,
                "target_chars": 0,
                "token_usage": {},
                "executed_at": datetime.now().isoformat(),
                "execution_time_ms": execution_time_ms,
                "error": str(e)
            }