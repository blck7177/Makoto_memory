# Makoto v5 Graph Structure Documentation

## Overview
This document provides a comprehensive reference for the Makoto v5 LangGraph structure, including all nodes, routing conditions, and state definitions.

## Main Graph Flow

```mermaid
graph TD
    Start([Start]) --> MR[memory_retrieval_node]
    MR --> JN[judge_node]
    JN --> RC{Route Condition}
    
    RC -->|intent_type = task| TS[Task Subgraph]
    RC -->|other intents| EN[ego_node]
    
    TS --> EN
    EN --> End([END])
    
    style MR fill:#3b82f6,color:#fff
    style JN fill:#a855f7,color:#fff
    style TS fill:#10b981,color:#fff
    style EN fill:#f97316,color:#fff
    style RC fill:#eab308,color:#000
```

## Task Subgraph Detail

```mermaid
graph TD
    subgraph "Task Subgraph"
        TE[task_entry] --> TP[task_parallel]
        
        TP --> TC1{needs_tasks?}
        TC1 -->|Yes| TEX[task_execution]
        TC1 -->|No| TCB[task_combine]
        
        TEX --> TSU[task_summary]
        TSU --> TCB
        TCB --> SubEnd([Subgraph End])
    end
    
    subgraph "task_parallel internals"
        TIR[task_immediate_response]
        TAN[task_analysis]
    end
    
    style TE fill:#4ade80,color:#fff
    style TP fill:#22c55e,color:#fff
    style TEX fill:#16a34a,color:#fff
    style TSU fill:#15803d,color:#fff
    style TCB fill:#14532d,color:#fff
```

## Ego Node Parallel Execution

```mermaid
graph TD
    subgraph "Ego Node Parallel Phase"
        direction LR
        ER[ego_rational_node]
        EM[ego_memory_retrieval_node]
        EP[preconscious_node]
    end
    
    subgraph "Ego Node Sequential Phase"
        FN[followup_node]
        RN[response_node]
        FN --> RN
    end
    
    ER --> FN
    EM --> FN
    EP --> FN
    
    style ER fill:#fb923c,color:#fff
    style EM fill:#f97316,color:#fff
    style EP fill:#ea580c,color:#fff
    style FN fill:#dc2626,color:#fff
    style RN fill:#b91c1c,color:#fff
```

## Node State Definitions

### 1. Memory Retrieval Node
**Purpose**: Retrieves relevant conversation context from Redis

**Input State**:
- `user_id: str` - User identifier
- `user_input: str` - Current user input
- `channels: List[str]` - Active channels
- `recent_ctx_tokens: int` - Token limit for context

**Output State**:
- `memory_retrieval_node: Dict` containing:
  - `memory_context: List[MemoryContext]` - Retrieved memories
  - `retrieval_metadata: Dict` - Retrieval statistics
  - `performance: NodePerformance` - Performance metrics

### 2. Judge Node
**Purpose**: Analyzes user intent and determines routing path

**Input State**:
- `user_id: str` - User identifier
- `user_input: str` - Current user input
- `memory_retrieval_node: Dict` - Memory context

**Output State**:
- `judge_node: Dict` containing:
  - `intent: IntentClassification` with:
    - `intent_type: str` - One of: chat, knowledge, task, personal_opinion, clarify
    - `confidence: float` - Confidence score (0-1)
    - `reasoning: str` - Explanation of classification
    - `search_query: Optional[str]` - Query for knowledge/opinion types
  - `metadata: JudgeMetadata` - Decision metadata
  - `performance: NodePerformance` - Performance metrics

### 3. Task Subgraph
**Purpose**: Handles task execution with immediate response generation

#### 3.1 task_entry
- Creates `task_id` and `task_response_id`
- Initializes task tracking in Redis

#### 3.2 task_parallel
- Executes two operations in parallel:
  - `task_immediate_response_node`: Generates immediate acknowledgment
  - `task_analysis_node`: Analyzes required tasks

#### 3.3 task_execution
- Executes identified tasks via Celery workers
- Handles task registry validation
- Manages timeout and error handling

#### 3.4 task_summary
- Summarizes task execution results using LLM
- Generates natural language summary

#### 3.5 task_combine
- Combines all task results
- Writes complete task object to Redis
- Returns `summary_so_far` to main graph

