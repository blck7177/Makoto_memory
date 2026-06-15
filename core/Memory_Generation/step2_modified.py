"""
Step 2 Modified: LLM Request Node for Memory Processing Graph
Modified version that:
- Uses cleaned_conversations from step 1a
- Removes entity extraction (moved to step 2a)
- Adds node_type categorization
- Uses simplified ID mapping for better token efficiency
"""

import os
import sys
import json
import uuid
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


# Define Gemini JSON Schema for memory structure (with entities and node_type)
def get_gemini_memory_schema():
    """
    Get the JSON schema for Gemini memory structure output
    Includes both entity fields and node_type categorization
    
    Returns:
        Schema object for Gemini API or None if not available
    """
    if not google_genai_types:
        return None

    return google_genai_types.Schema(
        type=google_genai_types.Type.OBJECT,
        properties={
            "memory": google_genai_types.Schema(
                type=google_genai_types.Type.ARRAY,
                items=google_genai_types.Schema(
                    type=google_genai_types.Type.OBJECT,
                    properties={
                        "schema": google_genai_types.Schema(type=google_genai_types.Type.STRING),
                        "topic": google_genai_types.Schema(
                            type=google_genai_types.Type.ARRAY,
                            items=google_genai_types.Schema(
                                type=google_genai_types.Type.OBJECT,
                                properties={
                                    "topic-name": google_genai_types.Schema(type=google_genai_types.Type.STRING),
                                    "nodes": google_genai_types.Schema(
                                        type=google_genai_types.Type.ARRAY,
                                        items=google_genai_types.Schema(
                                            type=google_genai_types.Type.OBJECT,
                                            properties={
                                                "node-label": google_genai_types.Schema(
                                                    type=google_genai_types.Type.STRING),
                                                "node-type": google_genai_types.Schema(
                                                    type=google_genai_types.Type.STRING,
                                                    enum=["Evidence", "Thoughts", "Intentions", 
                                                          "Preferences", "Habits", "Capabilities", "Desires"]),
                                                "log-id": google_genai_types.Schema(
                                                    type=google_genai_types.Type.INTEGER),
                                                "Person": google_genai_types.Schema(
                                                    type=google_genai_types.Type.ARRAY,
                                                    items=google_genai_types.Schema(type=google_genai_types.Type.STRING)
                                                ),
                                                "Emotion": google_genai_types.Schema(
                                                    type=google_genai_types.Type.ARRAY,
                                                    items=google_genai_types.Schema(type=google_genai_types.Type.STRING)
                                                ),
                                                "Concept": google_genai_types.Schema(
                                                    type=google_genai_types.Type.ARRAY,
                                                    items=google_genai_types.Schema(type=google_genai_types.Type.STRING)
                                                ),
                                                "Tool": google_genai_types.Schema(
                                                    type=google_genai_types.Type.ARRAY,
                                                    items=google_genai_types.Schema(type=google_genai_types.Type.STRING)
                                                )
                                            },
                                            required=["node-label", "node-type", "log-id", 
                                                     "Person", "Emotion", "Concept", "Tool"]
                                        )
                                    )
                                },
                                required=["topic-name", "nodes"]
                            )
                        )
                    },
                    required=["schema", "topic"]
                )
            )
        },
        required=["memory"]
    )


class LLMRequestNodeModified:
    """
    Modified Node responsible for sending LLM requests for memory analysis
    Uses cleaned conversations and adds node_type categorization
    """

    def __init__(self):
        """
        Initialize the LLM request node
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

    def build_prompt(self, cleaned_conversations: List[Dict[str, Any]], 
                     step1a_id_mapping: Dict[int, str],
                     existing_topics: List[str], 
                     schema_pool: List[str],
                     state=None) -> str:
        """
        Build the user prompt for memory analysis using cleaned conversations
        
        Args:
            cleaned_conversations: List of conversations with cleaned_content field
            step1a_id_mapping: Mapping from simple ID to UUID 
            existing_topics: Existing topic labels from database
            schema_pool: Available schema categories
            state: ProcessingState object to save formatted data entries
            
        Returns:
            str: The constructed user prompt
        """
        # Format conversation data using only cleaned_content
        # Remove user_input and response to save tokens
        data_entries_list = []
        formatted_entries = []
        
        for conv in cleaned_conversations:
            # Already has simple ID from step1a
            simple_id = conv.get("id", 0)
            
            # Only include cleaned content and time-stamp (exclude user_input/response for token saving)
            formatted_entry = {
                "id": simple_id,
                "content": conv.get("cleaned_content", ""),
                "time-stamp": conv.get("time-stamp", "")
            }
            formatted_entries.append(formatted_entry)
            data_entries_list.append(f"{simple_id}. {formatted_entry}")

        # Save formatted data entries in state if provided
        if state:
            state['step2_formatted_conversations'] = formatted_entries

        data_entries = "\n".join(data_entries_list)

        # Format existing topics
        existing_topics_str = ""
        if existing_topics:
            existing_topics_str = f"\n\n### 现有主题标签 (已存在的topics):\n{', '.join(existing_topics)}"

        # Format schema pool
        schema_pool_str = f"\n\n### 可用的Schema分类:\n{', '.join(schema_pool)}"

        # Build base prompt without format section
        base_prompt = f"""
