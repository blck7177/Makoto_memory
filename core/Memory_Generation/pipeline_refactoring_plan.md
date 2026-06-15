# Memory Generation Pipeline Refactoring Plan

## Overview
This document outlines the refactoring of the memory generation pipeline to incorporate entity perception generation and improve the deduplication logic.

## New Pipeline Structure

### Step 1: Data Pulling
**File**: `step1_data_pulling.py` (unchanged)
- Pull existing topics, schemas, and entities from database
- Prepare schema pool for later steps

### Step 1A: Quality Gate
**File**: `step1a_quality_gate.py` (unchanged)
- Clean and validate conversations
- Apply quality filters

### Step 2: LLM Memory Generation
**File**: `step2_modified.py` (unchanged)
- Generate memory nodes from conversations
- Extract entities and relationships
- Output nodes with entities

### Step 3 Block (Parallel Execution)
Three tasks execute in parallel using `asyncio.gather()`:

#### Step 3A: Fact Filter
**File**: `step3a_fact_filter.py` (rename from `step3_fact_filter.py`)
- Identify which nodes are facts vs. opinions/thoughts
- Mark nodes with `is_fact` field
- No changes to logic

#### Step 3B: Time Filter
**File**: `step3b_time_filter.py` (rename from `step4_time_filter.py`)
- Identify nodes that need time enhancement
- Filter nodes worthy of temporal context
- No changes to logic

#### Step 3C: Entity Deduplication & Perception Generation
**File**: `step3c_entity_perception.py` (new file)
- Perform entity deduplication against existing entities
- Generate perceptions for all entities
- Build complete entity payloads ready for storage

### Step 4 Block (Parallel Execution)
Two tasks execute in parallel:

#### Step 4A: Time Generation
**File**: `step4a_time_generation.py` (rename from `step4b_time_generation.py`)
- Generate temporal information for filtered nodes
- Add start/end timestamps and time series notes
- No changes to logic

#### Step 4B: Perception Processing
**File**: `step4b_perception_processing.py` (new file)
- Process perception generation results from Step 3C
- Finalize entity payloads with updated perceptions
- Prepare entity data for storage

### Step 5: Node Deduplication
**File**: `step5_node_deduplication.py` (simplify from `step5_duplication_check_new.py`)
- Only handle node deduplication
- Remove entity deduplication logic (moved to Step 3C)
- Apply entity remapping to nodes

### Step 6: Storage
**File**: `step6_storage.py` (minor updates)
- Store nodes with remapped entities
- Store pre-built entity payloads from Step 3C/4B
- No need to build entity payloads (already done)

### Step 8: Analytics Update
**File**: `step8_analytics_update.py` (unchanged)
- Update centroids and analytics
- No changes needed

## Key Changes Summary

### File Renaming
```
step3_fact_filter.py       → step3a_fact_filter.py
step4_time_filter.py       → step3b_time_filter.py
(new)                      → step3c_entity_perception.py
step4b_time_generation.py  → step4a_time_generation.py
(new)                      → step4b_perception_processing.py
step5_duplication_check_new.py → step5_node_deduplication.py
```

### Execution Flow
```
Step 1 → Step 1A → Step 2 →
[Parallel Block 1: Step 3A || Step 3B || Step 3C] →
[Parallel Block 2: Step 4A || Step 4B] →
Step 5 → Step 6 → Step 8
```

## Entity Payload Structure (Updated)

```python
{
    "record_type": "entity",
    "label": "Alice",
    "entity_type": "Person",
    "perception": [
        {
            "content": "AI project collaborator and technical lead",
            "generated_at": "2024-01-01T10:00:00"
        },
        {
            "content": "Experienced Python developer helping with ML tasks",
            "generated_at": "2024-01-02T15:00:00"
        }
    ],
    "frequency": 15,  # Total occurrence count
    # node_count removed - too expensive to maintain
    "first_mention": "2024-01-01T09:00:00",
    "last_mention": "2024-01-02T16:30:00",
    "created_at": "2024-01-01T10:00:00",
    "updated_at": "2024-01-02T16:30:00"
}
```

## Step 3C: Entity Perception Generation Details

### Input
- `state['step2']['entities_by_type']`: All extracted entities
- `state['step2']['new_entities']`: Entity to node mapping
- `state['conversations']`: Original conversations

### Processing Flow

