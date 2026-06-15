# Podcast Keyword Recommendation System Design
# Podcast 关键词推荐系统设计

## 1. 系统概述 System Overview

关键词推荐系统为用户自动生成 podcast 关键词推荐，采用 **3+3+2+2** 的推荐规格：
- **3个** 来自过去5天的 podcast keywords（历史偏好）
- **3个** 来自 Qdrant entity nodes（知识图谱）
- **2个** 来自 user profile（用户画像）
- **2个** 来自 conversation history（对话历史）

## 2. 触发机制 Trigger Mechanism

### 2.1 触发条件（需同时满足）
1. **时间周期**: 距离上次推荐超过 12 小时
2. **内容更新**: 存在新的 conversation 更新

### 2.2 检查流程
```python
# 在 user_statistics_scan 任务中检查
last_recommendation_time = redis_client.get(f"keyword_recommendation_last_update:{user_id}")
has_new_conversations = current_unprocessed > previous_unprocessed

if should_trigger_recommendation(last_recommendation_time, has_new_conversations):
    trigger_keyword_recommendation_task(user_id)
```

## 3. 数据源访问 Data Source Access

### 3.1 MongoDB - 历史 Podcast Keywords
```python
# 获取近5天的 podcast service 执行记录
from database.mongodb_service_manager import mongodb_service_manager

def get_recent_podcast_keywords(user_id: str, days: int = 5) -> List[str]:
    collection = mongodb_service_manager._get_user_collection(user_id)
    
    # 查询最近5天的成功执行
    cutoff_date = datetime.now() - timedelta(days=days)
    query = {
        "service": "podcast",
        "status.state": "completed",
        "created_at": {"$gte": cutoff_date}
    }
    
    # 提取所有 keywords 并去重
    all_keywords = set()
    for doc in collection.find(query):
        keywords = doc.get("request_data", {}).get("keywords", [])
        all_keywords.update(keywords)
    
    return list(all_keywords)
```

### 3.2 Qdrant - Entity Nodes
```python
# 获取用户的 entity 类型节点
from database.qdrant_model import QdrantModel
from qdrant_client import QdrantClient
from qdrant_client.models import Filter, FieldCondition, MatchValue

def get_user_entities(user_id: str) -> List[Dict[str, Any]]:
    client = QdrantClient(host="qdrant", port=6333)
    collection_name = f"user_{user_id}"
    
    # 构建过滤条件：node_type = entity 且 entity_type != emotion
    filter = Filter(
        must=[
            FieldCondition(
                key="node_type",
                match=MatchValue(value="entity")
            )
        ],
        must_not=[
            FieldCondition(
                key="entity_type",
                match=MatchValue(value="emotion")
            )
        ]
    )
    
    # 获取所有符合条件的节点
    results = client.scroll(
        collection_name=collection_name,
        scroll_filter=filter,
        limit=100
    )
    
    entities = []
    for point in results[0]:
        entities.append({
            "id": point.id,
            "label": point.payload.get("label", ""),
            "entity_type": point.payload.get("entity_type", ""),
            "frequency": point.payload.get("frequency", 1)
        })
    
    return entities
```

### 3.3 Redis - User Profile
```python
# 获取用户画像
import redis
import json

redis_client = redis.Redis(host='redis', port=6379, db=0, decode_responses=True)

def get_user_profile(user_id: str) -> Optional[Dict[str, Any]]:
    profile_key = f"user_profile:{user_id}"
    profile_json = redis_client.get(profile_key)
    
    if profile_json:
        return json.loads(profile_json)
    return None
```

### 3.4 ConversationDB - 对话历史
```python
# 获取最近10条对话
from database.sql_model import ConversationModel

def get_recent_conversations(user_id: str, limit: int = 10) -> List[Dict[str, Any]]:
    conversation_model = ConversationModel()
    
    # 使用已有的方法获取最近对话
    conversations = conversation_model.get_recent_conversations(
        user_id=user_id,
        hours=72,  # 最近3天
        limit=limit
    )
    
    return conversations
```

## 4. 推荐生成逻辑 Recommendation Logic

