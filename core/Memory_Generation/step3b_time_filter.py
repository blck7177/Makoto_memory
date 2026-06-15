"""
Step 4A: Time Filter Node for Memory Processing Graph

This module handles the first sub-step of Step 4:
1. Take chunks_parsed from step 2 as input
2. Use LLM to identify which nodes are valuable for time series analysis
3. Return filtered node IDs to be processed by time generation
4. Update processing state with filtered results

This is the first part of Step 4, which runs in parallel with Step 3.
"""

import os
import sys
import json
import asyncio
from typing import List, Dict, Any, Optional
from datetime import datetime

# Add project root to path for absolute imports
sys.path.append(os.path.join(os.path.dirname(__file__), '../..'))

from utils.llm_client import send_llm_request

# Import Google GenAI types for schema definition
try:
    from google.genai import types as google_genai_types
except ImportError:
    google_genai_types = None


# Define Gemini JSON Schema for filter output
def get_gemini_filter_schema():
    """
    Get the JSON schema for Gemini filter output
    
    Returns:
        Schema object for Gemini API or None if not available
    """
    if not google_genai_types:
        return None
    
    return google_genai_types.Schema(
        type=google_genai_types.Type.OBJECT,
        properties={
            "filtered_node_ids": google_genai_types.Schema(
                type=google_genai_types.Type.ARRAY,
                items=google_genai_types.Schema(type=google_genai_types.Type.STRING)
            )
        },
        required=["filtered_node_ids"]
    )


