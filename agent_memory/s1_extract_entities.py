"""
Extract entities from background.json using Gemini 2.5 Pro
Extracts Person, Tool, and Concept entities (excluding Emotion)
"""

import os
import sys
import json
import asyncio
from typing import List, Dict, Any
from datetime import datetime

# Add project root to path for absolute imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from utils.llm_client import send_llm_request

# Import Google GenAI types for schema definition
try:
    from google.genai import types as google_genai_types
except ImportError:
    google_genai_types = None


def get_entity_extraction_schema():
    """
    Get the JSON schema for entity extraction output
    
    Returns:
        Schema object for Gemini API or None if not available
    """
    if not google_genai_types:
        return None

    return google_genai_types.Schema(
        type=google_genai_types.Type.OBJECT,
        properties={
            "Person": google_genai_types.Schema(
                type=google_genai_types.Type.ARRAY,
                items=google_genai_types.Schema(type=google_genai_types.Type.STRING)
            ),
            "Tool": google_genai_types.Schema(
                type=google_genai_types.Type.ARRAY,
                items=google_genai_types.Schema(type=google_genai_types.Type.STRING)
            ),
            "Concept": google_genai_types.Schema(
                type=google_genai_types.Type.ARRAY,
                items=google_genai_types.Schema(type=google_genai_types.Type.STRING)
            )
        },
        required=["Person", "Tool", "Concept"]
    )