你是一名具有高度感情能力的智能体。现在你在回顾用户的陈述内容。你的任务是从这些陈述中识别出一组结构化的记忆单元,用于构建关于用户的记忆网络图谱。

每个结构单元应遵循以下层级识别流程:

---

## 【分析流程】
1. 第一层级: Schema 层级:识别该对话所涵盖的高层心理经验领域(Schema)。它应具备高度抽象性。每段对话可对应一个或多个 Schema。
    - Schema 的选择仅限于：{schema_pool_str}
    
2. 第二层级: Topic 层级:在每个 Schema 下,归纳出用户聚焦的一个或多个主题(Topic)。
    - 用户已有如下的主题标签: {existing_topics_str}
    - 如有高度符合的请直接使用现有Topic。
    - 若没有高度符合的,请根据内容,抽象出新的Topic。
    
3. 第三层级: Node 层级: 在每个 Topic 中,进一步识别出具体的记忆节点。
    - 每个节点必须有完整的主谓结构，能够独立表达一个完整的意思。
    - 在处理过程中，请注意忽略生活琐事，重点关心用户Episode记忆的提取。
    
4. Node Type 分类: 为每个节点分配一个类型，从以下7种中选择：
    - Evidence: 客观事实 - 已发生的具体事件、行为或状态
    - Thoughts: 主观想法 - 个人观点、理解、评价或反思
    - Intentions: 未来计划 - 明确的目标、计划或即将采取的行动
    - Preferences: 偏好价值观 - 喜好、厌恶、价值判断或选择倾向
    - Habits: 持续行为模式 - 重复性的行为、惯例或生活方式
    - Capabilities: 能力技能 - 掌握的技能、知识或能力水平
    - Desires: 需求渴望 - 愿望、梦想或内心的需求

5. Entity 层级: 在每个节点中,进一步识别出具体的要素。
    ** 注意 ** 每一个 node下 必须有至少一个entity。
    ** 注意 ** 禁止提取任何 **动词** 作为entity。
    - Person: 除了用户以外的某一个人的实体（人名）。
        -- **重要**：Person 必须具有唯一性。 不可为某一类人。
    - Emotion: 在这个节点中,用户表达的情绪（开心、难过、焦虑、兴奋等）。
    - Concept: 抽象概念，指代某种思想、理念、地点，人群，或无形的事物。
        -- **重要**：Concept是指字面上不具有物理实体，而是指代某一个概念的词汇
        -- 请一定加强对出现任何**地名**的识别，地名都属于Concept
        -- Concept 不能是形容词
    - Tool: 任何可以触摸的物理实体或工具。
        -- **重要**：Tool必须是具有物理形态、可以触摸的实体

---"""

        # Add format section only for non-Gemini providers
        if self.provider != 'GEMINI':
            base_prompt += """

 ## 【输出格式】
 
 请将结构化结果输出为如下格式:
 
 {{
   "memory": [
     {{
       "schema": "高层经验类别",
       "topic": [
         {{
           "topic-name": "主题名称",
           "nodes": [
             {{
               "node-label": "具体记忆内容",
               "node-type": "类型(Evidence/Thoughts/Intentions/Preferences/Habits/Capabilities/Desires)",
               "log-id": 对应的陈述ID数字,
               "Person": ["该节点中涉及的人物"],
               "Emotion": ["该节点中涉及的情绪"],
               "Concept": ["该节点中涉及的概念"],
               "Tool": ["该节点中涉及的工具"]
             }}
           ]
         }}
       ]
     }}
   ]
 }}
