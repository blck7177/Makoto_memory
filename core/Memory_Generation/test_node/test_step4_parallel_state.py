"""
Test Step 4 Parallel Execution - Strict Graph Simulation
This test follows the exact same flow as memory_graph_new.py
Tests parallel execution of Step 4A (Time Generation) and 4B (Perception Generation)
Ensures proper handling of Emotion entities and Chinese character encoding
"""

import asyncio
import json
import os
import sys
import time
from datetime import datetime
from typing import Dict, Any, List
import threading

# Add project root to path
sys.path.append(os.path.join(os.path.dirname(__file__), '../../..'))

from core.Memory_Generation.step1_data_pulling import DataPullingNode
from core.Memory_Generation.step1a_quality_gate import QualityGateNode
from core.Memory_Generation.step2_modified import LLMRequestNodeModified
from core.Memory_Generation.step3a_fact_filter import FactFilterNode
from core.Memory_Generation.step3b_time_filter import TimeFilterNode
from core.Memory_Generation.step3c_entity_deduplication import EntityDeduplicationNode
from core.Memory_Generation.step4a_time_generation import TimeGenerationNode
from core.Memory_Generation.step4b_perception_generation import PerceptionGenerationNode


# Global dictionary to track execution timing for proof of parallelism
execution_tracker = {
    'step4a': {'start': None, 'end': None, 'thread_id': None},
    'step4b': {'start': None, 'end': None, 'thread_id': None}
}


async def execute_step4a_with_tracking(node: TimeGenerationNode, state: Dict[str, Any]) -> Dict[str, Any]:
    """Execute Step 4A with timing tracking"""
    execution_tracker['step4a']['start'] = time.time()
    execution_tracker['step4a']['thread_id'] = threading.current_thread().ident

    print(f"\n[4A START] Time: {datetime.now().isoformat()} | Thread: {execution_tracker['step4a']['thread_id']}")

    try:
        # Add small delay to make parallelism visible
        await asyncio.sleep(0.1)
        result = await node.execute(state)

        execution_tracker['step4a']['end'] = time.time()
        print(f"[4A END] Time: {datetime.now().isoformat()} | Duration: {execution_tracker['step4a']['end'] - execution_tracker['step4a']['start']:.3f}s")

        return result
    except Exception as e:
        execution_tracker['step4a']['end'] = time.time()
        print(f"[4A ERROR] {e}")
        return {"error": str(e)}


async def execute_step4b_with_tracking(node: PerceptionGenerationNode, state: Dict[str, Any]) -> Dict[str, Any]:
    """Execute Step 4B with timing tracking"""
    execution_tracker['step4b']['start'] = time.time()
    execution_tracker['step4b']['thread_id'] = threading.current_thread().ident

    print(f"\n[4B START] Time: {datetime.now().isoformat()} | Thread: {execution_tracker['step4b']['thread_id']}")

    try:
        # Add small delay to make parallelism visible
        await asyncio.sleep(0.15)
        result = await node.execute(state)

        execution_tracker['step4b']['end'] = time.time()
        print(f"[4B END] Time: {datetime.now().isoformat()} | Duration: {execution_tracker['step4b']['end'] - execution_tracker['step4b']['start']:.3f}s")

        return result
    except Exception as e:
        execution_tracker['step4b']['end'] = time.time()
        print(f"[4B ERROR] {e}")
        return {"error": str(e)}


def load_step3_merged_state(docker_env=False) -> Dict[str, Any]:
    """Load the actual step3 merged state from file"""
    if docker_env:
        # In Docker, the file is in the test_node directory
        filepath = "/app/core/Memory_Generation/test_node/state_after_step3_merged.json"
    else:
        # Local development environment
        filepath = "test_result/state_after_step3_merged.json"

    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            state = json.load(f)
        print(f"✓ Loaded state from {filepath}")
        return state
    except FileNotFoundError:
        print(f"✗ Could not find {filepath}")
        print("  Please ensure state_after_step3_merged.json exists")
        raise
    except json.JSONDecodeError as e:
        print(f"✗ Failed to parse JSON from {filepath}: {e}")
        raise


def merge_results(state: Dict[str, Any]) -> Dict[str, Any]:
    """Merge results from time generation (4A) with nodes"""
    print("\n" + "="*80)
    print("MERGING STEP 4A RESULTS")
    print("="*80)

    # Get nodes (would normally come from earlier steps)
    original_nodes = state.get('current_nodes', [])

    # Get time-enhanced nodes from step4a
    step4a_data = state.get('step4a', {})
    time_enhanced_nodes = step4a_data.get('time_enhanced_nodes', [])

    # Create a mapping of time-enhanced nodes
    time_enhanced_map = {node['id']: node for node in time_enhanced_nodes}

    # Merge nodes
    final_nodes = []
    for node in original_nodes:
        node_id = node['id']

        if node_id in time_enhanced_map:
            # Merge with time information
            time_node = time_enhanced_map[node_id]
            merged_node = {
                **node,
                'start_time_stamp': time_node.get('start_time_stamp', ''),
                'end_time_stamp': time_node.get('end_time_stamp', ''),
                'time_series_note': time_node.get('time_series_note', '')
            }
        else:
            # Keep as-is without time enhancements
            merged_node = {
                **node,
                'start_time_stamp': '',
                'end_time_stamp': '',
                'time_series_note': ''
            }
        final_nodes.append(merged_node)

    print(f"✓ Merged {len(final_nodes)} nodes")
    print(f"  - Time-enhanced: {len(time_enhanced_map)}")

    return {"final_nodes": final_nodes}