### 4. Ego Node
**Purpose**: Coordinates parallel processing and response generation

**Parallel Execution** (simultaneous):
1. **ego_rational_node**:
   - Scene analysis (SOCIAL, WORK, etc.)
   - Intent analysis
   - Tool requirement assessment

2. **ego_memory_retrieval_node**:
   - Retrieves ego-specific memories
   - Filters by relevance

3. **preconscious_node**:
   - Emotion analysis
   - Defense strategy determination
   - Moderated emotion generation

**Sequential Execution**:
1. **followup_node**:
   - Generates internal thought based on parallel results
   - Maintains thought history

2. **response_node**:
   - Generates final user response
   - Handles streaming output
   - Manages tone and style

## Routing Conditions

### After Judge Node
```python
def route_after_judge(state: Dict[str, Any]) -> str:
    judge_output = state.get("judge_node", {})
    intent = judge_output.get("intent", {})
    
    if intent.get("intent_type") == "task":
        return "task_subgraph"
    else:
        return "ego"
```

### Within Task Subgraph
```python
def route_after_parallel(state):
    analysis = state.get("task_analysis", {})
    if analysis.get("needs_tasks", False) and analysis.get("tasks"):
        return "execute"
    return "combine"
```

## Redis State Management

### Key Patterns
- Main state: `graph:{user_id}:{execution_id}`
- Events: `graph:{user_id}:{execution_id}:events`
- Node completion: `graph:{user_id}:{execution_id}:node_complete`
- Token stream: `graph:{user_id}:{execution_id}:token_stream`
- Latest execution: `user:{user_id}:latest_execution`
- Execution history: `user:{user_id}:executions` (Sorted Set)

### State Fields
- Standard fields: `user_id`, `user_input`, `voice_response`, etc.
- Node outputs: `memory_retrieval_node`, `judge_node`, `ego_node`
- Dynamic response fields: `response_xxxxxx` (6-digit ID)
- Task fields: `task_xxxxxx` (6-digit ID) with complete task data

## Performance Tracking

Each node tracks:
- `execution_time_ms: float` - Total execution time
- `llm_calls: int` - Number of LLM API calls
- `total_tokens: int` - Total tokens used
- `llm_call_records: List[LLMCallRecord]` - Detailed call records

## Intent Types Reference

1. **chat** - 闲聊对话
   - Greetings, small talk, emotional expressions
   - No specific information or task required

2. **knowledge** - 知识问答
   - Factual questions, definitions, explanations
   - Can be answered via knowledge base or search

3. **task** - 任务执行
   - Requires tool execution or API calls
   - Examples: weather queries, calculations, searches

4. **personal_opinion** - 个人观点
   - Asking for AI's perspective or preferences
   - Subjective evaluations or recommendations

5. **clarify** - 需要澄清
   - Ambiguous or incomplete input
   - Requires additional context

## Updating the Graph

When modifying the graph structure:

1. **Update Python code** in `/Makoto_v5/graph_worker/graph.py`
2. **Update TypeScript types** in `/broker/Frontend/src/types/makotoGraph.ts`
3. **Update visualization** in `/broker/Frontend/src/components/MakotoGraphStructure.tsx`
4. **Update this documentation** with new nodes/conditions

## Common Modifications

### Adding a New Node
1. Create node file in `/graph_worker/nodes/`
2. Define node state (TypedDict)
3. Implement node function
4. Add to graph in `create_main_graph()`
5. Update visualization and types

### Adding a New Intent Type
1. Update `INTENT_DETECTION_TEMPLATE` in judge_node.py
2. Add routing logic in `route_after_judge()`
3. Update TypeScript IntentClassification type
4. Update visualization to show new type

### Modifying Task Registry
1. Add task in `/task_worker/tasks/`
2. Register in task_registry.py
3. Task will automatically appear in task_analysis_node

## Debugging Tips

1. **Check Redis state**: Key `graph:{user_id}:{execution_id}`
2. **Monitor node events**: Subscribe to `graph:{user_id}:{execution_id}:node_complete`
3. **Track performance**: Each node includes performance metrics
4. **Review task execution**: Task fields contain complete execution history
5. **Examine parallel timing**: Ego node tracks parallel vs sequential times