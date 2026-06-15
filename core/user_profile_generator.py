"""
User Profile Generator Module
=============================
Generates comprehensive user profiles by analyzing memory nodes stored in Qdrant.
Provides structured summaries of user characteristics based on their conversation history.
"""

import json
import os
import sys
import asyncio
from typing import Dict, Any, List, Optional, Union
from datetime import datetime
from dataclasses import dataclass, asdict

# Add parent directory to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from utils.llm_client import send_llm_request, LLMResponse
from database.qdrant_client import QdrantLocalClient
from database.qdrant_model import QdrantModel

# Import Google GenAI types for schema definition
try:
    from google.genai import types as google_genai_types
except ImportError:
    google_genai_types = None



def get_gemini_profile_schema():
    """
    Get the JSON schema for Gemini profile structure output
    
    Returns:
        Schema object for Gemini API or None if not available
    """
    if not google_genai_types:
        return None

    return google_genai_types.Schema(
        type=google_genai_types.Type.OBJECT,
        properties={
            "identity": google_genai_types.Schema(type=google_genai_types.Type.STRING),
            "education": google_genai_types.Schema(type=google_genai_types.Type.STRING),
            "work_and_skill": google_genai_types.Schema(type=google_genai_types.Type.STRING),
            "location": google_genai_types.Schema(type=google_genai_types.Type.STRING),
            "relationship": google_genai_types.Schema(type=google_genai_types.Type.STRING),
            "interest": google_genai_types.Schema(type=google_genai_types.Type.STRING),
            "lifestyle": google_genai_types.Schema(type=google_genai_types.Type.STRING),
            "health": google_genai_types.Schema(type=google_genai_types.Type.STRING),
            "finance": google_genai_types.Schema(type=google_genai_types.Type.STRING),
            "digital_behavior": google_genai_types.Schema(type=google_genai_types.Type.STRING),
            "values_beliefs": google_genai_types.Schema(type=google_genai_types.Type.STRING),
            "aspirations": google_genai_types.Schema(type=google_genai_types.Type.STRING)
        },
        required=["identity", "education", "work_and_skill", "location", "relationship", "interest", 
                  "lifestyle", "health", "finance", "digital_behavior", "values_beliefs", "aspirations"]
    )


@dataclass
class UserProfile:
    """Data class representing a user's profile summary."""
    identity: str = "暂无相关信息"
    education: str = "暂无相关信息"
    work_and_skill: str = "暂无相关信息"
    location: str = "暂无相关信息"
    relationship: str = "暂无相关信息"
    interest: str = "暂无相关信息"
    lifestyle: str = "暂无相关信息"
    health: str = "暂无相关信息"
    finance: str = "暂无相关信息"
    digital_behavior: str = "暂无相关信息"
    values_beliefs: str = "暂无相关信息"
    aspirations: str = "暂无相关信息"
    generated_at: Optional[str] = None
    
    def __post_init__(self):
        """Set generation timestamp if not provided."""
        if self.generated_at is None:
            self.generated_at = datetime.now().isoformat()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return asdict(self)
    
    def to_json(self) -> str:
        """Convert to JSON string."""
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)