### 4.1 Prompt 构造
```python
def build_recommendation_prompt(
    podcast_keywords: List[str],
    entities: List[Dict],
    user_profile: Dict,
    conversations: List[Dict]
) -> str:
    
    prompt = f"""
你是一个智能推荐助手，请根据用户的历史数据推荐 podcast 关键词。

## 数据输入

### 1. 历史 Podcast 关键词（过去5天）
{', '.join(podcast_keywords[:20])}  # 限制显示前20个

### 2. 用户知识图谱实体（按频率排序）
{format_entities(entities[:30])}  # 限制显示前30个

### 3. 用户画像
身份: {user_profile.get('identity', '未知')}
教育: {user_profile.get('education', '未知')}
工作技能: {user_profile.get('work_and_skill', '未知')}
兴趣: {user_profile.get('interest', '未知')}

### 4. 最近对话内容
{format_conversations(conversations)}

## 推荐要求

请严格按照以下规格推荐关键词：
1. 从"历史 Podcast 关键词"中选择 3 个最相关的
2. 从"用户知识图谱实体"中选择 3 个最重要的
3. 从"用户画像"中提炼 2 个核心关键词
4. 从"最近对话内容"中提炼 2 个热点关键词

总共推荐 10 个关键词。

## 输出格式
recommendation：【关键词1, 关键词2, ..., 关键词10】
"""
    return prompt
```

### 4.2 LLM 调用
```python
from utils.llm_client import send_llm_request

def generate_recommendations(prompt: str) -> List[str]:
    payload = {
        "model": "gemini-2.5-flash",
        "messages": [
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.3,
        "max_tokens": 500,
        "thinking": True,
        "thinking_budget": 400
    }
    
    response = send_llm_request(
        payload=payload,
        provider="gemini",
        api_key=os.getenv("GOOGLE_API_KEY")
    )
    
    # 解析响应，提取关键词列表
    content = response.content
    # 使用正则提取 recommendation：【...】中的内容
    import re
    match = re.search(r'recommendation[：:]\s*【([^】]+)】', content)
    if match:
        keywords_str = match.group(1)
        keywords = [k.strip() for k in keywords_str.split(',')]
        return keywords[:10]  # 确保最多10个
    
    return []
```

## 5. 结果存储 Result Storage

### 5.1 存储到 Redis
```python
def save_recommendations(user_id: str, keywords: List[str]) -> bool:
    try:
        # 构建存储数据
        recommendation_data = {
            "keywords": keywords,
            "generated_at": datetime.now().isoformat(),
            "source_distribution": {
                "podcast_history": keywords[:3],
                "knowledge_graph": keywords[3:6],
                "user_profile": keywords[6:8],
                "conversation": keywords[8:10]
            }
        }
        
        # 存储到 Redis
        key = f"podcast_keyword_recommendation:{user_id}"
        redis_client.set(key, json.dumps(recommendation_data, ensure_ascii=False))
        
        # 更新最后推荐时间
        redis_client.set(
            f"keyword_recommendation_last_update:{user_id}",
            datetime.now().isoformat()
        )
        
        return True
    except Exception as e:
        logger.error(f"Failed to save recommendations: {e}")
        return False
```

## 6. API 端点设计 API Endpoint Design

### 6.1 Container 端点
```python
# 在 /container/FastAPI/routers/ 创建新文件 keyword_recommendation.py

@router.get("/keyword-recommendation/{user_id}")
async def get_keyword_recommendation(user_id: str):
    """获取用户的 podcast 关键词推荐"""
    
    # 从 Redis 获取推荐
    key = f"podcast_keyword_recommendation:{user_id}"
    recommendation_json = redis_client.get(key)
    
    if recommendation_json:
        return json.loads(recommendation_json)
    else:
        # 如果没有推荐，触发生成任务
        task = generate_keyword_recommendation.apply_async(
            args=[user_id],
            queue='search_queue'
        )
        return {
            "status": "generating",
            "task_id": task.id,
            "message": "Recommendation is being generated"
        }

@router.post("/keyword-recommendation/{user_id}/refresh")
async def refresh_keyword_recommendation(user_id: str):
    """强制刷新关键词推荐"""
    
    task = generate_keyword_recommendation.apply_async(
        args=[user_id],
        queue='search_queue'
    )
    
    return {
        "status": "refreshing",
        "task_id": task.id
    }
```

