# =============================================================================
# Memory Management Container - Profile Tasks
# =============================================================================

import logging
import sys
import os
import json
import redis
from datetime import datetime
from typing import Dict, Any, Optional
from celery import current_task

# Add parent directory to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..'))

from FastAPI.celery_app import app
from core.user_profile_generator import UserProfileGenerator, UserProfile

# Setup logging
logger = logging.getLogger(__name__)

# Redis configuration
REDIS_HOST = os.getenv('REDIS_HOST', 'localhost')
REDIS_PORT = int(os.getenv('REDIS_PORT', '6379'))
REDIS_PASSWORD = os.getenv('REDIS_PASSWORD', '')
REDIS_DB = int(os.getenv('REDIS_DB', '0'))

# Initialize Redis client
if REDIS_PASSWORD:
    redis_client = redis.Redis(
        host=REDIS_HOST,
        port=REDIS_PORT,
        password=REDIS_PASSWORD,
        db=REDIS_DB,
        decode_responses=True
    )
else:
    redis_client = redis.Redis(
        host=REDIS_HOST,
        port=REDIS_PORT,
        db=REDIS_DB,
        decode_responses=True
    )

# Redis key prefix for user profiles
PROFILE_KEY_PREFIX = "user_profile:"

# =============================================================================
# Profile Tasks
# =============================================================================

@app.task(bind=True, name='profile_tasks.generate_user_profile')
def generate_user_profile_task(self, user_id: str) -> Dict[str, Any]:
    """
    Generate user profile task - 生成用户画像
    Always generates a fresh profile and replaces any existing one.
    
    Args:
        user_id (str): 用户ID
        
    Returns:
        Dict[str, Any]: 生成结果，包含profile数据和元信息
    """
    try:
        logger.info(f"Starting user profile generation for user: {user_id}")
        
        # 构建Redis key
        redis_key = f"{PROFILE_KEY_PREFIX}{user_id}"
        
        # 更新任务状态
        self.update_state(
            state='PROGRESS',
            meta={'current': 1, 'total': 4, 'status': 'Initializing profile generator'}
        )
        
        # 初始化profile generator
        generator = UserProfileGenerator()
        
        # 更新任务状态
        self.update_state(
            state='PROGRESS',
            meta={'current': 2, 'total': 4, 'status': 'Retrieving memory nodes'}
        )
        
        # 生成profile（使用异步方法）
        self.update_state(
            state='PROGRESS',
            meta={'current': 3, 'total': 4, 'status': 'Generating profile with LLM'}
        )
        
        # Run async method in Celery task
        import asyncio
        profile = asyncio.run(generator.generate_profile(user_id))
        
        # 转换为字典格式
        profile_dict = profile.to_dict()
        
        # 检查是否所有字段都是"暂无相关信息"
        default_value = "暂无相关信息"
        profile_fields = ['identity', 'education', 'work_and_skill', 'location', 'relationship', 'interest']
        all_fields_empty = all(profile_dict.get(field) == default_value for field in profile_fields)
        
        if all_fields_empty:
            logger.info(f"Profile for user {user_id} has no meaningful content (all fields are default)")
            
            # 不保存到Redis，直接返回空结果
            return {
                "task_id": self.request.id,
                "status": "SUCCESS",
                "user_id": user_id,
                "profile": None,
                "redis_saved": False,
                "generated_at": None,
                "completed_at": datetime.now().isoformat(),
                "message": "No meaningful profile data found - all fields are empty"
            }
        
        # 更新任务状态
        self.update_state(
            state='PROGRESS',
            meta={'current': 4, 'total': 4, 'status': 'Saving to Redis'}
        )
        
        # 保存到Redis（持久化存储，自动替换旧的）
        try:
            profile_json = json.dumps(profile_dict, ensure_ascii=False)
            redis_client.set(redis_key, profile_json)
            logger.info(f"Profile saved to Redis for user {user_id}")
            redis_saved = True
            
            # Reset the fact increment counter after successful profile generation
            increment_key = f"user_fact_increment:{user_id}"
            redis_client.set(increment_key, 0)
            logger.info(f"Reset fact increment counter for user {user_id} after profile generation")
            
            # Record profile generation timestamp
            redis_client.set(f"user_profile_last_generated:{user_id}", datetime.now().isoformat())
            
        except Exception as e:
            logger.error(f"Failed to save profile to Redis: {e}")
            redis_saved = False
        
        # 准备返回结果
        result = {
            "task_id": self.request.id,
            "status": "SUCCESS",
            "user_id": user_id,
            "profile": profile_dict,
            "redis_saved": redis_saved,
            "generated_at": profile_dict.get("generated_at"),
            "completed_at": datetime.now().isoformat(),
            "message": "Profile generated and saved successfully"
        }
        
        logger.info(f"User profile generation completed for user {user_id}")
        
        return result
        
    except Exception as e:
        error_msg = f"Error generating user profile: {str(e)}"
        logger.error(error_msg)
        
        return {
            "task_id": self.request.id,
            "status": "FAILURE", 
            "user_id": user_id,
            "error": error_msg,
            "profile": None,
            "completed_at": datetime.now().isoformat()
        }


