# =============================================================================
# Memory Management Container - Celery Application Configuration
# =============================================================================

import os
from celery import Celery
from kombu import Queue

# =============================================================================
# Configuration
# =============================================================================

# Redis broker URL (environment variable with fallback)
REDIS_HOST = os.getenv('REDIS_HOST', 'localhost')
REDIS_PORT = os.getenv('REDIS_PORT', '6379')
REDIS_PASSWORD = os.getenv('REDIS_PASSWORD', '')
REDIS_DB = os.getenv('REDIS_DB', '0')

# Construct Redis URL
if REDIS_PASSWORD:
    CELERY_BROKER_URL = f"redis://:{REDIS_PASSWORD}@{REDIS_HOST}:{REDIS_PORT}/{REDIS_DB}"
else:
    CELERY_BROKER_URL = f"redis://{REDIS_HOST}:{REDIS_PORT}/{REDIS_DB}"

CELERY_RESULT_BACKEND = CELERY_BROKER_URL

# =============================================================================
# Celery App Initialization
# =============================================================================

app = Celery(
    'memory_management',
    broker=CELERY_BROKER_URL,
    backend=CELERY_RESULT_BACKEND,
    include=[
        'FastAPI.tasks.monitoring_tasks',
        'FastAPI.tasks.conversation_tasks',
        'FastAPI.tasks.task_monitoring',
        'FastAPI.tasks.search_tasks',
        'FastAPI.tasks.profile_tasks',
        'FastAPI.tasks.hot_reload_tasks'
    ]
)

# =============================================================================
# Configuration
# =============================================================================

app.conf.update(
    # Task serialization
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    
    # Task routing
    task_routes={
        # Pure monitoring tasks (health checks, statistics) go to monitoring queue
        'monitoring_tasks.database_health_check': {'queue': 'monitoring_queue'},
        'monitoring_tasks.user_statistics_scan': {'queue': 'monitoring_queue'},
        'monitoring_tasks.system_health_check': {'queue': 'monitoring_queue'},
        'task_monitoring.*': {'queue': 'monitoring_queue'},
        
        # Business tasks go to appropriate worker queues
        'monitoring_tasks.process_user_memory': {'queue': 'conversation_queue'},
        'monitoring_tasks.check_user_profile_threshold': {'queue': 'conversation_queue'},
        'conversation_tasks.*': {'queue': 'conversation_queue'},
        'hot_reload_tasks.*': {'queue': 'conversation_queue'},  # Hot Reload is business logic
        'search_tasks.*': {'queue': 'search_queue'},
        'profile_tasks.*': {'queue': 'search_queue'},  # Profile tasks share search queue
    },
    
    # Queue configuration
    task_default_queue='default',
    task_queues=(
        Queue('default', routing_key='default'),
        Queue('monitoring_queue', routing_key='monitoring'),
        Queue('conversation_queue', routing_key='conversation'),
        Queue('search_queue', routing_key='search'),
    ),
    
    # Worker configuration
    worker_prefetch_multiplier=1,
    task_acks_late=True,
    worker_disable_rate_limits=False,
    
    # Result backend settings
    result_expires=3600,  # 1 hour
    result_persistent=True,
    
    # Task execution
    task_always_eager=False,
    task_eager_propagates=True,
    
    # Retry configuration
    task_reject_on_worker_lost=True,
    task_default_retry_delay=60,  # seconds
    task_max_retries=3,
    
    # Beat schedule (定时任务)
    beat_schedule={
        'database-health-check': {
            'task': 'monitoring_tasks.database_health_check',
            'schedule': 5.0,  # Every 5 seconds
            'options': {'queue': 'monitoring_queue'}
        },
        'user-statistics-scan': {
            'task': 'monitoring_tasks.user_statistics_scan',
            'schedule': 10.0,  # Every 10 seconds
            'options': {'queue': 'monitoring_queue'}
        },
        'task-monitoring-collection': {
            'task': 'task_monitoring.collect_task_metrics',
            'schedule': 15.0,  # Every 15 seconds
            'options': {'queue': 'monitoring_queue'}
        }
    },
    beat_schedule_filename='celerybeat-schedule',
)

# =============================================================================
# Note: Broker registration is now handled by a simple startup script
# No need for complex Celery tasks for registration
# =============================================================================

# =============================================================================
# Task Discovery
# =============================================================================

# Auto-discover tasks in the tasks modules
app.autodiscover_tasks([
    'FastAPI.tasks.monitoring_tasks',
    'FastAPI.tasks.conversation_tasks',
    'FastAPI.tasks.task_monitoring',
    'FastAPI.tasks.search_tasks',
    'FastAPI.tasks.profile_tasks',
    'FastAPI.tasks.hot_reload_tasks'
])

# =============================================================================
# Signal Handlers
# =============================================================================

@app.task(bind=True)
def debug_task(self):
    """Debug task for testing Celery setup"""
    print(f'Request: {self.request!r}')
    return f'Debug task executed successfully'

# =============================================================================
# Startup Message
# =============================================================================

if __name__ == '__main__':
    print("🚀 Memory Management Container - Celery App")
    print(f"📡 Broker: {CELERY_BROKER_URL}")
    print(f"📊 Backend: {CELERY_RESULT_BACKEND}")
    print("✅ Celery app configured successfully")
    
    # Start worker for development
    app.start() 