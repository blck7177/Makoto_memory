"""
Reorganize extracted entities into hierarchical categories using Gemini 2.5 Pro
Groups entities by cognitive parent categories
"""

import os
import sys
import json
import asyncio
from typing import Dict, Any, List
from datetime import datetime

# Add project root to path for absolute imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from utils.llm_client import send_llm_request


class EntityReorganizer:
    """
    Reorganize entities into hierarchical cognitive categories
    """
    
    def __init__(self):
        """Initialize the entity reorganizer"""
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
        self.thinking_budget = 6000
        self.temperature = 0.4  # Slightly higher for creative categorization
        self.top_p = 0.95
    
    def build_prompt(self, entities_dict: Dict[str, List[str]], background_text: str) -> str:
        """
        Build the user prompt for entity reorganization
        
        Args:
            entities_dict: Dictionary containing Person, Tool, Concept lists
            background_text: Original background story for context
            
        Returns:
            str: The constructed user prompt
        """
        user_prompt = f"""
请将以下提取的实体按照人类认知习惯进行母系归类。每个母类别应该是一个自然的上位概念。

## 归类原则：

1. **创建直观的母类别**
   - 母类别应该是简洁的上位概念（2-4个字为佳）
   - 根据实体的实际特征自然归类
   - 同一母类别下的实体应该有明显的共同特征

2. **归类方向参考**：
   - 可以按照功能、性质、领域等维度归类
   - Person类可能包括：家庭角色、职业、具体人名等
   - Tool类可能包括：日常用品、设备、收藏品等
   - Concept类可能包括：地理、心理、学术、艺术等
   - 但不限于以上分类，请根据实际实体灵活创建合适的母类别

## 输出格式：
请输出一个扁平的JSON对象，格式如下：
{{
  "母类别1": ["实体1", "实体2", ...],
  "母类别2": ["实体3", "实体4", ...],
  ...
}}

## 注意事项：
- 直接输出扁平的归类结构，不需要嵌套
- 每个实体只能出现在一个母类别中
- 母类别名称要简洁明了（优先使用2-4个字）
- 保持原始实体名称完全不变
- 所有提供的实体都必须被归类
- 根据实体特点灵活创建母类别，不要生硬套用

## 原始背景故事（帮助理解实体语境）：
{background_text}

## 待归类的实体：
Person（人物类）: {json.dumps(entities_dict.get('Person', []), ensure_ascii=False)}
Tool（工具物品类）: {json.dumps(entities_dict.get('Tool', []), ensure_ascii=False)}
Concept（概念类）: {json.dumps(entities_dict.get('Concept', []), ensure_ascii=False)}

请根据这些实体的特点，创建合适的母类别并进行归类。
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
你是一个概念归类专家，擅长将具体实体按照人类认知体系进行母系归类。你需要分析实体的特征，创建合适的母类别，形成清晰的归类结构。

你必须严格输出有效的JSON格式，只返回一个扁平的归类对象。
输出格式必须是：{"母类别1": [...], "母类别2": [...], ...}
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
        
        return payload
    
    async def reorganize_entities_async(self, entities_dict: Dict[str, List[str]], 
                                       background_text: str) -> Dict[str, List[str]]:
        """
        Reorganize entities into hierarchical categories asynchronously
        
        Args:
            entities_dict: Dictionary containing Person, Tool, Concept lists
            background_text: Original background story for context
            
        Returns:
            Dict containing reorganized entities by parent categories
        """
        try:
            # Build prompt and payload
            prompt = self.build_prompt(entities_dict, background_text)
            payload = self.build_payload(prompt)
            
            # Track request time
            request_start = datetime.now()
            print(f"[Entity Reorganization] Starting Gemini API call with thinking mode...")
            print(f"[Entity Reorganization] Model: {self.model}")
            print(f"[Entity Reorganization] Thinking Budget: {self.thinking_budget}")
            
            # Make API call
            response = await asyncio.to_thread(
                send_llm_request,
                payload=payload,
                provider=self.provider.lower(),
                api_key=self.api_key
            )
            
            # Calculate response time
            response_time = (datetime.now() - request_start).total_seconds()
            print(f"[Entity Reorganization] API call completed in {response_time:.2f} seconds")
            
            # Extract token usage if available
            if hasattr(response, 'usage') and response.usage:
                usage = response.usage
                print(f"[Entity Reorganization] Token usage - Input: {usage.get('input_tokens', 0)}, "
                      f"Output: {usage.get('output_tokens', 0)}, "
                      f"Thinking: {usage.get('thinking_tokens', 0)}, "
                      f"Total: {usage.get('total_tokens', 0)}")
            
            # Parse response
            response_text = response.content.strip()
            
            # Try to parse JSON
            try:
                reorganized = json.loads(response_text)
            except json.JSONDecodeError:
                # Try to extract JSON from markdown code blocks
                import re
                json_match = re.search(r'```(?:json)?\s*\n?(.*?)\n?```', response_text, re.DOTALL)
                if json_match:
                    reorganized = json.loads(json_match.group(1))
                else:
                    # Try to find JSON object directly
                    json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
                    if json_match:
                        reorganized = json.loads(json_match.group())
                    else:
                        raise ValueError(f"Could not extract JSON from response: {response_text[:200]}...")
            
            # Validate structure
            if not isinstance(reorganized, dict):
                raise ValueError(f"Expected dict, got {type(reorganized)}")
            
            # Validate all entities are categorized
            original_entities = set()
            for entity_list in entities_dict.values():
                original_entities.update(entity_list)
            
            categorized_entities = set()
            for category_entities in reorganized.values():
                if isinstance(category_entities, list):
                    categorized_entities.update(category_entities)
            
            missing_entities = original_entities - categorized_entities
            if missing_entities:
                print(f"[Warning] Some entities were not categorized: {missing_entities}")
            
            # Print statistics
            print(f"\n[Entity Reorganization] Results:")
            print(f"  - Total categories created: {len(reorganized)}")
            print(f"  - Total entities reorganized: {len(categorized_entities)}")
            
            # Print sample categories
            print(f"\n[Entity Reorganization] Categories created:")
            for category, entities in list(reorganized.items())[:10]:
                print(f"  - {category}: {len(entities)} items")
                if len(reorganized) > 10:
                    remaining = len(reorganized) - 10
                    if category == list(reorganized.keys())[9]:
                        print(f"  ... and {remaining} more categories")
            
            return reorganized
            
        except Exception as e:
            print(f"[Entity Reorganization Error] {str(e)}")
            raise


async def main():
    """Main function to run entity reorganization"""
    try:
        # Read extracted entities
        entities_file = os.path.join(os.path.dirname(__file__), 's1_extracted_entities.json')
        
        print(f"[Entity Reorganization] Reading entities from: {entities_file}")
        
        if not os.path.exists(entities_file):
            print("[Error] s1_extracted_entities.json not found. Please run s1_extract_entities.py first.")
            return
        
        with open(entities_file, 'r', encoding='utf-8') as f:
            entities_dict = json.load(f)
        
        # Read background text
        background_file = os.path.join(os.path.dirname(__file__), 'initial', 'background.json')
        
        print(f"[Entity Reorganization] Reading background from: {background_file}")
        
        with open(background_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        background_text = data.get('background', '')
        
        if not background_text:
            raise ValueError("No background text found in file")
        
        # Count total entities
        total_entities = sum(len(entities_dict[k]) for k in entities_dict)
        print(f"[Entity Reorganization] Total entities to reorganize: {total_entities}")
        
        # Create reorganizer and reorganize entities
        reorganizer = EntityReorganizer()
        reorganized = await reorganizer.reorganize_entities_async(entities_dict, background_text)
        
        # Save results
        output_file = os.path.join(os.path.dirname(__file__), 's2_reorganized_entities.json')
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(reorganized, f, ensure_ascii=False, indent=2)
        
        print(f"\n[Entity Reorganization] Results saved to: {output_file}")
        
        # Print sample reorganized entities
        print("\n[Entity Reorganization] Sample reorganized structure:")
        for category, entities in list(reorganized.items())[:5]:
            sample = entities[:3] if len(entities) > 3 else entities
            sample_str = ', '.join(sample)
            if len(entities) > 3:
                sample_str += f" ... ({len(entities)} total)"
            print(f"  {category}: {sample_str}")
        
        return reorganized
        
    except Exception as e:
        print(f"[Entity Reorganization Error] Failed to reorganize entities: {str(e)}")
        raise


if __name__ == "__main__":
    # Run the async main function
    asyncio.run(main())