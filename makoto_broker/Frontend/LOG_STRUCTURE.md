# Memory Processing Log Structure Documentation

## Overview
This document describes the structure of the memory processing logs based on the actual log data from the system.

## Root Structure
```json
{
  "timestamp": "2025-08-14T07:19:00.293488",
  "session_id": "a0edf72e",
  "task_id": "a0edf72e-5487-4331-a4f0-75c8c0c11216",
  "processing_time": 163.84834,
  "final_state": { ... }
}
```

## Final State Structure

### Basic Information
```json
{
  "conversations": [...],           // Array of conversation objects
  "user_id": "8f38b01d-fed5-4ddd-80bd-4474f8f12163",
  "current_nodes": [...],           // Array of processed memory nodes
  "process_start_time": "2025-08-14T15:16:16.455351",
  "process_end_time": "2025-08-14T15:19:00.283193"
}
```

### Processing Steps Structure

Each step in the processing pipeline has its own object with consistent structure:

#### Step 1: Data Initialization
```json
"step1": {
  "existing_topics": [],
  "existing_schemas": [],
  "schema_pool": [...],
  "all_schemas": [...],
  "statistics": {
    "topics_count": 0,
    "schemas_count": 0,
    "schema_pool_count": 14,
    "total_schemas_count": 14,
    "duration": 0.645148
  }
}
```

#### Step 1a: Conversation Cleaning
```json
"step1a": {
  "cleaned_conversations": [...],
  "conversation_id_mapping": { ... },
  "usage": {
    "input_tokens": 5086,
    "output_tokens": 1271,
    "total_tokens": 7226,
    "cached_tokens": 0
  },
  "performance": {
    "duration": 14.237826,
    "llm_request_time": 14.237541,
    "parsing_time": 0.000228
  },
  "config": {
    "model": "gemini-2.5-flash",
    "temperature": 0.7,
    "max_tokens": 4000
  },
  "_debug": {
    "llm_raw_response": "...",
    "cleaned_count": 20
  }
}
```

#### Step 2: Node Generation
```json
"step2": {
  "input": [...],              // Cleaned conversations
  "nodes": [...],              // Generated memory nodes
  "new_nodes": [...],          // Labels of new nodes
  "topics": [...],             // Topics identified
  "entities_by_type": { ... }, // Entities grouped by type
  "new_entities": { ... },     // New entities discovered
  "node_type_counts": { ... }, // Count of each node type
  "usage": { ... },            // Token usage
  "performance": { ... },      // Performance metrics
  "config": { ... },           // LLM configuration
  "_debug": { ... }            // Debug information
}
```

#### Step 3: Fact Filtering
```json
"step3": {
  "input": [...],              // Nodes to filter
  "is_fact_ids": [...],        // IDs of fact nodes
  "usage": { ... },
  "performance": { ... },
  "config": { ... },
  "_debug": {
    "total_nodes": 24,
    "fact_nodes": 13
  }
}
```

#### Step 4: Time Filtering
```json
"step4_time_filter": {
  "input": [...],
  "filtered_node_ids": [...],  // IDs of nodes selected for time processing
  "usage": { ... },
  "performance": { ... },
  "config": { ... },
  "_debug": {
    "total_nodes": 24,
    "filtered_nodes": 16
  }
}
```

#### Step 4b: Time Generation
```json
"step4b_time_generation": {
  "input": [...],
  "time_enhanced_nodes": [...], // Nodes with enhanced time information
  "usage": { ... },
  "performance": { ... },
  "config": { ... },
  "_debug": {
    "filtered_nodes_count": 16,
    "enhanced_nodes_count": 16
  }
}
```

#### Step 5: Duplication Check
```json
"step5": {
  "dropped_node_ids": [],
  "entity_remapping": {},
  "nodes_with_updated_entities": {},
  "comparison_matrix": {
    "nodes": [],
    "entities": []
  },
  "statistics": {
    "total_nodes_checked": 0,
    "nodes_dropped": 0,
    "total_entities_checked": 0,
    "entities_remapped": 0,
    "nodes_with_remapped_entities": 0,
    "duration": 0,
    "skipped_reason": "Database has 14 or fewer records (only preset schemas)"
  }
}
```

