"""
Admin routes with HMAC authentication
All sensitive monitor endpoints are protected here
"""

from fastapi import APIRouter, HTTPException, Request, Depends, Query, Body
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
from decimal import Decimal
import logging
import os
import json
import aiohttp
from datetime import datetime

from database_manager_async import async_db_manager
from auth_related.auth_manager import AuthManager
from monitoring.traffic_metrics import metrics_analyzer
from monitoring.cleanup_task import cleanup_task

# Import models for monitoring endpoints
from profile_related.profile_models import ProfileRequest, ProfileResponse
from entity_search_related.entity_search_models import EntitySearchRequest, EntitySearchResponse
from provider_related.provider_models import (
    ProviderDashboardResponse, ProviderDashboardData, DashboardSummary,
    ProviderDetailedStatus, TimeSeriesMetrics, RealtimeStats,
    ResourceSummary, HealthOverview, ContainerPerformance,
    ProviderStatus, ContainerState, ContainerMetrics, ContainerResources,
    ContainerStatus, ProviderMetrics, ProviderResources, ProviderCapabilities, ProviderModels
)

# Define models for agent memory query
class AgentQueryRequest(BaseModel):
    query: str
    user_id: str

# Configure logging
logger = logging.getLogger(__name__)

# Docker network configuration
DOCKER_HOST_INTERNAL = os.getenv("DOCKER_HOST_INTERNAL", "host.docker.internal")

def get_agent_url(internal_ip: str, port: int) -> str:
    """
    Build agent URL with proper address mapping for Docker environments.
    
    Maps localhost/127.0.0.1/0.0.0.0 to appropriate addresses based on environment.
    """
    # Check if broker is running in Docker
    is_docker = os.path.exists('/.dockerenv')
    
    # Remap problematic addresses
    if internal_ip in ['localhost', '127.0.0.1', '0.0.0.0']:
        if is_docker:
            # In Docker, use host.docker.internal to reach host machine
            remapped_ip = DOCKER_HOST_INTERNAL
            logger.info(f"Remapping {internal_ip} -> {remapped_ip} (Docker environment)")
        else:
            # Outside Docker, use localhost
            remapped_ip = 'localhost'
            logger.info(f"Remapping {internal_ip} -> {remapped_ip} (Host environment)")
    else:
        # Use the IP as-is for other addresses
        remapped_ip = internal_ip
    
    url = f"http://{remapped_ip}:{port}"
    logger.debug(f"Agent URL: {url} (original: {internal_ip}:{port})")
    return url

# Create admin router
router = APIRouter(
    prefix="/admin",
    tags=["Admin"],
)

# ================== Frontend Management Endpoints ==================

@router.get("/frontend/containers", response_model=List[Dict[str, Any]])
async def get_all_containers(request: Request):
    """
    Get all registered containers.
    Protected admin endpoint for monitoring.
    """
    try:
        admin_user = request.state.admin_user  # Set by middleware
        logger.info(f"Admin {admin_user} fetching all registered containers")
        
        await async_db_manager.init_pool()
        containers = await async_db_manager.get_all_registered_containers()
        
        logger.info(f"Admin {admin_user} retrieved {len(containers)} containers")
        return containers
    except Exception as e:
        logger.error(f"Error fetching registered containers: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error while fetching containers")


@router.get("/frontend/object-services", response_model=List[Dict[str, Any]])
async def get_all_object_services(request: Request):
    """
    Get all registered object services.
    Protected admin endpoint for monitoring.
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} fetching all registered object services")

        await async_db_manager.init_pool()
        object_services = await async_db_manager.get_all_registered_object_services()

        logger.info(f"Admin {admin_user} retrieved {len(object_services)} object services")
        return object_services
    except Exception as e:
        logger.error(f"Error fetching registered object services: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error while fetching object services")


@router.get("/frontend/providers", response_model=List[Dict[str, Any]])
async def get_all_providers(request: Request):
    """
    Get all registered provider services.
    Protected admin endpoint for monitoring.
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} fetching all registered providers")

        await async_db_manager.init_pool()
        providers = await async_db_manager.list_all_providers()

        logger.info(f"Admin {admin_user} retrieved {len(providers)} providers")
        return providers
    except Exception as e:
        logger.error(f"Error fetching registered providers: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error while fetching providers")


@router.get("/frontend/providers/summary", response_model=Dict[str, Any])
async def get_providers_summary(request: Request):
    """
    Get providers summary statistics.
    Protected admin endpoint for monitoring.
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} fetching providers summary")

        await async_db_manager.init_pool()
        providers = await async_db_manager.list_all_providers()

        # Calculate summary statistics
        total_count = len(providers)
        active_count = sum(1 for p in providers if p.get("status") == "active")
        confirmed_count = sum(1 for p in providers if p.get("confirmed"))

        # Collect all supported models
        all_tts_models = set()
        all_embedding_models = set()

        for provider in providers:
            if provider.get("models"):
                if "tts" in provider["models"]:
                    all_tts_models.update(provider["models"]["tts"])
                if "embedding" in provider["models"]:
                    all_embedding_models.update(provider["models"]["embedding"])

        summary = {
            "total_registered": total_count,
            "active_providers": active_count,
            "confirmed_providers": confirmed_count,
            "inactive_providers": total_count - active_count,
            "available_tts_models": list(all_tts_models),
            "available_embedding_models": list(all_embedding_models),
            "providers": providers
        }

        logger.info(f"Admin {admin_user} retrieved providers summary: {total_count} total, {active_count} active")
        return summary
    except Exception as e:
        logger.error(f"Error fetching providers summary: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error while fetching providers summary")


# ================== Provider Monitoring Dashboard Endpoints ==================

@router.get("/providers/dashboard")
async def get_providers_dashboard(request: Request) -> ProviderDashboardResponse:
    """
    Get comprehensive dashboard data for all providers.
    Includes health scores, metrics, and alerts.
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} fetching providers dashboard")

        await async_db_manager.init_pool()

        # Get dashboard data for all providers
        providers_data = await async_db_manager.get_provider_dashboard_data()

        # Transform raw data to model
        dashboard_providers = []
        for provider in providers_data:
            # Parse capabilities and models
            capabilities = ProviderCapabilities(
                **(json.loads(provider.get('capabilities', '{}')) if provider.get('capabilities') else {})
            )
            models = ProviderModels(
                **(json.loads(provider.get('models', '{}')) if provider.get('models') else {})
            )

            # Build metrics with cumulative data (safely handle types)
            provider_metrics = provider.get('metrics', {})
            # Safely convert values, handling Decimal, int, float, and None
            def safe_float(val, default=0.0):
                if val is None:
                    return default
                if isinstance(val, Decimal):
                    return float(val)
                return float(val)

            def safe_int(val, default=0):
                if val is None:
                    return default
                if isinstance(val, Decimal):
                    return int(val)
                return int(val)

            cumulative_requests = safe_int(provider_metrics.get('cumulative_total_requests', 0))
            cumulative_errors = safe_int(provider_metrics.get('cumulative_total_errors', 0))

            metrics = ProviderMetrics(
                total_requests=safe_int(provider_metrics.get('total_requests', 0)),  # Recent requests
                total_errors=safe_int(provider_metrics.get('total_errors', 0)),  # Recent errors
                cumulative_total_requests=cumulative_requests,  # All-time total
                cumulative_total_errors=cumulative_errors,  # All-time errors
                success_rate=1.0 - (float(cumulative_errors) / max(float(cumulative_requests), 1)) if cumulative_requests > 0 else 1.0,
                avg_latency=safe_float(provider_metrics.get('avg_latency', 0)),
                all_time_avg_latency=safe_float(provider_metrics.get('all_time_avg_latency', 0)),
                p95_latency=safe_float(provider_metrics.get('p95_latency', 0)),
                p99_latency=safe_float(provider_metrics.get('p99_latency', 0))
            )

            # Build resources
            resources = ProviderResources(
                avg_cpu_percent=safe_float(provider_metrics.get('avg_cpu', 0)),
                avg_memory_mb=safe_float(provider_metrics.get('avg_memory', 0))
            )

            # Determine status
            if provider.get('status') == 'active':
                status = ProviderStatus.ACTIVE
            elif provider.get('status') == 'inactive':
                status = ProviderStatus.INACTIVE
            else:
                status = ProviderStatus.OFFLINE

            dashboard_provider = ProviderDashboardData(
                provider_id=provider['provider_id'],
                provider_name=provider['provider_name'],
                description=provider.get('provider_description'),
                internal_ip=provider['internal_ip'],
                port=provider['port'],
                status=status,
                health_score=provider.get('health_score', 0),
                capabilities=capabilities,
                models=models,
                container_count=provider.get('container_count', 0),
                active_containers=provider.get('active_containers', 0),
                containers=[],  # Will be populated separately if needed
                metrics=metrics,
                resources=resources,
                alerts=provider.get('alerts', []),
                registered_at=provider['registered_at'],
                last_seen=provider['last_seen'],
                confirmed=provider.get('confirmed', False)
            )
            dashboard_providers.append(dashboard_provider)

        # Calculate summary
        total_providers = len(dashboard_providers)
        active_providers = sum(1 for p in dashboard_providers if p.status == ProviderStatus.ACTIVE)
        offline_providers = sum(1 for p in dashboard_providers if p.status == ProviderStatus.OFFLINE)
        unhealthy_providers = sum(1 for p in dashboard_providers if p.health_score < 70)

        total_containers = sum(p.container_count for p in dashboard_providers)
        active_containers = sum(p.active_containers for p in dashboard_providers)

        total_requests_24h = sum(p.metrics.total_requests for p in dashboard_providers)
        total_errors_24h = sum(p.metrics.total_errors for p in dashboard_providers)
        avg_success_rate = 1.0 - (total_errors_24h / max(total_requests_24h, 1)) if total_requests_24h > 0 else 1.0
        avg_latency_ms = sum(p.metrics.avg_latency for p in dashboard_providers) / max(len(dashboard_providers), 1)

        # Determine system health
        if active_providers >= total_providers * 0.9 and avg_success_rate >= 0.95:
            system_health = "healthy"
        elif active_providers >= total_providers * 0.7 and avg_success_rate >= 0.9:
            system_health = "degraded"
        else:
            system_health = "critical"

        summary = DashboardSummary(
            total_providers=total_providers,
            active_providers=active_providers,
            offline_providers=offline_providers,
            unhealthy_providers=unhealthy_providers,
            total_containers=total_containers,
            active_containers=active_containers,
            system_health=system_health,
            total_requests_24h=total_requests_24h,
            total_errors_24h=total_errors_24h,
            avg_success_rate=avg_success_rate,
            avg_latency_ms=avg_latency_ms
        )

        logger.info(f"Admin {admin_user} retrieved dashboard for {total_providers} providers")

        return ProviderDashboardResponse(
            providers=dashboard_providers,
            summary=summary
        )

    except Exception as e:
        logger.error(f"Error fetching providers dashboard: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error while fetching providers dashboard")


