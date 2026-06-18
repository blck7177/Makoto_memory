"""
Conversation Proxy Module
对话代理模块 - 处理向容器转发对话数据的异步HTTP请求
"""

import logging
from typing import Dict, Any, List
import aiohttp
from datetime import datetime

# 配置日志
logger = logging.getLogger(__name__)

class ConversationProxy:
    """对话数据代理类 - 处理异步HTTP转发"""
    
    def __init__(self, timeout: int = 30):
        """
        初始化代理
        
        Args:
            timeout (int): HTTP请求超时时间（秒）
        """
        self.timeout = timeout
    
    async def forward_conversation_data(self, 
                                      container_ip: str, 
                                      container_port: int,
                                      conversation_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        转发对话数据到指定容器
        
        Args:
            container_ip (str): 容器IP地址
            container_port (int): 容器端口
            conversation_data (List[Dict[str, Any]]): 对话数据列表
            
        Returns:
            Dict[str, Any]: 转发结果
        """
        try:
            # 构建目标URL
            target_url = f"http://{container_ip}:{container_port}/conversation/add"
            
            # 准备请求载荷
            payload = {
                "data": conversation_data
            }
            
            logger.info(f"🚀 Forwarding conversation data to: {target_url}")
            logger.info(f"📊 Payload contains {len(conversation_data)} conversation entries")
            
            # Log audio data presence
            if conversation_data:
                first_entry = conversation_data[0]
                has_audio = 'response_audio' in first_entry or 'user_input_audio' in first_entry
                if has_audio:
                    logger.info(f"🎵 Audio data detected in conversation")
                    if 'response_audio' in first_entry:
                        if isinstance(first_entry['response_audio'], list):
                            logger.info(f"🎵 Response audio: {len(first_entry['response_audio'])} segments")
                        else:
                            logger.info(f"🎵 Response audio: single Base64 string")
                    if 'audio_metadata' in first_entry:
                        logger.info(f"📝 Audio metadata: {first_entry['audio_metadata']}")
                
                # Log basic entry info without full audio data
                entry_info = {k: v for k, v in first_entry.items() 
                             if k not in ['response_audio', 'user_input_audio']}
                logger.info(f"🔍 First entry (without audio): {entry_info}")
            
            # 使用aiohttp发送异步HTTP请求
            timeout = aiohttp.ClientTimeout(total=self.timeout)
            
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.post(target_url, json=payload) as response:
                    # 检查响应状态
                    if response.status == 200:
                        result = await response.json()
                        logger.info(f"✅ Successfully forwarded conversation data to {container_ip}:{container_port}")
                        logger.info(f"📋 Task ID: {result.get('task_id', 'Unknown')}")
                        
                        return {
                            "success": True,
                            "status_code": response.status,
                            "response_data": result,
                            "target_url": target_url,
                            "entries_count": len(conversation_data),
                            "forwarded_at": datetime.now().isoformat()
                        }
                    else:
                        response_text = await response.text()
                        logger.error(f"❌ Failed to forward conversation data. Status: {response.status}")
                        logger.error(f"Response: {response_text}")
                        
                        return {
                            "success": False,
                            "status_code": response.status,
                            "error": response_text,
                            "target_url": target_url,
                            "entries_count": len(conversation_data),
                            "forwarded_at": datetime.now().isoformat()
                        }
                
        except aiohttp.ClientError as e:
            if isinstance(e, aiohttp.ServerTimeoutError):
                error_msg = f"Timeout while forwarding to {container_ip}:{container_port}"
                error_type = "timeout"
            elif isinstance(e, aiohttp.ClientConnectorError):
                error_msg = f"Connection error while forwarding to {container_ip}:{container_port}"
                error_type = "connection_error"
            else:
                error_msg = f"Client error while forwarding to {container_ip}:{container_port}: {str(e)}"
                error_type = "client_error"
            
            logger.error(f"🔌 {error_msg}")
            return {
                "success": False,
                "error": error_msg,
                "error_type": error_type,
                "target_url": f"http://{container_ip}:{container_port}/conversation/add",
                "entries_count": len(conversation_data),
                "forwarded_at": datetime.now().isoformat()
            }
            
        except Exception as e:
            error_msg = f"Unexpected error while forwarding to {container_ip}:{container_port}: {str(e)}"
            logger.error(f"❌ {error_msg}")
            return {
                "success": False,
                "error": error_msg,
                "error_type": "unexpected_error",
                "target_url": f"http://{container_ip}:{container_port}/conversation/add",
                "entries_count": len(conversation_data),
                "forwarded_at": datetime.now().isoformat()
            }


# 便捷函数用于简单的代理操作
async def proxy_conversation_to_container(container_ip: str, 
                                        container_port: int,
                                        conversation_data: List[Dict[str, Any]],
                                        timeout: int = 30) -> Dict[str, Any]:
    """
    便捷函数：代理对话数据到容器
    
    Args:
        container_ip (str): 容器IP地址
        container_port (int): 容器端口
        conversation_data (List[Dict[str, Any]]): 对话数据列表
        timeout (int): 请求超时时间（秒）
        
    Returns:
        Dict[str, Any]: 代理结果
    """
    proxy = ConversationProxy(timeout=timeout)
    return await proxy.forward_conversation_data(container_ip, container_port, conversation_data) 