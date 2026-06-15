"""
Unified Embedding Engine
支持多个 provider 的统一 embedding 接口
通过环境变量 EMBEDDING_PROVIDER 切换不同的实现

Supported providers:
- OPENAI: OpenAI text-embedding models
- ALIBABA: Alibaba DashScope text-embedding-v4
- OLLAMA: Local Ollama with bge-m3
- MAKOTO: Self-hosted Makoto Provider (OpenAI-compatible)
"""

import os
import logging
from typing import List, Union, Optional
from http import HTTPStatus

logger = logging.getLogger(__name__)


def embedding_engine(
    input: Union[str, List[str]],
    dimension: int = None,
    batch: int = 1
) -> Union[List[float], List[List[float]]]:
    """
    统一的 embedding 生成接口

    Args:
        input: 单个文本或文本列表
        dimension: 向量维度（默认 1536）
        batch: 批次大小（当前未使用，预留接口）

    Returns:
        单个向量或向量列表

    环境变量:
        EMBEDDING_PROVIDER: 选择 provider (OPENAI/ALIBABA/OLLAMA/MAKOTO)
        OPENAI_API_KEY: OpenAI API key
        DASHSCOPE_API_KEY: 阿里云 API key
        OLLAMA_HOST: Ollama 服务地址
        OLLAMA_PORT: Ollama 服务端口
        OLLAMA_MODEL: Ollama 模型名称
        MAKOTO_PROVIDER_URL: Makoto Provider 服务地址 (当 PROVIDER=MAKOTO 时)
    """
    # Use environment variable if dimension not specified
    if dimension is None:
        dimension = int(os.getenv('EMBEDDING_DIMENSIONS', '1024'))

    provider = os.getenv('EMBEDDING_PROVIDER', 'OPENAI').upper()

    if provider == 'ALIBABA':
        return _alibaba_embedding(input, dimension)
    elif provider == 'OPENAI':
        return _openai_embedding(input, dimension)
    elif provider == 'OLLAMA':
        return _ollama_embedding(input, dimension)
    elif provider == 'MAKOTO':
        return _makoto_embedding(input, dimension)
    else:
        # 默认使用 OpenAI
        logger.warning(f"Unknown provider {provider}, falling back to OpenAI")
        return _openai_embedding(input, dimension)


def _openai_embedding(
    input: Union[str, List[str]], 
    dimension: int
) -> Union[List[float], List[List[float]]]:
    """
    OpenAI embedding 实现
    """
    try:
        import openai
        
        # 获取 API key
        api_key = os.getenv('OPENAI_API_KEY')
        if not api_key:
            raise ValueError("OPENAI_API_KEY not found in environment variables")
        
        openai.api_key = api_key
        
        # 获取模型名称
        model = os.getenv('EMBEDDING_MODEL', 'text-embedding-3-small')
        
        # 调用 OpenAI API
        response = openai.embeddings.create(
            input=input,
            model=model
        )
        
        # 处理返回结果
        if isinstance(input, str):
            # 单个文本，返回单个向量
            return response.data[0].embedding
        else:
            # 多个文本，返回向量列表
            return [item.embedding for item in response.data]
            
    except Exception as e:
        logger.error(f"OpenAI embedding error: {e}")
        raise


def _alibaba_embedding(
    input: Union[str, List[str]], 
    dimension: int
) -> Union[List[float], List[List[float]]]:
    """
    阿里云 DashScope embedding 实现
    """
    try:
        import dashscope
        
        # 获取 API key (QWEN_API_KEY 就是 DashScope 的 API key)
        api_key = os.getenv('QWEN_API_KEY')
        if not api_key:
            raise ValueError("QWEN_API_KEY not found in environment variables")
        
        dashscope.api_key = api_key
        
        # 处理批量输入
        if isinstance(input, list):
            # 阿里云限制每批最多 10 条
            batch_size = 10
            all_embeddings = []
            
            for i in range(0, len(input), batch_size):
                batch = input[i:i+batch_size]
                
                resp = dashscope.TextEmbedding.call(
                    model="text-embedding-v4",
                    input=batch,
                    dimension=dimension
                )
                
                if resp.status_code == HTTPStatus.OK:
                    # 按原始顺序提取 embeddings
                    batch_embeddings = [None] * len(batch)
                    for emb_data in resp.output['embeddings']:
                        text_index = emb_data['text_index']
                        batch_embeddings[text_index] = emb_data['embedding']
                    all_embeddings.extend(batch_embeddings)
                else:
                    logger.error(f"Alibaba API error: {resp}")
                    raise Exception(f"Alibaba embedding API error: {resp}")
            
            return all_embeddings
        else:
            # 单个文本
            resp = dashscope.TextEmbedding.call(
                model="text-embedding-v4",
                input=input,
                dimension=dimension
            )
            
            if resp.status_code == HTTPStatus.OK:
                return resp.output['embeddings'][0]['embedding']
            else:
                logger.error(f"Alibaba API error: {resp}")
                raise Exception(f"Alibaba embedding API error: {resp}")
                
    except ImportError:
        logger.error("dashscope not installed. Run: pip install dashscope")
        raise
    except Exception as e:
        logger.error(f"Alibaba embedding error: {e}")
        raise


# 兼容性别名（方便异步调用）
async def async_embedding_engine(
    input: Union[str, List[str]],
    dimension: int = None, 
    batch: int = 1
) -> Union[List[float], List[List[float]]]:
    """
    异步版本的 embedding 引擎（实际上是同步调用的包装）
    为了兼容现有的 async 代码
    """
    return embedding_engine(input, dimension, batch)


