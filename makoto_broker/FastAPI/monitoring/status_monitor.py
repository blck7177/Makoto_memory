"""
Status Monitor - Background task for monitoring active/inactive status
监控容器和Agent的活跃状态，实现双重检查机制
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List
import aiohttp
import sys
import os

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database_manager_async import async_db_manager

# Configure logging
logger = logging.getLogger(__name__)

# Configuration
REPORT_TIMEOUT_MINUTES = 5  # Time without report before health check
CHECK_INTERVAL_SECONDS = 60  # How often to run the monitor
HEALTH_CHECK_TIMEOUT = 5  # Timeout for health check requests


class StatusMonitor:
    """Monitor container and agent status with double-check mechanism"""
    
    def __init__(self):
        self.session = None
        self.running = False
        
    async def start(self):
        """Start the monitoring loop"""
        logger.info("Starting status monitor...")
        self.running = True
        self.session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=HEALTH_CHECK_TIMEOUT))
        
        try:
            while self.running:
                await self.check_all_statuses()
                await asyncio.sleep(CHECK_INTERVAL_SECONDS)
        except Exception as e:
            logger.error(f"Status monitor error: {str(e)}")
        finally:
            if self.session:
                await self.session.close()
    
    async def stop(self):
        """Stop the monitoring loop"""
        logger.info("Stopping status monitor...")
        self.running = False
    
    async def check_all_statuses(self):
        """Check all containers and agents for inactive status"""
        try:
            # Ensure database connection
            await async_db_manager.init_pool()
            
            # Check containers
            await self.check_containers()
            
            # Check agents
            await self.check_agents()
            
        except Exception as e:
            logger.error(f"Error in status check cycle: {str(e)}")
    
    async def check_containers(self):
        """Check container statuses and update inactive ones"""
        try:
            # Get all containers
            containers = await async_db_manager.get_all_registered_containers()
            threshold_time = datetime.now() - timedelta(minutes=REPORT_TIMEOUT_MINUTES)
            
            for container in containers:
                # Skip if already inactive
                if container.get('status') == 'inactive':
                    continue
                    
                # Check if last_seen is older than threshold
                last_seen = container.get('last_seen')
                if last_seen:
                    # Convert string to datetime if needed
                    if isinstance(last_seen, str):
                        last_seen = datetime.fromisoformat(last_seen.replace('Z', '+00:00'))
                    if last_seen < threshold_time:
                        # Perform health check
                        container_id = container['container_id']
                        is_healthy = await self.health_check_container(container)
                        
                        if not is_healthy:
                            # Mark as inactive
                            await self.mark_container_inactive(container_id)
                            logger.warning(f"Container {container_id} marked as inactive after failed health check")
                        else:
                            # Update last_seen if health check passed
                            await async_db_manager.update_container_last_seen(container_id)
                            logger.info(f"Container {container_id} passed health check, updated last_seen")
                        
        except Exception as e:
            logger.error(f"Error checking containers: {str(e)}")
    
    async def check_agents(self):
        """Check agent statuses and update inactive ones"""
        try:
            # Get all agents
            agents = await async_db_manager.get_all_registered_agents()
            threshold_time = datetime.now() - timedelta(minutes=REPORT_TIMEOUT_MINUTES)
            
            for agent in agents:
                # Skip if already inactive
                if agent.get('status') == 'inactive':
                    continue
                    
                # Check if last_seen is older than threshold
                last_seen = agent.get('last_seen')
                if last_seen:
                    # Convert string to datetime if needed
                    if isinstance(last_seen, str):
                        last_seen = datetime.fromisoformat(last_seen.replace('Z', '+00:00'))
                    if last_seen < threshold_time:
                        # Perform health check
                        agent_id = agent['agent_id']
                        is_healthy = await self.health_check_agent(agent)
                        
                        if not is_healthy:
                            # Mark as inactive
                            await self.mark_agent_inactive(agent_id)
                            logger.warning(f"Agent {agent_id} marked as inactive after failed health check")
                        else:
                            # Update last_seen if health check passed
                            await async_db_manager.update_agent_last_seen(agent_id)
                            logger.info(f"Agent {agent_id} passed health check, updated last_seen")
                        
        except Exception as e:
            logger.error(f"Error checking agents: {str(e)}")
    
    async def health_check_container(self, container: Dict[str, Any]) -> bool:
        """
        Perform direct health check on container
        Returns True if healthy, False otherwise
        """
        try:
            url = f"http://{container['internal_ip']}:{container['port']}/health"
            async with self.session.get(url) as response:
                return response.status == 200
        except Exception as e:
            logger.debug(f"Health check failed for container {container['container_id']}: {str(e)}")
            return False
    
    async def health_check_agent(self, agent: Dict[str, Any]) -> bool:
        """
        Perform direct health check on agent
        Returns True if healthy, False otherwise
        """
        try:
            # Agents might have a different health endpoint
            url = f"http://{agent['internal_ip']}:{agent['port']}/health"
            async with self.session.get(url) as response:
                return response.status == 200
        except Exception as e:
            logger.debug(f"Health check failed for agent {agent['agent_id']}: {str(e)}")
            return False
    
    async def mark_container_inactive(self, container_id: str):
        """Mark container as inactive in database"""
        try:
            async with async_db_manager.get_connection() as conn:
                await conn.execute(
                    "UPDATE registered_containers SET status = 'inactive' WHERE container_id = $1",
                    container_id
                )
                logger.info(f"Container {container_id} marked as inactive")
        except Exception as e:
            logger.error(f"Error marking container {container_id} as inactive: {str(e)}")
    
    async def mark_agent_inactive(self, agent_id: str):
        """Mark agent as inactive in database"""
        try:
            async with async_db_manager.get_connection() as conn:
                await conn.execute(
                    "UPDATE registered_agents SET status = 'inactive' WHERE agent_id = $1",
                    agent_id
                )
                logger.info(f"Agent {agent_id} marked as inactive")
        except Exception as e:
            logger.error(f"Error marking agent {agent_id} as inactive: {str(e)}")


# Global monitor instance
status_monitor = StatusMonitor()


async def start_monitoring():
    """Start the status monitoring background task"""
    asyncio.create_task(status_monitor.start())
    logger.info("Status monitoring task started")


if __name__ == "__main__":
    # Test the monitor
    logging.basicConfig(level=logging.INFO)
    asyncio.run(status_monitor.start())