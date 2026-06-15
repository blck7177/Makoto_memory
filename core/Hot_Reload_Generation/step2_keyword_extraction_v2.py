"""
Step 2: Keyword Extraction V2
Returns independent result without modifying state

Changes:
- Implements StepInterface pattern
- Returns Step2Result dict
- Doesn't modify input state
- Uses Gemini 2.5 Flash
- Generates two sets of keywords (all 10 vs last 5 conversations)
"""

import asyncio
import logging
from typing import Dict, Any, List
from datetime import datetime
import json
import sys
import os

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from utils.llm_client import send_llm_request

# Import Google GenAI types for schema definition
try:
    from google.genai import types as google_genai_types
except ImportError:
    google_genai_types = None

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# Define Gemini JSON Schema for keyword extraction output
def get_gemini_keywords_schema():
    """
    Get the JSON schema for Gemini keyword extraction output
    Returns two sets of keywords: all_keywords and last5_keywords
    
    Returns:
        Schema object for Gemini API or None if not available
    """
    if not google_genai_types:
        return None

    keyword_schema = google_genai_types.Schema(
        type=google_genai_types.Type.OBJECT,
        properties={
            "keyword": google_genai_types.Schema(type=google_genai_types.Type.STRING),
            "score": google_genai_types.Schema(
                type=google_genai_types.Type.STRING,
                enum=["极低", "偏低", "低", "中", "高", "偏高", "极高"]
            ),
            "entity_type": google_genai_types.Schema(
                type=google_genai_types.Type.STRING,
                enum=["Person", "Tool", "Concept", "Emotion", "Other"]
            ),
            "context": google_genai_types.Schema(type=google_genai_types.Type.STRING),
            "source_ids": google_genai_types.Schema(
                type=google_genai_types.Type.ARRAY,
                items=google_genai_types.Schema(type=google_genai_types.Type.INTEGER)
            )
        },
        required=["keyword", "score", "entity_type", "context", "source_ids"]
    )

    return google_genai_types.Schema(
        type=google_genai_types.Type.OBJECT,
        properties={
            "all_keywords": google_genai_types.Schema(
                type=google_genai_types.Type.ARRAY,
                items=keyword_schema
            ),
            "last5_keywords": google_genai_types.Schema(
                type=google_genai_types.Type.ARRAY,
                items=keyword_schema
            )
        },
        required=["all_keywords", "last5_keywords"]
    )


