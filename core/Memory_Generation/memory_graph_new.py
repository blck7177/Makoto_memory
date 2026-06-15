"""
Memory Processing Graph with New State Management

This module implements the memory processing pipeline with proper state management:
- Steps return their outputs without modifying state directly
- State updates are handled by a wrapper function
- Follows the pattern from test_graph_pipeline.py
"""

import asyncio
import json
import os
from datetime import datetime
from typing import Dict, Any, List, Optional
import uuid

# Import step modules
from core.Memory_Generation.step1_data_pulling import DataPullingNode
from core.Memory_Generation.step1a_quality_gate import QualityGateNode
from core.Memory_Generation.step2_modified import LLMRequestNodeModified
from core.Memory_Generation.step3a_fact_filter import FactFilterNode
from core.Memory_Generation.step3b_time_filter import TimeFilterNode
from core.Memory_Generation.step3c_entity_deduplication import EntityDeduplicationNode
from core.Memory_Generation.step4a_time_generation import TimeGenerationNode
from core.Memory_Generation.step4b_perception_generation import PerceptionGenerationNode
from core.Memory_Generation.step5_node_deduplication import DuplicationCheckNode
from core.Memory_Generation.step6_storage import QdrantStorageNode
from core.Memory_Generation.step8_analytics_update import AnalyticsUpdateStep


