#!/usr/bin/env python3
"""
测试 embedding_engine 是否能支持 Ollama 的一键切换
测试单个和批量 embedding 生成
"""

import os
import sys
import time
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity
import requests

# 添加项目路径
sys.path.append(os.path.dirname(__file__))

# 先测试 Ollama 原生 API
def test_ollama_native():
    """测试 Ollama 原生 API"""
    print("\n" + "="*60)
    print("测试 Ollama 原生 API")
    print("="*60)

    host = os.getenv('OLLAMA_HOST', 'localhost')
    port = int(os.getenv('OLLAMA_PORT', '11434'))
    model = 'nomic-embed-text'

    # 测试单个文本
    print(f"\n1. 测试单个文本 embedding")
    url = f"http://{host}:{port}/api/embeddings"

    try:
        response = requests.post(url, json={
            "model": model,
            "prompt": "Hello world"
        })

        if response.status_code == 200:
            data = response.json()
            embedding = data['embedding']
            print(f"✅ 成功获取 embedding，维度: {len(embedding)}")
        else:
            print(f"❌ 失败: {response.status_code} - {response.text}")
            return False
    except Exception as e:
        print(f"❌ 连接失败: {e}")
        return False

    # 测试批量文本（通过 input 参数）
    print(f"\n2. 测试批量文本 embedding (使用 input 参数)")
    texts = ["Hello world", "How are you?", "Machine learning is great"]

    try:
        # Ollama 批量处理方式：使用 input 而不是 prompt
        response = requests.post(url, json={
            "model": model,
            "input": texts  # 批量输入
        })

        if response.status_code == 200:
            data = response.json()
            embeddings = data.get('embeddings', [])
            if embeddings:
                print(f"✅ 成功获取 {len(embeddings)} 个 embeddings")
                for i, emb in enumerate(embeddings):
                    print(f"   - 文本 {i+1} embedding 维度: {len(emb)}")
            else:
                # 如果没有 embeddings 字段，可能返回的是单个 embedding
                print(f"⚠️ 返回格式可能不支持批量，尝试逐个处理")
                return False
        else:
            print(f"❌ 批量处理失败: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ 批量处理异常: {e}")
        return False

    return True


def test_ollama_with_engine():
    """测试通过 embedding_engine 使用 Ollama"""
    print("\n" + "="*60)
    print("测试通过 embedding_engine 使用 Ollama")
    print("="*60)

    # 临时设置环境变量以使用 Ollama
    original_provider = os.getenv('EMBEDDING_PROVIDER')
    original_dimensions = os.getenv('EMBEDDING_DIMENSIONS')

    os.environ['EMBEDDING_PROVIDER'] = 'OLLAMA'
    os.environ['EMBEDDING_DIMENSIONS'] = '768'
    os.environ['OLLAMA_HOST'] = os.getenv('OLLAMA_HOST', 'localhost')
    os.environ['OLLAMA_PORT'] = os.getenv('OLLAMA_PORT', '11434')
    os.environ['OLLAMA_MODEL'] = 'nomic-embed-text'

    try:
        # 动态导入，确保使用最新的环境变量
        from core.embedding_engine import embedding_engine

        # 测试单个文本
        print("\n1. 测试单个文本 embedding")
        text = "Hello world from embedding engine"

        try:
            embedding = embedding_engine(text, dimension=768)
            print(f"✅ 成功获取 embedding，维度: {len(embedding)}")
        except Exception as e:
            print(f"❌ 失败: {e}")
            print("   需要在 embedding_engine.py 中添加 OLLAMA 支持")
            return False

        # 测试批量文本
        print("\n2. 测试批量文本 embedding")
        texts = [
            "First test message",
            "Second test message",
            "Third test message"
        ]

        try:
            embeddings = embedding_engine(texts, dimension=768)
            print(f"✅ 成功获取 {len(embeddings)} 个 embeddings")
            for i, emb in enumerate(embeddings):
                print(f"   - 文本 {i+1} embedding 维度: {len(emb)}")
        except Exception as e:
            print(f"❌ 批量处理失败: {e}")
            return False

        # 测试相似度计算
        print("\n3. 测试相似度计算")
        text1 = "Machine learning is awesome"
        text2 = "Deep learning is great"
        text3 = "The weather is nice today"

        try:
            emb1 = embedding_engine(text1, dimension=768)
            emb2 = embedding_engine(text2, dimension=768)
            emb3 = embedding_engine(text3, dimension=768)

            # 计算相似度
            sim12 = cosine_similarity([emb1], [emb2])[0][0]
            sim13 = cosine_similarity([emb1], [emb3])[0][0]
            sim23 = cosine_similarity([emb2], [emb3])[0][0]

            print(f"✅ 相似度计算成功:")
            print(f"   - '{text1}' vs '{text2}': {sim12:.4f}")
            print(f"   - '{text1}' vs '{text3}': {sim13:.4f}")
            print(f"   - '{text2}' vs '{text3}': {sim23:.4f}")

            # 验证语义相似度是否合理
            if sim12 > sim13 and sim12 > sim23:
                print("   ✅ 语义相似度合理 (ML相关的文本相似度更高)")
            else:
                print("   ⚠️ 语义相似度可能有问题")

        except Exception as e:
            print(f"❌ 相似度计算失败: {e}")
            return False

        return True

    finally:
        # 恢复原始环境变量
        if original_provider:
            os.environ['EMBEDDING_PROVIDER'] = original_provider
        elif 'EMBEDDING_PROVIDER' in os.environ:
            del os.environ['EMBEDDING_PROVIDER']

        if original_dimensions:
            os.environ['EMBEDDING_DIMENSIONS'] = original_dimensions
        elif 'EMBEDDING_DIMENSIONS' in os.environ:
            del os.environ['EMBEDDING_DIMENSIONS']


