"""
Step 3: Fact Filter Node for Memory Processing Graph

This module handles the third step of the memory processing workflow:
1. Take chunks_parsed from step 2 as input
2. Use LLM to identify which nodes should be marked as "Fact" nodes
3. Add "is_fact" field to each node in the state
4. Update processing state with filtered results

This step runs in parallel with Step 4 (Time Generation).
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


class FactFilterNode:
    """
    Node responsible for filtering memory nodes to identify Facts
    
    This node takes the structured memory chunks from Step 2 and identifies
    which ones should be processed as fact nodes based on user profile criteria.
    """
    
    def __init__(self):
        """
        Initialize the fact filter node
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
            # Check required fields - removed schema and topic as they're not needed
            required_fields = ['id', 'label', 'node_type']
            for field in required_fields:
                if field not in chunk:
                    raise ValueError(f"Chunk at index {i} missing required field '{field}'")
            
            validated_chunks.append(chunk)
        
        return validated_chunks
    
    def build_filter_prompt(self, chunks_parsed: List[Dict[str, Any]], id_mapping: Dict[str, str]) -> tuple[str, Dict[str, str]]:
        """
        Build the prompt for filtering nodes that should be Facts
        
        Args:
            chunks_parsed: Parsed chunks from step 2
            id_mapping: Mapping from simple ID to original UUID (not used anymore)
            
        Returns:
            tuple: (The constructed prompt for filtering, simple_id to node mapping)
        """
        node_entries = []
        
        for i, entry in enumerate(chunks_parsed):
            # Use the simple ID that already exists in the node
            simple_id = entry.get('id', f"N{i + 1}")  # Fallback to generated if not found
            
            # Only use simple ID in prompt, no UUID
            node_entries.append(f"""{i + 1}. 
   ID: {simple_id}
   Label: {entry.get('label', 'N/A')}
   Node Type: {entry.get('node_type', 'N/A')}
   Entities:
     - Person: {entry.get('Person', [])}
     - Emotion: {entry.get('Emotion', [])}
     - Concept: {entry.get('Concept', [])}
     - Tool: {entry.get('Tool', [])}""")
        node_entries = "\n".join(node_entries)
        
        # Build base prompt based on test_step3_filter.py logic
        base_prompt = f"""
你是一名专业的记忆分析专家。你的任务是：从提供的记忆节点中，识别出那些包含可作为用户画像（User Profile）事实信息的节点。

【任务说明】
从提供的记忆节点中，筛选出那些节点的Concept或Tool字段，包含了可以归入以下12个档案字段的信息。

【档案字段定义】
1. 教育背景（Education）：专业、学历、就读阶段
2. 技能方法（Skill）：分析工具、平台、方法
3. 地域归属（Location）：生活、学习或工作的城市或国家
4. 兴趣偏好（Interest）：稳定持续的兴趣、习惯行为
5. 关系人物（Relationship）：女朋友、家庭成员、导师等
6. 职业工作（Occupation）：工作内容、职位、行业类别
7. 生活方式（Lifestyle）：饮食偏好、养宠物、作息习惯、健身习惯、长期活动模式等
8. 健康状态（Health）：慢性疾病、体质状态、饮食禁忌、身体状况等
9. 财务状况（Finance）：消费习惯、理财方式、经济能力、储蓄模式等
10. 数字行为（Digital Behavior）：社交平台偏好、使用工具/设备习惯、线上活跃行为等
11. 价值观与信念（Values & Beliefs）：宗教信仰、核心价值观、世界观、政治立场等
12. 人生目标与规划（Aspirations）：未来迁移计划、职业愿景、家庭计划、人生阶段目标等

【筛选标准】
**应该保留的节点**：
1. 节点的Concept字段包含了可以稳定填入上述档案字段的概念
2. 节点描述了用户的长期、稳定属性信息（而非临时状态）
3. 节点包含了具体的、可用于用户画像构建的事实性信息
4. 例如包含：专业名称、技能工具、城市名称、兴趣爱好、人物关系、信仰标签、消费习惯、养宠物、人生目标等

**应该过滤的节点**：
1. 仅包含临时状态或短期情境的信息
2. 概念过于宽泛，无法归入具体档案字段（如“网课”、“考试”、“开会”）
3. 仅描述情绪或模糊想法，缺乏具体事实（如“很焦虑”、“最近压力大”）
4. 仅描述一次性活动、偶发事件或不具稳定性的行为

【输入数据】
记忆节点列表：
{node_entries}

【分析要求】
1. 仔细检查每个节点的Concept和Tool字段
2. 判断这些概念是否能稳定填入上述12个档案字段之一
3. 只返回包含可用于用户画像事实信息的节点ID
4. 重点关注包含具体专业、技能、地点、人物关系等信息的节点"""

        # Add format section only for non-Gemini providers
        if self.provider != 'GEMINI':
            base_prompt += """

输出格式要求：
{
  "filtered_node_ids": ["节点ID1", "节点ID2", ...]
}"""

        # Add common footer
        prompt = base_prompt + """

请严格按照JSON格式输出，只返回符合Fact定义的节点ID列表（使用简单ID如N1, N2等）。
"""
        return prompt, None  # No mapping needed as we use simple IDs directly
    
    def build_payload(self, prompt: str) -> Dict[str, Any]:
        """Build the LLM API payload"""
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": "你是一名专业的记忆分析和事实识别专家，擅长从记忆节点中识别可用于用户画像的稳定属性信息。"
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
            payload['thinking_budget'] = 1700  # Set thinking budget to 1700
            # Add Gemini-specific schema for structured output
            gemini_schema = get_gemini_filter_schema()
            if gemini_schema:
                payload['gemini_response_schema'] = gemini_schema
                print("[DEBUG] Added Gemini response schema to filter payload with thinking budget=1700")
        
        # Special handling for Qwen provider - use JSON mode without thinking
        elif self.provider == 'QWEN':
            # Keep response_format for structured JSON output (no thinking mode)
            print(f"[Step 3] Qwen using response_format JSON mode (no thinking)")
        
        return payload
    
    async def call_llm_api_async(self, payload: Dict[str, Any], state: Dict[str, Any] = None) -> tuple[str, Dict[str, Any]]:
        """
        Make the actual async API call to LLM provider
        
        Args:
            payload (Dict[str, Any]): The prepared payload
            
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
                request_type='memory-fact_filtering'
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
                print(f"[Step 3] Token usage - Input: {token_usage['input_tokens']}, "
                      f"Output: {token_usage['output_tokens']}, Total: {token_usage['total_tokens']}")
            
            return response.content.strip(), token_usage
            
        except Exception as e:
            error_msg = f"{self.provider} API call failed in step 3: {e}"
            raise Exception(error_msg)
    
    async def filter_nodes(self, chunks_parsed: List[Dict[str, Any]], state: Dict[str, Any] = None) -> tuple[List[str], Dict[str, Any]]:
        """
        Filter nodes and return IDs of fact-worthy ones
        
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
            prompt, _ = self.build_filter_prompt(validated_chunks, {})
            
            # Build payload
            payload = self.build_payload(prompt)
            
            # Make API call and get token usage
            response_content, token_usage = await self.call_llm_api_async(payload, state)
            
            # Parse response
            response_data = json.loads(response_content)
            simple_filtered_ids = response_data.get("filtered_node_ids", [])
            
            print(f"[Step 3] Filtered {len(simple_filtered_ids)} nodes as Facts from {len(chunks_parsed)} total nodes")
            return simple_filtered_ids, token_usage
            
        except json.JSONDecodeError as e:
            error_msg = f"Invalid JSON format in fact filter response: {e}"
            raise ValueError(error_msg)
        except Exception as e:
            error_msg = f"Error in filter_nodes: {str(e)}"
            raise
    
    def apply_filter_to_nodes(self, chunks_parsed: List[Dict[str, Any]], filtered_ids: List[str]) -> List[Dict[str, Any]]:
        """
        Apply the filter results to nodes by adding 'is_fact' field
        
        Args:
            chunks_parsed: Original parsed chunks from step 2
            filtered_ids: List of simple IDs (N1, N2, etc.) that passed the fact filter
            
        Returns:
            List[Dict[str, Any]]: Nodes with 'is_fact' field added
        """
        # Create a set for O(1) lookup
        fact_ids = set(filtered_ids)
        
        # Add 'is_fact' field to each node
        result_nodes = []
        for i, node in enumerate(chunks_parsed):
            node_copy = node.copy()
            # Use simple ID (N1, N2, etc.) for comparison
            simple_id = f"N{i + 1}"
            node_copy['is_fact'] = simple_id in fact_ids
            result_nodes.append(node_copy)
        
        return result_nodes
    
    async def execute(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute the fact filter step with detailed monitoring
        
        Args:
            state: Current state dictionary
            
        Returns:
            Dict[str, Any]: Step3 output with filter results and monitoring info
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
            
            # === FACT FILTER PHASE ===
            llm_request_sent_time = datetime.now()
            
            # Filter nodes and get simple IDs
            simple_filtered_ids, token_usage = await self.filter_nodes(nodes, state)
            
            # Record LLM response received
            llm_response_received_time = datetime.now()
            
            # === APPLY FILTER PHASE ===
            parsing_start_time = datetime.now()
            
            # Apply filter to nodes using simple IDs
            fact_filtered_nodes = self.apply_filter_to_nodes(nodes, simple_filtered_ids)
            
            # Record parsing completion
            parsing_end_time = datetime.now()
            
            # Calculate performance metrics
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()
            
            # Count actual fact nodes
            actual_fact_count = sum(1 for node in fact_filtered_nodes if node.get('is_fact', False))
            print(f"[Step 3] Marked {actual_fact_count} nodes as facts from {len(nodes)} total nodes")
            
            # Prepare input for next steps (使用simple ID)
            step3_input = []
            for i, node in enumerate(nodes):
                simple_id = f"N{i + 1}"
                step3_input.append({
                    'simple_id': simple_id,  # 添加simple ID
                    'label': node.get('label'),
                    'node_type': node.get('node_type'),
                    'entities': {
                        'Person': node.get('Person', []),
                        'Emotion': node.get('Emotion', []),
                        'Concept': node.get('Concept', []),
                        'Tool': node.get('Tool', [])
                    }
                })
            
            # Return step3 output according to new structure
            return {
                "input": step3_input,
                "is_fact_ids": simple_filtered_ids,  # Simple ID list only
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
                    "fact_nodes": len(simple_filtered_ids)
                }
            }
            
        except Exception as e:
            # Record error and timing
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()
            
            print(f"[Step 3 Error] {str(e)}")
            
            # Return error state for step3
            return {
                "input": [],
                "is_fact_ids": [],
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


def create_fact_filter_node() -> FactFilterNode:
    """
    Factory function to create a fact filter node
        
    Returns:
        FactFilterNode: Configured fact filter node
    """
    return FactFilterNode()