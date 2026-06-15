"""
Step 4B: Time Generation Node for Memory Processing Graph

This module handles the time generation step after time filter:
1. Take filtered nodes from step 4A as input
2. Generate time-related enhancements for memory nodes using LLM
3. Parse and structure the results
4. Return time-enhanced nodes according to new state structure
"""

import os
import sys
import json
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


# Define Gemini JSON Schema for time generation output
def get_gemini_time_schema():
    """
    Get the JSON schema for Gemini time generation output
    
    Returns:
        Schema object for Gemini API or None if not available
    """
    if not google_genai_types:
        return None

    return google_genai_types.Schema(
        type=google_genai_types.Type.OBJECT,
        properties={
            "time_enhanced_nodes": google_genai_types.Schema(
                type=google_genai_types.Type.ARRAY,
                items=google_genai_types.Schema(
                    type=google_genai_types.Type.OBJECT,
                    properties={
                        "id": google_genai_types.Schema(type=google_genai_types.Type.STRING),
                        "start-time-stamp": google_genai_types.Schema(type=google_genai_types.Type.STRING),
                        "end-time-stamp": google_genai_types.Schema(type=google_genai_types.Type.STRING),
                        "time-series-note": google_genai_types.Schema(type=google_genai_types.Type.STRING)
                    },
                    required=["id", "start-time-stamp", "end-time-stamp", "time-series-note"]
                )
            )
        },
        required=["time_enhanced_nodes"]
    )


