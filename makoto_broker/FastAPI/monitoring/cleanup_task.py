"""
Cleanup Task for Traffic Metrics
定期清理旧的流量监控数据，保持数据库性能
"""

import asyncio
import logging
from datetime import datetime, timedelta
import sys
import os

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database_manager_async import async_db_manager

logger = logging.getLogger(__name__)

# Configuration
RETENTION_DAYS = int(os.getenv("METRICS_RETENTION_DAYS", "3"))  # 默认保留3天
CLEANUP_INTERVAL_HOURS = 24  # 每24小时执行一次清理
BATCH_SIZE = 10000  # 每批删除的记录数


class MetricsCleanupTask:
    """
    Background task to cleanup old traffic metrics data
    """
    
    def __init__(self):
        self.running = False
        self.cleanup_task = None
        
    async def start(self):
        """Start the cleanup task"""
        if self.running:
            logger.warning("Cleanup task is already running")
            return
            
        self.running = True
        self.cleanup_task = asyncio.create_task(self._cleanup_loop())
        logger.info(f"Started metrics cleanup task (retention: {RETENTION_DAYS} days)")
        
    async def stop(self):
        """Stop the cleanup task"""
        self.running = False
        if self.cleanup_task:
            self.cleanup_task.cancel()
            try:
                await self.cleanup_task
            except asyncio.CancelledError:
                pass
        logger.info("Stopped metrics cleanup task")
        
    async def _cleanup_loop(self):
        """Main cleanup loop"""
        while self.running:
            try:
                # Calculate next cleanup time (2 AM local time)
                now = datetime.now()
                next_cleanup = now.replace(hour=2, minute=0, second=0, microsecond=0)
                if next_cleanup <= now:
                    next_cleanup += timedelta(days=1)
                    
                wait_seconds = (next_cleanup - now).total_seconds()
                logger.info(f"Next cleanup scheduled at {next_cleanup} ({wait_seconds/3600:.1f} hours from now)")
                
                # Wait until next cleanup time
                await asyncio.sleep(wait_seconds)
                
                if not self.running:
                    break
                    
                # Perform cleanup
                await self._cleanup_old_metrics()
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in cleanup loop: {str(e)}")
                # Wait an hour before retrying
                await asyncio.sleep(3600)
                
    async def _cleanup_old_metrics(self):
        """Clean up old metrics data"""
        try:
            cutoff_date = datetime.utcnow() - timedelta(days=RETENTION_DAYS)
            logger.info(f"Starting cleanup of metrics older than {cutoff_date}")
            
            async with async_db_manager.pool.acquire() as conn:
                # Count records to be deleted
                count_result = await conn.fetchval(
                    "SELECT COUNT(*) FROM request_metrics WHERE requested_at < $1",
                    cutoff_date
                )
                
                if count_result == 0:
                    logger.info("No old metrics to clean up")
                    return
                    
                logger.info(f"Found {count_result} metrics records to delete")
                
                # Delete in batches to avoid locking issues
                total_deleted = 0
                while total_deleted < count_result:
                    # Delete a batch
                    deleted = await conn.execute("""
                        DELETE FROM request_metrics 
                        WHERE id IN (
                            SELECT id FROM request_metrics 
                            WHERE requested_at < $1
                            LIMIT $2
                        )
                    """, cutoff_date, BATCH_SIZE)
                    
                    batch_deleted = int(deleted.split()[-1])
                    total_deleted += batch_deleted
                    
                    if batch_deleted == 0:
                        break
                        
                    logger.info(f"Deleted batch: {batch_deleted} records (total: {total_deleted}/{count_result})")
                    
                    # Small delay between batches
                    await asyncio.sleep(0.1)
                
                # Vacuum analyze the table to reclaim space
                await conn.execute("VACUUM ANALYZE request_metrics")
                
                logger.info(f"Cleanup completed: deleted {total_deleted} records")
                
                # Log cleanup statistics
                await self._log_cleanup_stats(conn, total_deleted, cutoff_date)
                
        except Exception as e:
            logger.error(f"Error during metrics cleanup: {str(e)}")
            
    async def _log_cleanup_stats(self, conn, deleted_count: int, cutoff_date: datetime):
        """Log statistics about the cleanup operation"""
        try:
            # Get current table statistics
            stats = await conn.fetchrow("""
                SELECT 
                    COUNT(*) as total_records,
                    MIN(requested_at) as oldest_record,
                    MAX(requested_at) as newest_record,
                    pg_size_pretty(pg_total_relation_size('request_metrics')) as table_size
                FROM request_metrics
            """)
            
            logger.info(f"Cleanup statistics:")
            logger.info(f"  - Records deleted: {deleted_count}")
            logger.info(f"  - Records remaining: {stats['total_records']}")
            logger.info(f"  - Oldest record: {stats['oldest_record']}")
            logger.info(f"  - Newest record: {stats['newest_record']}")
            logger.info(f"  - Table size: {stats['table_size']}")
            
        except Exception as e:
            logger.warning(f"Failed to log cleanup statistics: {str(e)}")
            
    async def manual_cleanup(self, days: int = None):
        """
        Manually trigger a cleanup
        
        Args:
            days: Number of days to retain (overrides default)
        """
        retention = days or RETENTION_DAYS
        cutoff_date = datetime.utcnow() - timedelta(days=retention)
        
        logger.info(f"Manual cleanup triggered (retention: {retention} days)")
        
        try:
            async with async_db_manager.pool.acquire() as conn:
                # Count and delete
                count = await conn.fetchval(
                    "SELECT COUNT(*) FROM request_metrics WHERE requested_at < $1",
                    cutoff_date
                )
                
                if count > 0:
                    deleted = await conn.execute(
                        "DELETE FROM request_metrics WHERE requested_at < $1",
                        cutoff_date
                    )
                    
                    deleted_count = int(deleted.split()[-1])
                    await conn.execute("VACUUM ANALYZE request_metrics")
                    
                    logger.info(f"Manual cleanup completed: deleted {deleted_count} records")
                    return deleted_count
                else:
                    logger.info("No records to clean up")
                    return 0
                    
        except Exception as e:
            logger.error(f"Error during manual cleanup: {str(e)}")
            raise


# Global instance
cleanup_task = MetricsCleanupTask()


async def start_cleanup_task():
    """Start the global cleanup task"""
    await cleanup_task.start()
    

async def stop_cleanup_task():
    """Stop the global cleanup task"""
    await cleanup_task.stop()