@router.get("/providers/{provider_id}/detailed-status")
async def get_provider_detailed_status(provider_id: str, request: Request) -> ProviderDetailedStatus:
    """
    Get detailed status for a specific provider including containers and trends.
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} fetching detailed status for provider {provider_id}")

        await async_db_manager.init_pool()

        # Get detailed status
        detailed_data = await async_db_manager.get_provider_detailed_status(provider_id)

        if not detailed_data:
            raise HTTPException(status_code=404, detail=f"Provider {provider_id} not found")

        provider_info = detailed_data['provider']

        # Build provider dashboard data
        capabilities = ProviderCapabilities(
            **(json.loads(provider_info.get('capabilities', '{}')) if provider_info.get('capabilities') else {})
        )
        models = ProviderModels(
            **(json.loads(provider_info.get('models', '{}')) if provider_info.get('models') else {})
        )

        # Build containers list
        containers = []
        for container in detailed_data.get('containers', []):
            container_metrics = ContainerMetrics(
                request_count=container.get('total_requests', 0),
                error_count=container.get('total_errors', 0),
                success_rate=1.0 - (container.get('total_errors', 0) / max(container.get('total_requests', 1), 1)),
                avg_latency=container.get('latency_avg', 0),
                p95_latency=container.get('latency_p95', 0),
                p99_latency=container.get('latency_p99', 0)
            )

            container_resources = ContainerResources(
                cpu_percent=container.get('cpu_percent', 0),
                memory_mb=container.get('memory_mb', 0),
                gpu_percent=container.get('gpu_percent'),
                gpu_memory_mb=container.get('gpu_memory_mb')
            )

            container_status = ContainerStatus(
                container_id=container['container_id'],
                container_type=container.get('container_type', ''),
                container_name=container.get('container_name'),
                model_name=container.get('model_name'),
                status=ContainerState(container.get('state', 'idle')) if container.get('state') else ContainerState.IDLE,
                metrics=container_metrics,
                resources=container_resources,
                queue_size=container.get('queue_size', 0),
                active_requests=container.get('active_requests', 0),
                capacity=container.get('capacity', 0),
                last_seen=container.get('last_seen', datetime.now())
            )
            containers.append(container_status)

        # Aggregate metrics from all containers
        cumulative_total_requests = sum(c.metrics.request_count for c in containers)
        cumulative_total_errors = sum(c.metrics.error_count for c in containers)

        # Calculate aggregated latency (weighted average by request count)
        total_latency_weighted = sum(c.metrics.avg_latency * c.metrics.request_count for c in containers if c.metrics.request_count > 0)
        all_time_avg_latency = total_latency_weighted / cumulative_total_requests if cumulative_total_requests > 0 else 0.0

        # Success rate across all containers
        overall_success_rate = 1.0 - (cumulative_total_errors / cumulative_total_requests) if cumulative_total_requests > 0 else 1.0

        # Build aggregated provider metrics
        provider_metrics = ProviderMetrics(
            total_requests=cumulative_total_requests,  # For now, same as cumulative
            total_errors=cumulative_total_errors,
            cumulative_total_requests=cumulative_total_requests,
            cumulative_total_errors=cumulative_total_errors,
            success_rate=overall_success_rate,
            avg_latency=all_time_avg_latency,
            all_time_avg_latency=all_time_avg_latency,
            p95_latency=0.0,  # Could calculate from container p95s
            p99_latency=0.0,  # Could calculate from container p99s
            requests_per_second=0.0,  # Would need time-series data
            errors_per_second=0.0  # Would need time-series data
        )

        # Aggregate resources from all containers
        total_cpu = sum(c.resources.cpu_percent for c in containers)
        total_memory = sum(c.resources.memory_mb for c in containers)
        avg_cpu = total_cpu / len(containers) if containers else 0.0
        avg_memory = total_memory / len(containers) if containers else 0.0

        provider_resources = ProviderResources(
            total_cpu_percent=total_cpu,
            total_memory_mb=total_memory,
            avg_cpu_percent=avg_cpu,
            avg_memory_mb=avg_memory,
            total_gpu_percent=None,  # Could aggregate if available
            total_gpu_memory_mb=None
        )

        # Build provider dashboard data
        provider_dashboard = ProviderDashboardData(
            provider_id=provider_info['provider_id'],
            provider_name=provider_info['provider_name'],
            description=provider_info.get('provider_description'),
            internal_ip=provider_info['internal_ip'],
            port=provider_info['port'],
            status=ProviderStatus(provider_info.get('status', 'unknown')),
            health_score=0,  # Will be calculated
            capabilities=capabilities,
            models=models,
            container_count=len(containers),
            active_containers=sum(1 for c in containers if c.status != ContainerState.OFFLINE),
            containers=containers,
            metrics=provider_metrics,
            resources=provider_resources,
            alerts=[],
            registered_at=provider_info['registered_at'],
            last_seen=provider_info['last_seen'],
            confirmed=provider_info.get('confirmed', False)
        )

        # Build detailed status response
        detailed_status = ProviderDetailedStatus(
            provider=provider_dashboard,
            recent_activity=[],  # Could be populated from logs
            performance_trend=detailed_data.get('performance_trend', 'stable'),
            uptime_percentage=95.0,  # Could be calculated from historical data
            mttr=15.0,  # Mean time to recovery - could be calculated
            mtbf=168.0,  # Mean time between failures - could be calculated
            recommendations=[]
        )

        logger.info(f"Admin {admin_user} retrieved detailed status for provider {provider_id}")
        return detailed_status

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching provider detailed status: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error while fetching provider detailed status")


@router.get("/providers/health-overview")
async def get_providers_health_overview(request: Request) -> HealthOverview:
    """
    Get system-wide health overview for all providers.
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} fetching providers health overview")

        await async_db_manager.init_pool()

        # Get health overview
        health_data = await async_db_manager.get_system_health_overview()

        # Build response
        health_overview = HealthOverview(
            overall_health=health_data.get('overall_health', 'unknown'),
            health_score=85.0,  # Could be calculated more precisely
            active_alerts=0,  # Could be fetched from alerts table
            critical_alerts=0,
            warning_alerts=0,
            providers_health={},  # Could be populated per provider
            recommendations=[]
        )

        logger.info(f"Admin {admin_user} retrieved health overview")
        return health_overview

    except Exception as e:
        logger.error(f"Error fetching health overview: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error while fetching health overview")


@router.get("/providers/containers/all")
async def get_all_containers_performance(request: Request) -> List[ContainerPerformance]:
    """
    Get performance data for all containers across all providers.
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} fetching all containers performance")

        await async_db_manager.init_pool()

        # Get all containers with performance
        containers_data = await async_db_manager.get_all_containers_with_performance()

        # Transform to performance models
        container_performances = []
        for idx, container in enumerate(containers_data):
            metrics = ContainerMetrics(
                request_count=container.get('request_count', 0),
                error_count=container.get('error_count', 0),
                success_rate=container.get('success_rate', 1.0),
                avg_latency=container.get('latency_avg', 0),
                p95_latency=container.get('latency_p95', 0),
                p99_latency=0  # Not in current data
            )

            # Calculate performance score
            performance_score = container.get('success_rate', 1.0) * 100
            if container.get('latency_avg', 0) > 500:
                performance_score -= 20
            elif container.get('latency_avg', 0) > 200:
                performance_score -= 10

            performance = ContainerPerformance(
                container_id=container['container_id'],
                provider_id=container['provider_id'],
                container_type=container.get('container_type', ''),
                performance_score=max(0, performance_score),
                metrics=metrics,
                rank=idx + 1
            )
            container_performances.append(performance)

        logger.info(f"Admin {admin_user} retrieved performance for {len(container_performances)} containers")
        return container_performances

    except Exception as e:
        logger.error(f"Error fetching containers performance: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error while fetching containers performance")


@router.get("/providers/metrics/timeseries")
async def get_provider_timeseries_metrics(
    provider_id: str,
    metric_name: str = Query(..., description="Metric name: requests, errors, latency, cpu, memory"),
    time_range: str = Query("1h", description="Time range: 1h, 6h, 24h, 7d"),
    interval: str = Query("5m", description="Interval: 1m, 5m, 1h, 1d"),
    request: Request = None
) -> TimeSeriesMetrics:
    """
    Get time-series metrics for a specific provider.
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} fetching timeseries metrics for provider {provider_id}")

        await async_db_manager.init_pool()

        # Get timeseries data
        data_points = await async_db_manager.get_provider_timeseries_metrics(
            provider_id, metric_name, time_range, interval
        )

        # Transform to model
        from provider_related.provider_models import TimeSeriesDataPoint

        points = []
        for point in data_points:
            try:
                # Handle potential None values and ensure timestamp is datetime
                timestamp_val = point.get('timestamp')
                value_val = point.get('value', 0)

                # Convert float to proper value if needed
                if value_val is None:
                    value_val = 0.0
                else:
                    value_val = float(value_val)

                points.append(TimeSeriesDataPoint(
                    timestamp=timestamp_val if timestamp_val else datetime.now(),
                    value=value_val,
                    container_id=point.get('container_id')
                ))
            except Exception as e:
                logger.warning(f"Skipping invalid data point: {e}")
                continue

        timeseries = TimeSeriesMetrics(
            provider_id=provider_id,
            metric_name=metric_name,
            time_range=time_range,
            interval=interval,
            data_points=points,
            aggregation="avg"
        )

        logger.info(f"Admin {admin_user} retrieved {len(points)} data points for {metric_name}")
        return timeseries

    except Exception as e:
        logger.error(f"Error fetching timeseries metrics: {e}", exc_info=True)
        logger.error(f"Request params - provider_id: {provider_id}, metric: {metric_name}, range: {time_range}, interval: {interval}")
        raise HTTPException(status_code=500, detail=f"Internal server error while fetching timeseries metrics: {str(e)}")


@router.get("/providers/realtime/stats")
async def get_realtime_statistics(request: Request) -> RealtimeStats:
    """
    Get real-time statistics for the provider system.
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} fetching realtime statistics")

        await async_db_manager.init_pool()

        # Get realtime stats
        stats_data = await async_db_manager.get_realtime_statistics()

        # Build response
        realtime_stats = RealtimeStats(
            timestamp=datetime.now(),
            requests_per_second=stats_data.get('requests_per_second', 0),
            errors_per_second=stats_data.get('errors_per_second', 0),
            avg_latency_ms=stats_data.get('avg_latency_ms', 0),
            active_requests=stats_data.get('active_requests', 0),
            queued_requests=stats_data.get('queued_requests', 0),
            active_providers=stats_data.get('active_providers', 0),
            active_containers=stats_data.get('active_containers', 0),
            trending=stats_data.get('trending', 'stable')
        )

        logger.info(f"Admin {admin_user} retrieved realtime statistics")
        return realtime_stats

    except Exception as e:
        logger.error(f"Error fetching realtime statistics: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error while fetching realtime statistics")


@router.get("/providers/resources/summary")
async def get_resource_utilization_summary(request: Request) -> ResourceSummary:
    """
    Get resource utilization summary for all providers.
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} fetching resource utilization summary")

        await async_db_manager.init_pool()

        # Get resource data
        resource_data = await async_db_manager.get_resource_utilization_summary()

        # Build response
        resource_summary = ResourceSummary(
            timestamp=datetime.now(),
            providers=resource_data.get('providers', []),
            total_cpu_cores_used=resource_data.get('total_cpu_cores_used', 0),
            total_memory_gb_used=resource_data.get('total_memory_gb_used', 0),
            total_gpu_count=0,  # Could be calculated from providers with GPU
            total_gpu_memory_gb_used=resource_data.get('total_gpu_memory_gb_used', 0),
            resource_efficiency=75.0  # Could be calculated based on utilization
        )

        logger.info(f"Admin {admin_user} retrieved resource utilization summary")
        return resource_summary

    except Exception as e:
        logger.error(f"Error fetching resource utilization: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error while fetching resource utilization")


@router.get("/frontend/object-service-reports/{object_service_id}", response_model=Dict[str, Any])
async def get_object_service_reports(object_service_id: str, request: Request):
    """
    Get recent reports for a specific object service.
    Protected admin endpoint.
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} fetching reports for object service: {object_service_id}")
        
        await async_db_manager.init_pool()
        
        service_info = await async_db_manager.get_object_service_registration(object_service_id)
        if not service_info:
            raise HTTPException(status_code=404, detail=f"Object service {object_service_id} not found")
        
        latest_report = await async_db_manager.get_object_service_report(object_service_id)
        reports = [latest_report] if latest_report else []
        
        return {
            "service": service_info,
            "reports": reports,
            "report_count": len(reports)
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching object service reports: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error while fetching object service reports")


@router.get("/frontend/database-users", response_model=Dict[str, Any])
async def get_database_users(request: Request):
    """
    Get registered databases (containers) and their assigned users.
    Protected admin endpoint for monitoring user-database mappings.
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} fetching database users information")
        
        await async_db_manager.init_pool()
        
        # Get all registered containers
        containers = await async_db_manager.get_all_registered_containers()
        
        # Get user counts per container
        user_counts = await async_db_manager.get_container_user_counts()
        
        # Get all user-container mappings
        async with async_db_manager.get_connection() as conn:
            user_mappings = await conn.fetch("""
                SELECT user_id, container_id, assigned_at 
                FROM user_container_mapping 
                ORDER BY assigned_at DESC
            """)
        
        # Get all users with their usernames
        all_users = await async_db_manager.get_all_users(limit=1000)
        user_id_to_username = {user["id"]: user["username"] for user in all_users}
        
        # Get all agents data
        agents = await async_db_manager.get_all_registered_agents()
        
        # Get all user-agent sessions
        async with async_db_manager.get_connection() as conn:
            agent_sessions = await conn.fetch("""
                SELECT session_id, user_id, agent_id, started_at, ended_at 
                FROM user_agent_sessions 
                ORDER BY started_at DESC
            """)
        
        # Organize data by container
        container_data = {}
        for container in containers:
            container_id = container["container_id"]
            container_data[container_id] = {
                "container_info": dict(container),
                "user_count": user_counts.get(container_id, 0),
                "users": []
            }
        
        # Add users to their respective containers
        for mapping in user_mappings:
            container_id = mapping["container_id"]
            if container_id in container_data:
                user_id = mapping["user_id"]
                container_data[container_id]["users"].append({
                    "user_id": user_id,
                    "username": user_id_to_username.get(user_id, "Unknown"),
                    "assigned_at": mapping["assigned_at"].isoformat() if mapping["assigned_at"] else None
                })
        
        # Convert to list format
        result = []
        for container_id, data in container_data.items():
            result.append({
                "container_id": container_id,
                "container_name": data["container_info"].get("container_name", "Unknown"),
                "status": data["container_info"].get("status", "unknown"),
                "internal_ip": data["container_info"].get("internal_ip"),
                "port": data["container_info"].get("port"),
                "registered_at": data["container_info"]["registered_at"].isoformat() if data["container_info"].get("registered_at") else None,
                "user_count": data["user_count"],
                "users": data["users"]
            })
        
        # Sort by user count (descending)
        result.sort(key=lambda x: x["user_count"], reverse=True)
        
        # Organize agent data with user sessions
        agent_user_sessions = {}
        for agent in agents:
            agent_id = agent["agent_id"]
            agent_user_sessions[agent_id] = {
                "agent_info": agent,
                "sessions": []
            }
        
        # Add sessions to agents
        for session in agent_sessions:
            agent_id = session["agent_id"]
            if agent_id in agent_user_sessions:
                user_id = session["user_id"]
                agent_user_sessions[agent_id]["sessions"].append({
                    "session_id": session["session_id"],
                    "user_id": user_id,
                    "username": user_id_to_username.get(user_id, "Unknown"),
                    "started_at": session["started_at"].isoformat() if session["started_at"] else None,
                    "ended_at": session["ended_at"].isoformat() if session["ended_at"] else None,
                    "is_active": session["ended_at"] is None
                })
        
        logger.info(f"Admin {admin_user} retrieved database users info: {len(result)} containers, {sum(c['user_count'] for c in result)} total users")
        
        return {
            "total_containers": len(result),
            "total_users": sum(c["user_count"] for c in result),
            "total_registered_users": len(all_users),
            "databases": result,
            "users": [
                {
                    "id": user["id"],
                    "username": user["username"],
                    "created_at": user["created_at"],
                    "last_seen": user["last_seen"]
                }
                for user in all_users
            ],
            "agent_sessions": agent_user_sessions
        }
        
    except Exception as e:
        logger.error(f"Error fetching database users: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Internal server error while fetching database users")


