"""
Generate context-based explanations and questions for all entities
Uses Gemini 2.5 Pro for explanations, hardcoded questions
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


class ExplanationGenerator:
    """
    Generate context-based explanations for entities and categories
    """
    
    def __init__(self):
        """Initialize the explanation generator"""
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
        self.temperature = 0.5  # Balanced for creative but consistent explanations
        self.top_p = 0.95
    
    def collect_all_terms(self, reorganized_entities: Dict[str, List[str]]) -> List[str]:
        """
        Collect all terms that need explanations (categories + entities)
        
        Args:
            reorganized_entities: Dictionary with categories and their entities
            
        Returns:
            List of all unique terms
        """
        all_terms = []
        
        # Add category names (母系类别)
        all_terms.extend(reorganized_entities.keys())
        
        # Add all entities
        for entities in reorganized_entities.values():
            all_terms.extend(entities)
        
        # Remove duplicates while preserving order
        seen = set()
        unique_terms = []
        for term in all_terms:
            if term not in seen:
                seen.add(term)
                unique_terms.append(term)
        
        return unique_terms
    
    def build_prompt(self, terms: List[str], background_text: str) -> str:
        """
        Build the user prompt for explanation generation
        
        Args:
            terms: List of all terms needing explanations
            background_text: Original background story for context
            
        Returns:
            str: The constructed user prompt
        """
        # Format terms list for display
        terms_str = json.dumps(terms, ensure_ascii=False, indent=2)
        
        user_prompt = f"""
请为以下所有词语生成基于背景故事的解释。注意：解释必须基于背景故事中的具体语境，而不是通用的字典定义。

## 生成规则：

1. **解释要求**：
   - 必须从背景故事中提取相关信息
   - 使用第一人称视角（从西野真琴的角度）
   - 如果是母系类别（如"家人"、"职业"等），解释这个类别在故事中的整体意义
   - 如果故事中没有直接提及，根据语境合理推断其关联
   - 解释要简洁，一般1-2句话
   - 保持情感色彩和故事氛围

2. **解释示例**：
   - "巴赫": "我出生时母亲弹奏《G弦上的咏叹调》的作曲家"
   - "收音机": "十一岁时在父亲工具箱里发现的旧设备，能收到永远播放爵士乐的神秘电台13.3"
   - "家人": "构成我童年记忆和成长背景的血缘关系者"
   - "东京": "我出生和成长的城市，充满了声音记忆的地方"
   - "味增汤": "大学时雨夜捡到的橘猫，我称它为深夜的看客"

3. **特殊处理**：
   - 对于人名，说明与我的关系或在故事中的角色
   - 对于地点，描述在我生活中的意义
   - 对于物品，说明获得的时间和特殊含义
   - 对于概念，解释在我人生中的体现

## 输出格式：
请输出一个简单的JSON对象，格式如下：
{{
  "词语1": "基于背景的解释",
  "词语2": "基于背景的解释",
  ...
}}

## 背景故事：
{background_text}

## 需要生成解释的词语列表：
{terms_str}

请为以上每个词语生成符合要求的解释。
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
你是一个深度理解文本的助手，擅长从第一人称视角解释词语在特定故事语境中的含义。你需要基于提供的背景故事，为每个词语生成贴合语境的解释，而不是通用定义。

重要：
- 使用第一人称（我）的视角
- 基于故事中的具体情节和细节
- 保持故事的情感色彩