class EntityExtractor:
    """
    Extract entities from background text using Gemini
    """
    
    def __init__(self):
        """Initialize the entity extractor"""
        self.provider = os.getenv('LLM_PROVIDER', 'GEMINI').upper()
        self.model = os.getenv('LLM_MODEL', 'gemini-2.5-pro')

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
        
        # LLM parameters
        self.max_tokens = 8000
        self.thinking_budget = 20000
        self.temperature = 0.3  # Lower temperature for more consistent extraction
        self.top_p = 0.95
    
    def build_prompt(self, background_text: str) -> str:
        """
        Build the user prompt for entity extraction
        
        Args:
            background_text: The background story text
            
        Returns:
            str: The constructed user prompt
        """
        user_prompt = f"""
请从以下背景故事中提取所有重要实体，按照以下三个类别分类：

## 实体类别定义：

1. **Person（人物）**: 文中提到的所有人物实体
   - 包括：人名（如"西野真琴"、"西野太一"、"藤井沙织"、"西野遥"）
   - 包括：角色关系（如"父亲"、"母亲"、"妹妹"）
   - 包括：职业身份（如"邮局职员"、"音乐教师"、"调音师"、"大学生"、"自由译者"）
   - 包括：作曲家、作家等人物（如"巴赫"、"比尔·埃文斯"、"普鲁斯特"、"荣格"）
   - 注意：主角本人也要包含

2. **Tool（工具/物品）**: 任何可以触摸的物理实体
   - 包括：物理物品（如"收音机"、"钥匙"、"音乐盒"、"录音带"、"信封"）
   - 包括：乐器（如"钢琴"）
   - 包括：书籍作为物理对象（如"《消失的兔子》"、"《钟表和迷路者》"）
   - 包括：动物（如"橘猫"、"味增汤"）
   - 包括：建筑物和家具（如"公寓"、"阳台"）
   - 包括：交通工具（如"卡车"、"空列车"）
   - 包括：其他物理物品（如"风铃"、"黑胶"、"画作明信片"、"白衬衫"）
   - 必须是具有物理形态、可以触摸的实体

3. **Concept（概念/地点）**: 抽象概念或地点
   - 包括：所有地名（如"东京"、"目黑区"、"东京下町"、"名古屋"）
   - 包括：抽象概念（如"声音"、"记忆"、"孤独"、"情绪"、"存在"）
   - 包括：音乐类型和理论（如"爵士音乐"、"爵士乐"、"G弦上的咏叹调"）
   - 包括：学术理论（如"梦象理论"、"声音美学"）
   - 包括：创作风格（如"静音式情绪散文"）
   - 包括：机构和组织（如"图书馆"、"私立大学"、"文学院"）
   - 包括：抽象的项目或概念（如"声音档案馆"、"声音墓碑"、"昨日三种声音"）
   - 包括：疾病（如"阿兹海默症"）
   - 包括：虚构或神秘事物（如"13.3电台"）
   - 不能是形容词

## 提取要求：
- 提取所有重要的实体，不要遗漏
- 每个实体只在最合适的类别中出现一次
- 使用文中的原始表述，不要改写或简化
- 如果有书名、作品名等，保留完整名称（包括书名号）
- 人名要完整（如"西野真琴"而不是只有"真琴"）

## 输出格式：
{{
  "Person": ["人物1", "人物2", ...],
  "Tool": ["物品1", "物品2", ...],
  "Concept": ["概念1", "概念2", ...]
}}

## 背景故事：
{background_text}
"""
        return user_prompt
    
    def build_payload(self, prompt: str) -> Dict[str, Any]:
        """
        Build the payload for Gemini API
        
        Args:
            prompt: The user prompt
            
        Returns:
            Dict[str, Any]: The API payload
        """
        system_prompt = """
你是一个精准的实体提取助手，擅长从文本中识别和提取关键实体。你需要仔细阅读文本，提取所有重要的实体并分类。

重要提醒：
1. Person类别包括所有人名、职业、角色关系
2. Tool类别只包括物理实体，必须是可触摸的
3. Concept类别包括所有地名、抽象概念、理论等

你必须严格输出有效的JSON格式，只返回一个包含三个数组的对象。
输出格式必须是：
{"Person": [...], "Tool": [...], "Concept": [...]}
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
            "thinking": True,  # Enable thinking mode
            "thinking_budget": self.thinking_budget,  # Set thinking budget
            "response_format": {"type": "json_object"}  # Ensure JSON output
        }
        
        # Add Gemini-specific schema for structured output
        gemini_schema = get_entity_extraction_schema()
        if gemini_schema:
            payload['gemini_response_schema'] = gemini_schema
            print("[DEBUG] Added Gemini response schema to payload")
        
        return payload
    
    async def extract_entities_async(self, background_text: str) -> Dict[str, List[str]]:
        """
        Extract entities from background text asynchronously
        
        Args:
            background_text: The background story text
            
        Returns:
            Dict containing Person, Tool, and Concept lists
        """
        try:
            # Build prompt and payload
            prompt = self.build_prompt(background_text)
            payload = self.build_payload(prompt)
            
            # Track request time
            request_start = datetime.now()
            print(f"[Entity Extraction] Starting Gemini API call with thinking mode...")
            print(f"[Entity Extraction] Model: {self.model}")
            print(f"[Entity Extraction] Thinking Budget: {self.thinking_budget}")
            
            # Make API call
            response = await asyncio.to_thread(
                send_llm_request,
                payload=payload,
                provider=self.provider.lower(),
                api_key=self.api_key
            )
            
            # Calculate response time
            response_time = (datetime.now() - request_start).total_seconds()
            print(f"[Entity Extraction] API call completed in {response_time:.2f} seconds")
            
            # Extract token usage if available
            if hasattr(response, 'usage') and response.usage:
                usage = response.usage
                print(f"[Entity Extraction] Token usage - Input: {usage.get('input_tokens', 0)}, "
                      f"Output: {usage.get('output_tokens', 0)}, "
                      f"Thinking: {usage.get('thinking_tokens', 0)}, "
                      f"Total: {usage.get('total_tokens', 0)}")
            
            # Parse response
            response_text = response.content.strip()
            
            # Try to parse JSON
            try:
                entities = json.loads(response_text)
            except json.JSONDecodeError:
                # Try to extract JSON from markdown code blocks
                import re
                json_match = re.search(r'```(?:json)?\s*\n?(.*?)\n?```', response_text, re.DOTALL)
                if json_match:
                    entities = json.loads(json_match.group(1))
                else:
                    # Try to find JSON object directly
                    json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
                    if json_match:
                        entities = json.loads(json_match.group())
                    else:
                        raise ValueError(f"Could not extract JSON from response: {response_text[:200]}...")
            
            # Validate structure
            if not isinstance(entities, dict):
                raise ValueError(f"Expected dict, got {type(entities)}")
            
            # Ensure all required keys exist
            for key in ['Person', 'Tool', 'Concept']:
                if key not in entities:
                    entities[key] = []
                elif not isinstance(entities[key], list):
                    entities[key] = [entities[key]]  # Convert single item to list
            
            # Print statistics
            print(f"\n[Entity Extraction] Results:")
            print(f"  - Person entities: {len(entities['Person'])}")
            print(f"  - Tool entities: {len(entities['Tool'])}")
            print(f"  - Concept entities: {len(entities['Concept'])}")
            print(f"  - Total entities: {sum(len(entities[k]) for k in entities)}")
            
            return entities
            
        except Exception as e:
            print(f"[Entity Extraction Error] {str(e)}")
            raise


async def main():
    """Main function to run entity extraction"""
    try:
        # Read background.json
        background_file = os.path.join(os.path.dirname(__file__), 'initial', 'background.json')
        
        print(f"[Entity Extraction] Reading background from: {background_file}")
        
        with open(background_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        background_text = data.get('background', '')
        
        if not background_text:
            raise ValueError("No background text found in file")
        
        print(f"[Entity Extraction] Background text length: {len(background_text)} characters")
        
        # Create extractor and extract entities
        extractor = EntityExtractor()
        entities = await extractor.extract_entities_async(background_text)
        
        # Save results
        output_file = os.path.join(os.path.dirname(__file__), 's1_extracted_entities.json')
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(entities, f, ensure_ascii=False, indent=2)
        
        print(f"\n[Entity Extraction] Results saved to: {output_file}")
        
        # Print sample entities
        print("\n[Entity Extraction] Sample entities:")
        for entity_type in ['Person', 'Tool', 'Concept']:
            if entities[entity_type]:
                sample = entities[entity_type][:5]
                print(f"  {entity_type}: {', '.join(sample)}")
                if len(entities[entity_type]) > 5:
                    print(f"    ... and {len(entities[entity_type]) - 5} more")
        
        return entities
        
    except Exception as e:
        print(f"[Entity Extraction Error] Failed to extract entities: {str(e)}")
        raise


if __name__ == "__main__":
    # Run the async main function
    asyncio.run(main())