# ================== Destructive Operations ==================

@router.delete("/frontend/reset-container-mappings")
async def reset_container_mappings(confirm: str, request: Request):
    """
    Reset all user-container mappings and container registrations.
    Requires confirmation string 'RESET_CONTAINER_MAPPINGS' for safety.
    
    WARNING: This will delete all user-container mappings and container registrations!
    """
    try:
        admin_user = request.state.admin_user
        
        if confirm != "RESET_CONTAINER_MAPPINGS":
            raise HTTPException(
                status_code=400,
                detail="Confirmation required. Pass confirm='RESET_CONTAINER_MAPPINGS' to proceed."
            )
        
        logger.warning(f"ADMIN {admin_user} INITIATED CONTAINER MAPPINGS RESET")
        
        await async_db_manager.init_pool()
        
        async with async_db_manager.get_connection() as conn:
            async with conn.transaction():
                user_count = await conn.fetchval("SELECT COUNT(*) FROM user_container_mapping")
                container_count = await conn.fetchval("SELECT COUNT(*) FROM registered_containers")
                
                logger.warning(f"Admin {admin_user} deleting {user_count} user mappings and {container_count} container registrations")
                
                await conn.execute("DELETE FROM user_container_mapping")
                await conn.execute("DELETE FROM container_reports")
                await conn.execute("DELETE FROM registered_containers")
        
        logger.warning(f"ADMIN {admin_user} COMPLETED CONTAINER MAPPINGS RESET")
        
        return {
            "status": "success",
            "message": "Container mappings have been reset successfully",
            "deleted": {
                "user_mappings": user_count,
                "containers": container_count
            },
            "admin_user": admin_user,
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error resetting container mappings: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@router.delete("/frontend/reset-users")
async def reset_users(confirm: str, request: Request):
    """
    Delete all registered users from the users table.
    Requires confirmation string 'RESET_ALL_USERS' for safety.
    
    WARNING: This will delete all user records permanently!
    """
    try:
        admin_user = request.state.admin_user
        
        if confirm != "RESET_ALL_USERS":
            raise HTTPException(
                status_code=400,
                detail="Confirmation required. Pass confirm='RESET_ALL_USERS' to proceed."
            )
        
        logger.warning(f"ADMIN {admin_user} INITIATED USER RESET")
        
        await async_db_manager.init_pool()
        
        async with async_db_manager.get_connection() as conn:
            async with conn.transaction():
                user_count = await conn.fetchval("SELECT COUNT(*) FROM users")
                
                logger.warning(f"Admin {admin_user} deleting {user_count} user records")
                
                await conn.execute("DELETE FROM users")
        
        logger.warning(f"ADMIN {admin_user} COMPLETED USER RESET")
        
        return {
            "status": "success",
            "message": "All users have been deleted successfully",
            "deleted": {
                "users": user_count
            },
            "admin_user": admin_user,
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error resetting users: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@router.delete("/frontend/reset-agent-sessions")
async def reset_agent_sessions(confirm: str, request: Request):
    """
    Delete all agent sessions from the user_agent_sessions table.
    Requires confirmation string 'RESET_ALL_SESSIONS' for safety.
    
    WARNING: This will delete all session records permanently!
    """
    try:
        admin_user = request.state.admin_user
        
        if confirm != "RESET_ALL_SESSIONS":
            raise HTTPException(
                status_code=400,
                detail="Confirmation required. Pass confirm='RESET_ALL_SESSIONS' to proceed."
            )
        
        logger.warning(f"ADMIN {admin_user} INITIATED AGENT SESSIONS RESET")
        
        await async_db_manager.init_pool()
        
        async with async_db_manager.get_connection() as conn:
            async with conn.transaction():
                session_count = await conn.fetchval("SELECT COUNT(*) FROM user_agent_sessions")
                
                logger.warning(f"Admin {admin_user} deleting {session_count} agent session records")
                
                await conn.execute("DELETE FROM user_agent_sessions")
        
        logger.warning(f"ADMIN {admin_user} COMPLETED AGENT SESSIONS RESET")
        
        return {
            "status": "success",
            "message": "All agent sessions have been deleted successfully",
            "deleted": {
                "sessions": session_count
            },
            "admin_user": admin_user,
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error resetting agent sessions: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


# ================== Status and Monitoring Endpoints ==================

@router.get("/agents/status")
async def get_agents_status(request: Request):
    """Get all agents status - admin protected"""
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} fetching agents status")
    
    await async_db_manager.init_pool()
    agents = await async_db_manager.get_all_registered_agents()
    
    # Format response similar to original endpoint
    agents_dict = {}
    for agent in agents:
        agent_id = agent["agent_id"]
        agents_dict[agent_id] = {
            "registration": agent,
            "latest_report": await async_db_manager.get_agent_report(agent_id),
            "current_active_sessions": 0  # TODO: Calculate from sessions
        }
    
    return {
        "status": "success",
        "timestamp": datetime.utcnow().isoformat(),
        "summary": {
            "total_agents": len(agents),
            "confirmed_agents": sum(1 for a in agents if a.get("confirmed")),
            "active_agents": len(agents),  # TODO: Calculate based on recent reports
            "total_active_sessions": 0  # TODO: Calculate from sessions
        },
        "agents": agents_dict,
        "accessed_by": admin_user
    }


@router.get("/agents/{agent_id}/status")
async def get_agent_status(agent_id: str, request: Request):
    """Get specific agent status - admin protected"""
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} fetching status for agent {agent_id}")
    
    await async_db_manager.init_pool()
    
    registration = await async_db_manager.get_agent_registration(agent_id)
    if not registration:
        raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")
    
    latest_report = await async_db_manager.get_agent_report(agent_id)
    
    return {
        "status": "success",
        "agent_id": agent_id,
        "registration": registration,
        "latest_report": latest_report,
        "current_active_sessions": 0,  # TODO: Calculate
        "is_reporting": latest_report is not None,
        "is_confirmed": registration.get("confirmed", False),
        "accessed_by": admin_user
    }


@router.get("/agents/available")
async def get_available_agents(request: Request):
    """Get available agents for load balancing - admin protected"""
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} fetching available agents")
    
    await async_db_manager.init_pool()
    agents = await async_db_manager.get_all_registered_agents()
    
    # Filter for available agents (confirmed and active)
    available = []
    for agent in agents:
        if agent.get("confirmed") and agent.get("status") == "active":
            available.append({
                "agent_id": agent["agent_id"],
                "agent_name": agent.get("agent_name", "Unknown"),
                "agent_type": agent.get("agent_type", "Unknown"),
                "internal_ip": agent.get("internal_ip"),
                "port": agent.get("port"),
                "active_sessions": 0,  # TODO: Calculate
                "capabilities": agent.get("capabilities", {})
            })
    
    return {
        "status": "success",
        "timestamp": datetime.utcnow().isoformat(),
        "available_agents": available,
        "total_available": len(available),
        "accessed_by": admin_user
    }


@router.delete("/agents/{agent_id}")
async def delete_agent(agent_id: str, request: Request):
    """Delete an agent registration - admin protected"""
    admin_user = request.state.admin_user
    logger.warning(f"Admin {admin_user} deleting agent {agent_id}")
    
    await async_db_manager.init_pool()
    
    # Check if agent exists
    registration = await async_db_manager.get_agent_registration(agent_id)
    if not registration:
        raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")
    
    # Delete agent
    async with async_db_manager.get_connection() as conn:
        async with conn.transaction():
            # Delete reports first (foreign key)
            await conn.execute("DELETE FROM agent_reports WHERE agent_id = $1", agent_id)
            # Delete sessions
            await conn.execute("DELETE FROM user_agent_sessions WHERE agent_id = $1", agent_id)
            # Delete registration
            await conn.execute("DELETE FROM registered_agents WHERE agent_id = $1", agent_id)
    
    logger.warning(f"Admin {admin_user} successfully deleted agent {agent_id}")
    
    return {
        "status": "success",
        "message": f"Agent {agent_id} deleted successfully",
        "deleted_by": admin_user,
        "timestamp": datetime.utcnow().isoformat()
    }


# ================== Container Status Endpoints ==================

@router.get("/container/containers/status")
async def get_containers_status(request: Request):
    """Get all containers status - admin protected"""
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} fetching all containers status")
    
    await async_db_manager.init_pool()
    containers = await async_db_manager.get_all_registered_containers()
    
    return {
        "status": "success",
        "total_containers": len(containers),
        "containers": containers,
        "accessed_by": admin_user,
        "timestamp": datetime.utcnow().isoformat()
    }


@router.get("/container/containers/{container_id}/status")
async def get_container_status(container_id: str, request: Request):
    """Get specific container status - admin protected"""
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} fetching status for container {container_id}")
    
    await async_db_manager.init_pool()
    
    container = await async_db_manager.get_container_registration(container_id)
    if not container:
        raise HTTPException(status_code=404, detail=f"Container {container_id} not found")
    
    latest_report = await async_db_manager.get_container_report(container_id)
    
    return {
        "status": "success",
        "container": container,
        "latest_report": latest_report,
        "accessed_by": admin_user,
        "timestamp": datetime.utcnow().isoformat()
    }


# ================== User Management Endpoints ==================

@router.get("/users/")
async def list_users(request: Request, limit: int = 100, offset: int = 0):
    """List users with pagination - admin protected"""
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} listing users (limit={limit}, offset={offset})")
    
    await async_db_manager.init_pool()
    
    users = await async_db_manager.get_all_users(limit=limit, offset=offset)
    total_count = await async_db_manager.get_user_count()
    
    return {
        "status": "success",
        "users": users,
        "total_count": total_count,
        "limit": limit,
        "offset": offset,
        "accessed_by": admin_user,
        "timestamp": datetime.utcnow().isoformat()
    }


@router.get("/users/stats/summary")
async def get_user_stats_summary(request: Request):
    """Get user statistics summary - admin protected"""
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} fetching user statistics summary")
    
    await async_db_manager.init_pool()
    
    total_users = await async_db_manager.get_user_count()
    
    # Get users created in last 24 hours
    async with async_db_manager.get_connection() as conn:
        new_users_24h = await conn.fetchval("""
            SELECT COUNT(*) FROM users 
            WHERE created_at >= NOW() - INTERVAL '24 hours'
        """)
        
        active_users_7d = await conn.fetchval("""
            SELECT COUNT(*) FROM users 
            WHERE last_seen >= NOW() - INTERVAL '7 days'
        """)
    
    return {
        "status": "success",
        "summary": {
            "total_users": total_users,
            "new_users_24h": new_users_24h,
            "active_users_7d": active_users_7d
        },
        "accessed_by": admin_user,
        "timestamp": datetime.utcnow().isoformat()
    }


