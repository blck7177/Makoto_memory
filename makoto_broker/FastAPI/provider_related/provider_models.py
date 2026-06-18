"""
Provider Monitoring Response Models
Pydantic models for provider monitoring dashboard API responses
"""

from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
from datetime import datetime
from enum import Enum

class ProviderStatus(str, Enum):
    """Provider status enumeration"""
    ACTIVE = "active"
    INACTIVE = "inactive"
    OFFLINE = "offline"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"

class ContainerState(str, Enum):
    """Container state enumeration"""
    IDLE = "idle"
    WORKING = "working"
    OVERLOADED = "overloaded"
    ERROR = "error"
    OFFLINE = "offline"

class Alert(BaseModel):
    """Alert model for provider issues"""
    alert_id: str
    provider_id: str
    container_id: Optional[str] = None
    alert_type: str  # "high_error_rate", "offline", "high_latency", "resource_threshold"
    severity: str  # "critical", "warning", "info"
    message: str
    details: Optional[Dict[str, Any]] = None
    created_at: datetime
    resolved: bool = False
    resolved_at: Optional[datetime] = None

class ContainerMetrics(BaseModel):
    """Container performance metrics"""
    request_count: int = Field(0, description="Total requests in period")
    error_count: int = Field(0, description="Total errors in period")
    success_rate: float = Field(0.0, description="Success rate (0-1)")
    avg_latency: float = Field(0.0, description="Average latency in ms")
    p95_latency: float = Field(0.0, description="95th percentile latency")
    p99_latency: float = Field(0.0, description="99th percentile latency")

class ContainerResources(BaseModel):
    """Container resource usage"""
    cpu_percent: float = Field(0.0, description="CPU usage percentage")
    memory_mb: float = Field(0.0, description="Memory usage in MB")
    gpu_percent: Optional[float] = Field(None, description="GPU usage percentage")
    gpu_memory_mb: Optional[float] = Field(None, description="GPU memory in MB")

class ContainerStatus(BaseModel):
    """Individual container status"""
    container_id: str
    container_type: str
    container_name: Optional[str] = None
    model_name: Optional[str] = None
    status: ContainerState
    metrics: ContainerMetrics
    resources: ContainerResources
    queue_size: int = 0
    active_requests: int = 0
    capacity: float = Field(0.0, description="Utilization (0-1)")
    last_seen: datetime
    uptime_seconds: Optional[int] = None

class ProviderMetrics(BaseModel):
    """Provider-level aggregated metrics"""
    total_requests: int = 0  # Recent requests (e.g., last hour)
    total_errors: int = 0  # Recent errors (e.g., last hour)
    cumulative_total_requests: int = 0  # All-time total requests
    cumulative_total_errors: int = 0  # All-time total errors
    success_rate: float = 0.0
    avg_latency: float = 0.0  # Recent average latency
    all_time_avg_latency: float = 0.0  # All-time average latency
    p95_latency: float = 0.0
    p99_latency: float = 0.0
    requests_per_second: float = 0.0
    errors_per_second: float = 0.0

class ProviderResources(BaseModel):
    """Provider-level resource usage"""
    total_cpu_percent: float = 0.0
    total_memory_mb: float = 0.0
    avg_cpu_percent: float = 0.0
    avg_memory_mb: float = 0.0
    total_gpu_percent: Optional[float] = None
    total_gpu_memory_mb: Optional[float] = None

class ProviderCapabilities(BaseModel):
    """Provider service capabilities"""
    tts: bool = False
    stt: bool = False
    embedding: bool = False
    nlp: bool = False
    vision: bool = False
    custom: Optional[Dict[str, bool]] = None

class ProviderModels(BaseModel):
    """Available models in provider"""
    tts: Optional[List[str]] = None
    stt: Optional[List[str]] = None
    embedding: Optional[List[str]] = None
    nlp: Optional[List[str]] = None
    vision: Optional[List[str]] = None
    custom: Optional[Dict[str, List[str]]] = None

