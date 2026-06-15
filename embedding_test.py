#!/usr/bin/env python3
"""
快速测试两个字符串的 embedding cosine similarity
使用 Ollama bge-m3 模型 (1024维)
"""

import os
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
import requests
import json
import sys

def get_embedding(text, host="localhost", port=11434, model="bge-m3"):
    """获取文本的 embedding"""
    try:
        url = f"http://{host}:{port}/api/embeddings"
        response = requests.post(url, json={
            "model": model,
            "prompt": text
        })
        if response.status_code == 200:
            return response.json()['embedding']
        else:
            print(f"获取 embedding 失败: {response.text}")
            return None
    except Exception as e:
        print(f"获取 embedding 失败: {e}")
        return None

def calculate_cosine_similarity(embedding1, embedding2):
    """计算两个 embedding 的余弦相似度"""
    # 转换为 numpy 数组并增加维度
    emb1 = np.array(embedding1).reshape(1, -1)
    emb2 = np.array(embedding2).reshape(1, -1)
    
    # 计算余弦相似度
    similarity = cosine_similarity(emb1, emb2)[0][0]
    return similarity

def main():
    """主函数"""
    # 配置 Ollama 服务
    host = os.getenv('OLLAMA_HOST', 'localhost')
    port = int(os.getenv('OLLAMA_PORT', '11434'))
    model = os.getenv('OLLAMA_MODEL', 'bge-m3')

    print("🔤 文本 Embedding 相似度测试工具")
    print("=" * 50)
    print(f"使用 Ollama 服务: http://{host}:{port}")
    print(f"使用模型: {model} (1024维)")
    print()
    
    # 获取用户输入
    if len(sys.argv) >= 3:
        # 从命令行参数获取
        text1 = sys.argv[1]
        text2 = sys.argv[2]
    else:
        # 交互式输入
        text1 = input("请输入第一个文本: ").strip()
        text2 = input("请输入第二个文本: ").strip()
    
    if not text1 or not text2:
        print("❌ 错误: 请输入有效的文本")
        sys.exit(1)
    
    print(f"\n📝 文本1: {text1}")
    print(f"📝 文本2: {text2}")
    print()
    
    # 获取 embeddings
    print("🔄 获取 embeddings...")
    embedding1 = get_embedding(text1, host, port, model)
    embedding2 = get_embedding(text2, host, port, model)
    
    if embedding1 is None or embedding2 is None:
        print("❌ 无法获取 embeddings")
        sys.exit(1)
    
    print(f"✅ Embedding 1 维度: {len(embedding1)}")
    print(f"✅ Embedding 2 维度: {len(embedding2)}")
    
    # 计算余弦相似度
    print("\n🔍 计算余弦相似度...")
    similarity = calculate_cosine_similarity(embedding1, embedding2)
    
    # 显示结果
    print(f"\n📊 余弦相似度: {similarity:.6f}")
    
    # 相似度解释
    if similarity > 0.9:
        level = "非常高"
        emoji = "🔥"
    elif similarity > 0.7:
        level = "高"
        emoji = "✨"
    elif similarity > 0.5:
        level = "中等"
        emoji = "📊"
    elif similarity > 0.3:
        level = "较低"
        emoji = "📉"
    else:
        level = "很低"
        emoji = "❄️"
    
    print(f"{emoji} 相似度等级: {level}")
    
    # 额外信息
    print(f"\n📋 详细信息:")
    print(f"   - 向量维度: {len(embedding1)}")
    print(f"   - 相似度范围: [-1, 1]")
    print(f"   - 1 表示完全相同，-1 表示完全相反")
    print(f"   - 0 表示正交（无相关性）")

if __name__ == "__main__":
    main() 