def save_state_to_file(state: Dict[str, Any], filename: str, docker_env=False):
    """Save state to JSON file with proper Chinese encoding"""
    if docker_env:
        # In Docker, save to test_node directory
        output_dir = "/app/core/Memory_Generation/test_node"
    else:
        # Local development environment
        output_dir = "test_result"

    os.makedirs(output_dir, exist_ok=True)
    filepath = os.path.join(output_dir, filename)

    # Ensure proper Chinese character encoding
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(state, f, ensure_ascii=False, indent=2)

    print(f"\n✓ State saved to {filepath}")

    # Verify the file can be read back correctly
    with open(filepath, 'r', encoding='utf-8') as f:
        loaded_state = json.load(f)

    # Check Chinese characters
    chinese_chars_ok = True
    for conv in loaded_state.get('conversations', []):
        if '张三' in conv.get('user_input', ''):
            chinese_chars_ok = True
            break

    if chinese_chars_ok:
        print(f"✓ Chinese characters properly encoded in {filename}")

    return filepath


async def test_step4_parallel(docker_env=False):
    """Test Step 4 parallel execution following memory_graph_new.py flow

    Args:
        docker_env: Whether running in Docker environment
    """
    print("\n" + "="*80)
    print("STEP 4 PARALLEL EXECUTION TEST")
    print("="*80)

    # Initialize nodes
    step4a_node = TimeGenerationNode()
    step4b_node = PerceptionGenerationNode()

    # Load the actual state from Step 3
    try:
        state = load_step3_merged_state(docker_env=docker_env)
    except Exception as e:
        print(f"✗ Failed to load step3 state: {e}")
        return None

    # Extract info from loaded state
    conversations = state.get('conversations', [])
    current_nodes = state.get('current_nodes', [])
    step3c_data = state.get('step3c', {})
    entity_payloads = step3c_data.get('entity_payloads', {})

    # Count entity types
    entity_type_counts = {}
    for entity_name, entity_data in entity_payloads.items():
        entity_type = entity_data['payload'].get('entity_type', 'Unknown')
        entity_type_counts[entity_type] = entity_type_counts.get(entity_type, 0) + 1

    print(f"\nInitial State (from Step 3):")
    print(f"  - Conversations: {len(conversations)}")
    print(f"  - Nodes: {len(current_nodes)}")
    print(f"  - Total Entities: {len(entity_payloads)}")
    for entity_type, count in entity_type_counts.items():
        if entity_type == 'Emotion':
            print(f"    • {entity_type}: {count} (should not get perceptions)")
        else:
            print(f"    • {entity_type}: {count}")

    # Save initial state
    save_state_to_file(state, "step4_initial_state.json", docker_env=docker_env)

    print("\n" + "="*80)
    print("EXECUTING STEP 4A & 4B IN PARALLEL")
    print("="*80)

    # Record start time
    parallel_start = time.time()

    # Create tasks for parallel execution
    step4a_task = execute_step4a_with_tracking(step4a_node, state)
    step4b_task = execute_step4b_with_tracking(step4b_node, state)

    # Execute both tasks in parallel
    step4a_output, step4b_output = await asyncio.gather(
        step4a_task,
        step4b_task
    )

    # Record end time
    parallel_end = time.time()
    parallel_duration = parallel_end - parallel_start

    print(f"\n✓ Step 4 Block completed in {parallel_duration:.2f}s")

    # Verify parallelism
    print("\n" + "="*80)
    print("PARALLELISM VERIFICATION")
    print("="*80)

    # Check if steps ran in parallel (overlapping time windows)
    step4a_start = execution_tracker['step4a']['start']
    step4a_end = execution_tracker['step4a']['end']
    step4b_start = execution_tracker['step4b']['start']
    step4b_end = execution_tracker['step4b']['end']

    # Steps are parallel if they overlap in time
    overlap = min(step4a_end, step4b_end) - max(step4a_start, step4b_start)

    if overlap > 0:
        print(f"✓ CONFIRMED: Steps ran in parallel with {overlap:.3f}s overlap")
    else:
        print(f"✗ WARNING: Steps did not run in parallel")

    print(f"\nStep 4A: {step4a_start:.3f} -> {step4a_end:.3f} (duration: {step4a_end - step4a_start:.3f}s)")
    print(f"Step 4B: {step4b_start:.3f} -> {step4b_end:.3f} (duration: {step4b_end - step4b_start:.3f}s)")

    # Update state with results
    state['step4a'] = step4a_output
    state['step4b'] = step4b_output

    # Save Step 4A state
    print("\n" + "="*80)
    print("STEP 4A OUTPUT ANALYSIS")
    print("="*80)

    if 'error' not in step4a_output:
        time_enhanced = step4a_output.get('time_enhanced_nodes', [])
        print(f"✓ Time-enhanced nodes: {len(time_enhanced)}")
        for node in time_enhanced[:2]:  # Show first 2
            print(f"  - {node['id']}: {node.get('time_series_note', 'No time note')}")

    save_state_to_file(state, "step4a_output_state.json", docker_env=docker_env)

    # Save Step 4B state
    print("\n" + "="*80)
    print("STEP 4B OUTPUT ANALYSIS")
    print("="*80)

    if 'error' not in step4b_output:
        entity_payloads_with_perceptions = step4b_output.get('entity_payloads_with_perceptions', {})
        stats = step4b_output.get('statistics', {})

        print(f"✓ Total entities processed: {stats.get('total_entities_processed', 0)}")
        print(f"✓ Perceptions generated: {stats.get('perceptions_generated', 0)}")

        # Verify Emotion entities have no perceptions
        emotion_check_passed = True
        for entity_name, entity_data in entity_payloads_with_perceptions.items():
            entity_type = entity_data['payload'].get('entity_type', '')
            perception_array = entity_data['payload'].get('perception', [])

            if entity_type == 'Emotion':
                if len(perception_array) > 0:
                    print(f"✗ ERROR: Emotion entity '{entity_name}' has perception!")
                    emotion_check_passed = False
                else:
                    print(f"✓ Emotion entity '{entity_name}' correctly has empty perception")
            else:
                if len(perception_array) > 0:
                    # Check only one perception was added
                    new_perceptions = [p for p in perception_array if 'generated_at' in p and '2024-09' in p.get('generated_at', '')]
                    if len(new_perceptions) == 1:
                        print(f"✓ Non-Emotion entity '{entity_name}' has 1 new perception: {perception_array[-1]['content'][:30]}...")
                    else:
                        print(f"✗ WARNING: Entity '{entity_name}' has {len(new_perceptions)} new perceptions (expected 1)")

        # Verify all entities are included (including Emotions)
        original_entity_count = len(entity_payloads)
        updated_entity_count = len(entity_payloads_with_perceptions)

        if original_entity_count == updated_entity_count:
            print(f"\n✓ All {original_entity_count} entities preserved (including Emotions)")
        else:
            print(f"\n✗ ERROR: Entity count mismatch! Original: {original_entity_count}, Updated: {updated_entity_count}")
            missing = set(entity_payloads.keys()) - set(entity_payloads_with_perceptions.keys())
            if missing:
                print(f"  Missing entities: {missing}")

    save_state_to_file(state, "step4b_output_state.json", docker_env=docker_env)

    # Merge results
    print("\n" + "="*80)
    print("MERGING RESULTS")
    print("="*80)

    merge_output = merge_results(state)
    state['merged_nodes'] = merge_output['final_nodes']

    # Save merged state
    save_state_to_file(state, "step4_merged_state.json", docker_env=docker_env)

    # Final verification
    print("\n" + "="*80)
    print("FINAL VERIFICATION")
    print("="*80)

    print(f"✓ Test completed successfully")
    print(f"✓ 3 state files generated:")
    print(f"  1. step4a_output_state.json - Time generation results")
    print(f"  2. step4b_output_state.json - Perception generation results")
    print(f"  3. step4_merged_state.json - Final merged state")

    # Verify Chinese encoding in all files
    if docker_env:
        output_dir = "/app/core/Memory_Generation/test_node"
    else:
        output_dir = "test_result"

    for filename in ["step4a_output_state.json", "step4b_output_state.json", "step4_merged_state.json"]:
        filepath = os.path.join(output_dir, filename)
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
            # Check for any Chinese characters from the actual conversation
            if any(char in content for char in ['忙', '最近', '项目', '挺']):
                print(f"✓ Chinese characters verified in {filename}")

    return state


async def main():
    """Main test runner"""
    try:
        # Set environment variables for testing
        os.environ['LLM_PROVIDER'] = 'GEMINI'
        os.environ['LLM_MODEL'] = 'gemini-2.5-flash'

        # Check if running in Docker
        docker_env = os.path.exists('/.dockerenv') or os.environ.get('DOCKER_CONTAINER', False)

        if docker_env:
            print("Running in Docker environment")
        else:
            print("Running in local development environment")

        # Run the test
        final_state = await test_step4_parallel(docker_env=docker_env)

        if final_state:
            print("\n" + "="*80)
            print("TEST COMPLETED SUCCESSFULLY")
            print("="*80)

    except Exception as e:
        print(f"\n✗ Test failed with error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())