@router.get("/users/health")
async def check_users_health(request: Request):
    """Check users service health - admin protected"""
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} checking users service health")
    
    try:
        await async_db_manager.init_pool()
        # Simple health check - can we query the users table?
        count = await async_db_manager.get_user_count()
        
        return {
            "status": "healthy",
            "service": "users",
            "user_count": count,
            "checked_by": admin_user,
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error(f"Users service health check failed: {e}")
        return {
            "status": "unhealthy",
            "service": "users",
            "error": str(e),
            "checked_by": admin_user,
            "timestamp": datetime.utcnow().isoformat()
        }


# ================== Object Service Endpoints ==================

@router.get("/object-service/status")
async def get_object_services_status(request: Request):
    """Get all object services status - admin protected"""
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} fetching object services status")
    
    await async_db_manager.init_pool()
    services = await async_db_manager.get_all_registered_object_services()
    
    return {
        "status": "success",
        "total_services": len(services),
        "services": services,
        "accessed_by": admin_user,
        "timestamp": datetime.utcnow().isoformat()
    }


@router.get("/object-service/{object_service_id}/status")
async def get_object_service_status(object_service_id: str, request: Request):
    """Get specific object service status - admin protected"""
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} fetching status for object service {object_service_id}")
    
    await async_db_manager.init_pool()
    
    service = await async_db_manager.get_object_service_registration(object_service_id)
    if not service:
        raise HTTPException(status_code=404, detail=f"Object service {object_service_id} not found")
    
    latest_report = await async_db_manager.get_object_service_report(object_service_id)
    
    return {
        "status": "success",
        "service": service,
        "latest_report": latest_report,
        "accessed_by": admin_user,
        "timestamp": datetime.utcnow().isoformat()
    }


@router.get("/object-service/summary")
async def get_object_service_summary(request: Request):
    """Get object service statistics - admin protected"""
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} fetching object service summary")
    
    await async_db_manager.init_pool()
    services = await async_db_manager.get_all_registered_object_services()
    
    # Calculate summary statistics
    total_services = len(services)
    active_services = sum(1 for s in services if s.get("status") == "active")
    storage_types = {}
    for service in services:
        storage_type = service.get("storage_type", "unknown")
        storage_types[storage_type] = storage_types.get(storage_type, 0) + 1
    
    return {
        "status": "success",
        "summary": {
            "total_services": total_services,
            "active_services": active_services,
            "storage_types": storage_types
        },
        "accessed_by": admin_user,
        "timestamp": datetime.utcnow().isoformat()
    }


@router.get("/object/service/stats")
async def get_object_service_stats(request: Request):
    """Get object service statistics (alternate endpoint) - admin protected"""
    # Redirect to the summary endpoint
    return await get_object_service_summary(request)


# ================== Monitoring Endpoints ==================

@router.get("/monitoring/agents")
async def get_monitoring_agents(request: Request):
    """Get monitoring-capable agents - admin protected"""
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} fetching monitoring agents")
    
    await async_db_manager.init_pool()
    agents = await async_db_manager.get_all_registered_agents()
    
    # Filter for monitoring-capable agents
    monitoring_agents = []
    for agent in agents:
        capabilities = agent.get("capabilities", {})
        if capabilities.get("monitoring", False):
            monitoring_agents.append({
                "agent_id": agent["agent_id"],
                "agent_name": agent.get("agent_name"),
                "agent_type": agent.get("agent_type"),
                "status": agent.get("status"),
                "internal_url": f"http://{agent.get('internal_ip')}:{agent.get('port')}"
            })
    
    return {
        "agents": monitoring_agents,
        "total_count": len(monitoring_agents),
        "accessed_by": admin_user,
        "timestamp": datetime.utcnow().isoformat()
    }


# ================== Conversation Management ==================

@router.get("/conversation/containers/load")
async def get_container_load_info(request: Request):
    """Get container load balancing information - admin protected"""
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} fetching container load information")
    
    await async_db_manager.init_pool()
    
    containers = await async_db_manager.get_all_registered_containers()
    user_counts = await async_db_manager.get_container_user_counts()
    
    load_info = []
    for container in containers:
        container_id = container["container_id"]
        load_info.append({
            "container_id": container_id,
            "container_name": container.get("container_name"),
            "user_count": user_counts.get(container_id, 0),
            "status": container.get("status"),
            "internal_ip": container.get("internal_ip"),
            "port": container.get("port")
        })
    
    # Sort by user count (ascending) for load balancing
    load_info.sort(key=lambda x: x["user_count"])
    
    return {
        "containers": load_info,
        "total_containers": len(load_info),
        "total_users": sum(c["user_count"] for c in load_info),
        "accessed_by": admin_user,
        "timestamp": datetime.utcnow().isoformat()
    }


# ================== WebSocket Stats ==================

@router.get("/ws/stats")
async def get_websocket_stats(request: Request):
    """Get WebSocket connection statistics - admin protected"""
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} fetching WebSocket stats")
    
    # TODO: Implement actual WebSocket stats tracking
    return {
        "status": "success",
        "stats": {
            "active_connections": 0,
            "total_connections": 0,
            "messages_sent": 0,
            "messages_received": 0
        },
        "accessed_by": admin_user,
        "timestamp": datetime.utcnow().isoformat()
    }


@router.get("/ws/debug")
async def get_websocket_debug(request: Request):
    """Get WebSocket debug information - admin protected"""
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} fetching WebSocket debug info")
    
    # TODO: Implement actual WebSocket debug info
    return {
        "status": "success",
        "debug_info": {
            "connections": [],
            "errors": []
        },
        "accessed_by": admin_user,
        "timestamp": datetime.utcnow().isoformat()
    }


@router.get("/ws-redis/stats")
async def get_websocket_redis_stats(request: Request):
    """Get Redis-backed WebSocket statistics - admin protected"""
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} fetching Redis WebSocket stats")

    # Get actual WebSocket connection stats from the Redis manager
    from redis_connection_manager import get_redis_manager
    manager = get_redis_manager()

    # Ensure Redis is connected
    await manager.connect()

    # Get all connected clients from Redis (across all workers)
    client_keys = await manager._redis.keys(f"{manager.CLIENT_KEY}*")
    connected_clients = [key.replace(manager.CLIENT_KEY, "") for key in client_keys]

    # Get all connected agents from Redis (across all workers)
    agent_keys = await manager._redis.keys(f"{manager.AGENT_KEY}*")
    connected_agents = [key.replace(manager.AGENT_KEY, "") for key in agent_keys]

    # Get all active sessions from Redis
    session_keys = await manager._redis.keys(f"{manager.SESSION_KEY}*")
    active_sessions = [key.replace(manager.SESSION_KEY, "") for key in session_keys]

    # Get local stats for additional info
    local_stats = manager.get_connection_stats()

    # Format response to match expected structure
    # Use Redis data for counts since it includes all workers
    return {
        "worker_id": local_stats.get("worker_id", "main"),
        "local_client_connections": len(connected_clients),  # Total clients from Redis
        "local_agent_connections": len(connected_agents),    # Total agents from Redis
        "clients": connected_clients,
        "agents": connected_agents,
        "active_sessions": len(active_sessions),
        "sessions": {},  # Sessions details not included for performance
        "accessed_by": admin_user,
        "timestamp": datetime.utcnow().isoformat()
    }


@router.get("/ws-redis/debug")
async def get_websocket_redis_debug(request: Request):
    """Get Redis WebSocket debug information - admin protected"""
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} fetching Redis WebSocket debug info")
    
    # TODO: Implement actual Redis WebSocket debug info
    return {
        "status": "success",
        "debug_info": {
            "redis_status": "connected",
            "channels": [],
            "errors": []
        },
        "accessed_by": admin_user,
        "timestamp": datetime.utcnow().isoformat()
    }


# ================== Health Check ==================

@router.get("/health")
async def admin_health_check(request: Request):
    """Admin panel health check endpoint"""
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} performing health check")
    
    return {
        "status": "healthy",
        "service": "admin",
        "authenticated_user": admin_user,
        "timestamp": datetime.utcnow().isoformat()
    }


# ================== Invite Management ==================

# Request/Response Models for Invite Management
class GenerateInvitesRequest(BaseModel):
    """Generate invite codes request"""
    count: int = Field(default=5, ge=1, le=100)
    metadata: Optional[dict] = None

class InviteCodeResponse(BaseModel):
    """Invite code response"""
    code: str
    created_at: str
    created_by: str
    used_at: Optional[str] = None
    used_by_user_id: Optional[str] = None
    used_by_username: Optional[str] = None
    is_active: bool
    metadata: dict = {}

@router.post("/invites/generate")
async def generate_invite_codes(request: Request, body: GenerateInvitesRequest):
    """Generate multiple invite codes - admin protected"""
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} generating {body.count} invite codes")
    
    try:
        generated_codes = []
        
        for _ in range(body.count):
            # Generate unique invite code
            max_attempts = 10
            for attempt in range(max_attempts):
                code = AuthManager.generate_invite_code()
                
                # Check if code exists
                if not await async_db_manager.check_invite_code_exists(code):
                    # Save to database
                    success = await async_db_manager.create_invite_code(
                        code=code,
                        created_by=admin_user,  # Use actual admin user
                        metadata=body.metadata or {}
                    )
                    
                    if success:
                        generated_codes.append(code)
                        break
                
                if attempt == max_attempts - 1:
                    logger.warning(f"Failed to generate unique code after {max_attempts} attempts")
        
        return {
            "generated_count": len(generated_codes),
            "codes": generated_codes
        }
        
    except Exception as e:
        logger.error(f"Error generating invite codes: {e}")
        raise HTTPException(status_code=500, detail="Failed to generate invite codes")

@router.get("/invites")
async def list_invite_codes(
    request: Request,
    only_active: bool = Query(False, description="Only show active codes"),
    only_unused: bool = Query(False, description="Only show unused codes"),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0)
):
    """List all invite codes and their status - admin protected"""
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} listing invite codes")
    
    try:
        codes = await async_db_manager.list_invite_codes(
            only_active=only_active,
            only_unused=only_unused,
            limit=limit,
            offset=offset
        )
        
        result = []
        for code in codes:
            # Handle metadata
            metadata = code.get('metadata', {})
            if isinstance(metadata, str):
                try:
                    metadata = json.loads(metadata)
                except:
                    metadata = {}
            elif metadata is None:
                metadata = {}
                
            result.append(InviteCodeResponse(
                code=code['code'],
                created_at=code['created_at'].isoformat(),
                created_by=code['created_by'],
                used_at=code['used_at'].isoformat() if code['used_at'] else None,
                used_by_user_id=str(code['used_by_user_id']) if code['used_by_user_id'] else None,
                used_by_username=code.get('used_by_username'),
                is_active=code['is_active'],
                metadata=metadata
            ))
        
        return result
        
    except Exception as e:
        logger.error(f"Error listing invite codes: {e}")
        raise HTTPException(status_code=500, detail="Failed to list invite codes")

@router.get("/invites/stats/summary")
async def get_invite_stats(request: Request):
    """Get invite code statistics - admin protected"""
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} fetching invite stats")
    
    try:
        stats = await async_db_manager.get_invite_code_stats()
        
        return {
            "total_codes": stats['total'],
            "active_codes": stats['active'],
            "used_codes": stats['used'],
            "deactivated_codes": stats['deactivated'],
            "usage_rate": f"{(stats['used'] / stats['total'] * 100):.1f}%" if stats['total'] > 0 else "0%",
            "accessed_by": admin_user,
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error getting invite stats: {e}")
        raise HTTPException(status_code=500, detail="Failed to get invite statistics")

@router.get("/invites/{code}")
async def get_invite_code(request: Request, code: str):
    """Get specific invite code details - admin protected"""
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} fetching invite code {code}")
    
    try:
        code = code.strip().upper()
        code_data = await async_db_manager.get_invite_code(code)
        
        if not code_data:
            raise HTTPException(status_code=404, detail="Invite code not found")
        
        # Handle metadata
        metadata = code_data.get('metadata', {})
        if isinstance(metadata, str):
            try:
                metadata = json.loads(metadata)
            except:
                metadata = {}
        elif metadata is None:
            metadata = {}
        
        return InviteCodeResponse(
            code=code_data['code'],
            created_at=code_data['created_at'].isoformat(),
            created_by=code_data['created_by'],
            used_at=code_data['used_at'].isoformat() if code_data['used_at'] else None,
            used_by_user_id=str(code_data['used_by_user_id']) if code_data['used_by_user_id'] else None,
            used_by_username=code_data.get('used_by_username'),
            is_active=code_data['is_active'],
            metadata=metadata
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting invite code {code}: {e}")
        raise HTTPException(status_code=500, detail="Failed to get invite code")

@router.delete("/invites/{code}")
async def deactivate_invite_code(request: Request, code: str):
    """Deactivate a specific invite code - admin protected"""
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} deactivating invite code {code}")
    
    try:
        code = code.strip().upper()
        
        # Check if code exists
        code_data = await async_db_manager.get_invite_code(code)
        if not code_data:
            raise HTTPException(status_code=404, detail="Invite code not found")
        
        if code_data['used_at']:
            raise HTTPException(status_code=400, detail="Cannot deactivate used invite code")
        
        # Deactivate the code
        success = await async_db_manager.deactivate_invite_code(code)
        
        if success:
            return {"message": f"Invite code {code} deactivated successfully", "deactivated_by": admin_user}
        else:
            raise HTTPException(status_code=500, detail="Failed to deactivate invite code")
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deactivating invite code {code}: {e}")
        raise HTTPException(status_code=500, detail="Failed to deactivate invite code")

