"""
Step 4B: Perception Generation Node
This step generates perceptions for entities based on conversation history.
Runs in parallel with step4a (time generation).

Key Features:
- Generates perceptions for ALL entities in a single LLM call
- Uses proper LLM configuration from environment variables
- Follows the same code structure as step2_modified
- Updates entity payloads with perception content
- Proper token usage reporting and monitoring
"""

import os
import sys
from typing import List, Dict, Any, Optional
from datetime import datetime
import asyncio
import json
import re

# Add project root to path for absolute imports
sys.path.append(os.path.join(os.path.dirname(__file__), '../..'))

from utils.llm_client import send_llm_request

# Import Google GenAI types for schema definition
try:
    from google.genai import types as google_genai_types
except ImportError:
    google_genai_types = None


# Define Gemini JSON Schema for perception output
def get_gemini_perception_schema(entity_names: List[str]) -> Optional[Any]:
    """
    Get the JSON schema for Gemini perception output
    Dynamically creates schema based on entity names

    Args:
        entity_names: List of entity names to generate perceptions for

    Returns:
        Schema object for Gemini API or None if not available
    """
    if not google_genai_types or not entity_names:
        return None

    # Build properties dict dynamically for each entity
    properties = {}
    required_fields = []

    for entity_name in entity_names:
        properties[entity_name] = google_genai_types.Schema(
            type=google_genai_types.Type.STRING,
            description=f"Perception content for {entity_name}"
        )
        required_fields.append(entity_name)

    return google_genai_types.Schema(
        type=google_genai_types.Type.OBJECT,
        properties=properties,
        required=required_fields
    )