@app.task(bind=True, name='profile_tasks.get_user_profile')
def get_user_profile_task(self, user_id: str) -> Dict[str, Any]:
    """
    Get user profile task - 获取用户画像（仅从缓存）
    
    Args:
        user_id (str): 用户ID
        
    Returns:
        Dict[str, Any]: Profile数据或未找到信息
    """
    try:
        logger.info(f"Getting user profile for user: {user_id}")
        
        # 构建Redis key
        redis_key = f"{PROFILE_KEY_PREFIX}{user_id}"
        
        # 从Redis获取profile
        cached_profile = redis_client.get(redis_key)
        
        if cached_profile:
            profile_data = json.loads(cached_profile)
            
            # 检查是否所有字段都是"暂无相关信息"
            default_value = "暂无相关信息"
            profile_fields = ['identity', 'education', 'work_and_skill', 'location', 'relationship', 'interest']
            all_fields_empty = all(profile_data.get(field) == default_value for field in profile_fields)
            
            if all_fields_empty:
                # 如果所有字段都是默认值，视为没有有意义的profile
                return {
                    "task_id": self.request.id,
                    "status": "SUCCESS",
                    "user_id": user_id,
                    "profile": None,
                    "found": False,
                    "retrieved_at": datetime.now().isoformat(),
                    "message": "Profile exists but has no meaningful content"
                }
            
            return {
                "task_id": self.request.id,
                "status": "SUCCESS",
                "user_id": user_id,
                "profile": profile_data,
                "found": True,
                "generated_at": profile_data.get("generated_at"),
                "retrieved_at": datetime.now().isoformat(),
                "message": "Profile found in cache"
            }
        else:
            return {
                "task_id": self.request.id,
                "status": "SUCCESS",
                "user_id": user_id,
                "profile": None,
                "found": False,
                "retrieved_at": datetime.now().isoformat(),
                "message": "No profile found for this user"
            }
            
    except Exception as e:
        error_msg = f"Error retrieving user profile: {str(e)}"
        logger.error(error_msg)
        
        return {
            "task_id": self.request.id,
            "status": "FAILURE",
            "user_id": user_id,
            "error": error_msg,
            "profile": None,
            "found": False,
            "retrieved_at": datetime.now().isoformat()
        }


@app.task(bind=True, name='profile_tasks.delete_user_profile')
def delete_user_profile_task(self, user_id: str) -> Dict[str, Any]:
    """
    Delete user profile task - 删除用户画像缓存
    
    Args:
        user_id (str): 用户ID
        
    Returns:
        Dict[str, Any]: 删除结果
    """
    try:
        logger.info(f"Deleting user profile for user: {user_id}")
        
        # 构建Redis key
        redis_key = f"{PROFILE_KEY_PREFIX}{user_id}"
        
        # 删除Redis中的profile
        deleted = redis_client.delete(redis_key)
        
        if deleted:
            return {
                "task_id": self.request.id,
                "status": "SUCCESS",
                "user_id": user_id,
                "deleted": True,
                "deleted_at": datetime.now().isoformat(),
                "message": "Profile deleted successfully"
            }
        else:
            return {
                "task_id": self.request.id,
                "status": "SUCCESS",
                "user_id": user_id,
                "deleted": False,
                "deleted_at": datetime.now().isoformat(),
                "message": "No profile found to delete"
            }
            
    except Exception as e:
        error_msg = f"Error deleting user profile: {str(e)}"
        logger.error(error_msg)
        
        return {
            "task_id": self.request.id,
            "status": "FAILURE",
            "user_id": user_id,
            "error": error_msg,
            "deleted": False,
            "deleted_at": datetime.now().isoformat()
        }