class UserProfileGenerator:
    """
    Generates structured user profiles from memory nodes stored in Qdrant.
    
    This class provides functionality to:
    1. Retrieve all memory nodes for a specific user
    2. Filter and process nodes to extract stable, long-term information
    3. Generate comprehensive user profiles using LLM analysis
    4. Return structured profile summaries
    """
    
    def __init__(self):
        """
        Initialize the UserProfileGenerator.
        All configuration is loaded from environment variables.
        """
        # Initialize Qdrant client with proper Docker host
        qdrant_host = os.getenv('QDRANT_HOST', 'qdrant')  # Default to 'qdrant' for Docker
        qdrant_port = int(os.getenv('QDRANT_PORT', '6334'))
        self.qdrant_client = QdrantLocalClient(host=qdrant_host, port=qdrant_port)
        
        # Configure LLM settings from environment
        self.llm_provider = os.getenv('LLM_PROVIDER', 'GEMINI').lower()
        self.llm_model = os.getenv('LLM_MODEL', 'gemini-2.5-flash')
        self.api_key = self._get_api_key()
        
        # Configure LLM parameters
        self.max_tokens = int(os.getenv('LLM_MAX_TOKENS', '2000'))
        self.temperature = float(os.getenv('LLM_TEMPERATURE', '0.2'))
        self.top_p = float(os.getenv('LLM_TOP_P', '0.95'))
        self.timeout = int(os.getenv('LLM_TIMEOUT', '60'))
        self.retry_attempts = int(os.getenv('LLM_RETRY_ATTEMPTS', '3'))
    
    def _get_api_key(self) -> str:
        """Get API key based on provider."""
        provider_upper = self.llm_provider.upper()
        key_env_var = f"{provider_upper}_API_KEY"
        api_key = os.getenv(key_env_var)
        
        if not api_key:
            raise ValueError(f"{key_env_var} environment variable not set")
        
        return api_key
    
    def _retrieve_memory_nodes(self, user_id: str, limit: int = 1000) -> List[Dict[str, Any]]:
        """
        Retrieve fact-based memory nodes for a specific user from Qdrant.
        
        Args:
            user_id: The user's ID (also the collection name)
            limit: Maximum number of nodes to retrieve
            
        Returns:
            List of memory node dictionaries filtered by is_fact==True
        """
        try:
            # Initialize Qdrant model for the user
            qdrant_model = QdrantModel(
                client=self.qdrant_client,
                user_id=user_id,
                openai_api_key=self.api_key if self.llm_provider == 'openai' else None
            )
            
            # Use the existing search_by_filter method to get fact nodes
            filter_conditions = {
                "is_fact": True  # Actually stored as boolean, not string
            }
            
            # Get filtered results using the existing method
            # Don't retrieve vectors - they're huge and not needed for profile generation
            results = qdrant_model.search_by_filter(
                filter_conditions=filter_conditions,
                limit=limit,
                with_vectors=False
            )
            
            # Extract payload data from results
            memory_nodes = []
            for result in results:
                payload = result.payload
                # Add point ID for reference
                payload['point_id'] = result.id
                memory_nodes.append(payload)
            
            return memory_nodes
            
        except Exception as e:
            print(f"Error retrieving memory nodes: {e}")
            return []
    
    def _extract_json_from_response(self, raw_response: str) -> Dict[str, Any]:
        """
        Robustly extract JSON from LLM response with multiple fallback strategies.
        
        Args:
            raw_response: Raw response string from LLM
            
        Returns:
            Parsed JSON dictionary
            
        Raises:
            ValueError: If JSON cannot be extracted
        """
        import re
        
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
    
    def _build_profile_prompt(self, memory_nodes: List[Dict[str, Any]]) -> str:
        """
        Build the prompt for LLM to generate user profile.
        
        Args:
            memory_nodes: List of memory node dictionaries
            
        Returns:
            Formatted prompt string
        """
        # Convert nodes to JSON string
        nodes_str = json.dumps(memory_nodes, indent=2, ensure_ascii=False)
        
        # Log the prompt size for debugging
        print(f"[DEBUG] Building prompt with {len(memory_nodes)} nodes, JSON size: {len(nodes_str)} chars")
        
        # Base prompt without format section
        base_prompt = f"""
你是一名资深的用户画像分析专家。你的任务是从一组用户记忆节点中，提取并综合生成一个结构化的用户画像摘要。这些节点是用户对话中提取出的关键信息片段，可能反映其长期背景、行为习惯或身份特征。

请仅基于具有"长期稳定性、非临时事件、不依赖上下文"的信息，生成一个用户画像。请忽略临时行为、短期情绪、一次性事件等内容。

---

【输入数据：记忆节点】
```json
{nodes_str}
```

---

【输出要求】

- 输出必须是一个 **JSON 对象**，包含如下十二个字段，每个字段为一段简洁描述（用中文书写）：
  1. `identity`：身份特征（如年龄、性别、性格等）
  2. `education`：教育背景（如学校、学历、专业、考试成绩）
  3. `work_and_skill`：职业经历与技能（如行业、职位、擅长工具或方法）
  4. `location`：地理背景（如居住地、家乡、常驻城市）
  5. `relationship`：长期社会关系（如伴侣、家人、密友）
  6. `interest`：稳定兴趣偏好（如持续的爱好、固定行为习惯）
  7. `lifestyle`：生活方式（如饮食偏好、养宠物、作息习惯、健身习惯、长期活动模式）
  8. `health`：健康状态（如慢性疾病、体质状态、饮食禁忌、身体状况）
  9. `finance`：财务状况（如消费习惯、理财方式、经济能力、储蓄模式）
  10. `digital_behavior`：数字行为（如社交平台偏好、使用工具/设备习惯、线上活跃行为）
  11. `values_beliefs`：价值观与信念（如宗教信仰、核心价值观、世界观、政治立场）
  12. `aspirations`：人生目标与规划（如未来迁移计划、职业愿景、家庭计划、人生阶段目标）

- 对每个字段，请结合多个节点综合归纳。
- 若某一类信息缺失，请返回 "暂无相关信息"。
- 输出必须为标准 JSON 格式，无需添加解释说明或其他文本。"""

        # Add format section only for non-Gemini providers
        if self.llm_provider.upper() != 'GEMINI':
            base_prompt += """

【输出示例格式】：
```json
{{
  "identity": "",
  "education": "",
  "work_and_skill": "",
  "location": "",
  "relationship": "",
  "interest": ""
}}
```"""

        base_prompt += "\n\n请开始处理以上记忆节点，并严格按照格式返回结果。"
        
        return base_prompt
    
    async def _generate_profile_with_llm(self, prompt: str, user_id: str = None) -> Dict[str, Any]:
        """
        Generate user profile using LLM.
        
        Args:
            prompt: The formatted prompt
            user_id: User ID for monitoring (optional)
            
        Returns:
            Dictionary containing the profile data
        """
        
        system_prompt = """
你是一个用户画像分析专家，擅长从记忆节点中提取用户的长期稳定特征。你始终输出结构化的JSON格式数据，专注于用户的身份、教育、工作技能、地理位置、人际关系和兴趣爱好。

CRITICAL: 你必须严格输出有效的JSON格式。不要添加任何解释、注释或其他文本。只返回纯JSON对象。
- 开头必须是 {
- 结尾必须是 }  
- 所有字符串必须用双引号包围
- 不要在JSON外添加任何文字

"""
        
        payload = {
            "model": self.llm_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
            "top_p": self.top_p
        }
        
        # Add response format for JSON output (all providers benefit from this)
        payload["response_format"] = {"type": "json_object"}
        
        # Special handling for Gemini provider
        if self.llm_provider.upper() == 'GEMINI':
            payload['thinking'] = True
            # Add Gemini-specific schema for structured output
            gemini_schema = get_gemini_profile_schema()
            if gemini_schema:
                payload['gemini_response_schema'] = gemini_schema
                print("[DEBUG] Added Gemini response schema to payload")
        
        try:
            # send_llm_request is synchronous, so we run it in a thread
            # Note: user_id is passed to this method and will be included
            response: LLMResponse = await asyncio.to_thread(
                send_llm_request,
                payload=payload,
                provider=self.llm_provider,
                api_key=self.api_key,
                user_id=user_id,  # user_id is available from the method parameter
                request_type='user_profile-generation'
            )
            
            # Debug logging
            print(f"[DEBUG] LLM Response received - Type: {type(response)}")
            if response:
                print(f"[DEBUG] Response has content: {hasattr(response, 'content')}")
                if hasattr(response, 'content'):
                    print(f"[DEBUG] Content type: {type(response.content)}, Content: {response.content if response.content else 'None'}")
            
            # Parse the JSON response
            if response is None or response.content is None:
                print(f"Error: LLM returned None response")
                return {}
            
            # Handle response based on type
            if isinstance(response.content, dict):
                # Already parsed (Gemini might return dict directly)
                profile_data = response.content
            elif isinstance(response.content, str):
                # Extract JSON from response (handles markdown blocks)
                profile_data = self._extract_json_from_response(response.content)
            else:
                print(f"Error: Unexpected response type: {type(response.content)}")
                print(f"Response content: {response.content}")
                return {}
                
            return profile_data
            
        except ValueError as e:
            # This comes from our _extract_json_from_response method
            print(f"[DEBUG] JSON Extraction Error: {str(e)}")
            if 'response' in locals() and hasattr(response, 'content'):
                print(f"[DEBUG] Raw response preview: {str(response.content)[:500]}...")
            return {}
        except json.JSONDecodeError as e:
            print(f"Failed to parse LLM response as JSON: {e}")
            if 'response' in locals() and hasattr(response, 'content'):
                print(f"Raw response: {response.content}")
            return {}
        except Exception as e:
            print(f"LLM API call failed: {e}")
            import traceback
            print(f"[DEBUG] Traceback: {traceback.format_exc()}")
            return {}
    
    async def generate_profile(self, user_id: str) -> UserProfile:
        """
        Generate a comprehensive user profile for the given user ID.
        
        This is the main entry point for profile generation.
        
        Args:
            user_id: The user's ID to generate profile for
            
        Returns:
            UserProfile object containing the generated profile
        """
        
        # Step 1: Retrieve memory nodes
        memory_nodes = self._retrieve_memory_nodes(user_id)
        
        if not memory_nodes:
            print(f"Warning: No memory nodes found for user {user_id}")
            return UserProfile()
        
        # Step 2: Build prompt
        prompt = self._build_profile_prompt(memory_nodes)
        
        # Step 3: Generate profile with LLM
        profile_data = await self._generate_profile_with_llm(prompt, user_id)
        
        # Step 4: Create UserProfile object
        profile = UserProfile(
            identity=profile_data.get("identity", "暂无相关信息"),
            education=profile_data.get("education", "暂无相关信息"),
            work_and_skill=profile_data.get("work_and_skill", "暂无相关信息"),
            location=profile_data.get("location", "暂无相关信息"),
            relationship=profile_data.get("relationship", "暂无相关信息"),
            interest=profile_data.get("interest", "暂无相关信息"),
            lifestyle=profile_data.get("lifestyle", "暂无相关信息"),
            health=profile_data.get("health", "暂无相关信息"),
            finance=profile_data.get("finance", "暂无相关信息"),
            digital_behavior=profile_data.get("digital_behavior", "暂无相关信息"),
            values_beliefs=profile_data.get("values_beliefs", "暂无相关信息"),
            aspirations=profile_data.get("aspirations", "暂无相关信息")
        )
        
        return profile