@router.post("/invites/{code}/activate")
async def activate_invite_code(request: Request, code: str):
    """Reactivate an invite code - admin protected"""
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} activating invite code {code}")
    
    try:
        code = code.strip().upper()
        
        # Check if code exists
        code_data = await async_db_manager.get_invite_code(code)
        if not code_data:
            raise HTTPException(status_code=404, detail="Invite code not found")
        
        if code_data['used_at']:
            raise HTTPException(status_code=400, detail="Cannot activate used invite code")
        
        # Activate the code
        success = await async_db_manager.activate_invite_code(code)
        
        if success:
            return {"message": f"Invite code {code} activated successfully", "activated_by": admin_user}
        else:
            raise HTTPException(status_code=500, detail="Failed to activate invite code")
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error activating invite code {code}: {e}")
        raise HTTPException(status_code=500, detail="Failed to activate invite code")


# ================== Profile Management (TODO: Route through containers) ==================
# Note: These endpoints need to be routed through containers
# /admin/profile/generate
# /admin/profile/retrieve


# ================== Agent Monitoring Endpoints (Graph States) ==================

@router.get("/monitoring/agents/{agent_id}/users")
async def get_agent_users(agent_id: str, request: Request):
    """
    Get users from a specific agent's graph states.
    Admin protected endpoint.
    """
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} fetching users for agent {agent_id}")
    
    try:
        # Ensure database pool is initialized
        await async_db_manager.init_pool()
        
        # Get agent info
        agent_data = await async_db_manager.get_agent_registration(agent_id)
        if not agent_data:
            raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")
        
        if not agent_data.get("confirmed"):
            raise HTTPException(status_code=400, detail=f"Agent {agent_id} not confirmed")
        
        # Build agent URL with address remapping
        agent_url = get_agent_url(agent_data['internal_ip'], agent_data['port'])
        
        # Proxy request to agent
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{agent_url}/graph-states/users",
                timeout=aiohttp.ClientTimeout(total=10)
            ) as response:
                if response.status != 200:
                    error_text = await response.text()
                    raise HTTPException(
                        status_code=response.status,
                        detail=f"Agent error: {error_text}"
                    )
                
                data = await response.json()
                # Add agent info and admin context to response
                data["agent_id"] = agent_id
                data["agent_name"] = agent_data.get("agent_name")
                data["accessed_by"] = admin_user
                data["timestamp"] = datetime.utcnow().isoformat()
                return data
                
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting users from agent {agent_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/monitoring/agents/{agent_id}/users/{user_id}/executions")
async def get_user_executions(agent_id: str, user_id: str, request: Request):
    """
    Get execution history for a user from an agent.
    Admin protected endpoint.
    """
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} fetching executions for user {user_id} from agent {agent_id}")
    
    try:
        # Ensure database pool is initialized
        await async_db_manager.init_pool()
        
        # Get agent info
        agent_data = await async_db_manager.get_agent_registration(agent_id)
        if not agent_data:
            raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")
        
        # Build agent URL with address remapping
        agent_url = get_agent_url(agent_data['internal_ip'], agent_data['port'])
        
        # Proxy request to agent
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{agent_url}/graph-states/users/{user_id}/executions",
                timeout=aiohttp.ClientTimeout(total=10)
            ) as response:
                if response.status != 200:
                    error_text = await response.text()
                    raise HTTPException(
                        status_code=response.status,
                        detail=f"Agent error: {error_text}"
                    )
                
                data = await response.json()
                # Add agent info and admin context to response
                data["agent_id"] = agent_id
                data["agent_name"] = agent_data.get("agent_name")
                data["accessed_by"] = admin_user
                data["timestamp"] = datetime.utcnow().isoformat()
                return data
                
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting executions: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/monitoring/agents/{agent_id}/users/{user_id}/executions/{execution_id}")
async def get_execution_state(agent_id: str, user_id: str, execution_id: str, request: Request):
    """
    Get specific execution state from an agent.
    Admin protected endpoint.
    """
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} fetching execution {execution_id} for user {user_id} from agent {agent_id}")
    
    try:
        # Ensure database pool is initialized
        await async_db_manager.init_pool()
        
        # Get agent info
        agent_data = await async_db_manager.get_agent_registration(agent_id)
        if not agent_data:
            raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")
        
        # Build agent URL with address remapping
        agent_url = get_agent_url(agent_data['internal_ip'], agent_data['port'])
        
        # Proxy request to agent
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{agent_url}/graph-states/users/{user_id}/executions/{execution_id}",
                timeout=aiohttp.ClientTimeout(total=10)
            ) as response:
                if response.status != 200:
                    error_text = await response.text()
                    raise HTTPException(
                        status_code=response.status,
                        detail=f"Agent error: {error_text}"
                    )
                
                data = await response.json()
                # Add agent info and admin context to response
                data["agent_id"] = agent_id
                data["agent_name"] = agent_data.get("agent_name")
                data["accessed_by"] = admin_user
                data["timestamp"] = datetime.utcnow().isoformat()
                return data
                
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting execution state: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/monitoring/agents/{agent_id}/users/{user_id}/latest")
async def get_latest_execution(agent_id: str, user_id: str, request: Request):
    """
    Get latest execution state for a user from an agent.
    Admin protected endpoint.
    """
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} fetching latest execution for user {user_id} from agent {agent_id}")
    
    try:
        # Ensure database pool is initialized
        await async_db_manager.init_pool()
        
        # Get agent info
        agent_data = await async_db_manager.get_agent_registration(agent_id)
        if not agent_data:
            raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")
        
        # Build agent URL with address remapping
        agent_url = get_agent_url(agent_data['internal_ip'], agent_data['port'])
        
        # Proxy request to agent
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{agent_url}/graph-states/users/{user_id}/latest",
                timeout=aiohttp.ClientTimeout(total=10)
            ) as response:
                if response.status != 200:
                    error_text = await response.text()
                    raise HTTPException(
                        status_code=response.status,
                        detail=f"Agent error: {error_text}"
                    )
                
                data = await response.json()
                # Add agent info and admin context to response
                data["agent_id"] = agent_id
                data["agent_name"] = agent_data.get("agent_name")
                data["accessed_by"] = admin_user
                data["timestamp"] = datetime.utcnow().isoformat()
                return data
                
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting latest execution: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/monitoring/agents/{agent_id}/storage-info")
async def get_agent_storage_info(agent_id: str, request: Request):
    """
    Get storage information from an agent.
    Admin protected endpoint.
    """
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} fetching storage info for agent {agent_id}")
    
    try:
        # Ensure database pool is initialized
        await async_db_manager.init_pool()
        
        # Get agent info
        agent_data = await async_db_manager.get_agent_registration(agent_id)
        if not agent_data:
            raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")
        
        # Build agent URL with address remapping
        agent_url = get_agent_url(agent_data['internal_ip'], agent_data['port'])
        
        # Proxy request to agent
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{agent_url}/graph-states/storage-info",
                timeout=aiohttp.ClientTimeout(total=10)
            ) as response:
                if response.status != 200:
                    error_text = await response.text()
                    raise HTTPException(
                        status_code=response.status,
                        detail=f"Agent error: {error_text}"
                    )
                
                data = await response.json()
                # Add agent info and admin context to response
                data["agent_id"] = agent_id
                data["agent_name"] = agent_data.get("agent_name")
                data["accessed_by"] = admin_user
                data["timestamp"] = datetime.utcnow().isoformat()
                return data
                
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting storage info: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ================== Container Proxy Endpoints ==================