def get_embedding_dimension() -> int:
    """
    获取当前配置的 embedding 维度
    """
    return int(os.getenv('EMBEDDING_DIMENSIONS', '1024'))


def _ollama_embedding(
    input: Union[str, List[str]],
    dimension: int
) -> Union[List[float], List[List[float]]]:
    """
    Ollama embedding 实现
    使用 nomic-embed-text 或其他本地模型
    """
    try:
        import requests
        import json

        # 获取 Ollama 配置
        host = os.getenv('OLLAMA_HOST', 'localhost')
        # 只有当 host 是 localhost 且在 Docker 环境中时，才替换为 host.docker.internal
        if host == 'localhost' and os.path.exists('/.dockerenv'):
            host = 'host.docker.internal'

        port = int(os.getenv('OLLAMA_PORT', '11434'))
        model = os.getenv('OLLAMA_MODEL', 'bge-m3')

        url = f"http://{host}:{port}/api/embeddings"

        # 处理输入
        if isinstance(input, str):
            # 单个文本
            response = requests.post(url, json={
                "model": model,
                "prompt": input
            })

            if response.status_code == 200:
                data = response.json()
                return data['embedding']
            else:
                logger.error(f"Ollama API error: {response.status_code} - {response.text}")
                raise Exception(f"Ollama embedding API error: {response.status_code}")
        else:
            # 批量文本 - Ollama 需要逐个处理
            # 因为 Ollama 的批量 API 格式不太标准
            all_embeddings = []

            for text in input:
                response = requests.post(url, json={
                    "model": model,
                    "prompt": text
                })

                if response.status_code == 200:
                    data = response.json()
                    all_embeddings.append(data['embedding'])
                else:
                    logger.error(f"Ollama API error for text: {response.status_code}")
                    raise Exception(f"Ollama embedding API error: {response.status_code}")

            return all_embeddings

    except requests.exceptions.ConnectionError:
        logger.error(f"Cannot connect to Ollama at {host}:{port}. Make sure Ollama is running.")
        raise
    except Exception as e:
        logger.error(f"Ollama embedding error: {e}")
        raise


def _makoto_embedding(
    input: Union[str, List[str]],
    dimension: int
) -> Union[List[float], List[List[float]]]:
    """
    Makoto Self-Provider embedding 实现
    使用自托管的 BGE-M3 模型，API 格式与 OpenAI 兼容
    """
    try:
        import requests

        # 获取 Makoto Provider URL
        provider_url = os.getenv('MAKOTO_PROVIDER_URL')
        if not provider_url:
            raise ValueError("MAKOTO_PROVIDER_URL not found in environment variables")

        # 移除末尾的斜杠（如果有）
        provider_url = provider_url.rstrip('/')

        # 构建完整的 endpoint URL
        url = f"{provider_url}/api/v1/embeddings"

        # 获取模型名称（默认 bge-m3）
        model = os.getenv('EMBEDDING_MODEL', 'bge-m3')

        # 构建请求体（OpenAI 兼容格式）
        request_body = {
            "input": input,
            "model": model,
            "encoding_format": "float"
        }

        # 发送请求
        response = requests.post(
            url,
            json=request_body,
            headers={'Content-Type': 'application/json'},
            timeout=30  # 30 秒超时
        )

        # 检查响应状态
        if response.status_code == 200:
            data = response.json()

            # 验证响应格式
            if 'data' not in data or not isinstance(data['data'], list):
                logger.error(f"Invalid response format from Makoto Provider: {data}")
                raise Exception("Invalid response format: missing 'data' field")

            # 处理返回结果（OpenAI 兼容格式）
            if isinstance(input, str):
                # 单个文本，返回单个向量
                if len(data['data']) == 0:
                    raise Exception("Empty embedding response")
                return data['data'][0]['embedding']
            else:
                # 多个文本，返回向量列表
                # 按 index 排序确保顺序正确
                sorted_data = sorted(data['data'], key=lambda x: x.get('index', 0))
                return [item['embedding'] for item in sorted_data]
        else:
            # 处理错误响应
            try:
                error_data = response.json()
                error_msg = error_data.get('detail', response.text)
            except:
                error_msg = response.text

            logger.error(f"Makoto Provider API error: {response.status_code} - {error_msg}")
            raise Exception(f"Makoto Provider embedding API error: {response.status_code} - {error_msg}")

    except requests.exceptions.ConnectionError as e:
        logger.error(f"Cannot connect to Makoto Provider at {provider_url}. Make sure the service is running.")
        raise ConnectionError(f"Cannot connect to Makoto Provider at {provider_url}: {e}")

    except requests.exceptions.Timeout as e:
        logger.error(f"Makoto Provider request timed out after 30 seconds")
        raise TimeoutError(f"Makoto Provider request timed out: {e}")

    except requests.exceptions.HTTPError as e:
        logger.error(f"Makoto Provider HTTP error: {e}")
        raise

    except ValueError as e:
        # 配置错误
        logger.error(f"Makoto Provider configuration error: {e}")
        raise

    except Exception as e:
        logger.error(f"Makoto Provider embedding error: {e}")
        raise


def get_embedding_provider() -> str:
    """
    获取当前配置的 provider
    """
    return os.getenv('EMBEDDING_PROVIDER', 'OPENAI').upper()