---"""

        # Add common footer
        user_prompt = base_prompt + f"""

 ## 【注意事项】
 - 要以用户陈述为核心，提取关键记忆点;
 - 不要强行合并主题,若一个 schema 中包含多个关注点,应独立列出 topic；
 - node-label 应尽量短、具体、有意义,同时要具有完整的语法结构, 且以 ** 用户 ** 为主语；
 - node-type 要准确反映该记忆的本质特征；
 - log-id 必须使用提供的数字ID，不要使用原始UUID；
 - 不要输出原始对话内容,只需输出结构化结果；
 - 若只有一个结构,也请保持列表输出格式；
 - 严格输出JSON格式,不要输出任何其他内容。
 - 你的处理思路应该是先通读梳理,再进行整理,最后输出。总共nodes限制在15个以内。
---

以下是用户陈述数据:
数据结构如下:
{{
    "id": 简化ID数字,
    "content": "用户陈述内容",
    "time-stamp": "时间戳"
}}

{data_entries}
"""

        return user_prompt

    def build_payload(self, prompt: str) -> Dict[str, Any]:
        """
        Build the payload for LLM API with system instructions.
        
        Args:
            prompt (str): The user prompt containing data to analyze
            
        Returns:
            Dict[str, Any]: The API payload
        """
        system_prompt = """
你是一个结构记忆提取助手,擅长从用户陈述中分析出心理结构单元,并以分层方式输出(包括 schema、topic、nodes和entities)。你始终保持结构清晰、语言抽象、避免重复内容。请严格遵循用户给出的格式与流程进行处理。

重要提醒：
1. 你需要为每个记忆节点分配正确的node-type
2. 你需要提取每个节点中的实体(Person/Emotion/Concept/Tool)

CRITICAL: 你必须严格输出有效的JSON格式。不要添加任何解释、注释或其他文本。只返回纯JSON对象。
- 开头必须是 {
- 结尾必须是 }  
- 所有字符串必须用双引号包围
- 不要在JSON外添加任何文字