@router.post("/profile/generate", response_model=ProfileResponse)
async def generate_user_profile(request: Request, body: ProfileRequest):
    """
    Generate user profile.
    Admin protected endpoint that proxies to container.
    """
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} generating profile for user {body.user_id}")
    
    try:
        await async_db_manager.init_pool()
        
        # Get user's container
        container_id = await async_db_manager.get_user_container(body.user_id)
        
        if not container_id:
            raise HTTPException(
                status_code=404,
                detail=f"User {body.user_id} has no container mapping"
            )
        container_info = await async_db_manager.get_container_registration(container_id)
        
        if not container_info:
            raise HTTPException(
                status_code=404,
                detail=f"Container {container_id} not found"
            )
        
        # Build container URL
        container_url = get_agent_url(container_info['internal_ip'], container_info['port'])
        
        # Forward to container
        target_url = f"{container_url}/profile/generate"
        timeout = aiohttp.ClientTimeout(total=30.0)
        
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(target_url, json=body.dict()) as response:
                data = await response.json()
                
                if response.status != 200:
                    raise HTTPException(
                        status_code=response.status,
                        detail=data.get("detail", "Container error")
                    )
                
                data["accessed_by"] = admin_user
                data["timestamp"] = datetime.utcnow().isoformat()
                return ProfileResponse(**data)
                
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error generating profile: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/profile/retrieve", response_model=ProfileResponse)
async def retrieve_user_profile(request: Request, body: ProfileRequest):
    """
    Retrieve user profile.
    Admin protected endpoint that proxies to container.
    """
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} retrieving profile for user {body.user_id}")
    
    try:
        await async_db_manager.init_pool()
        
        # Get user's container
        container_id = await async_db_manager.get_user_container(body.user_id)
        
        if not container_id:
            raise HTTPException(
                status_code=404,
                detail=f"User {body.user_id} has no container mapping"
            )
        container_info = await async_db_manager.get_container_registration(container_id)
        
        if not container_info:
            raise HTTPException(
                status_code=404,
                detail=f"Container {container_id} not found"
            )
        
        # Build container URL
        container_url = get_agent_url(container_info['internal_ip'], container_info['port'])
        
        # Forward to container
        target_url = f"{container_url}/profile/retrieve"
        timeout = aiohttp.ClientTimeout(total=10.0)
        
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(target_url, json=body.dict()) as response:
                data = await response.json()
                
                if response.status != 200:
                    raise HTTPException(
                        status_code=response.status,
                        detail=data.get("detail", "Container error")
                    )
                
                data["accessed_by"] = admin_user
                data["timestamp"] = datetime.utcnow().isoformat()
                return ProfileResponse(**data)
                
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving profile: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/search/entities", response_model=EntitySearchResponse)
async def search_entities_admin(request: Request, body: EntitySearchRequest):
    """
    Search entities in user memory.
    Admin protected endpoint that proxies to container.
    """
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} searching entities for user {body.user_id}")
    
    try:
        await async_db_manager.init_pool()
        
        # Get user's container
        container_id = await async_db_manager.get_user_container(body.user_id)
        
        if not container_id:
            raise HTTPException(
                status_code=404,
                detail=f"User {body.user_id} has no container mapping"
            )
        container_info = await async_db_manager.get_container_registration(container_id)
        
        if not container_info:
            raise HTTPException(
                status_code=404,
                detail=f"Container {container_id} not found"
            )
        
        # Build container URL
        container_url = get_agent_url(container_info['internal_ip'], container_info['port'])
        
        # Forward to container
        target_url = f"{container_url}/search/entities"
        timeout = aiohttp.ClientTimeout(total=10.0)
        
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(target_url, json=body.dict()) as response:
                data = await response.json()
                
                if response.status != 200:
                    raise HTTPException(
                        status_code=response.status,
                        detail=data.get("detail", "Container error")
                    )
                
                data["accessed_by"] = admin_user
                data["timestamp"] = datetime.utcnow().isoformat()
                return EntitySearchResponse(**data)
                
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error searching entities: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/hot-reload/pull/{user_id}")
async def pull_hot_reload_data(user_id: str, request: Request):
    """
    Pull hot reload data for a user.
    Admin protected endpoint that proxies to container.
    """
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} pulling hot reload data for user {user_id}")
    
    try:
        await async_db_manager.init_pool()
        
        # Get user's container
        container_id = await async_db_manager.get_user_container(user_id)
        
        if not container_id:
            raise HTTPException(
                status_code=404,
                detail=f"User {user_id} has no container mapping"
            )
        container_info = await async_db_manager.get_container_registration(container_id)
        
        if not container_info:
            raise HTTPException(
                status_code=404,
                detail=f"Container {container_id} not found"
            )
        
        # Build container URL
        container_url = get_agent_url(container_info['internal_ip'], container_info['port'])
        
        # Forward to container
        target_url = f"{container_url}/hot-reload/pull/{user_id}"
        timeout = aiohttp.ClientTimeout(total=10.0)
        
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(target_url) as response:
                data = await response.json()
                
                if response.status != 200:
                    raise HTTPException(
                        status_code=response.status,
                        detail=data.get("detail", "Container error")
                    )
                
                return {
                    "success": True,
                    "user_id": user_id,
                    "hot_reload_data": data,
                    "container_id": container_id,
                    "accessed_by": admin_user,
                    "timestamp": datetime.utcnow().isoformat()
                }
                
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error pulling hot reload data: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/hot-reload/status/{user_id}")
async def get_hot_reload_status(user_id: str, request: Request):
    """
    Get hot reload status for a user.
    Admin protected endpoint that proxies to container.
    """
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} checking hot reload status for user {user_id}")
    
    try:
        await async_db_manager.init_pool()
        
        # Get user's container
        container_id = await async_db_manager.get_user_container(user_id)
        
        if not container_id:
            raise HTTPException(
                status_code=404,
                detail=f"User {user_id} has no container mapping"
            )
        container_info = await async_db_manager.get_container_registration(container_id)
        
        if not container_info:
            raise HTTPException(
                status_code=404,
                detail=f"Container {container_id} not found"
            )
        
        # Build container URL
        container_url = get_agent_url(container_info['internal_ip'], container_info['port'])
        
        # Forward to container
        target_url = f"{container_url}/hot-reload/status/{user_id}"
        timeout = aiohttp.ClientTimeout(total=10.0)
        
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(target_url) as response:
                data = await response.json()
                
                if response.status != 200:
                    raise HTTPException(
                        status_code=response.status,
                        detail=data.get("detail", "Container error")
                    )
                
                # Add admin context to response
                data["accessed_by"] = admin_user
                data["timestamp"] = datetime.utcnow().isoformat()
                data["container_id"] = container_id
                return data
                
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting hot reload status: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/frontend/users/{container_id}", response_model=Dict[str, Any])
async def get_container_users(container_id: str, request: Request):
    """
    Get all users for a specific container.
    Protected admin endpoint for frontend use.
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} fetching users for container {container_id}")
        
        await async_db_manager.init_pool()
        
        # Verify container exists
        container_info = await async_db_manager.get_container_registration(container_id)
        if not container_info:
            raise HTTPException(
                status_code=404,
                detail=f"Container {container_id} not found"
            )
        
        # Build container URL
        container_url = get_agent_url(container_info['internal_ip'], container_info['port'])
        
        # Forward request to container's /database/users endpoint
        target_url = f"{container_url}/database/users"
        timeout = aiohttp.ClientTimeout(total=10.0)
        
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(target_url) as response:
                data = await response.json()
                
                if response.status != 200:
                    raise HTTPException(
                        status_code=response.status,
                        detail=data.get("detail", "Failed to fetch users from container")
                    )
                
                # Add metadata to response
                return {
                    "container_id": container_id,
                    "container_name": container_info.get('container_name', 'Unknown'),
                    "users": data.get("users", []),
                    "sources": data.get("sources", {}),
                    "total_users": data.get("total_users", 0),
                    "accessed_by": admin_user,
                    "timestamp": datetime.utcnow().isoformat()
                }
                
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching container users: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@router.get("/task-monitoring/{user_id}", response_model=Dict[str, Any])
async def get_task_monitoring_by_user(user_id: str, request: Request):
    """
    Get task monitoring data for a specific user.
    Routes to the appropriate container based on user_id.
    Protected admin endpoint.
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} fetching task monitoring for user {user_id}")
        
        await async_db_manager.init_pool()
        
        # Get user's container
        container_id = await async_db_manager.get_user_container(user_id)
        
        if not container_id:
            # If no user mapping exists, return a placeholder response
            # This allows admins to monitor any container by using a dummy user_id
            logger.info(f"No container mapping for user {user_id}, attempting direct container lookup")
            # Try to use the user_id as a container_id for admin flexibility
            container_info = await async_db_manager.get_container_registration(user_id)
            if container_info:
                container_id = user_id
            else:
                # Return empty monitoring data for unmapped users
                return {
                    "status": "success",
                    "message": "No container assigned to user",
                    "user_id": user_id,
                    "data": {
                        "summary": {
                            "timestamp": datetime.utcnow().isoformat(),
                            "total_workers": 0,
                            "active_tasks": 0,
                            "scheduled_tasks": 0,
                            "beat_tasks": 0,
                            "queued_tasks": 0,
                            "registered_tasks": 0,
                            "healthy": False,
                            "status": "no_container"
                        },
                        "active_tasks": {"workers": 0, "total_tasks": 0, "tasks": []},
                        "scheduled_tasks": {"workers": 0, "total_tasks": 0, "tasks": []},
                        "worker_stats": {"workers": 0, "stats": {}},
                        "queue_lengths": {"total_queued": 0, "queues": {}},
                        "registered_tasks": {"workers": 0, "total_unique_tasks": 0, "tasks": []}
                    }
                }
        
        container_info = await async_db_manager.get_container_registration(container_id)
        if not container_info:
            raise HTTPException(
                status_code=404,
                detail=f"Container {container_id} not found"
            )
        
        # Build container URL
        container_url = get_agent_url(container_info['internal_ip'], container_info['port'])
        
        # Forward request to container's task monitoring endpoint
        target_url = f"{container_url}/task-monitoring/"
        timeout = aiohttp.ClientTimeout(total=15.0)
        
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(target_url) as response:
                data = await response.json()
                
                if response.status != 200:
                    raise HTTPException(
                        status_code=response.status,
                        detail=data.get("detail", "Failed to fetch task monitoring data")
                    )
                
                # Wrap response with metadata
                return {
                    "status": "success",
                    "user_id": user_id,
                    "container_id": container_id,
                    "container_name": container_info.get('container_name', 'Unknown'),
                    "data": data,
                    "accessed_by": admin_user,
                    "timestamp": datetime.utcnow().isoformat()
                }
                
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching task monitoring: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@router.get("/database/info/{user_id}", response_model=Dict[str, Any])
async def get_database_info_by_user(user_id: str, request: Request):
    """
    Get database info for a specific user.
    Routes to the appropriate container based on user_id.
    Protected admin endpoint.
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} fetching database info for user {user_id}")
        
        await async_db_manager.init_pool()
        
        # Get user's container
        container_id = await async_db_manager.get_user_container(user_id)
        
        if not container_id:
            # Try using user_id as container_id for flexibility
            container_info = await async_db_manager.get_container_registration(user_id)
            if container_info:
                container_id = user_id
            else:
                return {
                    "status": "error",
                    "message": "No container assigned to user",
                    "user_id": user_id,
                    "data": {}
                }
        
        container_info = await async_db_manager.get_container_registration(container_id)
        if not container_info:
            raise HTTPException(
                status_code=404,
                detail=f"Container {container_id} not found"
            )
        
        # Build container URL
        container_url = get_agent_url(container_info['internal_ip'], container_info['port'])
        
        # Forward request to container's database info endpoint
        target_url = f"{container_url}/database/info"
        timeout = aiohttp.ClientTimeout(total=10.0)
        
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(target_url) as response:
                data = await response.json()
                
                if response.status != 200:
                    raise HTTPException(
                        status_code=response.status,
                        detail=data.get("detail", "Failed to fetch database info")
                    )
                
                return {
                    "status": "success",
                    "user_id": user_id,
                    "container_id": container_id,
                    "data": data,
                    "accessed_by": admin_user,
                    "timestamp": datetime.utcnow().isoformat()
                }
                
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching database info: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@router.get("/database/extract/{user_id}/{database_type}", response_model=Dict[str, Any])
async def extract_database_by_user(
    user_id: str,
    database_type: str,
    request: Request,
    limit: Optional[int] = Query(None),
    extract_user_id: Optional[str] = Query(None, description="User ID for extraction (for qdrant)"),
    table: Optional[str] = Query(None, description="Table name for vector database")
):
    """
    Extract database data for a specific user.
    Routes to the appropriate container based on user_id.
    Protected admin endpoint.
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} extracting {database_type} data for user {user_id}")
        
        await async_db_manager.init_pool()
        
        # Get user's container
        container_id = await async_db_manager.get_user_container(user_id)
        
        if not container_id:
            container_info = await async_db_manager.get_container_registration(user_id)
            if container_info:
                container_id = user_id
            else:
                return {
                    "status": "error",
                    "message": "No container assigned to user",
                    "user_id": user_id,
                    "data": {}
                }
        
        container_info = await async_db_manager.get_container_registration(container_id)
        if not container_info:
            raise HTTPException(
                status_code=404,
                detail=f"Container {container_id} not found"
            )
        
        # Build container URL with query params
        params = []
        if limit:
            params.append(f"limit={limit}")
        if extract_user_id:
            params.append(f"user_id={extract_user_id}")
        if table:
            params.append(f"table={table}")
        
        query_string = "&".join(params) if params else ""
        container_url = get_agent_url(container_info['internal_ip'], container_info['port'])
        target_url = f"{container_url}/database/extract/{database_type}"
        if query_string:
            target_url += f"?{query_string}"
        
        timeout = aiohttp.ClientTimeout(total=30.0)
        
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(target_url) as response:
                data = await response.json()
                
                if response.status != 200:
                    raise HTTPException(
                        status_code=response.status,
                        detail=data.get("detail", "Failed to extract database data")
                    )
                
                return {
                    "status": "success",
                    "user_id": user_id,
                    "container_id": container_id,
                    "database_type": database_type,
                    "data": data,
                    "accessed_by": admin_user,
                    "timestamp": datetime.utcnow().isoformat()
                }
                
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error extracting database data: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@router.delete("/database/clear/{user_id}/{database_type}", response_model=Dict[str, Any])
async def clear_database_by_user(
    user_id: str,
    database_type: str,
    request: Request,
    confirm: str = Query(..., description="Must be 'DELETE_ALL_DATA' to confirm"),
    force: bool = Query(False, description="Force deletion even with errors"),
    clear_user_id: Optional[str] = Query(None, description="Specific user ID to clear (for qdrant)")
):
    """
    Clear database data for a specific user.
    Routes to the appropriate container based on user_id.
    Protected admin endpoint.
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} clearing {database_type} data for user {user_id}")
        
        if confirm != "DELETE_ALL_DATA":
            raise HTTPException(
                status_code=400,
                detail="Confirmation required: confirm parameter must be 'DELETE_ALL_DATA'"
            )
        
        await async_db_manager.init_pool()
        
        # Get user's container
        container_id = await async_db_manager.get_user_container(user_id)
        
        if not container_id:
            container_info = await async_db_manager.get_container_registration(user_id)
            if container_info:
                container_id = user_id
            else:
                raise HTTPException(
                    status_code=404,
                    detail=f"No container assigned to user {user_id}"
                )
        
        container_info = await async_db_manager.get_container_registration(container_id)
        if not container_info:
            raise HTTPException(
                status_code=404,
                detail=f"Container {container_id} not found"
            )
        
        # Build container URL with query params
        params = [f"confirm={confirm}"]
        if force:
            params.append("force=true")
        if clear_user_id:
            params.append(f"user_id={clear_user_id}")
        
        query_string = "&".join(params)
        container_url = get_agent_url(container_info['internal_ip'], container_info['port'])
        target_url = f"{container_url}/database/clear/{database_type}?{query_string}"
        
        timeout = aiohttp.ClientTimeout(total=30.0)
        
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.delete(target_url) as response:
                data = await response.json()
                
                if response.status not in [200, 204]:
                    raise HTTPException(
                        status_code=response.status,
                        detail=data.get("detail", "Failed to clear database")
                    )
                
                return {
                    "status": "success",
                    "user_id": user_id,
                    "container_id": container_id,
                    "database_type": database_type,
                    "result": data,
                    "accessed_by": admin_user,
                    "timestamp": datetime.utcnow().isoformat()
                }
                
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error clearing database: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@router.get("/user-statistics/{user_id}", response_model=Dict[str, Any])
async def get_user_statistics_by_user(user_id: str, request: Request):
    """
    Get user statistics for a specific user.
    Routes to the appropriate container based on user_id.
    Protected admin endpoint.
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} fetching user statistics for user {user_id}")
        
        await async_db_manager.init_pool()
        
        # Get user's container
        container_id = await async_db_manager.get_user_container(user_id)
        
        if not container_id:
            container_info = await async_db_manager.get_container_registration(user_id)
            if container_info:
                container_id = user_id
            else:
                return {
                    "status": "error",
                    "message": "No container assigned to user",
                    "user_id": user_id,
                    "data": {}
                }
        
        container_info = await async_db_manager.get_container_registration(container_id)
        if not container_info:
            raise HTTPException(
                status_code=404,
                detail=f"Container {container_id} not found"
            )
        
        # Build container URL
        container_url = get_agent_url(container_info['internal_ip'], container_info['port'])
        
        # Forward request to container's user statistics endpoint
        target_url = f"{container_url}/user-statistics/"
        timeout = aiohttp.ClientTimeout(total=10.0)
        
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(target_url) as response:
                data = await response.json()
                
                if response.status != 200:
                    raise HTTPException(
                        status_code=response.status,
                        detail=data.get("detail", "Failed to fetch user statistics")
                    )
                
                return {
                    "status": "success",
                    "user_id": user_id,
                    "container_id": container_id,
                    "data": data,
                    "accessed_by": admin_user,
                    "timestamp": datetime.utcnow().isoformat()
                }
                
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching user statistics: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@router.get("/user-statistics/summary/{user_id}", response_model=Dict[str, Any])
async def get_user_statistics_summary_by_user(user_id: str, request: Request):
    """
    Get user statistics summary for a specific user.
    Routes to the appropriate container based on user_id.
    Protected admin endpoint.
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} fetching user statistics summary for user {user_id}")
        
        await async_db_manager.init_pool()
        
        # Get user's container
        container_id = await async_db_manager.get_user_container(user_id)
        
        if not container_id:
            container_info = await async_db_manager.get_container_registration(user_id)
            if container_info:
                container_id = user_id
            else:
                return {
                    "status": "error",
                    "message": "No container assigned to user",
                    "user_id": user_id,
                    "data": {}
                }
        
        container_info = await async_db_manager.get_container_registration(container_id)
        if not container_info:
            raise HTTPException(
                status_code=404,
                detail=f"Container {container_id} not found"
            )
        
        # Build container URL
        container_url = get_agent_url(container_info['internal_ip'], container_info['port'])
        
        # Forward request to container's user statistics summary endpoint
        target_url = f"{container_url}/user-statistics/summary"
        timeout = aiohttp.ClientTimeout(total=10.0)
        
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(target_url) as response:
                data = await response.json()
                
                if response.status != 200:
                    raise HTTPException(
                        status_code=response.status,
                        detail=data.get("detail", "Failed to fetch user statistics summary")
                    )
                
                return {
                    "status": "success",
                    "user_id": user_id,
                    "container_id": container_id,
                    "data": data,
                    "accessed_by": admin_user,
                    "timestamp": datetime.utcnow().isoformat()
                }
                
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching user statistics summary: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@router.get("/user-statistics/health/{user_id}", response_model=Dict[str, Any])
async def get_user_statistics_health_by_user(user_id: str, request: Request):
    """
    Get user statistics health for a specific user.
    Routes to the appropriate container based on user_id.
    Protected admin endpoint.
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} fetching user statistics health for user {user_id}")
        
        await async_db_manager.init_pool()
        
        # Get user's container
        container_id = await async_db_manager.get_user_container(user_id)
        
        if not container_id:
            container_info = await async_db_manager.get_container_registration(user_id)
            if container_info:
                container_id = user_id
            else:
                return {
                    "status": "error",
                    "message": "No container assigned to user",
                    "user_id": user_id,
                    "data": {}
                }
        
        container_info = await async_db_manager.get_container_registration(container_id)
        if not container_info:
            raise HTTPException(
                status_code=404,
                detail=f"Container {container_id} not found"
            )
        
        # Build container URL
        container_url = get_agent_url(container_info['internal_ip'], container_info['port'])
        
        # Forward request to container's user statistics health endpoint
        target_url = f"{container_url}/user-statistics/health"
        timeout = aiohttp.ClientTimeout(total=10.0)
        
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(target_url) as response:
                data = await response.json()
                
                if response.status != 200:
                    raise HTTPException(
                        status_code=response.status,
                        detail=data.get("detail", "Failed to fetch user statistics health")
                    )
                
                return {
                    "status": "success",
                    "user_id": user_id,
                    "container_id": container_id,
                    "data": data,
                    "accessed_by": admin_user,
                    "timestamp": datetime.utcnow().isoformat()
                }
                
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching user statistics health: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


