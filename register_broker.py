#!/usr/bin/env python3
"""
Simple Broker Registration Script
在容器启动时运行，如果注册失败就退出
"""

import os
import sys
import logging
from utils.broker_client import create_broker_client_from_env, is_broker_registration_enabled

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def main():
    """主函数：简单的broker注册"""
    
    # 检查是否启用broker注册
    if not is_broker_registration_enabled():
        logger.info("✅ Broker registration is disabled, skipping...")
        return True
    
    # 检查必要的环境变量
    if not os.getenv('CONTAINER_BROKER_URL'):
        logger.error("❌ CONTAINER_BROKER_URL not configured")
        return False
    
    try:
        # 创建broker客户端
        logger.info("🔗 Starting broker registration...")
        client = create_broker_client_from_env()
        
        # 测试连接
        logger.info("🔍 Testing broker connection...")
        conn_success, conn_message = client.test_connection()
        if not conn_success:
            logger.error(f"❌ Broker connection failed: {conn_message}")
            return False
        
        logger.info("✅ Broker connection successful")
        
        # 执行注册
        logger.info("📝 Registering container...")
        reg_success, reg_message = client.perform_intelligent_registration()
        
        if reg_success:
            logger.info(f"✅ Registration successful: {reg_message}")
            return True
        else:
            logger.error(f"❌ Registration failed: {reg_message}")
            return False
            
    except Exception as e:
        logger.error(f"❌ Registration error: {str(e)}")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1) 