@app.task(bind=True, name='profile_tasks.list_cached_profiles')
def list_cached_profiles_task(self) -> Dict[str, Any]:
    """
    List all cached user profiles - 列出所有缓存的用户画像
    
    Returns:
        Dict[str, Any]: 缓存的profile列表
    """
    try:
        logger.info("Listing all cached user profiles")
        
        # 获取所有profile keys
        pattern = f"{PROFILE_KEY_PREFIX}*"
        profile_keys = redis_client.keys(pattern)
        
        # 提取user_ids
        user_ids = []
        for key in profile_keys:
            # Remove prefix to get user_id
            user_id = key.replace(PROFILE_KEY_PREFIX, '')
            user_ids.append(user_id)
        
        # 获取每个profile的基本信息
        profiles_info = []
        for user_id in user_ids:
            try:
                redis_key = f"{PROFILE_KEY_PREFIX}{user_id}"
                cached_profile = redis_client.get(redis_key)
                if cached_profile:
                    profile_data = json.loads(cached_profile)
                    profiles_info.append({
                        "user_id": user_id,
                        "generated_at": profile_data.get("generated_at"),
                        "has_identity": bool(profile_data.get("identity") and profile_data.get("identity") != "暂无相关信息"),
                        "has_education": bool(profile_data.get("education") and profile_data.get("education") != "暂无相关信息"),
                        "has_work": bool(profile_data.get("work_and_skill") and profile_data.get("work_and_skill") != "暂无相关信息"),
                        "has_location": bool(profile_data.get("location") and profile_data.get("location") != "暂无相关信息"),
                        "has_relationship": bool(profile_data.get("relationship") and profile_data.get("relationship") != "暂无相关信息"),
                        "has_interest": bool(profile_data.get("interest") and profile_data.get("interest") != "暂无相关信息")
                    })
            except Exception as e:
                logger.warning(f"Error processing profile for user {user_id}: {e}")
                continue
        
        return {
            "task_id": self.request.id,
            "status": "SUCCESS",
            "total_profiles": len(profiles_info),
            "profiles": profiles_info,
            "listed_at": datetime.now().isoformat(),
            "message": f"Found {len(profiles_info)} cached profiles"
        }
        
    except Exception as e:
        error_msg = f"Error listing cached profiles: {str(e)}"
        logger.error(error_msg)
        
        return {
            "task_id": self.request.id,
            "status": "FAILURE",
            "error": error_msg,
            "total_profiles": 0,
            "profiles": [],
            "listed_at": datetime.now().isoformat()
        }


# =============================================================================
# Utility Functions
# =============================================================================

def get_profile_cache_info(user_id: str) -> Dict[str, Any]:
    """
    Get cache information for a specific user profile
    
    Args:
        user_id (str): User ID
        
    Returns:
        Dict[str, Any]: Cache information
    """
    redis_key = f"{PROFILE_KEY_PREFIX}{user_id}"
    
    exists = redis_client.exists(redis_key)
    
    # Get profile info if exists
    profile_info = None
    if exists:
        try:
            cached_profile = redis_client.get(redis_key)
            if cached_profile:
                profile_data = json.loads(cached_profile)
                profile_info = {
                    "generated_at": profile_data.get("generated_at"),
                    "has_data": any([
                        profile_data.get("identity") != "暂无相关信息",
                        profile_data.get("education") != "暂无相关信息",
                        profile_data.get("work_and_skill") != "暂无相关信息",
                        profile_data.get("location") != "暂无相关信息",
                        profile_data.get("relationship") != "暂无相关信息",
                        profile_data.get("interest") != "暂无相关信息"
                    ])
                }
        except Exception:
            pass
    
    return {
        "user_id": user_id,
        "cached": exists,
        "key": redis_key,
        "profile_info": profile_info
    }