你必须严格输出有效的JSON格式。
输出格式必须是：{"词语1": "解释1", "词语2": "解释2", ...}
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
    
    def add_questions_to_explanations(self, explanations_dict: Dict[str, str]) -> Dict[str, Dict[str, str]]:
        """
        Add hardcoded questions to each explanation
        
        Args:
            explanations_dict: Dictionary of term -> explanation
            
        Returns:
            Dictionary with both explanations and questions
        """
        result = {"explanations": {}}
        
        for term, explanation in explanations_dict.items():
            result["explanations"][term] = {
                "explanation": explanation,
                "question": f"什么是{term}？"  # Hardcoded question format
            }
        
        return result
    
    async def generate_explanations_async(self, reorganized_entities: Dict[str, List[str]], 
                                         background_text: str) -> Dict[str, Any]:
        """
        Generate explanations for all terms asynchronously
        
        Args:
            reorganized_entities: Dictionary with categories and their entities
            background_text: Original background story for context
            
        Returns:
            Dict containing explanations and questions for all terms
        """
        try:
            # Collect all terms
            all_terms = self.collect_all_terms(reorganized_entities)
            print(f"[Explanation Generation] Total terms to explain: {len(all_terms)}")
            
            # Build prompt and payload
            prompt = self.build_prompt(all_terms, background_text)
            payload = self.build_payload(prompt)
            
            # Track request time
            request_start = datetime.now()
            print(f"[Explanation Generation] Starting Gemini API call with thinking mode...")
            print(f"[Explanation Generation] Model: {self.model}")
            print(f"[Explanation Generation] Thinking Budget: {self.thinking_budget}")
            
            # Make API call
            response = await asyncio.to_thread(
                send_llm_request,
                payload=payload,
                provider=self.provider.lower(),
                api_key=self.api_key
            )
            
            # Calculate response time
            response_time = (datetime.now() - request_start).total_seconds()
            print(f"[Explanation Generation] API call completed in {response_time:.2f} seconds")
            
            # Extract token usage if available
            if hasattr(response, 'usage') and response.usage:
                usage = response.usage
                print(f"[Explanation Generation] Token usage - Input: {usage.get('input_tokens', 0)}, "
                      f"Output: {usage.get('output_tokens', 0)}, "
                      f"Thinking: {usage.get('thinking_tokens', 0)}, "
                      f"Total: {usage.get('total_tokens', 0)}")
            
            # Parse response
            response_text = response.content.strip()
            
            # Try to parse JSON
            try:
                explanations_dict = json.loads(response_text)
            except json.JSONDecodeError:
                # Try to extract JSON from markdown code blocks
                import re
                json_match = re.search(r'```(?:json)?\s*\n?(.*?)\n?```', response_text, re.DOTALL)
                if json_match:
                    explanations_dict = json.loads(json_match.group(1))
                else:
                    # Try to find JSON object directly
                    json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
                    if json_match:
                        explanations_dict = json.loads(json_match.group())
                    else:
                        raise ValueError(f"Could not extract JSON from response: {response_text[:200]}...")
            
            # Validate that all terms have explanations
            missing_terms = []
            for term in all_terms:
                if term not in explanations_dict:
                    missing_terms.append(term)
                    # Add default explanation for missing terms
                    explanations_dict[term] = "故事中提到的一个元素"
            
            if missing_terms:
                print(f"[Warning] Missing explanations for {len(missing_terms)} terms, added defaults")
                print(f"  Missing terms: {missing_terms[:5]}...")
            
            # Add hardcoded questions to all explanations
            result = self.add_questions_to_explanations(explanations_dict)
            
            # Print statistics
            print(f"\n[Explanation Generation] Results:")
            print(f"  - Total terms explained: {len(result['explanations'])}")
            print(f"  - Categories explained: {len([t for t in result['explanations'] if t in reorganized_entities.keys()])}")
            print(f"  - Entities explained: {len([t for t in result['explanations'] if t not in reorganized_entities.keys()])}")
            
            return result
            
        except Exception as e:
            print(f"[Explanation Generation Error] {str(e)}")
            raise


async def main():
    """Main function to run explanation generation"""
    try:
        # Read reorganized entities
        entities_file = os.path.join(os.path.dirname(__file__), 's2_reorganized_entities.json')
        
        print(f"[Explanation Generation] Reading reorganized entities from: {entities_file}")
        
        if not os.path.exists(entities_file):
            print("[Error] s2_reorganized_entities.json not found. Please run s2_reorganize_entities.py first.")
            return
        
        with open(entities_file, 'r', encoding='utf-8') as f:
            reorganized_entities = json.load(f)
        
        # Read background text
        background_file = os.path.join(os.path.dirname(__file__), 'initial', 'background.json')
        
        print(f"[Explanation Generation] Reading background from: {background_file}")
        
        with open(background_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        background_text = data.get('background', '')
        
        if not background_text:
            raise ValueError("No background text found in file")
        
        # Count total terms
        total_categories = len(reorganized_entities)
        total_entities = sum(len(entities) for entities in reorganized_entities.values())
        total_terms = total_categories + total_entities
        
        print(f"[Explanation Generation] Processing {total_categories} categories and {total_entities} entities")
        print(f"[Explanation Generation] Total terms to generate explanations for: {total_terms}")
        
        # Create generator and generate explanations
        generator = ExplanationGenerator()
        result = await generator.generate_explanations_async(reorganized_entities, background_text)
        
        # Save results
        output_file = os.path.join(os.path.dirname(__file__), 's3_explanations.json')
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        
        print(f"\n[Explanation Generation] Results saved to: {output_file}")
        
        # Print sample explanations
        print("\n[Explanation Generation] Sample explanations:")
        sample_items = list(result['explanations'].items())[:5]
        for term, data in sample_items:
            print(f"\n  {term}:")
            print(f"    问句: {data['question']}")
            print(f"    解释: {data['explanation'][:50]}..." if len(data['explanation']) > 50 else f"    解释: {data['explanation']}")
        
        if len(result['explanations']) > 5:
            print(f"\n  ... and {len(result['explanations']) - 5} more terms")
        
        return result
        
    except Exception as e:
        print(f"[Explanation Generation Error] Failed to generate explanations: {str(e)}")
        raise


if __name__ == "__main__":
    # Run the async main function
    asyncio.run(main())