class TimeFilterNode:
    """
    Node responsible for filtering memory nodes for time series analysis
    
    This node takes the structured memory chunks from Step 2 and identifies
    which ones are valuable for time enhancement processing.
    """
    
    def __init__(self):
        """
        Initialize the time filter node
        """
        # LLM Configuration
        self.provider = os.getenv('LLM_PROVIDER', 'GEMINI').upper()
        self.model = os.getenv('LLM_MODEL', 'gemini-2.5-flash')
        self.max_tokens = 2000
        self.temperature = float(os.getenv('LLM_TEMPERATURE', '0.3'))  # Lower temp for filtering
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
            raise ValueError(f"API key not found for provider {self.provider}. Please set the appropriate environment variable.")
    
    def validate_input_nodes(self, chunks_parsed: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Validate the input nodes from step 2
        
        Args:
            chunks_parsed (List[Dict[str, Any]]): Parsed chunks from step 2
            
        Returns:
            List[Dict[str, Any]]: Validated chunks
            
        Raises:
            ValueError: If validation fails
        """
        if not chunks_parsed:
            raise ValueError("No chunks_parsed provided from step 2")
        
        validated_chunks = []
        for i, chunk in enumerate(chunks_parsed):
            # Check required fields - 适应新的字段名
            required_fields = ['id', 'label', 'node_type']  # 'type' 改为 'node_type'，移除 schema 和 topic
            for field in required_fields:
                if field not in chunk:
                    raise ValueError(f"Chunk at index {i} missing required field '{field}'")
            
            validated_chunks.append(chunk)
        
        return validated_chunks
    
    def build_filter_prompt(self, chunks_parsed: List[Dict[str, Any]]) -> tuple[str, Dict[str, str]]:
        """
        Build the prompt for filtering nodes
        
        Args:
            chunks_parsed: Parsed chunks from step 2
            
        Returns:
            tuple: (The constructed prompt for filtering, None for mapping)
        """
        node_entries = []
        
        for i, entry in enumerate(chunks_parsed):
            # Use the simple ID that already exists in the node
            simple_id = entry.get('id', f"N{i + 1}")  # Fallback to generated if not found
            
            # Only use simple ID in prompt, no UUID
            node_entries.append(f"{i + 1}. ID: {simple_id}, Label: {entry.get('label', 'N/A')}, Type: {entry.get('node_type', 'N/A')}")
        node_entries = "\n".join(node_entries)
        
        # Build base prompt
        base_prompt = f"""
你是一名专业的记忆时间价值评估专家。你的任务是：筛选出对时间序列分析有价值的记忆节点。

【任务说明】
从提供的记忆节点中，识别出那些值得进行时间增强的节点。只返回有价值节点的ID列表。

【筛选标准】
**应该保留的节点**：
1. 人生重大事件：恋爱关系、分手、结婚、离婚等感情变化
2. 教育阶段：入学、毕业、考试、学业转折点
3. 职业发展：就业、离职、创业、职位变动、重要项目
4. 居住变化：搬家、移民、长期旅行
5. 健康事件：疾病、手术、康复过程
6. 家庭事件：家人关系变化、家庭冲突、重要家庭活动
7. 长期状态：持续的情绪状态、长期的生活模式、习惯养成
8. 重要决策：人生选择、重大决定的时刻

**应该过滤的节点**：
1. 瞬时情绪：一时的心情、短暂的感受
2. 日常琐事：吃饭、睡觉、普通聊天
3. 无具体内容的抽象表达
4. 缺乏时间跨度的单次事件（除非是里程碑事件）
5. 纯粹的观点或想法（没有时间维度）

【输入数据】
记忆节点列表：
{node_entries}

【分析要求】
1. 仔细阅读每个节点的标签、类型、主题和分类
2. 判断节点是否具有时间价值和时间跨度
3. 只返回有时间分析价值的节点ID
4. 如果节点描述的是持续性状态或有明确时间跨度的事件，应该保留
5. 如果节点只是瞬时想法或日常对话，应该过滤"""

        # Add format section only for non-Gemini providers
        if self.provider != 'GEMINI':
            base_prompt += """

输出格式要求：
{
  "filtered_node_ids": ["节点ID1", "节点ID2", ...]
}"""

        # Add common footer
        prompt = base_prompt + """

请严格按照JSON格式输出，只返回有价值节点的ID列表（使用简单ID如N1, N2等）。
"""
        return prompt, None  # No mapping needed as we use simple IDs directly
    
    def build_payload(self, prompt: str) -> Dict[str, Any]:
        """Build the LLM API payload"""
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": "你是一名专业的时间价值评估专家，擅长识别对时间序列分析有价值的记忆节点。"
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
            "top_p": self.top_p,
            "response_format": {"type": "json_object"}
        }
        
        # Special handling for Gemini provider
        if self.provider == 'GEMINI':
            payload['thinking'] = True
            # Add Gemini-specific schema for structured output
            gemini_schema = get_gemini_filter_schema()
            if gemini_schema:
                payload['gemini_response_schema'] = gemini_schema
                print("[DEBUG] Added Gemini response schema to time filter payload")
        
        # Special handling for Qwen provider - use JSON mode without thinking
        elif self.provider == 'QWEN':
            # Keep response_format for structured JSON output (no thinking mode)
            print(f"[Step 4 Filter] Qwen using response_format JSON mode (no thinking)")
        
        return payload
    
    async def call_llm_api_async(self, payload: Dict[str, Any], state: Dict[str, Any] = None) -> tuple[str, Dict[str, Any]]:
        """
        Make the actual async API call to LLM provider
        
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
            user_id = None
            if state and isinstance(state, dict):
                user_id = state.get('user_id')
            
            response = await asyncio.to_thread(
                send_llm_request,
                payload=payload,
                provider=self.provider.lower(),
                api_key=self.api_key,
                user_id=user_id,
                request_type='memory-time_filtering'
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
                print(f"[Step 4A] Token usage - Input: {token_usage['input_tokens']}, "
                      f"Output: {token_usage['output_tokens']}, Total: {token_usage['total_tokens']}")
            
            return response.content.strip(), token_usage
            
        except Exception as e:
            error_msg = f"{self.provider} API call failed in step 4a: {e}"
            raise Exception(error_msg)
    
    async def filter_nodes(self, chunks_parsed: List[Dict[str, Any]], state: Dict[str, Any] = None) -> tuple[List[str], Dict[str, Any]]:
        """
        Filter nodes and return IDs of valuable ones for time analysis
        
        Args:
            chunks_parsed: Parsed chunks from step 2
            state: Current state dictionary (optional)
            
        Returns:
            tuple: (List of simple IDs that passed filter, token usage dict)
        """
        try:
            # Validate input
            validated_chunks = self.validate_input_nodes(chunks_parsed)
            
            # Build prompt (mapping is no longer needed)
            prompt, _ = self.build_filter_prompt(validated_chunks)
            
            # Build payload
            payload = self.build_payload(prompt)
            
            # Make API call and get token usage
            response_content, token_usage = await self.call_llm_api_async(payload, state)
            
            # Parse response
            response_data = json.loads(response_content)
            simple_filtered_ids = response_data.get("filtered_node_ids", [])
            
            print(f"[Step 4A] Filtered {len(simple_filtered_ids)} nodes for time analysis from {len(chunks_parsed)} total nodes")
            return simple_filtered_ids, token_usage
            
        except json.JSONDecodeError as e:
            error_msg = f"Invalid JSON format in time filter response: {e}"
            raise ValueError(error_msg)
        except Exception as e:
            error_msg = f"Error in filter_nodes: {str(e)}"
            raise
    
    def extract_filtered_nodes(self, chunks_parsed: List[Dict[str, Any]], filtered_ids: List[str]) -> List[Dict[str, Any]]:
        """
        Extract the nodes that passed the filter
        
        Args:
            chunks_parsed: Original parsed chunks from step 2
            filtered_ids: List of IDs that passed the time filter
            
        Returns:
            List[Dict[str, Any]]: Filtered nodes for time generation
        """
        # Create a mapping for quick lookup
        id_to_node = {node['id']: node for node in chunks_parsed}
        
        # Extract filtered nodes
        time_series_nodes = []
        for node_id in filtered_ids:
            if node_id in id_to_node:
                time_series_nodes.append(id_to_node[node_id])
        
        return time_series_nodes
    
    async def execute(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute the time filter step with detailed monitoring
        
        Args:
            state: Current state dictionary
            
        Returns:
            Dict[str, Any]: Step4_time_filter output with filter results and monitoring info
        """
        # Record step start time
        start_time = datetime.now()
        
        try:
            # Read data from correct locations in new state structure
            # Get nodes from step2 output
            step2_data = state.get('step2', {})
            nodes = step2_data.get('nodes', [])
            
            if not nodes:
                raise ValueError("nodes not found in step2 output")
            
            # === TIME FILTER PHASE ===
            llm_request_sent_time = datetime.now()
            
            # Filter nodes and get simple IDs
            simple_filtered_ids, token_usage = await self.filter_nodes(nodes, state)
            
            # Record LLM response received
            llm_response_received_time = datetime.now()
            
            # === EXTRACT NODES PHASE ===
            parsing_start_time = datetime.now()
            
            # Extract filtered nodes using simple IDs
            time_series_nodes = self.extract_filtered_nodes(nodes, simple_filtered_ids)
            
            # Record parsing completion
            parsing_end_time = datetime.now()
            
            # Calculate performance metrics
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()
            
            print(f"[Step 4A] Successfully filtered {len(time_series_nodes)} time-worthy nodes from {len(nodes)} total nodes")
            
            # Prepare input for time generation (使用simple ID)
            step4_filter_input = []
            for i, node in enumerate(nodes):
                simple_id = f"N{i + 1}"
                step4_filter_input.append({
                    'simple_id': simple_id,
                    'label': node.get('label'),
                    'node_type': node.get('node_type')
                })
            
            # Return step4_time_filter output according to new structure
            return {
                "input": step4_filter_input,
                "filtered_node_ids": simple_filtered_ids,  # Simple ID list only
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
                    "total_nodes": len(nodes),
                    "filtered_nodes": len(simple_filtered_ids)
                }
            }
            
        except Exception as e:
            # Record error and timing
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()
            
            print(f"[Step 4A Error] {str(e)}")
            
            # Return error state for step4_time_filter
            return {
                "input": [],
                "filtered_node_ids": [],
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


def create_time_filter_node() -> TimeFilterNode:
    """
    Factory function to create a time filter node
        
    Returns:
        TimeFilterNode: Configured time filter node
    """
    return TimeFilterNode()