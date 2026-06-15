# Step 4C: Perception Generation Node Design

## Overview
This node generates perceptions for entities based on conversation history. It runs in parallel with step4b (Time Generation) and is responsible for creating user's perceptions about entities mentioned in conversations.

## Execution Context
- **Parallel Execution**: Runs concurrently with step4b using `asyncio.gather()`
- **Dependencies**: Only requires outputs from step2 (entities) and original conversations
- **Timing**: Executes after step3/step4a complete, parallel with step4b

## Input Requirements

### From State
```python
{
    "conversations": [...],  # Original conversation data
    "user_id": "xxx",

    "step2": {
        "entities_by_type": {
            "Person": ["Alice", "Bob"],
            "Tool": ["Python", "TensorFlow"],
            "Concept": ["AI project"],
            "Emotion": ["excited", "frustrated"]
        },
        "new_entities": {
            "Alice": ["N1", "N3"],  # Entity to node mapping
            "Python": ["N1", "N2"],
            ...
        }
    }
}
```

## Processing Flow

### Phase 1: Entity Deduplication Check
1. Initialize Qdrant client for the user
2. For each entity from `entities_by_type`:
   - Generate embedding for entity name
   - Search for similar existing entities:
     ```python
     results = qdrant.similarity_search_node(
         embedding=entity_embedding,
         filter={"record_type": "entity"},
         threshold=0.8,
         limit=5
     )
     ```
3. Categorize entities:
   - **New entities** (similarity < 0.8): Add to creation list
   - **Update entities** (0.8 ≤ similarity ≤ 1.0): Add to update list with matched entity ID
   - Track entity remapping for later reference

### Phase 2: Perception Generation
1. Prepare context for LLM:
   - Collect relevant conversation snippets where entity appears
   - Include temporal context (when entity was mentioned)
   - Consider entity type for appropriate perception framing

2. LLM Request for batch perception generation:
   ```python
   prompt = """
   Based on the conversation history, generate a perception for each entity.
   A perception is how the user views or understands this entity based on their interactions.

   Conversations:
   {conversations}

   Entities to process:
   {entities_with_context}

   For each entity, provide a concise perception (1-2 sentences) that captures:
   - The user's relationship or interaction with the entity
   - Key characteristics or importance to the user
   - Emotional or functional significance

   Output format:
   {
     "entity_name": "perception_content",
     ...
   }
   """
   ```

### Phase 3: Entity Storage/Update

#### For New Entities:
```python
entity_payload = {
    "record_type": "entity",
    "label": entity_name,
    "entity_type": entity_type,
    "perception": [
        {
            "content": generated_perception,
            "generated_at": datetime.now().isoformat()
        }
    ],
    "frequency": calculate_frequency(),
    "node_count": len(entity_to_nodes[entity_name]),
    "first_mention": earliest_timestamp,
    "last_mention": latest_timestamp,
    "created_at": datetime.now().isoformat(),
    "updated_at": datetime.now().isoformat()
}
```

#### For Existing Entities:
1. Fetch existing entity record from Qdrant
2. Append new perception to existing perception array:
   ```python
   existing_perceptions = existing_entity.get("perception", [])
   existing_perceptions.append({
       "content": generated_perception,
       "generated_at": datetime.now().isoformat()
   })
   ```
3. Update entity record with new perception array
4. Update `last_mention` and `updated_at` timestamps
5. Increment frequency and node_count if needed

## Output Structure

```python
{
    "entity_perceptions": {
        "new": {
            "Alice": {
                "perception": "User's AI project collaborator who provides technical guidance",
                "entity_type": "Person",
                "entity_id": "uuid-xxx"
            },
            ...
        },
        "updated": {
            "Python": {
                "perception": "Primary programming language for AI development",
                "entity_type": "Tool",
                "entity_id": "uuid-yyy",
                "previous_perception_count": 2
            },
            ...
        }
    },
    "entity_remapping": {
        "Bob": "Robert",  # Bob was mapped to existing Robert
        ...
    },
    "statistics": {
        "total_entities_processed": 15,
        "new_entities_created": 5,
        "existing_entities_updated": 10,
        "perceptions_generated": 15,
        "duration": 2.5
    },
    "usage": {
        "input_tokens": 1500,
        "output_tokens": 500,
        "total_tokens": 2000
    }
}
```

## Implementation Considerations

### Concurrency
- Uses `asyncio.to_thread()` for LLM calls to avoid blocking
- Batch processes entities to reduce API calls
- Implements retry logic for failed LLM requests

### Error Handling
- Graceful fallback if entity deduplication fails
- Continue processing other entities if one fails
- Log detailed errors for debugging

### Performance Optimization
- Batch entity processing (up to 20 entities per LLM call)
- Cache embeddings for repeated entity names
- Use bulk upsert for Qdrant operations

### Edge Cases
1. **Empty entity list**: Skip processing, return empty result [Impossible to happen]
2. **Qdrant connection failure**: Retry with exponential backoff
3. **LLM timeout**: Implement 30-second timeout with retry
4. **Duplicate entities in same batch**: Deduplicate before processing [Impossible to happen]
5. **Missing conversation context**: Generate generic perception based on entity type [Impossible to happen]

## Configuration

```python
class PerceptionGenerationNode:
    def __init__(self):
        self.llm_model = os.getenv('LLM_MODEL', 'gpt-4o-mini')
        self.max_tokens = 2000
        self.temperature = 0.7
        self.batch_size = 20  # Entities per LLM call
        self.similarity_threshold = 0.8
        self.max_context_length = 1000  # Characters per entity context
```

## Integration with Pipeline

In `memory_graph_new.py`:
```python
# After step3 and step4a complete
step4b_task = self.execute_step4b(state)
step4c_task = self.execute_step4c_perception(state)  # NEW

# Execute in parallel
step4b_output, step4c_output = await asyncio.gather(
    step4b_task,
    step4c_task
)

state['step4b_time_generation'] = step4b_output
state['step4c_perception_generation'] = step4c_output  # NEW
```

## Testing Strategy

1. **Unit Tests**:
   - Test entity deduplication logic
   - Test perception generation with mock LLM
   - Test Qdrant update operations

2. **Integration Tests**:
   - Test parallel execution with step4b
   - Test with various entity types
   - Test perception accumulation over multiple runs

3. **Performance Tests**:
   - Measure processing time for 100+ entities
   - Verify parallel execution efficiency
   - Test memory usage with large conversation sets

## Future Enhancements

1. **Perception Evolution**: Track how perceptions change over time
2. **Sentiment Analysis**: Add sentiment scores to perceptions
3. **Relationship Mapping**: Link perceptions between related entities
4. **Confidence Scoring**: Add confidence levels to generated perceptions
5. **Multi-language Support**: Generate perceptions in user's preferred language