### 6.2 层级结构
```
/keyword-recommendation/
├── {user_id}              # GET - 获取推荐
├── {user_id}/refresh       # POST - 强制刷新
└── {user_id}/history       # GET - 获取历史推荐（可选）
```

## 7. Periodic Task 集成

### 7.1 任务定义
```python
# 在 monitoring_tasks.py 中添加

@app.task(bind=True, name='monitoring_tasks.generate_keyword_recommendation')
def generate_keyword_recommendation(self, user_id: str) -> Dict[str, Any]:
    """生成 podcast 关键词推荐"""
    
    try:
        # Step 1: 获取数据
        podcast_keywords = get_recent_podcast_keywords(user_id)
        entities = get_user_entities(user_id)
        user_profile = get_user_profile(user_id)
        conversations = get_recent_conversations(user_id)
        
        # Step 2: 构建 prompt
        prompt = build_recommendation_prompt(
            podcast_keywords,
            entities,
            user_profile,
            conversations
        )
        
        # Step 3: 生成推荐
        recommendations = generate_recommendations(prompt)
        
        # Step 4: 存储结果
        success = save_recommendations(user_id, recommendations)
        
        return {
            "status": "success" if success else "failed",
            "user_id": user_id,
            "recommendations": recommendations,
            "timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Failed to generate recommendations for {user_id}: {e}")
        return {
            "status": "failed",
            "user_id": user_id,
            "error": str(e)
        }
```

### 7.2 触发集成
```python
# 在 user_statistics_scan 任务中添加触发逻辑

def should_trigger_recommendation(user_id: str, has_new_conversations: bool) -> bool:
    """判断是否应该触发关键词推荐"""
    
    # 检查时间间隔
    last_update_key = f"keyword_recommendation_last_update:{user_id}"
    last_update = redis_client.get(last_update_key)
    
    if last_update:
        last_time = datetime.fromisoformat(last_update)
        hours_passed = (datetime.now() - last_time).total_seconds() / 3600
        
        # 需要超过12小时且有新对话
        return hours_passed >= 12 and has_new_conversations
    
    # 如果从未生成过，且有对话，则触发
    return has_new_conversations
```

## 8. 实现步骤 Implementation Steps

1. **Phase 1 - 数据访问层**
   - [ ] 实现 MongoDB keywords 获取函数
   - [ ] 实现 Qdrant entities 查询函数
   - [ ] 实现 Redis profile 读取函数
   - [ ] 实现 ConversationDB 查询函数

2. **Phase 2 - 推荐逻辑**
   - [ ] 实现 prompt 构造函数
   - [ ] 实现 LLM 调用和解析
   - [ ] 实现结果存储

3. **Phase 3 - API 端点**
   - [ ] 创建 keyword_recommendation 路由
   - [ ] 实现获取和刷新端点
   - [ ] 添加到 main.py 路由注册

4. **Phase 4 - Periodic Task**
   - [ ] 实现推荐生成任务
   - [ ] 集成到 user_statistics_scan
   - [ ] 测试触发机制

5. **Phase 5 - 测试和优化**
   - [ ] 单元测试各个组件
   - [ ] 集成测试完整流程
   - [ ] 性能优化和错误处理

## 9. 注意事项 Considerations

1. **性能优化**
   - 使用批量查询减少数据库访问
   - 缓存常用数据
   - 异步处理避免阻塞

2. **错误处理**
   - 每个数据源都需要异常处理
   - 部分数据缺失时的降级策略
   - 日志记录便于调试

3. **扩展性**
   - 推荐规格可配置（3+3+2+2）
   - 支持不同的推荐策略
   - 便于添加新的数据源

4. **监控**
   - 记录推荐生成时间
   - 统计推荐质量指标
   - 追踪用户使用情况