#### Step 6: SQL Storage
```json
"step6": {
  "stored_node_ids": [...],    // IDs of stored nodes
  "schema_id_map": { ... },    // Schema name to ID mapping
  "topic_id_map": { ... },     // Topic name to ID mapping
  "entity_id_map": { ... },    // Entity name to ID mapping
  "statistics": {
    "nodes_stored": 24,
    "schemas_stored": 6,
    "topics_stored": 8,
    "entities_stored": 47,
    "duration": 105.095384
  }
}
```

#### Step 8: Analytics Update
```json
"step8": {
  "success": true,
  "topics_processed": 8,
  "topics_updated": 8,
  "topics_failed": 0,
  "schemas_processed": 6,
  "schemas_updated": 6,
  "schemas_failed": 0,
  "total_clusters_created": 25,
  "duration": 0.664518,
  "message": "Updated 8 topics and 6 schemas"
}
```

## Data Type Structures

### Conversation Object
```json
{
  "id": "1532961f-485a-4c96-8ee7-1639c91508c9",
  "user_input": "忙啥呢最近。",
  "response": "最近还挺充实的！...",
  "time-stamp": "2025-08-14T07:16:12.706241"
}
```

### Memory Node Object (current_nodes)
```json
{
  "id": "N1",
  "source_conversation_id": 2,
  "original_uuid": "7750c2c3-51bd-4d83-ab75-2c975b332e79",
  "label": "用户感到非常忙碌，因为Makoto项目已进入关键阶段",
  "node_type": "Evidence",      // Can be: Evidence, Thoughts, Habits, Preferences, Desires
  "log_time_stamp": "2025-08-14T07:16:12.706481",
  "schema": "工作经历",
  "topic": "Makoto项目进展",
  "Person": [],                  // Array of person entities
  "Emotion": ["忙碌"],           // Array of emotion entities
  "Concept": ["Makoto项目"],    // Array of concept entities
  "Tool": [],                    // Array of tool entities
  "is_fact": false,
  "start-time-stamp": "2025-08-01",    // Optional: actual time when event started
  "end-time-stamp": "持续中",           // Optional: actual time when event ended
  "time-series-note": "用户在2025年8月左右感到忙碌，Makoto项目处于关键阶段。",
  "time-series-index": ""
}
```

### Cleaned Conversation Object (step1a)
```json
{
  "id": 1,
  "cleaned_content": "我想询问你最近都在忙些什么事情呢？",
  "time-stamp": "2025-08-14T07:16:12.706241",
  "original_id": "1532961f-485a-4c96-8ee7-1639c91508c9",
  "user_input": "忙啥呢最近。",
  "response": "最近还挺充实的！..."
}
```

### Time Enhanced Node (step4b)
```json
{
  "id": "N1",
  "start_time_stamp": "2025-08-01",
  "end_time_stamp": "持续中",
  "time_series_note": "用户在2025年8月左右感到忙碌，Makoto项目处于关键阶段。"
}
```

## Entity Types

Entities are categorized into four types:
- **Person**: Names of people mentioned
- **Emotion**: Emotional states or feelings
- **Concept**: Abstract concepts, ideas, projects, etc.
- **Tool**: Physical tools, software, items, etc.

## Node Types

Memory nodes are classified into these types:
- **Evidence**: Factual statements or events
- **Thoughts**: Opinions, reflections, or interpretations
- **Habits**: Regular behaviors or patterns
- **Preferences**: Likes or dislikes
- **Desires**: Goals, wishes, or aspirations

## Usage and Performance Metrics

### Token Usage Structure
```json
{
  "input_tokens": 5086,
  "output_tokens": 1271,
  "total_tokens": 7226,
  "cached_tokens": 0
}
```

### Performance Structure
```json
{
  "duration": 14.237826,         // Total duration in seconds
  "llm_request_time": 14.237541, // LLM API call time
  "parsing_time": 0.000228       // Response parsing time
}
```

### Config Structure
```json
{
  "model": "gemini-2.5-flash",
  "temperature": 0.7,
  "max_tokens": 4000
}
```

## Key Points for Frontend Parsing

1. **Main Data Location**: The processed memory nodes are in `final_state.current_nodes`, not `chunks_parsed`
2. **Node Type Field**: Use `node_type` field, not `type`
3. **Timestamp Fields**: Use `log_time_stamp` with underscore, not `log-time-stamp` with hyphen
4. **Conversations**: Available in `final_state.conversations` array
5. **Step Data**: Each step has its own object with consistent structure including `usage`, `performance`, and `config`
6. **Statistics**: Most steps include a `statistics` or `_debug` object with counts and metrics