1. **Entity Deduplication**
```python
for entity in entities:
    # Search for similar existing entities
    results = qdrant.similarity_search(
        entity_embedding,
        filter={"record_type": "entity"},
        threshold=0.85
    )

    if results:
        # Pull complete existing entity
        existing = qdrant.get_point(results[0].id)
        entity_payloads[entity] = {
            "id": existing.id,
            "payload": existing.payload,
            "action": "update",
            "remapped_to": existing.label if entity != existing.label else None
        }
    else:
        # Create new entity payload
        entity_payloads[entity] = {
            "id": generate_uuid(),
            "payload": {
                "label": entity,
                "entity_type": entity_type,
                "perception": [],
                "frequency": 0,
                "first_mention": timestamp,
                "last_mention": timestamp,
                "created_at": now(),
                "updated_at": now()
            },
            "action": "create"
        }
```

2. **Perception Generation**
```python
# Batch process entities for perception generation
perception_batch = []
for entity, data in entity_payloads.items():
    perception_batch.append({
        "entity": entity,
        "entity_type": data["payload"]["entity_type"],
        "historical_perceptions": data["payload"].get("perception", [])
    })

# LLM call to generate perceptions
new_perceptions = await generate_perceptions(
    perception_batch,
    conversations,
    llm_model
)

# Update payloads with new perceptions
for entity, perception_text in new_perceptions.items():
    entity_payloads[entity]["payload"]["perception"].append({
        "content": perception_text,
        "generated_at": datetime.now().isoformat()
    })
```

### Output
```python
{
    "entity_payloads": {
        "Alice": {
            "id": "uuid-123",
            "action": "update",  # or "create"
            "remapped_to": None,  # or "Alice Smith" if remapped
            "payload": {...}  # Complete entity payload
        },
        ...
    },
    "entity_remapping": {
        "Bob": "Robert",  # For Step 5 to use
        ...
    },
    "statistics": {
        "new_entities": 5,
        "updated_entities": 10,
        "perceptions_generated": 15
    }
}
```

## Step 5 Simplification

Step 5 now only handles node deduplication:

```python
class NodeDeduplicationStep:
    def execute(self, state):
        # Get entity remapping from Step 3C
        entity_remapping = state['step3c']['entity_remapping']

        # Apply remapping to nodes
        for node in current_nodes:
            for old_entity, new_entity in entity_remapping.items():
                # Replace old entity with new in node
                for entity_type in ['Person', 'Tool', 'Concept', 'Emotion']:
                    if old_entity in node[entity_type]:
                        node[entity_type] = [
                            new_entity if e == old_entity else e
                            for e in node[entity_type]
                        ]

        # Check for duplicate nodes
        # ... existing node dedup logic ...

        return {
            "dropped_node_ids": [...],
            "updated_nodes": current_nodes
        }
```

## Step 6 Updates

Step 6 now receives pre-built entity payloads:

```python
class StorageStep:
    def execute(self, state):
        # Get pre-built entity payloads from Step 3C
        entity_payloads = state['step3c']['entity_payloads']

        # Update frequency for existing entities
        for entity_name, data in entity_payloads.items():
            if data['action'] == 'update':
                # Increment frequency based on current batch
                new_occurrences = count_entity_occurrences(entity_name, current_nodes)
                data['payload']['frequency'] += new_occurrences
                data['payload']['last_mention'] = get_latest_mention(entity_name, current_nodes)
                data['payload']['updated_at'] = datetime.now().isoformat()

        # Batch upsert entities
        entity_points = []
        for entity_name, data in entity_payloads.items():
            point = PointStruct(
                id=data['id'],
                vector=generate_embedding(entity_name),
                payload=data['payload']
            )
            entity_points.append(point)

        qdrant.upsert(entity_points)

        # Continue with node storage...
```

## Implementation Priority

1. **Phase 1**: Create new files
   - Create `step3c_entity_perception.py`
   - Create `step4b_perception_processing.py` (if needed)

2. **Phase 2**: Rename existing files
   - Rename files according to new naming scheme
   - Update imports in `memory_graph_new.py`

3. **Phase 3**: Refactor Step 5
   - Remove entity deduplication logic
   - Keep only node deduplication

4. **Phase 4**: Update Step 6
   - Handle pre-built entity payloads
   - Update frequency calculation logic

5. **Phase 5**: Update memory_graph_new.py
   - Adjust parallel execution blocks
   - Update state passing between steps

## Testing Strategy

1. **Unit Tests**
   - Test entity deduplication in Step 3C
   - Test perception generation
   - Test simplified Step 5

2. **Integration Tests**
   - Test new parallel execution blocks
   - Test entity payload flow from Step 3C to Step 6
   - Test backward compatibility

3. **Performance Tests**
   - Measure impact of moving entity dedup earlier
   - Verify parallel execution efficiency

## Migration Notes

- Existing data in Qdrant remains compatible
- Entity payloads gain perception field (backward compatible)
- Node structure unchanged
- No database schema changes required