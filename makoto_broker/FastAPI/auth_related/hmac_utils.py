"""
HMAC Authentication Utilities
用于服务间通信的HMAC签名生成和验证
"""

import hmac
import hashlib
import time
import json
from typing import Optional, Union, Dict, Any


def generate_signature(
    secret: str,
    method: str,
    path: str,
    timestamp: Union[int, str],
    body: Optional[Union[str, Dict[str, Any]]] = None
) -> str:
    """
    生成HMAC-SHA256签名
    
    Args:
        secret: 共享密钥
        method: HTTP方法 (GET, POST, etc.)
        path: 请求路径
        timestamp: Unix时间戳
        body: 请求体（可选）
    
    Returns:
        十六进制格式的签名字符串
    """
    # 将body转换为字符串
    body_str = ""
    if body:
        if isinstance(body, dict):
            body_str = json.dumps(body, sort_keys=True, separators=(',', ':'))
        else:
            body_str = str(body)
    
    # 构造待签名的消息
    # 格式: METHOD|PATH|TIMESTAMP|BODY
    message = f"{method.upper()}|{path}|{timestamp}|{body_str}"
    
    # 调试日志
    import logging
    logger = logging.getLogger(__name__)
    logger.info(f"[BROKER] HMAC Generation Debug:")
    logger.info(f"  Method: {method.upper()}")
    logger.info(f"  Path: {path}")
    logger.info(f"  Timestamp: {timestamp}")
    logger.info(f"  Body: {body_str}")
    logger.info(f"  Message: {message}")
    logger.info(f"  Secret: {secret[:10]}...{secret[-10:]}")
    
    # 生成HMAC-SHA256签名
    signature = hmac.new(
        secret.encode('utf-8'),
        message.encode('utf-8'),
        hashlib.sha256
    ).hexdigest()
    
    logger.info(f"  Generated Signature: {signature}")
    
    return signature


def verify_signature(
    secret: str,
    provided_signature: str,
    method: str,
    path: str,
    timestamp: Union[int, str],
    body: Optional[Union[str, Dict[str, Any]]] = None
) -> bool:
    """
    验证HMAC签名
    
    Args:
        secret: 共享密钥
        provided_signature: 客户端提供的签名
        method: HTTP方法
        path: 请求路径
        timestamp: Unix时间戳
        body: 请求体（可选）
    
    Returns:
        签名是否有效
    """
    # 生成期望的签名
    expected_signature = generate_signature(secret, method, path, timestamp, body)
    
    # 添加调试日志
    import logging
    logger = logging.getLogger(__name__)
    if expected_signature != provided_signature:
        logger.warning(f"Signature mismatch - Expected: {expected_signature}, Provided: {provided_signature}")
    
    # 使用hmac.compare_digest进行安全比较（防止时序攻击）
    return hmac.compare_digest(expected_signature, provided_signature)


def is_timestamp_valid(timestamp: Union[int, str], max_age_seconds: int = 300) -> bool:
    """
    验证时间戳是否在有效期内（防止重放攻击）
    
    Args:
        timestamp: Unix时间戳
        max_age_seconds: 最大有效期（秒），默认5分钟
    
    Returns:
        时间戳是否有效
    """
    try:
        # 转换为整数
        ts = int(timestamp)
        current_time = int(time.time())
        
        # 检查时间戳是否在有效范围内
        # 允许一定的时钟偏差（前后都检查）
        time_diff = abs(current_time - ts)
        return time_diff <= max_age_seconds
        
    except (ValueError, TypeError):
        return False


def extract_signature_headers(headers: Dict[str, str]) -> Optional[Dict[str, str]]:
    """
    从请求头中提取签名相关的头信息
    
    Args:
        headers: HTTP请求头字典
    
    Returns:
        包含service_id, timestamp, signature的字典，如果缺少必要字段则返回None
    """
    # 检查必要的头是否存在
    required_headers = ['x-service-id', 'x-timestamp', 'x-signature']
    
    # 转换为小写进行不区分大小写的比较
    headers_lower = {k.lower(): v for k, v in headers.items()}
    
    # 检查所有必要的头是否存在
    for header in required_headers:
        if header not in headers_lower:
            return None
    
    return {
        'service_id': headers_lower['x-service-id'],
        'timestamp': headers_lower['x-timestamp'],
        'signature': headers_lower['x-signature']
    }


def create_auth_headers(
    service_id: str,
    secret: str,
    method: str,
    path: str,
    body: Optional[Union[str, Dict[str, Any]]] = None
) -> Dict[str, str]:
    """
    创建包含HMAC认证的请求头
    
    Args:
        service_id: 服务标识
        secret: 共享密钥
        method: HTTP方法
        path: 请求路径
        body: 请求体（可选）
    
    Returns:
        包含认证信息的请求头字典
    """
    timestamp = str(int(time.time()))
    signature = generate_signature(secret, method, path, timestamp, body)
    
    return {
        'X-Service-ID': service_id,
        'X-Timestamp': timestamp,
        'X-Signature': signature
    }