# ============================================
# Helper function for Docker URL mapping
# ============================================

def get_container_url(container_info: Dict[str, Any]) -> str:
    """Get container URL with Docker host mapping"""
    host = container_info['internal_ip']
    # Map localhost to host.docker.internal in Docker environment
    if host in ['localhost', '127.0.0.1']:
        host = 'host.docker.internal'
    return f"http://{host}:{container_info['port']}"

# ============================================
# Logs endpoints for Memory Viz page
# ============================================

@router.get("/logs/health/{user_id}", response_model=Dict[str, Any])
async def get_logs_health_by_user(user_id: str, request: Request):
    """
    Get logs health for a specific user.
    Routes to the appropriate container based on user_id.
    Protected admin endpoint.
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} fetching logs health for user {user_id}")
        
        await async_db_manager.init_pool()
        
        # Get user's container
        container_id = await async_db_manager.get_user_container(user_id)
        
        if not container_id:
            container_info = await async_db_manager.get_container_registration(user_id)
            if container_info:
                container_id = user_id
            else:
                return {
                    "status": "error",
                    "message": "No container assigned to user",
                    "user_id": user_id,
                    "data": {}
                }
        
        container_info = await async_db_manager.get_container_registration(container_id)
        if not container_info:
            raise HTTPException(
                status_code=404,
                detail=f"Container {container_id} not found"
            )
        
        container_url = get_container_url(container_info)
        
        # Forward request to container's logs health endpoint
        target_url = f"{container_url}/logs/health"
        timeout = aiohttp.ClientTimeout(total=10.0)
        
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(target_url) as response:
                data = await response.json()
                
                if response.status != 200:
                    raise HTTPException(
                        status_code=response.status,
                        detail=data.get('detail', 'Error from container')
                    )
                
                return {
                    "status": "success",
                    "user_id": user_id,
                    "container_id": container_id,
                    "data": data
                }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching logs health: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@router.get("/logs/memory-processing", response_model=Dict[str, Any])
async def list_log_files_admin(
    request: Request,
    user_id: Optional[str] = Query(None),
    limit: Optional[int] = Query(None),
    sort: Optional[str] = Query(None)
):
    """
    List memory processing log files.
    If user_id is provided, routes to that user's container.
    Otherwise returns aggregated data from all containers.
    Protected admin endpoint.
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} listing log files")
        
        await async_db_manager.init_pool()
        
        # If user_id is provided, route to specific container
        if user_id:
            container_id = await async_db_manager.get_user_container(user_id)
            
            if not container_id:
                container_info = await async_db_manager.get_container_registration(user_id)
                if container_info:
                    container_id = user_id
                else:
                    return {
                        "status": "error",
                        "message": "No container assigned to user",
                        "user_id": user_id,
                        "data": {"files": [], "total_files": 0}
                    }
            
            container_info = await async_db_manager.get_container_registration(container_id)
            if not container_info:
                raise HTTPException(
                    status_code=404,
                    detail=f"Container {container_id} not found"
                )
            
            container_url = get_container_url(container_info)
            
            # Build query params
            params = []
            if user_id:
                params.append(f"user_id={user_id}")
            if limit:
                params.append(f"limit={limit}")
            if sort:
                params.append(f"sort={sort}")
            
            query_string = "?" + "&".join(params) if params else ""
            target_url = f"{container_url}/logs/memory-processing{query_string}"
            
            timeout = aiohttp.ClientTimeout(total=10.0)
            
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(target_url) as response:
                    data = await response.json()
                    
                    if response.status != 200:
                        raise HTTPException(
                            status_code=response.status,
                            detail=data.get('detail', 'Error from container')
                        )
                    
                    return {
                        "status": "success",
                        "user_id": user_id,
                        "container_id": container_id,
                        "data": data
                    }
        else:
            # TODO: Aggregate from all containers if needed
            return {
                "status": "success",
                "data": {"files": [], "total_files": 0}
            }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error listing log files: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@router.get("/logs/memory-processing/{user_id}", response_model=Dict[str, Any])
async def get_user_logs_admin(
    user_id: str,
    request: Request,
    session_id: Optional[str] = Query(None),
    stage: Optional[str] = Query(None),
    include_details: Optional[bool] = Query(None)
):
    """
    Get memory processing logs for a specific user.
    Routes to the appropriate container based on user_id.
    Protected admin endpoint.
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} fetching logs for user {user_id}")
        
        await async_db_manager.init_pool()
        
        # Get user's container
        container_id = await async_db_manager.get_user_container(user_id)
        
        if not container_id:
            container_info = await async_db_manager.get_container_registration(user_id)
            if container_info:
                container_id = user_id
            else:
                return {
                    "status": "error",
                    "message": "No container assigned to user",
                    "user_id": user_id,
                    "data": {}
                }
        
        container_info = await async_db_manager.get_container_registration(container_id)
        if not container_info:
            raise HTTPException(
                status_code=404,
                detail=f"Container {container_id} not found"
            )
        
        container_url = get_container_url(container_info)
        
        # Build query params
        params = []
        if session_id:
            params.append(f"session_id={session_id}")
        if stage:
            params.append(f"stage={stage}")
        if include_details is not None:
            params.append(f"include_details={str(include_details).lower()}")
        
        query_string = "?" + "&".join(params) if params else ""
        target_url = f"{container_url}/logs/memory-processing/{user_id}{query_string}"
        
        timeout = aiohttp.ClientTimeout(total=30.0)  # Longer timeout for log retrieval
        
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(target_url) as response:
                data = await response.json()
                
                if response.status != 200:
                    raise HTTPException(
                        status_code=response.status,
                        detail=data.get('detail', 'Error from container')
                    )
                
                return {
                    "status": "success",
                    "user_id": user_id,
                    "container_id": container_id,
                    "data": data
                }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching user logs: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@router.get("/logs/duplication-check/{user_id}/{session_id}", response_model=Dict[str, Any])
async def get_duplication_check_logs_admin(
    user_id: str,
    session_id: str,
    request: Request
):
    """
    Get duplication check logs for a specific user and session.
    Routes to the appropriate container based on user_id.
    Protected admin endpoint.
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} fetching duplication check logs for user {user_id}, session {session_id}")
        
        await async_db_manager.init_pool()
        
        # Get user's container
        container_id = await async_db_manager.get_user_container(user_id)
        
        if not container_id:
            container_info = await async_db_manager.get_container_registration(user_id)
            if container_info:
                container_id = user_id
            else:
                return {
                    "status": "error",
                    "message": "No container assigned to user",
                    "user_id": user_id,
                    "session_id": session_id,
                    "data": {}
                }
        
        container_info = await async_db_manager.get_container_registration(container_id)
        if not container_info:
            raise HTTPException(
                status_code=404,
                detail=f"Container {container_id} not found"
            )
        
        container_url = get_container_url(container_info)
        
        # Forward request to container's duplication check endpoint
        target_url = f"{container_url}/logs/duplication-check/{user_id}/{session_id}"
        timeout = aiohttp.ClientTimeout(total=10.0)
        
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(target_url) as response:
                data = await response.json()
                
                if response.status != 200:
                    raise HTTPException(
                        status_code=response.status,
                        detail=data.get('detail', 'Error from container')
                    )
                
                return {
                    "status": "success",
                    "user_id": user_id,
                    "session_id": session_id,
                    "container_id": container_id,
                    "data": data
                }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching duplication check logs: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


# ================== Memory Graph Endpoints ==================

