#!/usr/bin/env python3
"""
Broker Registration Client
处理与Broker的HTTP通信，包括容器注册、确认和报告
"""

import os
import json
import logging
import time
import hmac
import hashlib
from typing import Dict, Any, Optional, Tuple
from datetime import datetime
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# 配置日志
logger = logging.getLogger(__name__)

class BrokerClient:
    """
    Broker注册客户端
    负责与Broker服务器的所有HTTP通信
    """
    
    def __init__(self, 
                 broker_url: str = None,
                 container_id: str = None,
                 container_ip: str = None,
                 container_port: int = None,
                 container_name: str = None,
                 container_description: str = None,
                 ecs_id: str = None,
                 timeout: int = 10,
                 max_retries: int = 3):
        """
        初始化Broker客户端
        
        Args:
            broker_url: Broker服务器URL
            container_id: 容器唯一标识
            container_ip: 容器IP地址
            container_port: 容器端口
            container_name: 容器名称
            container_description: 容器描述
            ecs_id: ECS实例ID
            timeout: 请求超时时间(秒)
            max_retries: 最大重试次数
        """
        # 从环境变量获取配置，如果参数未提供
        self.broker_url = broker_url or os.getenv('CONTAINER_BROKER_URL', 'http://localhost:8080')
        self.container_id = container_id or os.getenv('CONTAINER_ID', 'memory-container-1')
        self.container_ip = container_ip or os.getenv('CONTAINER_IP', '0.0.0.0')
        self.container_port = container_port or int(os.getenv('CONTAINER_PORT', '8000'))
        self.container_name = container_name or os.getenv('CONTAINER_NAME', 'Memory Container Instance 1')
        self.container_description = container_description or os.getenv('CONTAINER_DESCRIPTION', 'Memory Management Container Instance')
        self.ecs_id = ecs_id or os.getenv('ECS_ID', 'ECS-Instance-1')
        self.timeout = timeout
        self.max_retries = max_retries
        
        # HMAC认证配置
        self.service_secret = os.getenv('CONTAINER_SERVICE_SECRET', '')
        self.enable_hmac = os.getenv('ENABLE_HMAC_AUTH', 'false').lower() == 'true'
        
        if self.enable_hmac and not self.service_secret:
            logger.warning("HMAC authentication is enabled but CONTAINER_SERVICE_SECRET is not set!")
        
        # 配置HTTP会话
        self.session = requests.Session()
        
        # 配置重试策略
        try:
            # 尝试使用新的参数名（urllib3 >= 1.26.0）
            retry_strategy = Retry(
                total=max_retries,
                status_forcelist=[429, 500, 502, 503, 504],
                allowed_methods=["HEAD", "GET", "OPTIONS", "POST"],
                backoff_factor=1
            )
        except TypeError:
            # 回退到旧的参数名（urllib3 < 1.26.0）
            retry_strategy = Retry(
                total=max_retries,
                status_forcelist=[429, 500, 502, 503, 504],
                method_whitelist=["HEAD", "GET", "OPTIONS", "POST"],
                backoff_factor=1
            )
        
        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)
        
        # 设置默认请求头
        self.session.headers.update({
            'Content-Type': 'application/json',
            'User-Agent': f'MemoryContainer/{self.container_id}',
        })
        
        logger.info(f"BrokerClient initialized: {self.container_id} -> {self.broker_url}")
        if self.enable_hmac:
            logger.info("HMAC authentication is enabled")
    
    def _generate_hmac_signature(self, method: str, path: str, timestamp: str, body: Optional[str] = None) -> str:
        """
        生成HMAC-SHA256签名

        Args:
            method: HTTP方法
            path: 请求路径
            timestamp: Unix时间戳字符串
            body: 请求体（已序列化的JSON字符串）

        Returns:
            十六进制格式的签名
        """
        # body现在已经是字符串，直接使用
        body_str = body if body else ""

        # 构造待签名的消息
        message = f"{method.upper()}|{path}|{timestamp}|{body_str}"

        # 调试日志
        logger.info(f"[CONTAINER] HMAC Generation Debug:")
        logger.info(f"  Method: {method.upper()}")
        logger.info(f"  Path: {path}")
        logger.info(f"  Timestamp: {timestamp}")
        logger.info(f"  Body: {body_str}")
        logger.info(f"  Message: {message}")
        logger.info(f"  Secret: {self.service_secret[:10]}...{self.service_secret[-10:]}")

        # 生成HMAC-SHA256签名
        signature = hmac.new(
            self.service_secret.encode('utf-8'),
            message.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()

        logger.info(f"  Generated Signature: {signature}")

        return signature
    
    def _add_hmac_headers(self, method: str, path: str, headers: Dict[str, str], body: Optional[str] = None) -> Dict[str, str]:
        """
        添加HMAC认证头

        Args:
            method: HTTP方法
            path: 请求路径
            headers: 现有的请求头
            body: 请求体（已序列化的JSON字符串）

        Returns:
            包含HMAC认证头的请求头字典
        """
        if not self.enable_hmac:
            return headers

        # 生成时间戳
        timestamp = str(int(time.time()))

        # 生成签名（使用字符串形式的body）
        signature = self._generate_hmac_signature(method, path, timestamp, body)

        # 添加认证头
        headers.update({
            'X-Service-ID': self.container_id,  # 使用具体的容器ID
            'X-Timestamp': timestamp,
            'X-Signature': signature
        })

        return headers
    
    def _make_request(self, method: str, endpoint: str, data: Dict[str, Any] = None) -> Tuple[bool, Optional[Dict[str, Any]], str]:
        """
        发送HTTP请求到Broker

        Args:
            method: HTTP方法 ('GET', 'POST', etc.)
            endpoint: 端点路径
            data: 请求数据

        Returns:
            Tuple[success, response_data, error_message]
        """
        url = f"{self.broker_url.rstrip('/')}/{endpoint.lstrip('/')}"

        # 从URL中提取路径部分（用于HMAC签名）
        from urllib.parse import urlparse
        parsed_url = urlparse(url)
        path = parsed_url.path

        # 预先序列化JSON以确保一致性（关键修复）
        json_body = None
        if data and method in ['POST', 'PUT', 'PATCH']:
            json_body = json.dumps(data, sort_keys=True, separators=(',', ':'))
            logger.debug(f"Pre-serialized JSON body: {json_body[:200]}..." if len(json_body) > 200 else f"Pre-serialized JSON body: {json_body}")

        # 准备请求头（使用序列化后的字符串生成HMAC）
        headers = dict(self.session.headers)
        headers = self._add_hmac_headers(method, path, headers, json_body)

        try:
            logger.debug(f"Making {method} request to: {url}")

            if json_body:
                # 使用预序列化的JSON字符串，确保与HMAC签名一致
                response = self.session.request(
                    method=method,
                    url=url,
                    data=json_body,  # 使用data而不是json参数
                    headers=headers,
                    timeout=self.timeout
                )
            else:
                # GET请求或无数据的请求
                response = self.session.request(
                    method=method,
                    url=url,
                    headers=headers,
                    timeout=self.timeout
                )

            # 检查响应状态
            if response.status_code == 200:
                try:
                    response_data = response.json()
                    logger.debug(f"Request successful: {response_data}")
                    return True, response_data, ""
                except json.JSONDecodeError:
                    logger.warning(f"Invalid JSON response: {response.text}")
                    return False, None, f"Invalid JSON response: {response.text}"
            else:
                error_msg = f"HTTP {response.status_code}: {response.text}"
                logger.error(f"Request failed: {error_msg}")
                return False, None, error_msg

        except requests.exceptions.ConnectionError as e:
            error_msg = f"Connection error: {str(e)}"
            logger.error(error_msg)
            return False, None, error_msg
        except requests.exceptions.Timeout as e:
            error_msg = f"Request timeout: {str(e)}"
            logger.error(error_msg)
            return False, None, error_msg
        except Exception as e:
            error_msg = f"Unexpected error: {str(e)}"
            logger.error(error_msg)
            return False, None, error_msg
    
    def register_container(self) -> Tuple[bool, Optional[Dict[str, Any]], str]:
        """
        向Broker注册容器
        自动处理重复注册的情况
        
        Returns:
            Tuple[success, response_data, error_message]
        """
        registration_data = {
            "container_id": self.container_id,
            "internal_ip": self.container_ip,
            "port": self.container_port,
            "container_name": self.container_name,
            "container_description": self.container_description,
            "ecs_id": self.ecs_id,
            "timestamp": datetime.now().isoformat()
        }
        
        logger.info(f"Registering container {self.container_id} with broker...")
        
        success, response_data, error_msg = self._make_request(
            method="POST",
            endpoint="/register",
            data=registration_data
        )
        
        if success:
            message = response_data.get('message', 'Unknown')
            logger.info(f"Container registration successful: {message}")
            
            # 检查是否是重复注册
            if 'already registered' in message.lower():
                logger.warning(f"Container {self.container_id} was already registered")
            elif 'registered successfully' in message.lower():
                logger.info(f"Container {self.container_id} newly registered")
        else:
            logger.error(f"Container registration failed: {error_msg}")
        
        return success, response_data, error_msg
    
    def confirm_registration(self) -> Tuple[bool, Optional[Dict[str, Any]], str]:
        """
        确认容器注册
        
        Returns:
            Tuple[success, response_data, error_message]
        """
        logger.info(f"Confirming registration for container {self.container_id}...")
        
        # container_id作为查询参数，不是JSON数据
        success, response_data, error_msg = self._make_request(
            method="POST",
            endpoint=f"/registration_confirmation?container_id={self.container_id}",
            data=None
        )
        
        if success:
            logger.info(f"Registration confirmation successful: {response_data.get('message', 'Unknown')}")
        else:
            logger.error(f"Registration confirmation failed: {error_msg}")
        
        return success, response_data, error_msg
    
    def report_token_usage(self, usage_data: Dict[str, Any]) -> Tuple[bool, Optional[Dict[str, Any]], str]:
        """
        报告LLM token使用情况

        Args:
            usage_data: Token使用数据，必须包含完整的TokenUsageReport字段：
                - task_id: 任务ID
                - worker_id: 工作节点ID（已包含container_id信息）
                - provider: 提供商
                - model: 模型名称
                - input_tokens: 输入token数
                - output_tokens: 输出token数
                - success: 是否成功
                - key_used: 使用的API密钥（已脱敏）
                - user_id: 用户ID
                - request_type: 请求类型
                - response_time_ms: 响应时间
                - error_message: 错误信息（可选）
                - metadata: 元数据（可选）

        Returns:
            Tuple[success, response_data, error_message]
        """
        # 不要添加额外字段，直接使用传入的数据
        # usage_data 应该已经包含了所有必要的字段

        # 确保 error_message 字段存在（broker要求）
        if 'error_message' not in usage_data:
            usage_data['error_message'] = None

        logger.debug(f"Reporting token usage for model {usage_data.get('model')}: "
                    f"{usage_data.get('input_tokens', 0)} input, {usage_data.get('output_tokens', 0)} output tokens")

        success, response_data, error_msg = self._make_request(
            method="POST",
            endpoint="/report/token-usage",
            data=usage_data  # 直接使用原始数据，不添加额外字段
        )

        if success:
            logger.debug(f"Token usage reported successfully")
        else:
            logger.warning(f"Failed to report token usage: {error_msg}")

        return success, response_data, error_msg

    def send_report(self, uptime_seconds: int, user_count: int, database_stats: Dict[str, Any]) -> Tuple[bool, Optional[Dict[str, Any]], str]:
        """
        发送容器状态报告

        Args:
            uptime_seconds: 运行时间(秒)
            user_count: 用户数量
            database_stats: 数据库统计信息

        Returns:
            Tuple[success, response_data, error_message]
        """
        report_data = {
            "container_id": self.container_id,
            "uptime_seconds": uptime_seconds,
            "user_count": user_count,
            "database_stats": database_stats,
            "timestamp": datetime.now().isoformat()
        }

        logger.debug(f"Sending report for container {self.container_id}...")

        success, response_data, error_msg = self._make_request(
            method="POST",
            endpoint="/report",
            data=report_data
        )

        if success:
            logger.debug(f"Report sent successfully: {response_data.get('message', 'Unknown')}")
        else:
            logger.error(f"Report sending failed: {error_msg}")

        return success, response_data, error_msg
    
    def get_container_status(self) -> Tuple[bool, Optional[Dict[str, Any]], str]:
        """
        获取容器状态信息
        
        Returns:
            Tuple[success, response_data, error_message]
        """
        logger.debug(f"Getting status for container {self.container_id}...")
        
        success, response_data, error_msg = self._make_request(
            method="GET",
            endpoint=f"/containers/{self.container_id}/status"
        )
        
        if success:
            logger.debug(f"Container status retrieved successfully")
        else:
            logger.error(f"Failed to get container status: {error_msg}")
        
        return success, response_data, error_msg
    
    def get_all_containers_status(self) -> Tuple[bool, Optional[Dict[str, Any]], str]:
        """
        获取所有容器状态信息
        
        Returns:
            Tuple[success, response_data, error_message]
        """
        logger.debug("Getting all containers status...")
        
        success, response_data, error_msg = self._make_request(
            method="GET",
            endpoint="/containers/status"
        )
        
        if success:
            logger.debug("All containers status retrieved successfully")
        else:
            logger.error(f"Failed to get containers status: {error_msg}")
        
        return success, response_data, error_msg
    
    def check_registration_status(self) -> Tuple[bool, bool, Optional[Dict[str, Any]], str]:
        """
        检查容器注册状态
        
        Returns:
            Tuple[success, is_registered, registration_data, error_message]
        """
        logger.debug(f"Checking registration status for container {self.container_id}...")
        
        success, response_data, error_msg = self.get_container_status()
        
        if success:
            is_registered = response_data.get('registration') is not None
            is_confirmed = response_data.get('is_confirmed', False) if is_registered else False
            
            if is_registered:
                logger.info(f"Container {self.container_id} is already registered (confirmed: {is_confirmed})")
            else:
                logger.info(f"Container {self.container_id} is not registered")
            
            return True, is_registered, response_data, ""
        else:
            # 404错误表示容器未注册
            if "404" in error_msg:
                logger.info(f"Container {self.container_id} is not registered (404 response)")
                return True, False, None, ""
            else:
                logger.error(f"Failed to check registration status: {error_msg}")
                return False, False, None, error_msg
    
    def perform_intelligent_registration(self) -> Tuple[bool, str]:
        """
        执行智能注册流程
        先检查现有状态，然后决定是否需要注册或重新注册
        
        Returns:
            Tuple[success, message]
        """
        logger.info(f"Starting intelligent registration for container {self.container_id}...")
        
        # 步骤1: 检查现有注册状态
        status_success, is_registered, reg_data, status_error = self.check_registration_status()
        
        if not status_success:
            logger.warning(f"Cannot check registration status, proceeding with registration: {status_error}")
        
        # 步骤2: 根据状态决定操作
        if status_success and is_registered:
            # 容器已注册，检查是否已确认
            is_confirmed = reg_data.get('is_confirmed', False) if reg_data else False
            
            if is_confirmed:
                logger.info(f"Container {self.container_id} is already fully registered and confirmed")
                return True, "Container already fully registered"
            else:
                logger.info(f"Container {self.container_id} is registered but not confirmed, confirming now...")
                # 只需要确认注册
                conf_success, conf_data, conf_error = self.confirm_registration()
                if conf_success:
                    return True, "Re-registration confirmation completed"
                else:
                    return False, f"Re-registration confirmation failed: {conf_error}"
        else:
            # 容器未注册或状态检查失败，执行完整注册
            return self.perform_full_registration()
    
    def perform_full_registration(self) -> Tuple[bool, str]:
        """
        执行完整的注册流程（注册 + 确认）
        
        Returns:
            Tuple[success, message]
        """
        logger.info(f"Starting full registration for container {self.container_id}...")
        
        # 步骤1: 注册容器
        reg_success, reg_data, reg_error = self.register_container()
        if not reg_success:
            return False, f"Registration failed: {reg_error}"
        
        # 步骤2: 确认注册
        conf_success, conf_data, conf_error = self.confirm_registration()
        if not conf_success:
            return False, f"Registration confirmation failed: {conf_error}"
        
        logger.info(f"Full registration completed successfully for container {self.container_id}")
        return True, "Full registration completed successfully"
    
    def test_connection(self) -> Tuple[bool, str]:
        """
        测试与Broker的连接
        
        Returns:
            Tuple[success, message]
        """
        logger.info(f"Testing connection to broker: {self.broker_url}")
        
        try:
            # 尝试访问broker根端点
            response = self.session.get(f"{self.broker_url}/", timeout=5)
            if response.status_code == 200:
                logger.info("Broker connection test successful")
                return True, "Broker connection successful"
            else:
                error_msg = f"Broker returned status {response.status_code}"
                logger.error(error_msg)
                return False, error_msg
        except Exception as e:
            error_msg = f"Connection test failed: {str(e)}"
            logger.error(error_msg)
            return False, error_msg
    
    def collect_container_stats(self) -> Dict[str, Any]:
        """
        收集容器统计信息
        
        Returns:
            Dict: 包含容器统计信息的字典
        """
        try:
            # 这里应该实际收集容器的统计信息
            # 目前返回模拟数据，实际实现中应该从各个服务收集真实数据
            stats = {
                "conversation_database": 0,  # 对话数据库记录数
                "vector_database": {"total_collections": 0, "total_vectors": 0},  # 向量数据库统计
                "qdrant_database": 0  # Qdrant向量数
            }
            
            # TODO: 在实际实现中，这里应该：
            # 1. 查询PostgreSQL conversation数据库获取记录数
            # 2. 查询PostgreSQL vector数据库获取记录数
            # 3. 查询Qdrant获取向量数和集合信息
            
            logger.debug(f"Collected container stats: {stats}")
            return stats
            
        except Exception as e:
            logger.error(f"Failed to collect container stats: {str(e)}")
            return {
                "conversation_database": 0,
                "vector_database": {"total_collections": 0, "total_vectors": 0},
                "qdrant_database": 0
            }
    
    def send_periodic_report(self) -> Tuple[bool, str]:
        """
        发送定期状态报告
        
        Returns:
            Tuple[success, message]
        """
        try:
            # 计算运行时间（这里简化为固定值，实际应该计算真实运行时间）
            uptime_seconds = 300  # TODO: 计算实际运行时间
            
            # 收集统计信息
            stats = self.collect_container_stats()
            
            # 假设用户数量（实际应该从数据库查询）
            user_count = 1  # TODO: 从数据库查询实际用户数
            
            # 发送报告
            success, response_data, error_msg = self.send_report(
                uptime_seconds=uptime_seconds,
                user_count=user_count,
                database_stats=stats
            )
            
            if success:
                return True, "Periodic report sent successfully"
            else:
                return False, f"Failed to send periodic report: {error_msg}"
                
        except Exception as e:
            error_msg = f"Error sending periodic report: {str(e)}"
            logger.error(error_msg)
            return False, error_msg


def create_broker_client_from_env() -> BrokerClient:
    """
    从环境变量创建BrokerClient实例
    
    Returns:
        BrokerClient: 配置好的客户端实例
    """
    return BrokerClient(
        broker_url=os.getenv('CONTAINER_BROKER_URL'),
        container_id=os.getenv('CONTAINER_ID'),
        container_ip=os.getenv('CONTAINER_IP'),
        container_port=int(os.getenv('CONTAINER_PORT', '8000')),
        container_name=os.getenv('CONTAINER_NAME'),
        container_description=os.getenv('CONTAINER_DESCRIPTION'),
        ecs_id=os.getenv('ECS_ID'),
        timeout=int(os.getenv('BROKER_REGISTRATION_TIMEOUT', '10')),
        max_retries=int(os.getenv('BROKER_REGISTRATION_RETRIES', '3'))
    )


def is_broker_registration_enabled() -> bool:
    """
    检查是否启用了Broker注册
    
    Returns:
        bool: 是否启用Broker注册
    """
    return os.getenv('BROKER_REGISTRATION_ENABLED', 'true').lower() == 'true'


def is_broker_reporting_enabled() -> bool:
    """
    检查是否启用了Broker报告
    
    Returns:
        bool: 是否启用Broker报告
    """
    return os.getenv('BROKER_REPORTING_ENABLED', 'true').lower() == 'true'


def get_broker_reporting_interval() -> int:
    """
    获取Broker报告间隔
    
    Returns:
        int: 报告间隔（秒）
    """
    return int(os.getenv('BROKER_REPORTING_INTERVAL', '60'))


if __name__ == "__main__":
    # 测试脚本
    print("🔗 Testing Broker Client...")
    
    # 创建客户端
    client = create_broker_client_from_env()
    
    # 测试连接
    success, message = client.test_connection()
    print(f"Connection test: {'✅' if success else '❌'} {message}")
    
    if success:
        # 测试智能注册流程
        reg_success, reg_message = client.perform_intelligent_registration()
        print(f"Intelligent registration: {'✅' if reg_success else '❌'} {reg_message}")
        
        if reg_success:
            # 测试发送报告
            report_success, report_message = client.send_periodic_report()
            print(f"Periodic report: {'✅' if report_success else '❌'} {report_message}")
            
            # 测试获取状态
            status_success, status_data, status_error = client.get_container_status()
            if status_success:
                print(f"Container status: ✅ Retrieved successfully")
                print(f"  - Registered: {status_data.get('registration') is not None}")
                print(f"  - Confirmed: {status_data.get('is_confirmed', False)}")
            else:
                print(f"Container status: ❌ {status_error}")
    
    print("🎉 Broker Client test completed!") 