输出示例格式:
{"memory": [...]}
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
            gemini_schema = get_gemini_memory_schema()
            if gemini_schema:
                payload['gemini_response_schema'] = gemini_schema
                print("[DEBUG] Added Gemini response schema to payload")
        
        # Special handling for Qwen provider - use JSON mode without thinking
        elif self.provider == 'QWEN':
            # Keep response_format for structured JSON output (no thinking mode)
            print(f"[Step 2] Qwen using response_format JSON mode (no thinking)")

        return payload

    async def call_llm_api_async(self, payload: Dict[str, Any], user_id: Optional[str] = None) -> tuple[str, Dict[str, Any]]:
        """
        Make the actual async API call to LLM provider using the LLM utility function.
        
        Args:
            payload (Dict[str, Any]): The prepared payload
            user_id (Optional[str]): The user ID for monitoring
            
        Returns:
            tuple: (API response content, token usage dict)
        """
        try:
            # Track request time
            request_start = datetime.now()

            # Run the synchronous utility function in a separate thread
            response = await asyncio.to_thread(
                send_llm_request,
                payload=payload,
                provider=self.provider.lower(),
                api_key=self.api_key,
                user_id=user_id,
                request_type='memory-extraction'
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
                print(
                    f"[Step 2 Modified] Token usage - Input: {token_usage['input_tokens']}, "
                    f"Output: {token_usage['output_tokens']}, Total: {token_usage['total_tokens']}"
                )

            return response.content.strip(), token_usage

        except Exception as e:
            error_msg = f"{self.provider} API call failed: {e}"
            raise Exception(error_msg)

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

    def parse_llm_response(self, llm_response: str, step1a_id_mapping: Dict[int, str], 
                          cleaned_conversations: List[Dict[str, Any]], state=None) -> List[Dict[str, Any]]:
        """
        Parse the LLM JSON response into individual node structures.
        
        Args:
            llm_response (str): The JSON string response from LLM
            step1a_id_mapping: Mapping from simple ID to UUID
            cleaned_conversations: Cleaned conversations from step1a (includes timestamps)
            # state parameter removed
            
        Returns:
            List[Dict[str, Any]]: List of parsed nodes ready for further processing
        """
        try:
            # Robust JSON extraction
            if isinstance(llm_response, dict):
                response_data = llm_response
            elif isinstance(llm_response, str):
                response_data = self.extract_json_from_response(llm_response)
            else:
                raise ValueError(f"Invalid response type: {type(llm_response)}. Expected str or dict.")

            parsed_nodes = []
            node_counter = 0  # Counter for generating simple IDs

            # Process memory data
            memory_data = response_data.get("memory", [])

            if not memory_data:
                warning_msg = "No memory data found in LLM response"
                print(f"[WARNING] {warning_msg}")

            for schema in memory_data:
                schema_name = schema.get("schema", "")

                # Iterate through each topic in the schema
                for topic in schema.get("topic", []):
                    topic_name = topic.get("topic-name", "")

                    # Process nodes (no longer separated into situation/event)
                    for node in topic.get("nodes", []):
                        # Generate simple ID for this node
                        node_counter += 1
                        simple_id = f"N{node_counter}"
                        
                        # Get source conversation ID
                        source_conversation_id = node.get("log-id", 0)
                        
                        # Get original UUID from mapping for tracking
                        original_uuid = step1a_id_mapping.get(str(source_conversation_id), "") if step1a_id_mapping else ""
                        
                        # Get log timestamp from step1a cleaned conversations
                        log_timestamp = ""
                        if cleaned_conversations and source_conversation_id:
                            # Find the conversation with matching id
                            for conv in cleaned_conversations:
                                if conv.get('id') == source_conversation_id:
                                    log_timestamp = conv.get('time-stamp', '')
                                    break
                        
                        parsed_node = {
                            "id": simple_id,  # Use simple ID as the primary ID
                            "source_conversation_id": source_conversation_id,  # Track which conversation it came from
                            "original_uuid": original_uuid,  # Store original UUID for reference
                            "label": node.get("node-label", ""),
                            "node_type": node.get("node-type", ""),  # New field
                            "log_time_stamp": log_timestamp,  # Add log timestamp from step1a
                            "schema": schema_name,
                            "topic": topic_name,
                            # Entity fields extracted from LLM response
                            "Person": node.get("Person", []),
                            "Emotion": node.get("Emotion", []),
                            "Concept": node.get("Concept", []),
                            "Tool": node.get("Tool", [])
                        }
                        parsed_nodes.append(parsed_node)

            return parsed_nodes

        except json.JSONDecodeError as e:
            error_msg = f"Invalid JSON format in LLM response: {e}"
            debug_msg = f"Raw response preview: {llm_response[:500]}..." if len(
                llm_response) > 500 else f"Full response: {llm_response}"
            print(f"[DEBUG] JSON Parse Error: {error_msg}")
            print(f"[DEBUG] {debug_msg}")
            raise ValueError(error_msg)
        except ValueError as e:
            # This comes from our extract_json_from_response method
            error_msg = f"JSON extraction failed: {str(e)}"
            print(f"[DEBUG] JSON Extraction Error: {error_msg}")
            raise
        except Exception as e:
            error_msg = f"Error parsing LLM response: {str(e)}"
            debug_msg = f"Response type: {type(llm_response)}, Length: {len(str(llm_response))}"
            print(f"[DEBUG] General Parse Error: {error_msg}")
            print(f"[DEBUG] {debug_msg}")
            raise

    async def generate_llm_response(self, cleaned_conversations: List[Dict[str, Any]],
                                    step1a_id_mapping: Dict[int, str],
                                    existing_topics: List[str],
                                    schema_pool: List[str],
                                    state: Dict[str, Any] = None) -> tuple[str, Dict[str, Any]]:
        """
        Generate LLM response from cleaned conversation data and context.
        
        Args:
            cleaned_conversations: The cleaned conversation data from step 1a
            step1a_id_mapping: Mapping from simple ID to UUID
            existing_topics: Existing topic labels from database
            schema_pool: Available schema categories
            # state parameter removed
            
        Returns:
            tuple: (The generated LLM response, token usage dict)
        """
        try:
            # Build the prompt and save formatted entries to state
            prompt = self.build_prompt(cleaned_conversations, step1a_id_mapping, 
                                      existing_topics, schema_pool, state)

            # Build the payload
            payload = self.build_payload(prompt)

            # Make the async API call and get both response and token usage
            # Extract user_id from state if available
            user_id = state.get('user_id') if state else None
            response, token_usage = await self.call_llm_api_async(payload, user_id)

            return response, token_usage

        except Exception as e:
            error_msg = f"Error in generate_llm_response: {str(e)}"
            raise

    async def execute(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute the modified LLM request and parsing step
        
        Args:
            state: Current state dictionary
            
        Returns:
            Dict[str, Any]: Step2 output with parsed nodes and monitoring info
        """
        # Record step start time
        start_time = datetime.now()

        try:
            # Read data from correct locations in new state structure
            # Get cleaned conversations from step1a output
            step1a_data = state.get('step1a', {})
            cleaned_conversations = step1a_data.get('cleaned_conversations', [])
            conversation_id_mapping = step1a_data.get('conversation_id_mapping', {})
            
            if not cleaned_conversations:
                raise ValueError("cleaned_conversations not found in step1a output")
            
            if not conversation_id_mapping:
                raise ValueError("conversation_id_mapping not found in step1a output")

            # Get existing data from step1
            step1_data = state.get('step1', {})
            existing_topics = step1_data.get('existing_topics', [])
            schema_pool = step1_data.get('schema_pool', [])
            
            if not schema_pool:
                raise ValueError("schema_pool not found in step1 output")

            # === LLM REQUEST PHASE ===
            llm_request_sent_time = datetime.now()

            # Generate LLM response using cleaned conversations and get token usage
            llm_response, token_usage = await self.generate_llm_response(
                cleaned_conversations,
                conversation_id_mapping,
                existing_topics,
                schema_pool,
                state
            )

            # Record LLM response received
            llm_response_received_time = datetime.now()

            # === PARSING PHASE ===
            parsing_start_time = datetime.now()

            # Parse LLM response into individual nodes
            parsed_nodes = self.parse_llm_response(llm_response, conversation_id_mapping, cleaned_conversations)

            # Record parsing completion
            parsing_end_time = datetime.now()
            
            # Count nodes by type for monitoring
            node_type_counts = {}
            for node in parsed_nodes:
                node_type = node.get('node_type', 'Unknown')
                node_type_counts[node_type] = node_type_counts.get(node_type, 0) + 1
            
            # Create new_nodes list for duplication check (list of node labels)
            new_nodes = [node['label'] for node in parsed_nodes]
            
            # Extract unique topics
            topics = list(set(node.get('topic', '') for node in parsed_nodes if node.get('topic')))
            
            # Extract all unique entities and create new_entities mapping
            entities_by_type = {}  # Organized by type
            new_entities = {}  # Dict mapping entity label -> list of node IDs that contain it
            
            entity_types = ['Person', 'Emotion', 'Concept', 'Tool']
            for entity_type in entity_types:
                # Collect all entities of this type with their node IDs
                type_entities = {}
                for node in parsed_nodes:
                    node_id = node.get('id')  # Simple ID like N1, N2
                    for entity in node.get(entity_type, []):
                        # Add to entities_by_type
                        if entity_type not in entities_by_type:
                            entities_by_type[entity_type] = set()
                        entities_by_type[entity_type].add(entity)
                        
                        # Add to new_entities mapping
                        if entity not in new_entities:
                            new_entities[entity] = []
                        if node_id not in new_entities[entity]:
                            new_entities[entity].append(node_id)
                
                # Convert sets to lists for entities_by_type
                if entity_type in entities_by_type:
                    entities_by_type[entity_type] = list(entities_by_type[entity_type])
            
            # Calculate performance metrics
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()

            print(f"[Step 2 Modified] Successfully parsed {len(parsed_nodes)} nodes")

            # Prepare input for next steps (removing user_input/response)
            step2_input = []
            for conv in cleaned_conversations:
                step2_input.append({
                    'id': conv.get('id'),
                    'cleaned_content': conv.get('cleaned_content'),
                    'time-stamp': conv.get('time-stamp')
                })

            # Return step2 output according to new structure
            return {
                "input": step2_input,
                "nodes": parsed_nodes,
                "new_nodes": new_nodes,  # List of node labels for duplication check
                "topics": topics,
                "entities_by_type": entities_by_type,  # Organized by type
                "new_entities": new_entities,  # Dict: entity -> [node_ids] for efficient remapping
                "node_type_counts": node_type_counts,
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
                    "nodes_count": len(parsed_nodes)
                }
            }

        except Exception as e:
            # Record error and timing
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()
            
            print(f"[Step 2 Error] {str(e)}")
            
            # Return error state for step2
            return {
                "input": [],
                "nodes": [],
                "new_nodes": [],
                "topics": [],
                "entities_by_type": {},
                "new_entities": {},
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


def create_llm_request_node_modified() -> LLMRequestNodeModified:
    """
    Factory function to create a modified LLM request node
        
    Returns:
        LLMRequestNodeModified: Configured modified LLM request node
    """
    return LLMRequestNodeModified()