def test_performance_comparison():
    """性能对比测试"""
    print("\n" + "="*60)
    print("性能对比测试")
    print("="*60)

    test_texts = [
        "The quick brown fox jumps over the lazy dog",
        "Machine learning is a subset of artificial intelligence",
        "Python is a versatile programming language",
        "Data science involves statistics and programming",
        "Neural networks are inspired by biological neurons"
    ] * 2  # 10个文本

    # 测试 Ollama 批量处理性能
    print("\n测试 Ollama 批量处理性能...")
    host = os.getenv('OLLAMA_HOST', 'localhost')
    port = int(os.getenv('OLLAMA_PORT', '11434'))
    url = f"http://{host}:{port}/api/embeddings"

    start_time = time.time()
    try:
        response = requests.post(url, json={
            "model": "nomic-embed-text",
            "input": test_texts
        })
        if response.status_code == 200:
            ollama_time = time.time() - start_time
            print(f"✅ Ollama 批量处理 {len(test_texts)} 个文本耗时: {ollama_time:.2f}秒")
        else:
            print(f"❌ Ollama 批量处理失败")
    except Exception as e:
        print(f"❌ Ollama 连接失败: {e}")


def main():
    """主函数"""
    print("🚀 Ollama Embedding Engine 集成测试")
    print("="*60)

    # 显示当前配置
    print("\n📋 当前环境配置:")
    print(f"   - EMBEDDING_PROVIDER: {os.getenv('EMBEDDING_PROVIDER', 'OPENAI')}")
    print(f"   - EMBEDDING_DIMENSIONS: {os.getenv('EMBEDDING_DIMENSIONS', '1536')}")
    print(f"   - OLLAMA_HOST: {os.getenv('OLLAMA_HOST', 'localhost')}")
    print(f"   - OLLAMA_PORT: {os.getenv('OLLAMA_PORT', '11434')}")

    # 运行测试
    tests_passed = []

    # 1. 测试 Ollama 原生 API
    if test_ollama_native():
        tests_passed.append("Ollama 原生 API")

    # 2. 测试通过 embedding_engine 使用 Ollama
    if test_ollama_with_engine():
        tests_passed.append("Embedding Engine 集成")

    # 3. 性能测试
    test_performance_comparison()

    # 总结
    print("\n" + "="*60)
    print("📊 测试总结")
    print("="*60)

    if len(tests_passed) == 2:
        print("✅ 所有测试通过！")
        print("   embedding_engine 已经支持 Ollama 一键切换")
    elif len(tests_passed) == 1:
        print(f"⚠️ 部分测试通过: {', '.join(tests_passed)}")
        if "Ollama 原生 API" in tests_passed:
            print("\n需要在 embedding_engine.py 中添加 OLLAMA provider 支持:")
            print("1. 在 embedding_engine() 函数中添加 OLLAMA 分支")
            print("2. 实现 _ollama_embedding() 函数")
            print("3. 处理批量输入的逻辑")
    else:
        print("❌ 所有测试失败")
        print("请检查:")
        print("1. Ollama 服务是否运行 (ollama serve)")
        print("2. nomic-embed-text 模型是否已下载 (ollama pull nomic-embed-text)")
        print("3. 网络连接是否正常")


if __name__ == "__main__":
    main()