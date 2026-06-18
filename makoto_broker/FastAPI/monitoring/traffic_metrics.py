"""
Traffic Metrics Analysis Module
流量指标分析和统计模块
"""

import json
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
import sys
import os

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database_manager_async import async_db_manager

logger = logging.getLogger(__name__)


class TrafficMetricsAnalyzer:
    """
    Analyze and aggregate traffic metrics data
    """
    
    async def get_summary_stats(self, hours: int = 24) -> Dict[str, Any]:
        """
        Get summary statistics for the specified time period
        
        Args:
            hours: Number of hours to look back (default: 24)
            
        Returns:
            Dictionary with summary statistics
        """
        try:
            cutoff_time = datetime.utcnow() - timedelta(hours=hours)
            
            async with async_db_manager.pool.acquire() as conn:
                # Overall statistics
                overall_stats = await conn.fetchrow("""
                    SELECT 
                        COUNT(*) as total_requests,
                        AVG(response_time_ms)::numeric(10,2) as avg_response_time,
                        MIN(response_time_ms)::numeric(10,2) as min_response_time,
                        MAX(response_time_ms)::numeric(10,2) as max_response_time,
                        PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY response_time_ms)::numeric(10,2) as median_response_time,
                        PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY response_time_ms)::numeric(10,2) as p95_response_time,
                        PERCENTILE_CONT(0.99) WITHIN GROUP (ORDER BY response_time_ms)::numeric(10,2) as p99_response_time,
                        AVG(request_size_bytes)::bigint as avg_request_size,
                        AVG(response_size_bytes)::bigint as avg_response_size,
                        SUM(request_size_bytes)::bigint as total_request_bytes,
                        SUM(response_size_bytes)::bigint as total_response_bytes
                    FROM request_metrics
                    WHERE requested_at >= $1
                """, cutoff_time)
                
                # Status code distribution
                status_distribution = await conn.fetch("""
                    SELECT 
                        status_code,
                        COUNT(*) as count
                    FROM request_metrics
                    WHERE requested_at >= $1
                    GROUP BY status_code
                    ORDER BY count DESC
                """, cutoff_time)
                
                # Top endpoints
                top_endpoints = await conn.fetch("""
                    SELECT 
                        path,
                        method,
                        COUNT(*) as request_count,
                        AVG(response_time_ms)::numeric(10,2) as avg_response_time,
                        MAX(response_time_ms)::numeric(10,2) as max_response_time
                    FROM request_metrics
                    WHERE requested_at >= $1
                    GROUP BY path, method
                    ORDER BY request_count DESC
                    LIMIT 20
                """, cutoff_time)
                
                # Error rate
                error_stats = await conn.fetchrow("""
                    SELECT 
                        COUNT(CASE WHEN status_code >= 400 THEN 1 END) as error_count,
                        COUNT(CASE WHEN status_code >= 500 THEN 1 END) as server_error_count
                    FROM request_metrics
                    WHERE requested_at >= $1
                """, cutoff_time)
                
                # User activity
                user_activity = await conn.fetch("""
                    SELECT 
                        user_id,
                        COUNT(*) as request_count,
                        COUNT(DISTINCT path) as unique_endpoints
                    FROM request_metrics
                    WHERE requested_at >= $1 AND user_id IS NOT NULL
                    GROUP BY user_id
                    ORDER BY request_count DESC
                    LIMIT 10
                """, cutoff_time)
                
                # Agent activity
                agent_activity = await conn.fetch("""
                    SELECT 
                        agent_id,
                        COUNT(*) as request_count,
                        AVG(response_time_ms)::numeric(10,2) as avg_response_time
                    FROM request_metrics
                    WHERE requested_at >= $1 AND agent_id IS NOT NULL
                    GROUP BY agent_id
                    ORDER BY request_count DESC
                    LIMIT 10
                """, cutoff_time)
                
                # Calculate rates
                total_requests = overall_stats['total_requests'] or 0
                error_rate = (error_stats['error_count'] / total_requests * 100) if total_requests > 0 else 0
                server_error_rate = (error_stats['server_error_count'] / total_requests * 100) if total_requests > 0 else 0
                
                return {
                    "time_period": {
                        "hours": hours,
                        "from": cutoff_time.isoformat(),
                        "to": datetime.utcnow().isoformat()
                    },
                    "overall": {
                        "total_requests": total_requests,
                        "avg_response_time_ms": float(overall_stats['avg_response_time'] or 0),
                        "min_response_time_ms": float(overall_stats['min_response_time'] or 0),
                        "max_response_time_ms": float(overall_stats['max_response_time'] or 0),
                        "median_response_time_ms": float(overall_stats['median_response_time'] or 0),
                        "p95_response_time_ms": float(overall_stats['p95_response_time'] or 0),
                        "p99_response_time_ms": float(overall_stats['p99_response_time'] or 0),
                        "avg_request_size_bytes": overall_stats['avg_request_size'] or 0,
                        "avg_response_size_bytes": overall_stats['avg_response_size'] or 0,
                        "total_request_bytes": overall_stats['total_request_bytes'] or 0,
                        "total_response_bytes": overall_stats['total_response_bytes'] or 0,
                        "error_rate_percent": round(error_rate, 2),
                        "server_error_rate_percent": round(server_error_rate, 2)
                    },
                    "status_distribution": [
                        {"status_code": row['status_code'], "count": row['count']} 
                        for row in status_distribution
                    ],
                    "top_endpoints": [
                        {
                            "path": row['path'],
                            "method": row['method'],
                            "request_count": row['request_count'],
                            "avg_response_time_ms": float(row['avg_response_time']),
                            "max_response_time_ms": float(row['max_response_time'])
                        }
                        for row in top_endpoints
                    ],
                    "top_users": [
                        {
                            "user_id": row['user_id'],
                            "request_count": row['request_count'],
                            "unique_endpoints": row['unique_endpoints']
                        }
                        for row in user_activity
                    ],
                    "top_agents": [
                        {
                            "agent_id": row['agent_id'],
                            "request_count": row['request_count'],
                            "avg_response_time_ms": float(row['avg_response_time'])
                        }
                        for row in agent_activity
                    ]
                }
                
        except Exception as e:
            logger.error(f"Error getting summary stats: {str(e)}")
            raise
            
    async def get_realtime_metrics(self, minutes: int = 5) -> List[Dict[str, Any]]:
        """
        Get real-time metrics for the last N minutes
        
        Args:
            minutes: Number of minutes to look back (default: 5)
            
        Returns:
            List of recent request metrics
        """
        try:
            cutoff_time = datetime.utcnow() - timedelta(minutes=minutes)
            
            async with async_db_manager.pool.acquire() as conn:
                metrics = await conn.fetch("""
                    SELECT 
                        request_id,
                        method,
                        path,
                        status_code,
                        response_time_ms,
                        request_size_bytes,
                        response_size_bytes,
                        user_id,
                        agent_id,
                        auth_type,
                        client_ip,
                        error_type,
                        requested_at
                    FROM request_metrics
                    WHERE requested_at >= $1
                    ORDER BY requested_at DESC
                    LIMIT 100
                """, cutoff_time)
                
                return [
                    {
                        "request_id": str(row['request_id']),
                        "method": row['method'],
                        "path": row['path'],
                        "status_code": row['status_code'],
                        "response_time_ms": float(row['response_time_ms']),
                        "request_size_bytes": row['request_size_bytes'],
                        "response_size_bytes": row['response_size_bytes'],
                        "user_id": row['user_id'],
                        "agent_id": row['agent_id'],
                        "auth_type": row['auth_type'],
                        "client_ip": str(row['client_ip']) if row['client_ip'] else None,
                        "error_type": row['error_type'],
                        "requested_at": row['requested_at'].isoformat()
                    }
                    for row in metrics
                ]
                
        except Exception as e:
            logger.error(f"Error getting realtime metrics: {str(e)}")
            raise
            
    async def get_endpoint_analysis(self, path: str, method: str = None, hours: int = 24) -> Dict[str, Any]:
        """
        Get detailed analysis for a specific endpoint
        
        Args:
            path: The endpoint path
            method: HTTP method (optional)
            hours: Number of hours to analyze
            
        Returns:
            Detailed endpoint analysis
        """
        try:
            cutoff_time = datetime.utcnow() - timedelta(hours=hours)
            
            async with async_db_manager.pool.acquire() as conn:
                # Build query based on whether method is specified
                if method:
                    where_clause = "WHERE path = $1 AND method = $2 AND requested_at >= $3"
                    params = [path, method, cutoff_time]
                else:
                    where_clause = "WHERE path = $1 AND requested_at >= $2"
                    params = [path, cutoff_time]
                    
                # Get endpoint statistics
                stats = await conn.fetchrow(f"""
                    SELECT 
                        COUNT(*) as total_requests,
                        AVG(response_time_ms)::numeric(10,2) as avg_response_time,
                        MIN(response_time_ms)::numeric(10,2) as min_response_time,
                        MAX(response_time_ms)::numeric(10,2) as max_response_time,
                        PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY response_time_ms)::numeric(10,2) as median_response_time,
                        PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY response_time_ms)::numeric(10,2) as p95_response_time,
                        COUNT(CASE WHEN status_code >= 400 THEN 1 END) as error_count,
                        COUNT(CASE WHEN status_code >= 500 THEN 1 END) as server_error_count
                    FROM request_metrics
                    {where_clause}
                """, *params)
                
                # Get hourly distribution
                hourly = await conn.fetch(f"""
                    SELECT 
                        DATE_TRUNC('hour', requested_at) as hour,
                        COUNT(*) as request_count,
                        AVG(response_time_ms)::numeric(10,2) as avg_response_time
                    FROM request_metrics
                    {where_clause}
                    GROUP BY hour
                    ORDER BY hour
                """, *params)
                
                # Get status code distribution
                status_dist = await conn.fetch(f"""
                    SELECT 
                        status_code,
                        COUNT(*) as count
                    FROM request_metrics
                    {where_clause}
                    GROUP BY status_code
                    ORDER BY count DESC
                """, *params)
                
                # Get error details if any
                errors = []
                if stats['error_count'] > 0:
                    error_details = await conn.fetch(f"""
                        SELECT 
                            error_type,
                            error_message,
                            COUNT(*) as count
                        FROM request_metrics
                        {where_clause} AND error_type IS NOT NULL
                        GROUP BY error_type, error_message
                        ORDER BY count DESC
                        LIMIT 10
                    """, *params)
                    
                    errors = [
                        {
                            "error_type": row['error_type'],
                            "error_message": row['error_message'],
                            "count": row['count']
                        }
                        for row in error_details
                    ]
                
                total_requests = stats['total_requests'] or 0
                error_rate = (stats['error_count'] / total_requests * 100) if total_requests > 0 else 0
                
                return {
                    "endpoint": {
                        "path": path,
                        "method": method
                    },
                    "time_period": {
                        "hours": hours,
                        "from": cutoff_time.isoformat(),
                        "to": datetime.utcnow().isoformat()
                    },
                    "statistics": {
                        "total_requests": total_requests,
                        "avg_response_time_ms": float(stats['avg_response_time'] or 0),
                        "min_response_time_ms": float(stats['min_response_time'] or 0),
                        "max_response_time_ms": float(stats['max_response_time'] or 0),
                        "median_response_time_ms": float(stats['median_response_time'] or 0),
                        "p95_response_time_ms": float(stats['p95_response_time'] or 0),
                        "error_count": stats['error_count'],
                        "error_rate_percent": round(error_rate, 2)
                    },
                    "hourly_distribution": [
                        {
                            "hour": row['hour'].isoformat(),
                            "request_count": row['request_count'],
                            "avg_response_time_ms": float(row['avg_response_time'])
                        }
                        for row in hourly
                    ],
                    "status_distribution": [
                        {"status_code": row['status_code'], "count": row['count']}
                        for row in status_dist
                    ],
                    "errors": errors
                }
                
        except Exception as e:
            logger.error(f"Error getting endpoint analysis: {str(e)}")
            raise
            
    async def get_slow_queries(self, threshold_ms: float = 1000, limit: int = 20) -> List[Dict[str, Any]]:
        """
        Get the slowest queries
        
        Args:
            threshold_ms: Minimum response time threshold in milliseconds
            limit: Maximum number of results
            
        Returns:
            List of slow queries
        """
        try:
            async with async_db_manager.pool.acquire() as conn:
                slow_queries = await conn.fetch("""
                    SELECT 
                        request_id,
                        method,
                        path,
                        response_time_ms,
                        status_code,
                        user_id,
                        agent_id,
                        requested_at
                    FROM request_metrics
                    WHERE response_time_ms >= $1
                    ORDER BY response_time_ms DESC
                    LIMIT $2
                """, threshold_ms, limit)
                
                return [
                    {
                        "request_id": str(row['request_id']),
                        "method": row['method'],
                        "path": row['path'],
                        "response_time_ms": float(row['response_time_ms']),
                        "status_code": row['status_code'],
                        "user_id": row['user_id'],
                        "agent_id": row['agent_id'],
                        "requested_at": row['requested_at'].isoformat()
                    }
                    for row in slow_queries
                ]
                
        except Exception as e:
            logger.error(f"Error getting slow queries: {str(e)}")
            raise


# Global instance
metrics_analyzer = TrafficMetricsAnalyzer()