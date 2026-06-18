"""
Object Service Proxy Routes
处理文件上传的自动路由和负载均衡
"""

from fastapi import APIRouter, HTTPException, Request, UploadFile, File, Form
from fastapi.responses import JSONResponse
import aiohttp
from typing import Optional, Dict, Any
import logging
import uuid
from .load_balancer import load_balancer, LoadBalanceStrategy
import os

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/object", tags=["object-proxy"])

# Docker网络配置
DOCKER_HOST_INTERNAL = os.getenv("DOCKER_HOST_INTERNAL", "host.docker.internal")

@router.get("/service/select")
async def select_best_service(strategy: Optional[str] = "least_storage"):
    """
    选择最优的Object Service
    
    Args:
        strategy: 负载均衡策略 (least_storage, least_objects, least_users, round_robin, random)
    """
    try:
        # 转换策略字符串为枚举
        strategy_enum = LoadBalanceStrategy(strategy)
        
        # 选择服务
        selected_service = await load_balancer.select_service(strategy=strategy_enum)
        
        if not selected_service:
            raise HTTPException(status_code=503, detail="No available Object Service")
        
        # 构建服务URL
        internal_ip = selected_service['internal_ip']
        port = selected_service['port']
        
        # 处理localhost映射
        if internal_ip in ['localhost', '127.0.0.1', '0.0.0.0']:
            internal_ip = DOCKER_HOST_INTERNAL
        
        service_url = f"http://{internal_ip}:{port}"
        
        return {
            "success": True,
            "selected_service": {
                "service_id": selected_service['object_service_id'],
                "service_name": selected_service['service_name'],
                "service_url": service_url,
                "stats": selected_service.get('latest_report', {})
            },
            "strategy_used": strategy
        }
        
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid strategy: {strategy}")
    except Exception as e:
        logger.error(f"Error selecting service: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Service selection failed: {str(e)}")

@router.get("/service/stats")
async def get_service_statistics():
    """获取所有Object Service的统计信息"""
    try:
        stats = await load_balancer.get_service_stats()
        return {
            "success": True,
            "statistics": stats
        }
    except Exception as e:
        logger.error(f"Error getting service stats: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to get statistics: {str(e)}")

@router.post("/upload/auto/audio")
async def upload_audio_auto(
    request: Request,
    file: UploadFile = File(...),
    user_id: str = Form(...),
    object_id: str = Form(...),  # Required from client
    conversation_id: Optional[str] = Form(None),
    sentence_index: int = Form(0)
):
    """
    自动选择最优的Object Service并上传音频文件
    
    文件将被自动路由到负载最低的Object Service
    """
    try:
        # 选择最优的服务
        selected_service = await load_balancer.select_service(strategy=LoadBalanceStrategy.LEAST_STORAGE)
        
        if not selected_service:
            raise HTTPException(status_code=503, detail="No available Object Service")
        
        # 构建目标URL
        internal_ip = selected_service['internal_ip']
        port = selected_service['port']
        
        if internal_ip in ['localhost', '127.0.0.1', '0.0.0.0']:
            internal_ip = DOCKER_HOST_INTERNAL
        
        target_url = f"http://{internal_ip}:{port}/upload/audio/binary"
        
        # 准备multipart数据
        file_content = await file.read()
        
        # 使用aiohttp转发请求
        timeout = aiohttp.ClientTimeout(total=30.0)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            data = aiohttp.FormData()
            data.add_field('file', file_content, filename=file.filename, content_type=file.content_type)
            data.add_field('user_id', user_id)
            data.add_field('object_id', object_id)  # Pass through from client
            if conversation_id:
                data.add_field('conversation_id', conversation_id)
            data.add_field('sentence_index', str(sentence_index))
            
            logger.info(f"Forwarding audio upload to {selected_service['object_service_id']} at {target_url}")
            
            async with session.post(target_url, data=data) as response:
                if response.status >= 400:
                    error_text = await response.text()
                    logger.error(f"Object Service returned error {response.status}: {error_text}")
                    raise HTTPException(status_code=response.status, detail=f"Upload failed: {error_text}")
                
                result = await response.json()
                
                # 直接透传响应，不修改
                return result
                
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in auto audio upload: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")