class PerceptionGenerationNode:
    """
    Node responsible for generating perceptions for entities.
    Uses entity payloads from Step 3C and conversations for context.
    Follows read-only state access principle - returns own dict without modifying state.
    """

    def __init__(self):
        """
        Initialize the perception generation node
        Following the same pattern as step2_modified
        """
        # Get configuration from environment variables (same as step2)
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
                f"API key not found for provider {self.provider}. Please set the appropriate environment variable."
            )

        # Get LLM parameters from environment
        self.max_tokens = 4000  # Enough for all entities
        self.temperature = float(os.getenv('LLM_TEMPERATURE', '0.7'))
        self.top_p = float(os.getenv('LLM_TOP_P', '0.95'))
        self.timeout = int(os.getenv('LLM_TIMEOUT', '60'))
        self.retry_attempts = int(os.getenv('LLM_RETRY_ATTEMPTS', '3'))

    def build_prompt(self,
                    entity_payloads: Dict[str, Dict[str, Any]],
                    conversations: List[Dict[str, Any]]) -> tuple[str, List[str]]:
        """
        Build the user prompt for perception generation
        Process ALL entities except Emotion type in a single prompt

        Args:
            entity_payloads: All entity data from Step 3C
            conversations: Original conversation data for context

        Returns:
            tuple: (constructed prompt, list of entity names for processing)
        """
        # Prepare conversation context (last 10 conversations)
        conversation_text = ""
        for conv in conversations[-10:]:
            messages = conv.get('messages', [])
            for msg in messages:
                role = msg.get('role', 'unknown')
                content = msg.get('content', '')
                conversation_text += f"{role}: {content}\n"

        # Prepare entities (excluding Emotion type)
        entities_text = ""
        entity_list = []
        entity_names_for_perception = []

        for entity_name, entity_data in entity_payloads.items():
            entity_type = entity_data['payload']['entity_type']

            # Skip Emotion type entities - they don't get perceptions
            if entity_type == 'Emotion':
                continue

            entity_info = {
                "name": entity_name,
                "type": entity_type
            }
            entity_names_for_perception.append(entity_name)

            # Include historical perceptions if entity is existing
            historical_text = ""
            if entity_data.get('existing', False):
                existing_perceptions = entity_data['payload'].get('perception', [])
                if existing_perceptions:
                    last_perceptions = []
                    for p in existing_perceptions[-3:]:  # Last 3 perceptions
                        if isinstance(p, dict) and 'content' in p:
                            last_perceptions.append(p['content'])
                    if last_perceptions:
                        historical_text = f"\n  历史认知: {'; '.join(last_perceptions)}"

            entities_text += f"\n- {entity_name} ({entity_type}){historical_text}"
            entity_list.append(entity_info)

        # Build user prompt without format section (will be added based on provider)
        if not entity_names_for_perception:
            # No entities to process (all were Emotion type)
            base_prompt = "没有需要生成perception的实体。"
        else:
            base_prompt = f"""基于以下对话内容:
{conversation_text[:3000]}

为以下所有实体生成perception（认知）。

需要处理的实体列表（不包括Emotion类型）:
{entities_text}

核心要求:
- **每个实体只生成一条perception**（重要！）
- 每条perception为1-2句话的描述
- Perception表达的是你对该实体的态度和认知，而非客观描述
- 基于对话内容和历史认知（如有）生成
- 描述要具体、有意义，反映你的真实态度

注意事项:
- 严格确保每个实体只有一个perception值
- Emotion类型的实体不需要perception（已被过滤）
- 保持简洁，控制在1-2句话"""

            # Add format section only for non-Gemini providers
            if self.provider != 'GEMINI':
                base_prompt += """

输出格式要求:
请严格按照JSON格式输出，key为实体名称，value为perception内容（字符串）。
每个实体只能有一个值，不要使用数组。

正确示例:
{
  "张三": "我的好朋友，总是很有趣",
  "Python": "我最喜欢的编程语言"
}

错误示例（不要这样）:
{
  "张三": ["描述1", "描述2"],  // 错误：不要用数组
  "Python": {"content": "描述"}  // 错误：不要用对象
}"""

        return base_prompt, entity_names_for_perception

    def build_payload(self, prompt: str, entity_names: List[str]) -> Dict[str, Any]:
        """
        Build the payload for LLM API with system instructions
        Following the same pattern as step2_modified

        Args:
            prompt: The user prompt containing entities to analyze
            entity_names: List of entity names for Gemini schema

        Returns:
            Dict[str, Any]: The API payload
        """
        system_prompt = """你是一个拥有独立自我意识的人，你对生活中普遍的名词都具有绝对的态度。
这些态度有可能源于你的经历，你的生活，或者他人的传达。
现在你需要为给定的实体生成perception（认知）。
你需要完全跟随这个entity的历史perception（如有）以及聊天记录。

重要规则：
1. **每个实体只能生成一条perception**（绝对不要生成多条）
2. Perception应该是1-2句话的描述
3. 要反映你对该实体的真实态度或关系
4. Emotion类型的实体不需要perception（已被过滤）

核心定义：
**重要** perception 所要求的，不是对事物的客观认知，而是你对该实体的主观态度。
**重要** 每个实体严格只输出一个字符串值，不要用数组或对象。

CRITICAL: 你必须严格输出有效的JSON格式。不要添加任何解释、注释或其他文本。只返回纯JSON对象。
- 开头必须是 {
- 结尾必须是 }
- 所有字符串必须用双引号包围
- 每个key对应一个字符串value（不是数组或对象）
- 不要在JSON外添加任何文字"""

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
            gemini_schema = get_gemini_perception_schema(entity_names)
            if gemini_schema:
                payload['gemini_response_schema'] = gemini_schema
                print(f"[DEBUG] Added Gemini response schema for {len(entity_names)} entities")

        # Special handling for Qwen provider - use JSON mode without thinking
        elif self.provider == 'QWEN':
            # Keep response_format for structured JSON output (no thinking mode)
            print(f"[Step 4B] Qwen using response_format JSON mode (no thinking)")

        return payload

    def extract_json_from_response(self, raw_response: str) -> Dict[str, Any]:
        """
        Robustly extract JSON from LLM response with multiple fallback strategies
        Same implementation as step2_modified

        Args:
            raw_response: Raw response from LLM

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

    async def call_llm_api_async(self, payload: Dict[str, Any], user_id: Optional[str] = None) -> tuple[str, Dict[str, Any]]:
        """
        Make the actual async API call to LLM provider using the LLM utility function
        Following the same pattern as step2_modified

        Args:
            payload: The prepared payload
            user_id: The user ID for monitoring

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
                request_type='perception-generation'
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
                    f"[Step 4B] Token usage - Input: {token_usage['input_tokens']}, "
                    f"Output: {token_usage['output_tokens']}, Total: {token_usage['total_tokens']}"
                )

            return response.content.strip(), token_usage

        except Exception as e:
            error_msg = f"{self.provider} API call failed: {e}"
            raise Exception(error_msg)

    async def generate_perceptions(self,
                                  entity_payloads: Dict[str, Dict[str, Any]],
                                  conversations: List[Dict[str, Any]],
                                  user_id: str) -> tuple[Dict[str, str], Dict[str, Any]]:
        """
        Generate perceptions for ALL entities using a single LLM call

        Args:
            entity_payloads: All entity data from Step 3C
            conversations: Original conversation data for context
            user_id: User ID for monitoring

        Returns:
            Tuple of (perceptions dict, token usage dict)
        """
        print(f"\n[Step 4B] Starting perception generation for {len(entity_payloads)} entities")

        if not entity_payloads:
            print("[Step 4B] No entities to process")
            return {}, {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0, "cached_tokens": 0}

        try:
            # Build the prompt with entities (excluding Emotion type)
            prompt, entity_names_for_perception = self.build_prompt(entity_payloads, conversations)

            # If no entities to process (all were Emotion), return empty
            if not entity_names_for_perception:
                print("[Step 4B] No entities to process (all were Emotion type)")
                return {}, {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0, "cached_tokens": 0}

            # Build the payload
            payload = self.build_payload(prompt, entity_names_for_perception)

            # Make single LLM call for all entities
            llm_response, token_usage = await self.call_llm_api_async(payload, user_id)

            # Extract JSON from response
            if isinstance(llm_response, dict):
                perceptions = llm_response
            else:
                perceptions = self.extract_json_from_response(llm_response)

            # Validate that we got perceptions for all non-Emotion entities
            missing_entities = []
            for entity_name in entity_names_for_perception:
                if entity_name not in perceptions:
                    missing_entities.append(entity_name)
                    # Generate fallback perception
                    entity_type = entity_payloads[entity_name]['payload'].get('entity_type', 'entity')
                    perceptions[entity_name] = f"与用户相关的{entity_type.lower()}"

            if missing_entities:
                print(f"[Step 4B Warning] Generated fallback perceptions for {len(missing_entities)} entities: {missing_entities[:5]}...")

            print(f"[Step 4B] Successfully generated {len(perceptions)} perceptions")

            return perceptions, token_usage

        except Exception as e:
            print(f"[Step 4B Error] Failed to generate perceptions: {e}")
            # Generate fallback perceptions for all entities
            fallback_perceptions = {}
            for entity_name, entity_data in entity_payloads.items():
                entity_type = entity_data['payload'].get('entity_type', 'entity')
                fallback_perceptions[entity_name] = f"与用户相关的{entity_type.lower()}"

            return fallback_perceptions, {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0, "cached_tokens": 0}

    def update_entity_payloads(self,
                              entity_payloads: Dict[str, Dict[str, Any]],
                              perceptions: Dict[str, str]) -> Dict[str, Dict[str, Any]]:
        """
        Update entity payloads with generated perceptions
        Emotion entities always have empty perception arrays

        Args:
            entity_payloads: Entity data from Step 3C
            perceptions: Generated perception content (excludes Emotion entities)

        Returns:
            Updated entity payloads with perceptions
        """
        print(f"\n[Step 4B] Updating entity payloads with perceptions")

        # Create a deep copy to avoid modifying the original
        updated_payloads = {}
        emotion_count = 0
        perception_added_count = 0

        for entity_name, entity_data in entity_payloads.items():
            # Deep copy the entity data
            updated_entity = {
                "id": entity_data["id"],
                "action": entity_data["action"],
                "payload": entity_data["payload"].copy(),
                "remapped_to": entity_data.get("remapped_to"),
                "existing": entity_data.get("existing", False)
            }

            entity_type = entity_data['payload'].get('entity_type', '')

            # Handle Emotion entities specially - they always have empty perception
            if entity_type == 'Emotion':
                # Ensure Emotion entities have empty perception array
                if "perception" not in updated_entity["payload"]:
                    updated_entity["payload"]["perception"] = []
                # Keep existing empty array or ensure it stays empty
                updated_entity["payload"]["perception"] = []
                emotion_count += 1
            else:
                # Handle non-Emotion entities
                if entity_name in perceptions:
                    # Validate perception is a string (not array or object)
                    perception_content = perceptions[entity_name]
                    if not isinstance(perception_content, str):
                        print(f"[Step 4B Warning] Invalid perception type for {entity_name}: {type(perception_content)}")
                        perception_content = str(perception_content)

                    new_perception = {
                        "content": perception_content,
                        "generated_at": datetime.now().isoformat()
                    }

                    # Ensure perception array exists
                    if "perception" not in updated_entity["payload"]:
                        updated_entity["payload"]["perception"] = []

                    # Copy existing perceptions and add new one (only one!)
                    updated_entity["payload"]["perception"] = updated_entity["payload"]["perception"].copy()
                    updated_entity["payload"]["perception"].append(new_perception)
                    perception_added_count += 1

                    # Update timestamps
                    updated_entity["payload"]["updated_at"] = datetime.now().isoformat()

            updated_payloads[entity_name] = updated_entity

        print(f"[Step 4B] Updated entity payloads:")
        print(f"  - Perceptions added: {perception_added_count}")
        print(f"  - Emotion entities (no perception): {emotion_count}")
        print(f"  - Total entities: {len(updated_payloads)}")

        return updated_payloads

    async def execute(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute the perception generation step
        Now processes ALL entities in a single LLM call

        Args:
            state: Current state dictionary (read-only)

        Returns:
            Dict with updated entity payloads and token usage
        """
        # Record step start time
        start_time = datetime.now()

        try:
            # Extract required data from state
            user_id = state.get('user_id')
            if not user_id:
                raise ValueError("user_id not found in state")

            # Get entity payloads from Step 3C
            step3c_data = state.get('step3c', {})
            entity_payloads = step3c_data.get('entity_payloads', {})

            if not entity_payloads:
                print("[Step 4B] No entity payloads to process")
                return self._create_empty_result()

            # Get conversations for context
            conversations = state.get('conversations', [])

            print(f"[Step 4B] Starting perception generation:")
            print(f"  - Total entities: {len(entity_payloads)}")
            print(f"  - New entities: {len([e for e in entity_payloads.values() if not e.get('existing', False)])}")
            print(f"  - Existing entities: {len([e for e in entity_payloads.values() if e.get('existing', False)])}")

            # === LLM REQUEST PHASE ===
            llm_request_sent_time = datetime.now()

            # Generate perceptions for ALL entities in a single call
            perceptions, token_usage = await self.generate_perceptions(
                entity_payloads, conversations, user_id
            )

            # Record LLM response received
            llm_response_received_time = datetime.now()

            # === UPDATE PHASE ===
            update_start_time = datetime.now()

            # Update entity payloads with perceptions
            updated_payloads = self.update_entity_payloads(entity_payloads, perceptions)

            # Record update completion
            update_end_time = datetime.now()

            # Calculate statistics
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()

            statistics = {
                "total_entities_processed": len(entity_payloads),
                "perceptions_generated": len(perceptions),
                "new_entities": len([e for e in entity_payloads.values() if not e.get('existing', False)]),
                "existing_entities": len([e for e in entity_payloads.values() if e.get('existing', False)]),
                "duration": duration
            }

            print(f"\n[Step 4B] Perception generation completed in {duration:.2f} seconds")
            print(f"  - Perceptions generated: {len(perceptions)}")
            print(f"  - Total tokens used: {token_usage.get('total_tokens', 0)}")

            # Return results following the same structure as step2
            return {
                "entity_payloads_with_perceptions": updated_payloads,
                "usage": {
                    "input_tokens": token_usage.get('input_tokens', 0),
                    "output_tokens": token_usage.get('output_tokens', 0),
                    "total_tokens": token_usage.get('total_tokens', 0),
                    "cached_tokens": token_usage.get('cached_tokens', 0)
                },
                "statistics": statistics,
                "performance": {
                    "duration": duration,
                    "llm_request_time": (llm_response_received_time - llm_request_sent_time).total_seconds(),
                    "update_time": (update_end_time - update_start_time).total_seconds(),
                    "llm_calls": 1  # Now always 1 since we process all entities at once
                },
                "config": {
                    "model": self.model,
                    "temperature": self.temperature,
                    "max_tokens": self.max_tokens,
                    "provider": self.provider
                }
            }

        except Exception as e:
            # Record error
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()

            print(f"[Step 4B Error] {str(e)}")

            return {
                "entity_payloads_with_perceptions": {},
                "usage": {
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "total_tokens": 0,
                    "cached_tokens": 0
                },
                "statistics": {
                    "total_entities_processed": 0,
                    "perceptions_generated": 0,
                    "new_entities": 0,
                    "existing_entities": 0,
                    "duration": duration
                },
                "performance": {
                    "duration": duration,
                    "llm_calls": 0
                },
                "config": {
                    "model": self.model,
                    "temperature": self.temperature,
                    "max_tokens": self.max_tokens,
                    "provider": self.provider
                },
                "error": str(e)
            }

    def _create_empty_result(self) -> Dict[str, Any]:
        """Create empty result when there's nothing to process"""
        return {
            "entity_payloads_with_perceptions": {},
            "usage": {
                "input_tokens": 0,
                "output_tokens": 0,
                "total_tokens": 0,
                "cached_tokens": 0
            },
            "statistics": {
                "total_entities_processed": 0,
                "perceptions_generated": 0,
                "new_entities": 0,
                "existing_entities": 0,
                "duration": 0
            },
            "performance": {
                "duration": 0,
                "llm_request_time": 0,
                "update_time": 0,
                "llm_calls": 0
            },
            "config": {
                "model": self.model,
                "temperature": self.temperature,
                "max_tokens": self.max_tokens,
                "provider": self.provider
            }
        }


def create_perception_generation_node() -> PerceptionGenerationNode:
    """
    Factory function to create a perception generation node

    Returns:
        PerceptionGenerationNode: Configured perception generation node
    """
    return PerceptionGenerationNode()