@router.get("/memory-graph/users/{user_id}", response_model=Dict[str, Any])
async def get_memory_graph_users(user_id: str, request: Request):
    """Get memory graph user data - admin protected"""
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} fetching memory graph users for user {user_id}")
    
    try:
        # Get the container for this user
        container_id = await async_db_manager.get_user_container(user_id)
        if not container_id:
            raise HTTPException(status_code=404, detail=f"No container found for user {user_id}")
        
        # Get container info
        container_info = await async_db_manager.get_container_registration(container_id)
        if not container_info:
            raise HTTPException(status_code=404, detail=f"Container {container_id} not found")
        
        # Forward request to container's database users endpoint
        container_url = get_agent_url(container_info['internal_ip'], container_info['port'])
        target_url = f"{container_url}/database/users"
        
        timeout = aiohttp.ClientTimeout(total=10.0)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(target_url) as response:
                data = await response.json()
                
                if response.status != 200:
                    raise HTTPException(
                        status_code=response.status,
                        detail=data.get("detail", "Failed to fetch users")
                    )
                
                return {
                    "status": "success",
                    "user_id": user_id,
                    "container_id": container_id,
                    "data": data,
                    "accessed_by": admin_user,
                    "timestamp": datetime.utcnow().isoformat()
                }
                
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching memory graph users: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@router.get("/memory-graph/qdrant/{user_id}", response_model=Dict[str, Any])
async def get_memory_graph_qdrant(
    user_id: str, 
    request: Request,
    limit: int = Query(5000, description="Limit for Qdrant data")
):
    """Get memory graph Qdrant data for a specific user - admin protected"""
    admin_user = request.state.admin_user
    logger.info(f"Admin {admin_user} fetching memory graph Qdrant data for user {user_id}")
    
    try:
        # Get the container for this user
        container_id = await async_db_manager.get_user_container(user_id)
        if not container_id:
            raise HTTPException(status_code=404, detail=f"No container found for user {user_id}")
        
        # Get container info
        container_info = await async_db_manager.get_container_registration(container_id)
        if not container_info:
            raise HTTPException(status_code=404, detail=f"Container {container_id} not found")
        
        # Forward request to container's Qdrant extraction endpoint
        container_url = get_agent_url(container_info['internal_ip'], container_info['port'])
        target_url = f"{container_url}/database/extract/qdrant?user_id={user_id}&limit={limit}"
        
        timeout = aiohttp.ClientTimeout(total=30.0)  # Longer timeout for potentially large data
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(target_url) as response:
                data = await response.json()
                
                if response.status != 200:
                    raise HTTPException(
                        status_code=response.status,
                        detail=data.get("detail", "Failed to fetch Qdrant data")
                    )
                
                return {
                    "status": "success",
                    "user_id": user_id,
                    "container_id": container_id,
                    "data": data,
                    "accessed_by": admin_user,
                    "timestamp": datetime.utcnow().isoformat()
                }
                
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching memory graph Qdrant data: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


# ================== Agent Memory Endpoints ==================

@router.get("/agent-memory/extract/{user_id}", response_model=Dict[str, Any])
async def get_agent_memory_data(
    user_id: str,
    request: Request,
    limit: int = Query(1000, description="Limit for agent memory data")
):
    """Extract agent memory data for a specific user - admin protected"""
    admin_user = request.state.admin_user
    
    # Ensure we're querying the agent collection
    agent_user_id = user_id if user_id.endswith('_agent') else f"{user_id}_agent"
    
    logger.info(f"Admin {admin_user} extracting agent memory data for user {agent_user_id}")
    
    try:
        # Get the container for this user (use the base user_id for container lookup)
        base_user_id = user_id.replace('_agent', '') if user_id.endswith('_agent') else user_id
        container_id = await async_db_manager.get_user_container(base_user_id)
        if not container_id:
            raise HTTPException(status_code=404, detail=f"No container found for user {base_user_id}")
        
        # Get container info
        container_info = await async_db_manager.get_container_registration(container_id)
        if not container_info:
            raise HTTPException(status_code=404, detail=f"Container {container_id} not found")
        
        # Forward request to container's Qdrant extraction endpoint for agent collection
        container_url = get_agent_url(container_info['internal_ip'], container_info['port'])
        target_url = f"{container_url}/database/extract/qdrant?user_id={agent_user_id}&limit={limit}"
        
        timeout = aiohttp.ClientTimeout(total=30.0)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(target_url) as response:
                data = await response.json()
                
                if response.status != 200:
                    raise HTTPException(
                        status_code=response.status,
                        detail=data.get("detail", "Failed to fetch agent memory data")
                    )
                
                return {
                    "status": "success",
                    "user_id": agent_user_id,
                    "container_id": container_id,
                    "data": data,
                    "accessed_by": admin_user,
                    "timestamp": datetime.utcnow().isoformat()
                }
                
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error extracting agent memory data: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@router.post("/agent-memory/query", response_model=Dict[str, Any])
async def query_agent_memory(request: Request, body: AgentQueryRequest):
    """Query agent memory collection - admin protected"""
    admin_user = request.state.admin_user
    query = body.query
    user_id = body.user_id
    
    # Ensure we're querying the agent collection
    agent_user_id = user_id if user_id.endswith('_agent') else f"{user_id}_agent"
    
    logger.info(f"Admin {admin_user} querying agent memory for user {agent_user_id}")
    
    try:
        # Get the container for this user (use the base user_id for container lookup)
        base_user_id = user_id.replace('_agent', '') if user_id.endswith('_agent') else user_id
        container_id = await async_db_manager.get_user_container(base_user_id)
        if not container_id:
            raise HTTPException(status_code=404, detail=f"No container found for user {base_user_id}")
        
        # Get container info
        container_info = await async_db_manager.get_container_registration(container_id)
        if not container_info:
            raise HTTPException(status_code=404, detail=f"Container {container_id} not found")
        
        # Forward request to container's agent query endpoint
        container_url = get_agent_url(container_info['internal_ip'], container_info['port'])
        target_url = f"{container_url}/agent/query"
        
        timeout = aiohttp.ClientTimeout(total=10.0)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(
                target_url,
                json={"query": query, "user_id": agent_user_id}
            ) as response:
                data = await response.json()
                
                if response.status != 200:
                    raise HTTPException(
                        status_code=response.status,
                        detail=data.get("detail", "Failed to query agent memory")
                    )
                
                return {
                    "status": "success",
                    "user_id": agent_user_id,
                    "container_id": container_id,
                    "data": data,
                    "accessed_by": admin_user,
                    "timestamp": datetime.utcnow().isoformat()
                }
                
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error querying agent memory: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


# ================== Traffic Monitoring Endpoints ==================

@router.get("/metrics/raw", response_model=List[Dict[str, Any]])
async def get_raw_metrics(
    request: Request,
    hours: int = Query(default=24, description="Number of hours to look back", ge=1, le=168),
    limit: int = Query(default=10000, description="Maximum number of records", ge=1, le=50000)
):
    """
    Get raw traffic metrics data for frontend analysis.
    Returns unprocessed records from the database.
    
    Args:
        hours: Number of hours to look back (1-168, default: 24)
        limit: Maximum number of records to return (1-50000, default: 10000)
    
    Returns:
        List of raw metric records
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} fetching raw metrics for last {hours} hours")
        
        from datetime import datetime, timedelta
        cutoff_time = datetime.utcnow() - timedelta(hours=hours)
        
        async with async_db_manager.pool.acquire() as conn:
            records = await conn.fetch("""
                SELECT 
                    request_id,
                    method,
                    path,
                    full_path,
                    query_params,
                    client_ip,
                    user_agent,
                    referer,
                    user_id,
                    agent_id,
                    container_id,
                    auth_type,
                    request_size_bytes,
                    response_size_bytes,
                    response_time_ms,
                    status_code,
                    error_type,
                    error_message,
                    requested_at,
                    responded_at
                FROM request_metrics
                WHERE requested_at >= $1
                ORDER BY requested_at DESC
                LIMIT $2
            """, cutoff_time, limit)
            
            # Convert records to list of dicts
            result = []
            for record in records:
                item = dict(record)
                # Convert datetime to ISO string
                if item['requested_at']:
                    item['requested_at'] = item['requested_at'].isoformat()
                if item['responded_at']:
                    item['responded_at'] = item['responded_at'].isoformat()
                # Convert Decimal to float for response_time_ms
                if item['response_time_ms']:
                    item['response_time_ms'] = float(item['response_time_ms'])
                # Convert IP to string
                if item['client_ip']:
                    item['client_ip'] = str(item['client_ip'])
                result.append(item)
            
            logger.info(f"Returning {len(result)} raw metric records")
            return result
            
    except Exception as e:
        logger.error(f"Error fetching raw metrics: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to fetch raw metrics: {str(e)}")


@router.get("/metrics/summary", response_model=Dict[str, Any])
async def get_metrics_summary(
    request: Request,
    hours: int = Query(default=24, description="Number of hours to analyze", ge=1, le=168)
):
    """
    Get traffic metrics summary for the specified time period.
    Protected admin endpoint for monitoring.
    
    Args:
        hours: Number of hours to look back (1-168, default: 24)
    
    Returns:
        Comprehensive metrics summary including:
        - Overall statistics (requests, response times, data transfer)
        - Status code distribution
        - Top endpoints by request count
        - Top users and agents
        - Error rates
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} fetching metrics summary for last {hours} hours")
        
        summary = await metrics_analyzer.get_summary_stats(hours=hours)
        
        return summary
    except Exception as e:
        logger.error(f"Error fetching metrics summary: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to fetch metrics summary: {str(e)}")


@router.get("/metrics/realtime", response_model=List[Dict[str, Any]])
async def get_realtime_metrics(
    request: Request,
    minutes: int = Query(default=5, description="Number of minutes to look back", ge=1, le=60)
):
    """
    Get real-time traffic metrics for the last N minutes.
    Protected admin endpoint for monitoring.
    
    Args:
        minutes: Number of minutes to look back (1-60, default: 5)
    
    Returns:
        List of recent requests with details
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} fetching realtime metrics for last {minutes} minutes")
        
        metrics = await metrics_analyzer.get_realtime_metrics(minutes=minutes)
        
        return metrics
    except Exception as e:
        logger.error(f"Error fetching realtime metrics: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to fetch realtime metrics: {str(e)}")


@router.get("/metrics/endpoint", response_model=Dict[str, Any])
async def get_endpoint_metrics(
    request: Request,
    path: str = Query(..., description="Endpoint path to analyze"),
    method: Optional[str] = Query(None, description="HTTP method (optional)"),
    hours: int = Query(default=24, description="Number of hours to analyze", ge=1, le=168)
):
    """
    Get detailed metrics for a specific endpoint.
    Protected admin endpoint for monitoring.
    
    Args:
        path: The endpoint path to analyze
        method: Optional HTTP method filter
        hours: Number of hours to analyze (1-168, default: 24)
    
    Returns:
        Detailed endpoint analysis including:
        - Performance statistics
        - Hourly distribution
        - Status code distribution
        - Error details
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} fetching metrics for endpoint {method} {path}")
        
        analysis = await metrics_analyzer.get_endpoint_analysis(
            path=path,
            method=method,
            hours=hours
        )
        
        return analysis
    except Exception as e:
        logger.error(f"Error fetching endpoint metrics: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to fetch endpoint metrics: {str(e)}")


@router.get("/metrics/slow-queries", response_model=List[Dict[str, Any]])
async def get_slow_queries(
    request: Request,
    threshold_ms: float = Query(default=1000, description="Response time threshold in milliseconds", ge=0),
    limit: int = Query(default=20, description="Maximum number of results", ge=1, le=100)
):
    """
    Get the slowest API requests.
    Protected admin endpoint for monitoring.
    
    Args:
        threshold_ms: Minimum response time in milliseconds (default: 1000)
        limit: Maximum number of results (1-100, default: 20)
    
    Returns:
        List of slow queries with details
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} fetching slow queries (threshold: {threshold_ms}ms)")
        
        slow_queries = await metrics_analyzer.get_slow_queries(
            threshold_ms=threshold_ms,
            limit=limit
        )
        
        return slow_queries
    except Exception as e:
        logger.error(f"Error fetching slow queries: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to fetch slow queries: {str(e)}")


@router.post("/metrics/cleanup", response_model=Dict[str, Any])
async def manual_cleanup_metrics(
    request: Request,
    retention_days: int = Body(default=3, description="Number of days to retain", ge=1, le=30)
):
    """
    Manually trigger cleanup of old metrics data.
    Protected admin endpoint for maintenance.
    
    Args:
        retention_days: Number of days of data to retain (1-30, default: 3)
    
    Returns:
        Cleanup result with number of records deleted
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} triggering manual metrics cleanup (retention: {retention_days} days)")
        
        deleted_count = await cleanup_task.manual_cleanup(days=retention_days)
        
        return {
            "status": "success",
            "deleted_records": deleted_count,
            "retention_days": retention_days,
            "triggered_by": admin_user,
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.error(f"Error during manual cleanup: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to cleanup metrics: {str(e)}")


# ====== API Endpoints Explorer ======

@router.get("/endpoints")
async def get_all_endpoints(request: Request):
    """
    Get all API endpoints information from the endpoints documentation file.
    Protected admin endpoint for API exploration.
    
    Returns:
        List of all endpoints with their metadata
    """
    try:
        admin_user = request.state.admin_user
        logger.info(f"Admin {admin_user} fetching all endpoints data")
        
        # Read the endpoints file
        endpoints_file = os.path.join(os.path.dirname(__file__), "all_endpoints_detailed.jsonl")
        
        endpoints = []
        if os.path.exists(endpoints_file):
            with open(endpoints_file, 'r') as f:
                for line in f:
                    line = line.strip()
                    if line:
                        try:
                            endpoints.append(json.loads(line))
                        except json.JSONDecodeError:
                            logger.warning(f"Failed to parse line in endpoints file: {line}")
        else:
            logger.warning(f"Endpoints file not found at {endpoints_file}")
            
        logger.info(f"Admin {admin_user} retrieved {len(endpoints)} endpoints")
        
        return endpoints
        
    except Exception as e:
        logger.error(f"Error fetching endpoints data: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to fetch endpoints: {str(e)}")