@router.post("/upload/auto/image")
async def upload_image_auto(
    request: Request,
    file: UploadFile = File(...),
    user_id: str = Form(...),
    object_id: str = Form(...),  # Required from client
    conversation_id: Optional[str] = Form(None),
    message_index: int = Form(0),
    generate_description: bool = Form(True)
):
    """
    自动选择最优的Object Service并上传图片文件
    
    文件将被自动路由到负载最低的Object Service
    """
    try:
        # 选择最优的服务
        selected_service = await load_balancer.select_service(strategy=LoadBalanceStrategy.LEAST_STORAGE)
        
        if not selected_service:
            raise HTTPException(status_code=503, detail="No available Object Service")
        
        # 构建目标URL
        internal_ip = selected_service['internal_ip']
        port = selected_service['port']
        
        if internal_ip in ['localhost', '127.0.0.1', '0.0.0.0']:
            internal_ip = DOCKER_HOST_INTERNAL
        
        target_url = f"http://{internal_ip}:{port}/upload/image/binary"
        
        # 准备multipart数据
        file_content = await file.read()
        
        # 使用aiohttp转发请求
        timeout = aiohttp.ClientTimeout(total=60.0)  # 图片处理可能需要更长时间
        async with aiohttp.ClientSession(timeout=timeout) as session:
            data = aiohttp.FormData()
            data.add_field('file', file_content, filename=file.filename, content_type=file.content_type)
            data.add_field('user_id', user_id)
            data.add_field('object_id', object_id)  # Pass through from client
            if conversation_id:
                data.add_field('conversation_id', conversation_id)
            data.add_field('message_index', str(message_index))
            data.add_field('generate_description', str(generate_description).lower())
            
            logger.info(f"Forwarding image upload to {selected_service['object_service_id']} at {target_url}")
            
            async with session.post(target_url, data=data) as response:
                if response.status >= 400:
                    error_text = await response.text()
                    logger.error(f"Object Service returned error {response.status}: {error_text}")
                    raise HTTPException(status_code=response.status, detail=f"Upload failed: {error_text}")
                
                result = await response.json()
                
                # 直接透传响应，不修改
                return result
                
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in auto image upload: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")

@router.post("/upload/auto/file")
async def upload_file_auto(
    request: Request,
    file: UploadFile = File(...),
    user_id: str = Form(...),
    object_id: str = Form(...),  # Required from client
    object_type: str = Form(...),
    conversation_id: Optional[str] = Form(None),
    strategy: Optional[str] = Form("least_storage")
):
    """
    自动选择最优的Object Service并上传文件
    
    Args:
        file: 要上传的文件
        user_id: 用户ID (必需)
        object_id: 对象ID (必需)
        object_type: 对象类型 (audio, images, state)
        conversation_id: 会话ID (可选)
        strategy: 负载均衡策略
    """
    try:
        # 转换策略
        strategy_enum = LoadBalanceStrategy(strategy)
        
        # 选择最优的服务
        selected_service = await load_balancer.select_service(strategy=strategy_enum)
        
        if not selected_service:
            raise HTTPException(status_code=503, detail="No available Object Service")
        
        # 构建目标URL
        internal_ip = selected_service['internal_ip']
        port = selected_service['port']
        
        if internal_ip in ['localhost', '127.0.0.1', '0.0.0.0']:
            internal_ip = DOCKER_HOST_INTERNAL
        
        target_url = f"http://{internal_ip}:{port}/upload/file/binary"
        
        # 准备multipart数据
        file_content = await file.read()
        
        # 使用aiohttp转发请求
        timeout = aiohttp.ClientTimeout(total=30.0)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            data = aiohttp.FormData()
            data.add_field('file', file_content, filename=file.filename, content_type=file.content_type)
            data.add_field('user_id', user_id)
            data.add_field('object_id', object_id)  # Pass through from client
            data.add_field('object_type', object_type)
            if conversation_id:
                data.add_field('conversation_id', conversation_id)
            
            logger.info(f"Forwarding file upload to {selected_service['object_service_id']} at {target_url}")
            
            async with session.post(target_url, data=data) as response:
                if response.status >= 400:
                    error_text = await response.text()
                    logger.error(f"Object Service returned error {response.status}: {error_text}")
                    raise HTTPException(status_code=response.status, detail=f"Upload failed: {error_text}")
                
                result = await response.json()
                
                # 添加服务信息到响应
                result['routed_to'] = {
                    'service_id': selected_service['object_service_id'],
                    'service_name': selected_service['service_name'],
                    'strategy_used': strategy
                }
                
                return result
                
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid strategy: {strategy}")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in auto file upload: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")