class MemoryGraph:
    """
    Memory processing graph with proper state management.
    Steps return their outputs without modifying state directly.
    """
    
    def __init__(self):
        """Initialize the memory processing graph"""
        self.user_id = None  # Will be set by factory function
        self.step1_node = DataPullingNode()
        self.step1a_node = QualityGateNode()
        self.step2_node = LLMRequestNodeModified()
        self.step3a_node = FactFilterNode()  # Renamed
        self.step3b_node = TimeFilterNode()  # Renamed from step4
        self.step3c_node = EntityDeduplicationNode()  # Entity deduplication
        self.step4a_node = TimeGenerationNode()  # Renamed from step4b
        self.step4b_node = PerceptionGenerationNode()  # Perception generation
        self.step5_node = DuplicationCheckNode()
        self.step6_node = QdrantStorageNode()
        self.step8_node = AnalyticsUpdateStep()
    
    async def execute_step1(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Execute Step 1: Data Pulling"""
        print("\n" + "="*80)
        print("STEP 1: DATA PULLING")
        print("="*80)
        
        try:
            result = await self.step1_node.execute(state)
            print(f"✓ Pulled {len(result.get('existing_topics', []))} topics")
            print(f"✓ Pulled {len(result.get('existing_schemas', []))} schemas")
            return result
        except Exception as e:
            print(f"✗ Error in Step 1: {e}")
            return {"error": str(e)}
    
    async def execute_step1a(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Execute Step 1a: Quality Gate"""
        print("\n" + "="*80)
        print("STEP 1a: QUALITY GATE")
        print("="*80)
        
        try:
            result = await self.step1a_node.execute(state)
            print(f"✓ Cleaned {len(result.get('cleaned_conversations', []))} conversations")
            return result
        except Exception as e:
            print(f"✗ Error in Step 1a: {e}")
            return {"error": str(e)}
    
    async def execute_step2(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Execute Step 2: LLM Request"""
        print("\n" + "="*80)
        print("STEP 2: LLM REQUEST")
        print("="*80)
        
        try:
            result = await self.step2_node.execute(state)
            print(f"✓ Generated {len(result.get('nodes', []))} nodes")
            print(f"✓ Extracted {len(result.get('new_entities', {}))} entity types")
            return result
        except Exception as e:
            print(f"✗ Error in Step 2: {e}")
            return {"error": str(e)}
    
    async def execute_step3a(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Execute Step 3A: Fact Filter"""
        print("\n" + "="*80)
        print("STEP 3A: FACT FILTER")
        print("="*80)

        try:
            result = await self.step3a_node.execute(state)
            debug_info = result.get('_debug', {})
            fact_count = len(result.get('is_fact_ids', []))
            total_count = debug_info.get('total_nodes', 0)
            print(f"✓ Fact nodes: {fact_count}")
            print(f"✓ Non-fact nodes: {total_count - fact_count}")
            return result
        except Exception as e:
            print(f"✗ Error in Step 3A: {e}")
            return {"error": str(e)}

    async def execute_step3b(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Execute Step 3B: Time Filter"""
        print("\n" + "="*80)
        print("STEP 3B: TIME FILTER")
        print("="*80)

        try:
            result = await self.step3b_node.execute(state)
            print(f"✓ Time-worthy nodes: {len(result.get('filtered_node_ids', []))}")
            return result
        except Exception as e:
            print(f"✗ Error in Step 3B: {e}")
            return {"error": str(e)}

    async def execute_step3c(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Execute Step 3C: Entity Deduplication"""
        print("\n" + "="*80)
        print("STEP 3C: ENTITY DEDUPLICATION")
        print("="*80)

        try:
            result = await self.step3c_node.execute(state)
            stats = result.get('statistics', {})
            print(f"✓ Total entities checked: {stats.get('total_entities_checked', 0)}")
            print(f"✓ Deduplicated entities: {stats.get('deduplicated_entities', 0)}")
            print(f"✓ New unique entities: {stats.get('new_unique_entities', 0)}")
            return result
        except Exception as e:
            print(f"✗ Error in Step 3C: {e}")
            return {"error": str(e)}
    
    async def execute_step4a(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Execute Step 4A: Time Generation"""
        print("\n" + "="*80)
        print("STEP 4A: TIME GENERATION")
        print("="*80)

        try:
            result = await self.step4a_node.execute(state)
            print(f"✓ Time-enhanced nodes: {len(result.get('time_enhanced_nodes', []))}")
            return result
        except Exception as e:
            print(f"✗ Error in Step 4A: {e}")
            return {"error": str(e)}

    async def execute_step4b(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Execute Step 4B: Perception Generation"""
        print("\n" + "="*80)
        print("STEP 4B: PERCEPTION GENERATION")
        print("="*80)

        try:
            result = await self.step4b_node.execute(state)
            stats = result.get('statistics', {})
            print(f"✓ Perceptions generated: {stats.get('perceptions_generated', 0)}")
            print(f"✓ Emotion entities (no perception): {stats.get('total_entities_processed', 0) - stats.get('perceptions_generated', 0)}")
            return result
        except Exception as e:
            print(f"✗ Error in Step 4B: {e}")
            return {"error": str(e)}
    
    def merge_results(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Merge results from fact filter and time generation"""
        print("\n" + "="*80)
        print("MERGING RESULTS")
        print("="*80)
        
        # Get original nodes from step2
        step2_data = state.get('step2', {})
        original_nodes = step2_data.get('nodes', [])
        
        # Get fact filter results from step3a
        step3a_data = state.get('step3a', {})
        is_fact_ids = step3a_data.get('is_fact_ids', [])
        
        # Apply fact filter to nodes
        fact_filtered_nodes = []
        for i, node in enumerate(original_nodes):
            simple_id = f"N{i + 1}"
            node_copy = node.copy()
            node_copy['is_fact'] = simple_id in is_fact_ids
            fact_filtered_nodes.append(node_copy)
        
        # Get time-enhanced nodes from step4a
        step4a_data = state.get('step4a_time_generation', {})
        time_enhanced_nodes = step4a_data.get('time_enhanced_nodes', [])
        
        # Create a mapping of time-enhanced nodes using simple IDs
        time_enhanced_map = {node['id']: node for node in time_enhanced_nodes}
        
        # Merge nodes
        final_nodes = []
        for i, node in enumerate(fact_filtered_nodes):
            # Generate simple ID for this node
            simple_id = f"N{i + 1}"
            
            if simple_id in time_enhanced_map:
                # Merge with time information
                time_node = time_enhanced_map[simple_id]
                merged_node = {
                    **node,
                    'log_time_stamp': node.get('log_time_stamp', ''),  # Keep original with underscore
                    'start_time_stamp': time_node.get('start_time_stamp', ''),  # Use underscores consistently
                    'end_time_stamp': time_node.get('end_time_stamp', ''),      # Use underscores consistently
                    'time_series_note': time_node.get('time_series_note', ''),  # Use underscores consistently
                }
            else:
                # Keep as-is without time enhancements
                merged_node = {
                    **node,
                    'start_time_stamp': '',
                    'end_time_stamp': '',
                    'time_series_note': '',
                }
            final_nodes.append(merged_node)
        
        print(f"✓ Merged {len(final_nodes)} nodes")
        print(f"  - Fact nodes: {sum(1 for n in final_nodes if n.get('is_fact', False))}")
        print(f"  - Time-enhanced: {len(time_enhanced_map)}")
        
        return {"final_nodes": final_nodes}
    
    async def execute_step5(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Execute Step 5: Duplication Check"""
        print("\n" + "="*80)
        print("STEP 5: DUPLICATION CHECK")
        print("="*80)
        
        try:
            result = await self.step5_node.execute(state)
            stats = result.get('statistics', {})
            dropped_count = len(result.get('dropped_node_ids', []))
            remapped_count = sum(len(v) for v in result.get('entity_remapping', {}).values())
            print(f"✓ Nodes dropped: {dropped_count}")
            print(f"✓ Entities remapped: {remapped_count}")
            return result
        except Exception as e:
            print(f"✗ Error in Step 5: {e}")
            return {"error": str(e)}
    
    async def execute_step6(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Execute Step 6: Qdrant Storage"""
        print("\n" + "="*80)
        print("STEP 6: QDRANT STORAGE")
        print("="*80)
        
        try:
            result = await self.step6_node.execute(state)
            stats = result.get('statistics', {})
            print(f"✓ Nodes stored: {stats.get('nodes_stored', 0)}")
            print(f"✓ Schemas stored: {stats.get('schemas_stored', 0)}")
            print(f"✓ Topics stored: {stats.get('topics_stored', 0)}")
            print(f"✓ Entities stored: {stats.get('entities_stored', 0)}")
            return result
        except Exception as e:
            print(f"✗ Error in Step 6: {e}")
            return {"error": str(e)}
    
    async def execute_step8(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Execute Step 8: Analytics Update"""
        print("\n" + "="*80)
        print("STEP 8: ANALYTICS UPDATE")
        print("="*80)
        
        try:
            result = await self.step8_node.execute(state)
            print(f"✓ Topics with centroids: {result.get('topics_updated', 0)}")
            print(f"✓ Schemas with centroids: {result.get('schemas_updated', 0)}")
            print(f"✓ Total clusters created: {result.get('total_clusters_created', 0)}")
            return result
        except Exception as e:
            print(f"✗ Error in Step 8: {e}")
            return {"error": str(e)}
    
    def calculate_quality_metrics(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """
        Calculate quality metrics based on user input and generated content.
        
        Quality Index = Total User Input Characters / Number of Outputs
        - Node Density: chars/node (lower is better - more nodes from same input)
        - Entity Density: chars/entity (lower is better - more entities extracted)
        
        Args:
            state: Final state with all processing results
            
        Returns:
            Dict with quality metrics
        """
        # Calculate total user input characters
        total_user_chars = 0
        conversations = state.get('conversations', [])
        
        for conv in conversations:
            user_input = conv.get('user_input', '')
            # Only count user input, not system responses
            total_user_chars += len(user_input)
        
        # Get final node count (after deduplication)
        final_nodes = state.get('current_nodes', [])
        node_count = len(final_nodes)
        
        # Calculate total unique entities from final nodes
        unique_entities = set()
        for node in final_nodes:
            for entity_type in ['Person', 'Emotion', 'Concept', 'Tool']:
                entities = node.get(entity_type, [])
                for entity in entities:
                    unique_entities.add(f"{entity_type}:{entity}")
        
        entity_count = len(unique_entities)
        
        # Calculate density metrics (avoid division by zero)
        node_density = total_user_chars / node_count if node_count > 0 else float('inf')
        entity_density = total_user_chars / entity_count if entity_count > 0 else float('inf')
        
        metrics = {
            'total_user_input_chars': total_user_chars,
            'total_conversations': len(conversations),
            'final_node_count': node_count,
            'unique_entity_count': entity_count,
            'node_density': node_density,
            'entity_density': entity_density,
            'avg_chars_per_conversation': total_user_chars / len(conversations) if conversations else 0
        }
        
        return metrics
    
    async def run(self, conversations: List[Dict[str, Any]], user_id: str) -> Dict[str, Any]:
        """
        Run the complete memory processing pipeline.
        
        Args:
            conversations: List of conversation dictionaries
            user_id: User ID for processing
            
        Returns:
            Final state with all step outputs
        """
        # Initialize state
        state = {
            "conversations": conversations,
            "user_id": user_id,
            "current_nodes": [],
            "process_start_time": datetime.now()
        }
        
        print("\n" + "#"*80)
        print("# MEMORY PROCESSING PIPELINE")
        print("#"*80)
        print(f"User ID: {user_id}")
        print(f"Conversations: {len(conversations)}")
        print("#"*80)
        
        try:
            # Step 1: Data Pulling
            step1_output = await self.execute_step1(state)
            state['step1'] = step1_output
            
            # Step 1a: Quality Gate
            step1a_output = await self.execute_step1a(state)
            state['step1a'] = step1a_output
            
            # Step 2: LLM Request
            step2_output = await self.execute_step2(state)
            state['step2'] = step2_output
            state['current_nodes'] = step2_output.get('nodes', [])
            
            # Step 3 Block: Parallel execution of 3A (Fact Filter), 3B (Time Filter), 3C (Entity Deduplication)
            print("\n" + "="*80)
            print("STEP 3 BLOCK - PARALLEL EXECUTION")
            print("Step 3A: Fact Filter | Step 3B: Time Filter | Step 3C: Entity Deduplication")
            print("="*80)

            # Record parallel execution start time
            step3_start = datetime.now()

            # Create tasks for parallel execution
            step3a_task = self.execute_step3a(state)
            step3b_task = self.execute_step3b(state)
            step3c_task = self.execute_step3c(state)

            # Execute all three tasks in parallel
            step3a_output, step3b_output, step3c_output = await asyncio.gather(
                step3a_task,
                step3b_task,
                step3c_task
            )

            # Record parallel execution duration
            step3_duration = (datetime.now() - step3_start).total_seconds()
            print(f"\n✓ Step 3 Block completed in {step3_duration:.2f}s")

            # Update state with results
            state['step3a'] = step3a_output
            state['step3b'] = step3b_output
            state['step3c'] = step3c_output
            state['step4_time_filter'] = step3b_output  # Keep compatibility

            # Step 4 Block: Parallel execution of 4A (Time Generation) and 4B (Perception Generation)
            print("\n" + "="*80)
            print("STEP 4 BLOCK - PARALLEL EXECUTION")
            print("Step 4A: Time Generation | Step 4B: Perception Generation")
            print("="*80)

            # Record parallel execution start time
            step4_start = datetime.now()

            # Create tasks for parallel execution
            step4a_task = self.execute_step4a(state)
            step4b_task = self.execute_step4b(state)

            # Execute both tasks in parallel
            step4a_output, step4b_output = await asyncio.gather(
                step4a_task,
                step4b_task
            )

            # Record parallel execution duration
            step4_duration = (datetime.now() - step4_start).total_seconds()
            print(f"\n✓ Step 4 Block completed in {step4_duration:.2f}s")

            # Update state with results
            state['step4a_time_generation'] = step4a_output
            state['step4b'] = step4b_output
            
            # Merge Results
            merge_output = self.merge_results(state)
            state['current_nodes'] = merge_output['final_nodes']
            
            # Step 5: Duplication Check
            step5_output = await self.execute_step5(state)
            state['step5'] = step5_output
            # Apply entity remapping from Step 3C first
            entity_remapping_3c = step3c_output.get('entity_remapping', {})
            if entity_remapping_3c:
                print(f"\n[Memory Graph] Applying {len(entity_remapping_3c)} entity remappings from Step 3C")
                for node in state['current_nodes']:
                    for old_entity, new_entity in entity_remapping_3c.items():
                        # Replace old entity with new in all entity fields
                        for entity_type in ['Person', 'Emotion', 'Concept', 'Tool']:
                            if old_entity in node.get(entity_type, []):
                                node[entity_type] = [
                                    new_entity if e == old_entity else e
                                    for e in node[entity_type]
                                ]

            # Apply deduplication results to current_nodes
            dropped_ids = set(step5_output.get('dropped_node_ids', []))
            deduplicated_nodes = [node for node in state['current_nodes'] if node['id'] not in dropped_ids]
            # Update entities based on remapping from Step 5 (if any additional remapping)
            nodes_with_updated = step5_output.get('nodes_with_updated_entities', {})
            if nodes_with_updated:
                # nodes_with_updated is a dict: {node_id: {entity_type: [entities]}}
                for i, node in enumerate(deduplicated_nodes):
                    if node['id'] in nodes_with_updated:
                        # Update the entity fields for this node
                        updated_entities = nodes_with_updated[node['id']]
                        deduplicated_nodes[i] = {
                            **node,
                            'Person': updated_entities.get('Person', node.get('Person', [])),
                            'Emotion': updated_entities.get('Emotion', node.get('Emotion', [])),
                            'Concept': updated_entities.get('Concept', node.get('Concept', [])),
                            'Tool': updated_entities.get('Tool', node.get('Tool', []))
                        }
            state['current_nodes'] = deduplicated_nodes
            
            # Step 6: Qdrant Storage
            step6_output = await self.execute_step6(state)
            state['step6'] = step6_output
            
            # Step 8: Analytics Update (only if nodes were stored)
            if step6_output.get('stored_node_ids'):
                step8_output = await self.execute_step8(state)
                state['step8'] = step8_output
            else:
                print("\n[Step 8] Skipped - no nodes stored")
                state['step8'] = None
            
            # Record end time
            state['process_end_time'] = datetime.now()
            duration = (state['process_end_time'] - state['process_start_time']).total_seconds()
            
            # Calculate quality metrics
            quality_metrics = self.calculate_quality_metrics(state)
            state['quality_metrics'] = quality_metrics
            
            # Print embedding cache stats if available
            try:
                from core.Memory_Generation.embedding_cache import get_embedding_cache, clear_embedding_cache
                cache = get_embedding_cache()
                cache.print_stats()
                # Clear cache after processing to free memory
                clear_embedding_cache()
            except ImportError:
                pass
            
            print("\n" + "#"*80)
            print("# PIPELINE COMPLETED")
            print("#"*80)
            print(f"Total duration: {duration:.2f} seconds")
            print(f"Final nodes: {len(state['current_nodes'])}")
            print("\n# QUALITY METRICS")
            print(f"Total user input: {quality_metrics['total_user_input_chars']} characters")
            print(f"Node density: {quality_metrics['node_density']:.2f} chars/node")
            print(f"Entity density: {quality_metrics['entity_density']:.2f} chars/entity")
            print("#"*80 + "\n")
            
            return state
            
        except Exception as e:
            print(f"\n[ERROR] Pipeline failed: {e}")
            state['error'] = str(e)
            state['process_end_time'] = datetime.now()
            return state
    
    async def process_conversations(self, conversations: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Main entry point that matches the old graph's interface.
        Used by Celery tasks.
        
        Args:
            conversations: List of conversation dictionaries to process
            
        Returns:
            Processing results dictionary matching old graph format
        """
        # Run the pipeline
        state = await self.run(conversations, self.user_id)
        
        # Determine success
        success = 'error' not in state
        
        # Build response matching old graph format
        result = {
            "success": success,
            "message": "Memory processing completed" if success else f"Memory processing failed: {state.get('error')}",
            "processing_results": {},
            "errors": [],
            "warnings": [],
            "state": state,
            "monitoring": {},
            "final_nodes": state.get('current_nodes', [])
        }
        
        # Add processing results if successful
        if success:
            # Get counts from various steps
            step1_data = state.get('step1', {})
            step2_data = state.get('step2', {})
            step3a_data = state.get('step3a', {})
            step3c_data = state.get('step3c', {})
            step5_data = state.get('step5', {})
            step6_data = state.get('step6', {})
            step8_data = state.get('step8', {})
            
            result["processing_results"] = {
                "completed_steps": ["step1", "step1a", "step2", "step3a", "step3b", "step3c", "step4a", "step5", "step6", "step8"],
                "failed_steps": [],
                "nodes_generated": len(step2_data.get('nodes', [])),
                "fact_nodes_count": len(step3a_data.get('is_fact_ids', [])),
                "time_filtered_count": len(state.get('step4_time_filter', {}).get('filtered_node_ids', [])),
                "time_enhanced_count": len(state.get('step4a_time_generation', {}).get('time_enhanced_nodes', [])),
                "final_nodes_count": len(state.get('current_nodes', [])),
                "deduplicated_nodes_count": len(state.get('current_nodes', [])),
                "deduplication_stats": step5_data.get('statistics', {}),
                "existing_topics_used": len(step1_data.get('existing_topics', [])),
                "schema_pool_size": len(step1_data.get('schema_pool', [])),
                "sql_storage": {},  # No longer used
                "qdrant_storage": step6_data.get('statistics', {}),
                "analytics_update": step8_data if step8_data else {}
            }
            
            # Add monitoring info
            if state.get('process_start_time') and state.get('process_end_time'):
                duration = (state['process_end_time'] - state['process_start_time']).total_seconds()
                result["monitoring"] = {
                    "total_duration": duration,
                    "current_step": "completed",
                    "completed_steps": result["processing_results"]["completed_steps"],
                    "failed_steps": [],
                    "error_count": 0,
                    "warning_count": 0
                }
        else:
            result["errors"] = [state.get('error', 'Unknown error')]
            result["processing_results"]["failed_steps"] = ["unknown"]
        
        return result


def create_memory_graph(user_id: str) -> MemoryGraph:
    """
    Factory function to create a memory processing graph.
    
    Args:
        user_id: User ID for processing
    
    Returns:
        MemoryGraph instance
    """
    graph = MemoryGraph()
    graph.user_id = user_id
    return graph


async def run_memory_graph(graph: MemoryGraph, initial_state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Run the memory processing graph with the given initial state.
    
    Args:
        graph: MemoryGraph instance
        initial_state: Initial state with conversations and user_id
        
    Returns:
        Final state with all step outputs
    """
    conversations = initial_state.get('conversations', [])
    user_id = initial_state.get('user_id')
    
    if not user_id:
        raise ValueError("user_id is required in initial state")
    if not conversations:
        raise ValueError("conversations list is required in initial state")
    
    return await graph.run(conversations, user_id)