class Step2KeywordExtraction:
    """
    Step 2: Extract keywords from conversations using LLM
    Returns independent result dict
    """
    
    # Score mapping between text and numeric values
    SCORE_TEXT_TO_NUM = {
        "极低": 1,
        "偏低": 2,
        "低": 3,
        "中": 4,
        "高": 5,
        "偏高": 6,
        "极高": 7
    }
    
    SCORE_NUM_TO_TEXT = {v: k for k, v in SCORE_TEXT_TO_NUM.items()}
    
    def __init__(self, model: str = "gemini-2.5-flash", max_keywords: int = 10, user_id: str = None):
        """
        Args:
            model: LLM model to use
            max_keywords: Maximum keywords to extract per set
            user_id: User ID for monitoring
        """
        # Get configuration from environment variables
        self.provider = os.getenv('LLM_PROVIDER', 'GEMINI').upper()
        self.model = model
        self.max_keywords = max_keywords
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
        self.max_tokens = int(os.getenv('LLM_MAX_TOKENS', '4000'))
        self.temperature = float(os.getenv('LLM_TEMPERATURE', '0.7'))
        self.top_p = float(os.getenv('LLM_TOP_P', '0.95'))
        
        self._token_usage = {}
    
    async def execute(self, user_id: str, dependencies: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute step 2: Extract keywords from conversations
        
        Args:
            user_id: User identifier
            dependencies: Should contain 'conversations' from step 1
            
        Returns:
            Step2Result dict with keywords and metadata
        """
        logger.info(f"Extracting keywords for user: {user_id}")
        
        # Store user_id for use in API calls
        self.user_id = user_id
        
        # Get conversations from dependencies
        conversations = dependencies.get("conversations", [])
        
        if not conversations:
            logger.warning("No conversations provided")
            return {
                "keywords": [],
                "keyword_count": 0,
                "score_distribution": {},
                "extraction_model": self.model,
                "error": "No conversations to process"
            }
        
        logger.info(f"Processing {len(conversations)} conversations")
        
        try:
            # Format conversations with simple IDs
            formatted_conversations = []
            for i, conv in enumerate(conversations, 1):  # Start from 1
                messages = conv.get("messages", [])
                user_messages = []
                for msg in messages:
                    if msg.get("role") == "user":
                        user_messages.append(msg.get("content", ""))
                
                if user_messages:
                    formatted_conversations.append({
                        "id": i,
                        "content": " ".join(user_messages)  # Combine user messages
                    })
            
            # Extract keywords using LLM (for both sets)
            keywords_result = await self._extract_keywords_with_llm(
                formatted_conversations
            )
            
            all_keywords = keywords_result.get("all_keywords", [])
            last5_keywords = keywords_result.get("last5_keywords", [])
            
            # Calculate score distributions for both sets
            all_score_distribution = {}
            for kw in all_keywords:
                score = kw.get("score", "中")
                all_score_distribution[score] = all_score_distribution.get(score, 0) + 1
            
            last5_score_distribution = {}
            for kw in last5_keywords:
                score = kw.get("score", "中")
                last5_score_distribution[score] = last5_score_distribution.get(score, 0) + 1
            
            # Prepare result with both keyword sets
            result = {
                "keywords": all_keywords,  # For backward compatibility
                "all_keywords": all_keywords,  # Based on all 10 conversations
                "last5_keywords": last5_keywords,  # Based on last 5 conversations
                "keyword_count": len(all_keywords),
                "all_keyword_count": len(all_keywords),
                "last5_keyword_count": len(last5_keywords),
                "score_distribution": all_score_distribution,
                "all_score_distribution": all_score_distribution,
                "last5_score_distribution": last5_score_distribution,
                "extraction_model": self.model,
                "provider": self.provider,
                "conversation_count_processed": len(conversations),
                "last5_conversation_count": min(5, len(conversations)),
                "message_count_processed": len(formatted_conversations),
                "last5_message_count": min(5, len(formatted_conversations)),
                "token_usage": getattr(self, '_token_usage', {})
            }
            
            logger.info(f"✅ Extracted {len(all_keywords)} keywords from all conversations")
            logger.info(f"✅ Extracted {len(last5_keywords)} keywords from last 5 conversations")
            logger.info(f"All keywords score distribution: {all_score_distribution}")
            logger.info(f"Last 5 keywords score distribution: {last5_score_distribution}")
            
            return result
            
        except Exception as e:
            logger.error(f"Error in keyword extraction: {e}")
            
   
            return {}
    
    async def _extract_keywords_with_llm(self, formatted_conversations: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
        """
        Extract keywords using LLM API for both all conversations and last 5
        
        Args:
            formatted_conversations: List of conversations with IDs and content
            
        Returns:
            Dict with 'all_keywords' and 'last5_keywords' lists
        """
        # Format conversations for prompt
        conversations_text = ""
        for conv in formatted_conversations:
            conversations_text += f"\n[对话 {conv['id']}]: {conv['content'][:300]}"  # Limit each conversation
        
        # Calculate which IDs to use for last5
        total_count = len(formatted_conversations)
        last5_start = max(1, total_count - 4)  # Start of last 5 conversations
        
        # Build base prompt without format section
        base_prompt = f"""
你是一个关键词提取专家。请根据提供的对话内容，提取两组关键词。

## 对话数据（每条对话都有唯一ID）：
{conversations_text}

## 任务说明：
1. 第一组（all_keywords）：基于【对话1-{total_count}】提取最重要的{self.max_keywords}个关键词
2. 第二组（last5_keywords）：基于【对话{last5_start}-{total_count}】提取最重要的{self.max_keywords}个关键词

## 关键词要求：
每个关键词需要包含：
- keyword: 关键词本身（中文或英文）
- score: 重要性程度（极低/偏低/低/中/高/偏高/极高）
- entity_type: 实体类型 (Person/Tool/Concept/Emotion/Other)
- context: 简短的上下文说明（20字以内）
- source_ids: 来源对话ID列表（例如 [1,3,5] 表示来自对话1、3、5）

注意：
- 请严格使用提供的对话ID
- all_keywords 应该从对话1-{total_count}中提取
- last5_keywords 应该只从对话{last5_start}-{total_count}中提取
- score必须是文字描述（极低/偏低/低/中/高/偏高/极高），不要使用数字
- 在两组keywords中，被标记为 “极高” 的 keywords **必须有且仅能有两** 请严格遵守这个规定。
"""

        # Add format section only for non-Gemini providers
        if self.provider != 'GEMINI':
            prompt = base_prompt + """

## 输出格式：
请以JSON格式返回，结构如下：
{
    "all_keywords": [
        {"keyword": "...", "score": "极高", "entity_type": "...", "context": "...", "source_ids": [1,2,3,4,5]},
        ...
    ],
    "last5_keywords": [
        {"keyword": "...", "score": "高", "entity_type": "...", "context": "...", "source_ids": [6,7,8,7,10]},
        ...
    ]
}
"""
        else:
            # For Gemini, the format is handled by schema
            prompt = base_prompt + """

注意：请为两组对话分别生成独立的关键词集合。
"""
        
        try:
            # Build payload
            payload = self._build_payload(prompt)
            
            # Make LLM API call
            llm_response, token_usage = await self._call_llm_api_async(payload)
            
            # Store token usage
            self._token_usage = token_usage
            
            # Extract JSON from response
            data = self._extract_json_from_response(llm_response)
            
            # Extract both keyword sets
            all_keywords = data.get("all_keywords", [])
            last5_keywords = data.get("last5_keywords", [])
            
            # Ensure proper format and add timestamps
            formatted_all_keywords = []
            valid_scores = ["极低", "偏低", "低", "中", "高", "偏高", "极高"]
            
            for kw in all_keywords[:self.max_keywords]:
                score_text = kw.get("score", "中")
                # Validate score is in valid list
                if score_text not in valid_scores:
                    score_text = "中"
                    
                formatted_all_keywords.append({
                    "keyword": kw.get("keyword", ""),
                    "score": score_text,  # Text score for display
                    "score_num": self.SCORE_TEXT_TO_NUM.get(score_text, 4),  # Numeric score for processing
                    "entity_type": kw.get("entity_type", "Other"),
                    "context": kw.get("context", ""),
                    "source_ids": kw.get("source_ids", []),
                    "extracted_at": datetime.now().isoformat(),
                    "source": "all_conversations"
                })
            
            formatted_last5_keywords = []
            for kw in last5_keywords[:self.max_keywords]:
                score_text = kw.get("score", "中")
                # Validate score is in valid list
                if score_text not in valid_scores:
                    score_text = "中"
                    
                formatted_last5_keywords.append({
                    "keyword": kw.get("keyword", ""),
                    "score": score_text,  # Text score for display
                    "score_num": self.SCORE_TEXT_TO_NUM.get(score_text, 4),  # Numeric score for processing
                    "entity_type": kw.get("entity_type", "Other"),
                    "context": kw.get("context", ""),
                    "source_ids": kw.get("source_ids", []),
                    "extracted_at": datetime.now().isoformat(),
                    "source": "last5_conversations"
                })
            
            return {
                "all_keywords": formatted_all_keywords,
                "last5_keywords": formatted_last5_keywords
            }
            
        except Exception as e:
            logger.error(f"LLM extraction error: {e}")
            return {"all_keywords": [], "last5_keywords": []}
    
    def _build_payload(self, prompt: str) -> Dict[str, Any]:
        """
        Build the payload for LLM API
        """
        system_prompt = """
你是一个专业的关键词提取助手。你的任务是从对话中准确提取关键词，并根据内容的时间分布生成两组独立的关键词集合。
你始终：
1. 准确识别对话中的重要概念
2. 合理评估关键词的重要性分数
3. 正确分类实体类型
4. 提供简洁的上下文说明
5. 输出标准的JSON格式

CRITICAL: 必须严格输出有效的JSON格式。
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
            gemini_schema = get_gemini_keywords_schema()
            if gemini_schema:
                payload['gemini_response_schema'] = gemini_schema
                logger.info("Added Gemini response schema to payload")

        return payload
    
    async def _call_llm_api_async(self, payload: Dict[str, Any]) -> tuple[str, Dict[str, Any]]:
        """
        Make the actual async API call to LLM provider
        """
        try:
            # Track request time
            request_start = datetime.now()

            # Run the synchronous utility function in a separate thread
            # Use user_id from instance or parameter
            user_id = self.user_id if hasattr(self, 'user_id') and self.user_id else None
            
            response = await asyncio.to_thread(
                send_llm_request,
                payload=payload,
                provider=self.provider.lower(),
                api_key=self.api_key,
                user_id=user_id,
                request_type='hot_reload-keyword_extraction'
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

            return response.content.strip(), token_usage

        except Exception as e:
            error_msg = f"{self.provider} API call failed: {e}"
            raise Exception(error_msg)
    
    def _extract_json_from_response(self, raw_response: str) -> Dict[str, Any]:
        """
        Extract JSON from LLM response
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
    