class TimeGenerationNode:
    """
    Node responsible for generating time-related enhancements for memory nodes
    
    This node takes the filtered nodes from Step 4A and generates
    time-related information and temporal enhancements through LLM processing.
    """

    def __init__(self):
        """
        Initialize the time generation node
        """
        # LLM Configuration
        self.provider = os.getenv('LLM_PROVIDER', 'GEMINI').upper()
        self.model = os.getenv('LLM_MODEL', 'gemini-2.5-flash')
        self.max_tokens = 3000
        self.temperature = float(os.getenv('LLM_TEMPERATURE', '0.7'))
        self.top_p = float(os.getenv('LLM_TOP_P', '0.9'))

        # Get API key based on provider
        if self.provider == 'OPENAI':
            self.api_key = os.getenv('OPENAI_API_KEY')
        elif self.provider == 'ANTHROPIC':
            self.api_key = os.getenv('ANTHROPIC_API_KEY')
        elif self.provider == 'AZURE_OPENAI':
            self.api_key = os.getenv('AZURE_OPENAI_API_KEY')
        elif self.provider == 'DEEPSEEK':
            self.api_key = os.getenv('DEEPSEEK_API_KEY')
        elif self.provider == 'GEMINI':
            self.api_key = os.getenv('GEMINI_API_KEY')
        elif self.provider == 'QWEN':
            self.api_key = os.getenv('QWEN_API_KEY')
        else:
            self.api_key = None

        if not self.api_key and self.provider != 'LOCAL_LLM':
            raise ValueError(
                f"API key not found for provider {self.provider}. Please set the appropriate environment variable.")

    def validate_input_nodes(self, filtered_nodes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Validate the input nodes from step 4A
        
        Args:
            filtered_nodes: Filtered nodes from step 4A
            
        Returns:
            List[Dict[str, Any]]: Validated nodes
            
        Raises:
            ValueError: If validation fails
        """
        if not filtered_nodes:
            raise ValueError("No filtered nodes provided from step 4A")

        validated_nodes = []
        for i, node in enumerate(filtered_nodes):
            # Check required fields - 适应新的字段名
            required_fields = ['id', 'label', 'node_type']
            for field in required_fields:
                if field not in node:
                    raise ValueError(f"Node at index {i} missing required field '{field}'")

            validated_nodes.append(node)

        return validated_nodes

    def build_time_generation_prompt(self, filtered_nodes: List[Dict[str, Any]], 
                                    conversations: List[Dict[str, Any]]) -> Tuple[str, Dict[str, str]]:
        """
        Build the prompt for time generation with simple IDs
        
        Args:
            filtered_nodes: Filtered nodes from step 4A
            conversations: Original conversations for context
            
        Returns:
            tuple: (The constructed prompt, None for mapping)
        """
        node_entries = []
        
        for i, node in enumerate(filtered_nodes):
            # Use the simple ID that already exists in the node
            simple_id = node.get('id', f"N{i + 1}")  # Fallback to generated if not found
            
            # 只在prompt中使用simple ID，不包含UUID
            # 也包含log timestamp作为参考
            node_entries.append(f"""{i + 1}. 
   ID: {simple_id}
   Label: {node.get('label', 'N/A')}
   Type: {node.get('node_type', 'N/A')}
   Log Time: {node.get('log_time_stamp', 'N/A')}""")
        
        node_entries = "\n".join(node_entries)

        # 构建对话上下文（也使用简单ID）
        conversation_entries = []
        for i, conv in enumerate(conversations[:10]):  # 只取前10个对话作为上下文
            conversation_entries.append(f"{i + 1}. 时间: {conv.get('time-stamp', 'N/A')}, 内容: {conv.get('cleaned_content', conv.get('user_input', ''))[:100]}...")
        conversation_entries = "\n".join(conversation_entries)

        # Build base prompt without format section
        base_prompt = f"""
你是一名专业的用户记忆时间分析师，你的任务是：从用户的记忆节点和对话内容中，**分析并增强时间信息**。

【任务目标】  
为每个记忆节点推测合理的时间区间（开始时间和结束时间），并添加时间序列备注。

--------------------------------
输入的记忆节点（这些是已经过滤的有时间价值的节点）：
{node_entries}

对话上下文（用于推断时间）：
{conversation_entries}
--------------------------------

【处理逻辑说明】  
1. 分析对话中的时间线索
   - 明确时间：如"2023年8月""高考那年""大一上学期""昨天""去年国庆"
   - 相对时间：如"高三的时候""大学时""刚工作那会儿""分手那阵子"
   - **重要**：每个节点都有Log Time字段，这是该记忆产生时的对话时间戳，要作为重要参考
   - 根据Log Time推断事件发生的实际时间（可能早于或等于Log Time）

2. 为每个节点生成时间信息
   - start-time-stamp: 事件的开始时间（可以是模糊的，如"2023年初"）
   - end-time-stamp: 事件的结束时间（可以是"持续中"或具体时间）
   - time-series-note: 时间相关的补充说明（如"大学期间""疫情期间"等）

3. 时间推断原则
   - **首先参考Log Time**：这是用户谈论此事的时间，实际事件时间通常早于或等于Log Time
   - 如果无法确定具体时间，可以使用模糊时间（如"几年前"）
   - 持续性事件可以标记为"持续中"
   - 保持时间的逻辑一致性

**已知今年2025年，用户今年27岁**"""

        # Add format section only for non-Gemini providers
        if self.provider != 'GEMINI':
            base_prompt += """

输出格式要求：
{
  "time_enhanced_nodes": [
    {
        "id": "节点的简单ID（如N1）",
        "start-time-stamp": "推测的开始时间",
        "end-time-stamp": "推测的结束时间",
        "time-series-note": "时间序列相关的备注"
    }
  ]
}"""

        # Add common footer
        prompt = base_prompt + """

请严格按照JSON格式输出，只返回有时间增强价值的节点（使用简单ID如N1, N2等）。
"""
        return prompt, None  # No mapping needed as we use simple IDs directly

    def build_payload(self, prompt: str) -> Dict[str, Any]:
        """
        Build the LLM API payload
        
        Args:
            prompt: The prompt for time generation
            
        Returns:
            Dict[str, Any]: The API payload
        """
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": "你是一名专业的时间分析和时序推理专家。"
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
            gemini_schema = get_gemini_time_schema()
            if gemini_schema:
                payload['gemini_response_schema'] = gemini_schema
                print("[DEBUG] Added Gemini response schema to payload for time generation")
        
        # Special handling for Qwen provider - use JSON mode without thinking
        elif self.provider == 'QWEN':
            # Keep response_format for structured JSON output (no thinking mode)
            print(f"[Step 4b] Qwen using response_format JSON mode (no thinking)")

        return payload

    async def call_llm_api_async(self, payload: Dict[str, Any], state: Dict[str, Any] = None) -> Tuple[str, Dict[str, Any]]:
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
            # Extract user_id from state if available
            user_id = None
            if state and isinstance(state, dict):
                user_id = state.get('user_id')
            
            response = await asyncio.to_thread(
                send_llm_request,
                payload=payload,
                provider=self.provider.lower(),
                api_key=self.api_key,
                user_id=user_id,
                request_type='memory-time_generation'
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
                print(f"[Step 4B] Token usage - Input: {token_usage['input_tokens']}, "
                      f"Output: {token_usage['output_tokens']}, Total: {token_usage['total_tokens']}")

            return response.content.strip(), token_usage

        except Exception as e:
            error_msg = f"{self.provider} API call failed in step 4b: {e}"
            raise Exception(error_msg)

    async def generate_time_enhancements(self, filtered_nodes: List[Dict[str, Any]], 
                                        conversations: List[Dict[str, Any]], 
                                        state: Dict[str, Any] = None) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """
        Generate time enhancements for filtered nodes
        
        Args:
            filtered_nodes: Filtered nodes from step 4A
            conversations: Original conversations for context
            state: Current state dictionary (optional)
            
        Returns:
            tuple: (Enhanced nodes with simple IDs, token usage)
        """
        try:
            # Validate input
            validated_nodes = self.validate_input_nodes(filtered_nodes)

            # Build prompt (mapping is no longer needed)
            prompt, _ = self.build_time_generation_prompt(validated_nodes, conversations)

            # Build payload
            payload = self.build_payload(prompt)

            # Make API call and get token usage
            response_content, token_usage = await self.call_llm_api_async(payload, state)

            # Parse response
            response_data = json.loads(response_content)
            time_enhanced_nodes = response_data.get("time_enhanced_nodes", [])
            
            # Use simple IDs directly
            enhanced_nodes = []
            for node in time_enhanced_nodes:
                simple_id = node.get('id')
                enhanced_node = {
                    'id': simple_id,  # Keep simple ID
                    'start_time_stamp': node.get('start-time-stamp', ''),
                    'end_time_stamp': node.get('end-time-stamp', ''),
                    'time_series_note': node.get('time-series-note', '')
                }
                enhanced_nodes.append(enhanced_node)

            print(f"[Step 4B] Generated time enhancements for {len(enhanced_nodes)} nodes")
            return enhanced_nodes, token_usage

        except json.JSONDecodeError as e:
            error_msg = f"Invalid JSON format in time generation response: {e}"
            raise ValueError(error_msg)
        except Exception as e:
            error_msg = f"Error in generate_time_enhancements: {str(e)}"
            raise

    async def execute(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute the time generation step with detailed monitoring
        
        Args:
            state: Current state dictionary
            
        Returns:
            Dict[str, Any]: Step4b output with time generation results and monitoring info
        """
        # Record step start time
        start_time = datetime.now()

        try:
            # Read data from correct locations in new state structure
            # Get filtered nodes from step4_time_filter output
            step4_filter_data = state.get('step4_time_filter', {})
            filtered_node_ids = step4_filter_data.get('filtered_node_ids', [])
            
            # Get all nodes from step2
            step2_data = state.get('step2', {})
            all_nodes = step2_data.get('nodes', [])
            
            # Get conversations for context (from step1a)
            step1a_data = state.get('step1a', {})
            conversations = step1a_data.get('cleaned_conversations', [])
            
            if not filtered_node_ids:
                print("[Step 4B] No nodes to enhance with time information")
                # 返回空结果
                return {
                    "input": [],
                    "time_enhanced_nodes": [],
                    "id_mapping": {},
                    "usage": {
                        "input_tokens": 0,
                        "output_tokens": 0,
                        "total_tokens": 0,
                        "cached_tokens": 0
                    },
                    "performance": {
                        "duration": (datetime.now() - start_time).total_seconds()
                    },
                    "config": {
                        "model": self.model,
                        "temperature": self.temperature,
                        "max_tokens": self.max_tokens
                    }
                }
            
            # 提取需要处理的节点
            filtered_nodes = [node for node in all_nodes if node.get('id') in filtered_node_ids]
            
            if not filtered_nodes:
                raise ValueError("Could not find filtered nodes in step2 output")

            # === TIME GENERATION PHASE ===
            llm_request_sent_time = datetime.now()

            # Generate time enhancements
            enhanced_nodes, token_usage = await self.generate_time_enhancements(filtered_nodes, conversations, state)

            # Record LLM response received
            llm_response_received_time = datetime.now()

            # Calculate performance metrics
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()

            print(f"[Step 4B] Successfully generated time enhancements for {len(enhanced_nodes)} nodes")

            # Prepare input for next steps (使用simple ID)
            step4b_input = []
            for i, node in enumerate(filtered_nodes):
                simple_id = f"N{i + 1}"
                step4b_input.append({
                    'simple_id': simple_id,
                    'label': node.get('label'),
                    'node_type': node.get('node_type')
                })

            # Return step4b output according to new structure
            return {
                "input": step4b_input,
                "time_enhanced_nodes": enhanced_nodes,
                "usage": {
                    "input_tokens": token_usage.get('input_tokens', 0),
                    "output_tokens": token_usage.get('output_tokens', 0),
                    "total_tokens": token_usage.get('total_tokens', 0),
                    "cached_tokens": token_usage.get('cached_tokens', 0)
                },
                "performance": {
                    "duration": duration,
                    "llm_request_time": (llm_response_received_time - llm_request_sent_time).total_seconds()
                },
                "config": {
                    "model": self.model,
                    "temperature": self.temperature,
                    "max_tokens": self.max_tokens
                },
                "_debug": {
                    "filtered_nodes_count": len(filtered_nodes),
                    "enhanced_nodes_count": len(enhanced_nodes)
                }
            }

        except Exception as e:
            # Record error and timing
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()

            print(f"[Step 4B Error] {str(e)}")

            # Return error state for step4b
            return {
                "input": [],
                "time_enhanced_nodes": [],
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


def create_time_generation_node() -> TimeGenerationNode:
    """
    Factory function to create a time generation node
        
    Returns:
        TimeGenerationNode: Configured time generation node
    """
    return TimeGenerationNode()