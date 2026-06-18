"""
Object Service Load Balancer
负载均衡选择器 - 根据不同策略选择最优的Object Service
"""

import logging
from typing import Dict, Any, Optional, List
from enum import Enum
import random
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database_manager_async import async_db_manager

logger = logging.getLogger(__name__)

class LoadBalanceStrategy(Enum):
    """负载均衡策略"""
    LEAST_STORAGE = "least_storage"  # 选择存储使用最少的
    ROUND_ROBIN = "round_robin"      # 轮询
    RANDOM = "random"                # 随机
    LEAST_OBJECTS = "least_objects"  # 选择对象数最少的
    LEAST_USERS = "least_users"      # 选择用户数最少的

class ObjectServiceLoadBalancer:
    """Object Service负载均衡器"""
    
    def __init__(self, strategy: LoadBalanceStrategy = LoadBalanceStrategy.LEAST_STORAGE):
        self.strategy = strategy
        self.round_robin_index = 0
        
    async def select_service(self, 
                            strategy: Optional[LoadBalanceStrategy] = None,
                            exclude_services: Optional[List[str]] = None) -> Optional[Dict[str, Any]]:
        """
        选择最优的Object Service
        
        Args:
            strategy: 负载均衡策略（如果不指定则使用默认策略）
            exclude_services: 要排除的服务ID列表
            
        Returns:
            选中的Object Service信息，如果没有可用服务则返回None
        """
        try:
            # 确保数据库连接池已初始化
            await async_db_manager.init_pool()
            
            # 获取所有已确认的Object Service
            all_services = await async_db_manager.get_all_registered_object_services()
            
            # 过滤出已确认且活跃的服务
            available_services = []
            for service in all_services:
                # 跳过未确认的服务
                if not service.get('confirmed', False):
                    continue
                    
                # 跳过要排除的服务
                if exclude_services and service['object_service_id'] in exclude_services:
                    continue
                    
                # 获取服务的最新报告
                report = await async_db_manager.get_object_service_report(service['object_service_id'])
                
                # 将报告数据附加到服务信息中
                service['latest_report'] = report
                available_services.append(service)
            
            if not available_services:
                logger.warning("No available Object Services found")
                return None
            
            # 使用指定的策略或默认策略
            use_strategy = strategy or self.strategy
            
            # 根据策略选择服务
            selected_service = await self._apply_strategy(use_strategy, available_services)
            
            if selected_service:
                logger.info(f"Selected Object Service: {selected_service['object_service_id']} using strategy: {use_strategy.value}")
            
            return selected_service
            
        except Exception as e:
            logger.error(f"Error selecting Object Service: {str(e)}")
            return None
    
    async def _apply_strategy(self, 
                             strategy: LoadBalanceStrategy, 
                             services: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """
        应用负载均衡策略
        
        Args:
            strategy: 负载均衡策略
            services: 可用的服务列表
            
        Returns:
            选中的服务
        """
        if not services:
            return None
            
        if strategy == LoadBalanceStrategy.LEAST_STORAGE:
            # 选择存储使用最少的
            return min(services, 
                      key=lambda s: s['latest_report']['total_size_bytes'] if s.get('latest_report') else float('inf'))
        
        elif strategy == LoadBalanceStrategy.LEAST_OBJECTS:
            # 选择对象数最少的
            return min(services,
                      key=lambda s: s['latest_report']['total_objects'] if s.get('latest_report') else float('inf'))
        
        elif strategy == LoadBalanceStrategy.LEAST_USERS:
            # 选择用户数最少的
            return min(services,
                      key=lambda s: s['latest_report']['total_users'] if s.get('latest_report') else float('inf'))
        
        elif strategy == LoadBalanceStrategy.ROUND_ROBIN:
            # 轮询选择
            selected = services[self.round_robin_index % len(services)]
            self.round_robin_index = (self.round_robin_index + 1) % len(services)
            return selected
        
        elif strategy == LoadBalanceStrategy.RANDOM:
            # 随机选择
            return random.choice(services)
        
        else:
            # 默认使用最少存储策略
            return min(services,
                      key=lambda s: s['latest_report']['total_size_bytes'] if s.get('latest_report') else float('inf'))
    
    async def get_service_stats(self) -> Dict[str, Any]:
        """
        获取所有Object Service的统计信息
        
        Returns:
            包含所有服务统计信息的字典
        """
        try:
            await async_db_manager.init_pool()
            
            all_services = await async_db_manager.get_all_registered_object_services()
            
            stats = {
                "total_services": len(all_services),
                "confirmed_services": 0,
                "total_storage_bytes": 0,
                "total_objects": 0,
                "total_users": 0,
                "services": []
            }
            
            for service in all_services:
                if service.get('confirmed', False):
                    stats["confirmed_services"] += 1
                    
                    # 获取报告
                    report = await async_db_manager.get_object_service_report(service['object_service_id'])
                    
                    if report:
                        stats["total_storage_bytes"] += report.get('total_size_bytes', 0)
                        stats["total_objects"] += report.get('total_objects', 0)
                        stats["total_users"] = max(stats["total_users"], report.get('total_users', 0))
                        
                        stats["services"].append({
                            "service_id": service['object_service_id'],
                            "service_name": service['service_name'],
                            "storage_bytes": report.get('total_size_bytes', 0),
                            "objects": report.get('total_objects', 0),
                            "users": report.get('total_users', 0),
                            "last_report": report.get('reported_at')
                        })
            
            # 计算平均值
            if stats["confirmed_services"] > 0:
                stats["avg_storage_per_service"] = stats["total_storage_bytes"] / stats["confirmed_services"]
                stats["avg_objects_per_service"] = stats["total_objects"] / stats["confirmed_services"]
            else:
                stats["avg_storage_per_service"] = 0
                stats["avg_objects_per_service"] = 0
            
            return stats
            
        except Exception as e:
            logger.error(f"Error getting service stats: {str(e)}")
            return {
                "error": str(e),
                "total_services": 0,
                "confirmed_services": 0
            }
    
    async def get_best_service_for_upload(self, file_size: int) -> Optional[Dict[str, Any]]:
        """
        根据文件大小选择最适合的Object Service
        
        Args:
            file_size: 要上传的文件大小（字节）
            
        Returns:
            最适合的服务信息
        """
        try:
            # 获取所有服务的统计信息
            stats = await self.get_service_stats()
            
            if stats.get("confirmed_services", 0) == 0:
                logger.warning("No confirmed Object Services available")
                return None
            
            # 如果有多个服务，选择存储空间最充裕的
            # 这里简单地选择存储使用最少的服务
            return await self.select_service(strategy=LoadBalanceStrategy.LEAST_STORAGE)
            
        except Exception as e:
            logger.error(f"Error selecting service for upload: {str(e)}")
            return None

# 创建全局负载均衡器实例
load_balancer = ObjectServiceLoadBalancer()