class ProviderDashboardData(BaseModel):
    """Provider dashboard display data"""
    provider_id: str
    provider_name: str
    description: Optional[str] = None
    internal_ip: str
    port: int
    status: ProviderStatus
    health_score: float = Field(0.0, ge=0, le=100, description="Health score (0-100)")
    capabilities: ProviderCapabilities
    models: ProviderModels
    container_count: int = 0
    active_containers: int = 0
    containers: List[ContainerStatus] = []
    metrics: ProviderMetrics
    resources: ProviderResources
    alerts: List[Alert] = []
    registered_at: datetime
    last_seen: datetime
    confirmed: bool = False

class DashboardSummary(BaseModel):
    """System-wide dashboard summary"""
    total_providers: int = 0
    active_providers: int = 0
    offline_providers: int = 0
    unhealthy_providers: int = 0
    total_containers: int = 0
    active_containers: int = 0
    system_health: str = "unknown"  # "healthy", "degraded", "critical", "unknown"
    total_requests_24h: int = 0
    total_errors_24h: int = 0
    avg_success_rate: float = 0.0
    avg_latency_ms: float = 0.0

class ProviderDashboardResponse(BaseModel):
    """Main dashboard API response"""
    providers: List[ProviderDashboardData]
    summary: DashboardSummary
    generated_at: datetime = Field(default_factory=datetime.now)

class TimeSeriesDataPoint(BaseModel):
    """Time series data point"""
    timestamp: datetime
    value: float
    container_id: Optional[str] = None
    metric_type: Optional[str] = None

class TimeSeriesMetrics(BaseModel):
    """Time series metrics response"""
    provider_id: str
    metric_name: str  # "requests", "errors", "latency", "cpu", "memory"
    time_range: str  # "1h", "6h", "24h", "7d"
    interval: str  # "1m", "5m", "1h"
    data_points: List[TimeSeriesDataPoint]
    aggregation: str = "avg"  # "avg", "sum", "max", "min"

class ContainerPerformance(BaseModel):
    """Container performance ranking"""
    container_id: str
    provider_id: str
    container_type: str
    performance_score: float = Field(0.0, ge=0, le=100)
    metrics: ContainerMetrics
    rank: Optional[int] = None

class ResourceSummary(BaseModel):
    """System resource utilization summary"""
    timestamp: datetime
    providers: List[Dict[str, Any]]
    total_cpu_cores_used: float = 0.0
    total_memory_gb_used: float = 0.0
    total_gpu_count: int = 0
    total_gpu_memory_gb_used: float = 0.0
    resource_efficiency: float = Field(0.0, ge=0, le=100)

class HealthOverview(BaseModel):
    """System health overview"""
    overall_health: str  # "healthy", "degraded", "critical"
    health_score: float = Field(0.0, ge=0, le=100)
    active_alerts: int = 0
    critical_alerts: int = 0
    warning_alerts: int = 0
    providers_health: Dict[str, str] = {}  # provider_id -> health status
    recommendations: List[str] = []

class RealtimeStats(BaseModel):
    """Real-time statistics"""
    timestamp: datetime
    requests_per_second: float = 0.0
    errors_per_second: float = 0.0
    avg_latency_ms: float = 0.0
    active_requests: int = 0
    queued_requests: int = 0
    active_providers: int = 0
    active_containers: int = 0
    trending: str = "stable"  # "increasing", "decreasing", "stable"

class ProviderDetailedStatus(BaseModel):
    """Detailed provider status with full information"""
    provider: ProviderDashboardData
    recent_activity: List[Dict[str, Any]] = []
    performance_trend: str = "stable"  # "improving", "degrading", "stable"
    uptime_percentage: float = Field(0.0, ge=0, le=100)
    mttr: float = Field(0.0, description="Mean time to recovery in minutes")
    mtbf: float = Field(0.0, description="Mean time between failures in hours")
    recommendations: List[str] = []