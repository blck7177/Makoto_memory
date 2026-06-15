"""
Hot Reload Memory Graph V2 - Using LangGraph
重新设计的图结构，每个步骤独立返回结果

Key Changes:
1. Entry point only needs user_id
2. Each step returns independent result
3. Graph manages state updates
"""

import asyncio
import logging
from typing import Dict, Any, List
from datetime import datetime
from langgraph.graph import StateGraph, END
from langgraph.graph.state import CompiledStateGraph

# Import state definition
try:
    from hot_reload_state_v2 import (
        HotReloadState,
        create_initial_state,
        extract_dependencies,
        update_state_with_result
    )
except ImportError:
    from .hot_reload_state_v2 import (
        HotReloadState,
        create_initial_state,
        extract_dependencies,
        update_state_with_result
    )

# Import steps (V2 versions)
try:
    from step1_conversation_extraction_v2 import Step1ConversationExtraction
    from step2_keyword_extraction_v2 import Step2KeywordExtraction
    from stepx_determination import StepXDetermination
    from step3_keyword_unification_v2 import Step3KeywordUnification
    from step4_spread_collection_v2 import Step4SpreadCollection
    from step5_summary_generation import Step5SummaryGeneration
except ImportError:
    from .step1_conversation_extraction_v2 import Step1ConversationExtraction
    from .step2_keyword_extraction_v2 import Step2KeywordExtraction
    from .stepx_determination import StepXDetermination
    from .step3_keyword_unification_v2 import Step3KeywordUnification
    from .step4_spread_collection_v2 import Step4SpreadCollection
    from .step5_summary_generation import Step5SummaryGeneration

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class HotReloadMemoryGraph:
    """
    Main graph orchestrator for Hot Reload Memory generation
    
    Pipeline:
    1. Extract recent conversations
    2. Extract keywords from conversations
    X. Determine whether to continue (based on new keywords)
    3. Unify keywords with entities
    4. Collect nodes with spreading
    5. Generate summary
    """
    
    def __init__(self, user_id: str = None):
        self.graph = None
        self.compiled_graph = None
        self.user_id = user_id
        
        # Initialize step processors
        self.step1 = Step1ConversationExtraction()
        self.step2 = Step2KeywordExtraction(user_id=user_id)  # Pass user_id for monitoring
        self.stepx = StepXDetermination()
        self.step3 = Step3KeywordUnification()
        self.step4 = Step4SpreadCollection()
        self.step5 = Step5SummaryGeneration(user_id=user_id)  # Pass user_id for monitoring
        
        self._build_graph()
    
    def _build_graph(self):
        """Build the LangGraph workflow"""
        
        # Create state graph
        workflow = StateGraph(HotReloadState)
        
        # Add nodes (each node is a step function)
        workflow.add_node("step1_extract_conversations", self._step1_wrapper)
        workflow.add_node("step2_extract_keywords", self._step2_wrapper)
        workflow.add_node("stepx_determination", self._stepx_wrapper)
        workflow.add_node("step3_unify_keywords", self._step3_wrapper)
        workflow.add_node("step4_collect_nodes", self._step4_wrapper)
        workflow.add_node("step5_generate_summary", self._step5_wrapper)
        workflow.add_node("finalize", self._finalize)
        workflow.add_node("skip_finalize", self._skip_finalize)  # Add skip finalize node
        
        # Set entry point
        workflow.set_entry_point("step1_extract_conversations")
        
        # Add edges (linear flow with conditional after StepX)
        workflow.add_edge("step1_extract_conversations", "step2_extract_keywords")
        workflow.add_edge("step2_extract_keywords", "stepx_determination")
        
        # Conditional edge: continue to step3 or skip to skip_finalize
        workflow.add_conditional_edges(
            "stepx_determination",
            self._should_continue_pipeline,
            {
                "continue": "step3_unify_keywords",
                "skip": "skip_finalize"  # Skip to skip_finalize instead of END
            }
        )
        
        workflow.add_edge("step3_unify_keywords", "step4_collect_nodes")
        workflow.add_edge("step4_collect_nodes", "finalize")
        workflow.add_edge("finalize", "step5_generate_summary")
        workflow.add_edge("step5_generate_summary", END)
        workflow.add_edge("skip_finalize", END)  # Skip finalize goes to END
        
        # Compile the graph
        self.compiled_graph = workflow.compile()
        
        logger.info("Hot Reload Memory Graph V2 compiled successfully")
    
    def _should_continue_pipeline(self, state: HotReloadState) -> str:
        """
        Determine whether to continue the pipeline based on StepX result
        
        Returns:
            "continue" if pipeline should continue
            "skip" if pipeline should be stopped early
        """
        stepx_result = state.get("stepx", {})
        should_continue = stepx_result.get("should_continue", True)
        
        if should_continue:
            logger.info("✅ StepX decision: Continue pipeline")
            return "continue"
        else:
            logger.info("⏭️ StepX decision: Skip remaining steps (not enough new keywords)")
            return "skip"
    
    # ========== STEP WRAPPERS ==========
    # These wrappers handle:
    # 1. Extracting dependencies from state
    # 2. Calling the step
    # 3. Updating state with results
    
    async def _step1_wrapper(self, state: HotReloadState) -> HotReloadState:
        """Wrapper for Step 1: Conversation Extraction"""
        logger.info("=" * 80)
        logger.info("EXECUTING STEP 1: Conversation Extraction")
        logger.info("=" * 80)
        
        start_time = datetime.now()
        
        try:
            # Extract dependencies (only user_id for step1)
            deps = extract_dependencies(state, "step1")
            
            # Execute step (returns independent result)
            result = await self.step1.execute(
                user_id=deps["user_id"],
                dependencies=deps
            )
            
            # Add execution metadata
            result["executed_at"] = datetime.now().isoformat()
            result["execution_time_ms"] = (datetime.now() - start_time).total_seconds() * 1000
            
            # Update state with result
            state = update_state_with_result(state, "step1", result)
            
            logger.info(f"✅ Step 1 completed: {result['conversation_count']} conversations extracted")
            
        except Exception as e:
            logger.error(f"❌ Step 1 failed: {e}")
            state["pipeline_status"] = "failed"
            state["error_message"] = f"Step 1 error: {str(e)}"
        
        return state
    
    async def _step2_wrapper(self, state: HotReloadState) -> HotReloadState:
        """Wrapper for Step 2: Keyword Extraction"""
        logger.info("=" * 80)
        logger.info("EXECUTING STEP 2: Keyword Extraction")
        logger.info("=" * 80)
        
        start_time = datetime.now()
        
        try:
            # Extract dependencies
            deps = extract_dependencies(state, "step2")
            
            if "conversations" not in deps:
                raise ValueError("No conversations available from Step 1")
            
            # Execute step
            result = await self.step2.execute(
                user_id=deps["user_id"],
                dependencies=deps
            )
            
            # Add execution metadata
            result["executed_at"] = datetime.now().isoformat()
            result["execution_time_ms"] = (datetime.now() - start_time).total_seconds() * 1000
            
            # Update state
            state = update_state_with_result(state, "step2", result)
            
            logger.info(f"✅ Step 2 completed: {result['keyword_count']} keywords extracted")
            
        except Exception as e:
            logger.error(f"❌ Step 2 failed: {e}")
            state["pipeline_status"] = "failed"
            state["error_message"] = f"Step 2 error: {str(e)}"
        
        return state
    
    async def _stepx_wrapper(self, state: HotReloadState) -> HotReloadState:
        """Wrapper for StepX: Determination (whether to continue)"""
        logger.info("=" * 80)
        logger.info("EXECUTING STEP X: Determination")
        logger.info("=" * 80)
        
        start_time = datetime.now()
        
        try:
            # Extract dependencies
            deps = extract_dependencies(state, "stepx")
            
            if "step2" not in deps:
                raise ValueError("No Step2 result available for StepX")
            
            # Execute step
            result = await self.stepx.execute(
                user_id=deps["user_id"],
                dependencies=deps
            )
            
            # Add execution metadata
            result["executed_at"] = datetime.now().isoformat()
            result["execution_time_ms"] = (datetime.now() - start_time).total_seconds() * 1000
            
            # Update state
            state = update_state_with_result(state, "stepx", result)
            
            # Log decision
            if result.get("should_continue", True):
                logger.info(f"✅ StepX decision: Continue (found {result.get('new_unique_count', 0)} new keywords)")
            else:
                logger.info(f"⏭️ StepX decision: Skip (only {result.get('new_unique_count', 0)} new keywords)")
            
        except Exception as e:
            logger.error(f"❌ StepX failed: {e}")
            # On error, continue pipeline by default
            state["stepx"] = {
                "should_continue": True,
                "reason": f"error_occurred: {str(e)}",
                "error": str(e)
            }
        
        return state
    
    async def _step3_wrapper(self, state: HotReloadState) -> HotReloadState:
        """Wrapper for Step 3: Keyword Unification"""
        logger.info("=" * 80)
        logger.info("EXECUTING STEP 3: Keyword Unification")
        logger.info("=" * 80)
        
        start_time = datetime.now()
        
        try:
            # Extract dependencies
            deps = extract_dependencies(state, "step3")
            
            if "keywords" not in deps:
                raise ValueError("No keywords available from Step 2")
            
            # Execute step
            result = await self.step3.execute(
                user_id=deps["user_id"],
                dependencies=deps
            )
            
            # Add execution metadata
            result["executed_at"] = datetime.now().isoformat()
            result["execution_time_ms"] = (datetime.now() - start_time).total_seconds() * 1000
            
            # Update state
            state = update_state_with_result(state, "step3", result)
            
            logger.info(f"✅ Step 3 completed: {result['unified_count']} keywords unified")
            
        except Exception as e:
            logger.error(f"❌ Step 3 failed: {e}")
            state["pipeline_status"] = "failed"
            state["error_message"] = f"Step 3 error: {str(e)}"
        
        return state
    
    async def _step4_wrapper(self, state: HotReloadState) -> HotReloadState:
        """Wrapper for Step 4: Node Collection with Spreading"""
        logger.info("=" * 80)
        logger.info("EXECUTING STEP 4: Node Collection")
        logger.info("=" * 80)
        
        start_time = datetime.now()
        
        try:
            # Extract dependencies
            deps = extract_dependencies(state, "step4")
            
            if "keywords" not in deps or "jump_allocations" not in deps:
                raise ValueError("Missing keywords or jump allocations from Step 3")
            
            # Execute step
            result = await self.step4.execute(
                user_id=deps["user_id"],
                dependencies=deps
            )
            
            # Add execution metadata
            result["executed_at"] = datetime.now().isoformat()
            result["execution_time_ms"] = (datetime.now() - start_time).total_seconds() * 1000
            
            # Update state
            state = update_state_with_result(state, "step4", result)
            
            logger.info(f"✅ Step 4 completed: {result['total_collected']}/{result['total_required']} nodes collected")
            
        except Exception as e:
            logger.error(f"❌ Step 4 failed: {e}")
            state["pipeline_status"] = "failed"
            state["error_message"] = f"Step 4 error: {str(e)}"
        
        return state
    
    async def _step5_wrapper(self, state: HotReloadState) -> HotReloadState:
        """Wrapper for Step 5: Summary Generation"""
        logger.info("=" * 80)
        logger.info("EXECUTING STEP 5: Summary Generation")
        logger.info("=" * 80)
        
        start_time = datetime.now()
        
        try:
            # Extract dependencies
            deps = extract_dependencies(state, "step5")
            
            if "memory_content" not in deps or not deps.get("memory_content", {}).get("nodes"):
                logger.warning("No nodes available for summary generation, skipping step 5")
                state["step5"] = {
                    "summary": "",
                    "summary_length": 0,
                    "node_count": 0,
                    "target_chars": 0,
                    "token_usage": {},
                    "executed_at": datetime.now().isoformat(),
                    "execution_time_ms": 0,
                    "error": "No nodes available"
                }
                return state
            
            # Execute step
            result = await self.step5.execute(
                user_id=deps["user_id"],
                dependencies=deps
            )
            
            # Update state
            state = update_state_with_result(state, "step5", result)
            
            # Log execution time
            execution_time_ms = (datetime.now() - start_time).total_seconds() * 1000
            result["execution_time_ms"] = execution_time_ms
            result["executed_at"] = datetime.now().isoformat()
            
            logger.info(f"✅ Step 5 completed in {execution_time_ms:.2f} ms")
            logger.info(f"Generated summary with {result.get('summary_length', 0)} characters")
            
        except Exception as e:
            logger.error(f"❌ Step 5 failed: {e}")
            state["step5"] = {
                "summary": "",
                "summary_length": 0,
                "node_count": 0,
                "target_chars": 0,
                "token_usage": {},
                "executed_at": datetime.now().isoformat(),
                "execution_time_ms": (datetime.now() - start_time).total_seconds() * 1000,
                "error": str(e)
            }
        
        return state
    
    async def _skip_finalize(self, state: HotReloadState) -> HotReloadState:
        """Finalize for skipped pipeline - create empty but complete structure"""
        logger.info("=" * 80)
        logger.info("SKIP FINALIZE - Pipeline was skipped")
        logger.info("=" * 80)
        
        # Create empty but complete hot reload memory structure
        hot_reload_memory = {
            "user_id": state["user_id"],
            "generated_at": datetime.now().isoformat(),
            "pipeline_duration_ms": 0,
            "statistics": {},
            "memory_content": {},
            "skipped": True,
            "skip_reason": state.get("stepx", {}).get("reason", "unknown")
        }
        
        # Calculate pipeline duration if possible
        if state["pipeline_started_at"]:
            start = datetime.fromisoformat(state["pipeline_started_at"])
            duration_ms = (datetime.now() - start).total_seconds() * 1000
            hot_reload_memory["pipeline_duration_ms"] = duration_ms
        
        # Add any statistics we have from completed steps
        if state.get("step1"):
            hot_reload_memory["statistics"]["conversations"] = state["step1"].get("conversation_count", 0)
        
        if state.get("step2"):
            hot_reload_memory["statistics"]["keywords"] = state["step2"].get("keyword_count", 0)
        
        # Update state
        state["hot_reload_memory"] = hot_reload_memory
        state["pipeline_completed_at"] = datetime.now().isoformat()
        state["pipeline_status"] = "skipped"
        
        logger.info(f"✅ Pipeline skip finalized - Reason: {hot_reload_memory['skip_reason']}")
        
        return state
    
    async def _finalize(self, state: HotReloadState) -> HotReloadState:
        """Finalize the pipeline and prepare output"""
        logger.info("=" * 80)
        logger.info("FINALIZING PIPELINE")
        logger.info("=" * 80)
        
        # Construct final hot reload memory structure
        hot_reload_memory = {
            "user_id": state["user_id"],
            "generated_at": datetime.now().isoformat(),
            "pipeline_duration_ms": None,
            "statistics": {},
            "memory_content": {}
        }
        
        # Calculate pipeline duration
        if state["pipeline_started_at"]:
            start = datetime.fromisoformat(state["pipeline_started_at"])
            duration_ms = (datetime.now() - start).total_seconds() * 1000
            hot_reload_memory["pipeline_duration_ms"] = duration_ms
        
        # Gather statistics from all steps
        if state["step1"]:
            hot_reload_memory["statistics"]["conversations"] = state["step1"]["conversation_count"]
        
        if state["step2"]:
            hot_reload_memory["statistics"]["keywords"] = state["step2"]["keyword_count"]
        
        if state["step3"]:
            hot_reload_memory["statistics"]["unified_keywords"] = state["step3"]["unified_count"]
        
        if state["step4"]:
            hot_reload_memory["statistics"]["nodes_collected"] = state["step4"]["total_collected"]
            hot_reload_memory["statistics"]["collection_rate"] = state["step4"]["collection_rate"]
        
        # Package memory content
        if state["collected_nodes"]:
            hot_reload_memory["memory_content"]["nodes"] = state["collected_nodes"]
            hot_reload_memory["memory_content"]["node_count"] = len(state["collected_nodes"])
        
        # Update state
        state["hot_reload_memory"] = hot_reload_memory
        state["pipeline_completed_at"] = datetime.now().isoformat()
        state["pipeline_status"] = "completed" if not state.get("error_message") else "failed"
        
        logger.info("✅ Pipeline finalized successfully")
        logger.info(f"Total nodes in memory: {hot_reload_memory.get('memory_content', {}).get('node_count', 0)}")
        
        return state
    
    async def generate_memory(self, user_id: str) -> Dict[str, Any]:
        """
        Main entry point - generates hot reload memory for a user
        
        Args:
            user_id: The user identifier
            
        Returns:
            Complete state with all step results
        """
        logger.info("\n" + "=" * 80)
        logger.info("HOT RELOAD MEMORY GENERATION V2")
        logger.info("=" * 80)
        logger.info(f"User ID: {user_id}")
        logger.info(f"Started at: {datetime.now().isoformat()}")
        
        # Create initial state with only user_id
        initial_state = create_initial_state(user_id)
        
        # Run the graph
        try:
            final_state = await self.compiled_graph.ainvoke(initial_state)
            
            # Return the complete state structure with clear step1, step2, step3, step4 keys
            result = {
                "user_id": final_state["user_id"],
                "pipeline_status": final_state["pipeline_status"],
                "pipeline_started_at": final_state["pipeline_started_at"],
                "pipeline_completed_at": final_state.get("pipeline_completed_at"),
                "pipeline_duration_ms": final_state.get("hot_reload_memory", {}).get("pipeline_duration_ms"),
                
                # Clear step results
                "step1": final_state.get("step1", {}),
                "step2": final_state.get("step2", {}),
                "stepx": final_state.get("stepx", {}),
                "step3": final_state.get("step3", {}),
                "step4": final_state.get("step4", {}),
                "step5": final_state.get("step5", {}),
                
                # Statistics summary
                "statistics": final_state.get("hot_reload_memory", {}).get("statistics", {}),
                
                # Memory content
                "memory_content": final_state.get("hot_reload_memory", {}).get("memory_content", {}),
                
                # Summary from step5
                "summary": final_state.get("step5", {}).get("summary", ""),
                
                # Error info if any
                "error": final_state.get("error_message") is not None,
                "error_message": final_state.get("error_message")
            }
            
            if final_state["pipeline_status"] == "completed":
                logger.info("\n✅ HOT RELOAD MEMORY GENERATION COMPLETED")
            else:
                logger.error(f"\n❌ Pipeline failed: {final_state.get('error_message', 'Unknown error')}")
            
            return result
                
        except Exception as e:
            logger.error(f"\n❌ Unexpected error: {e}")
            return {
                "error": True,
                "error_message": str(e),
                "user_id": user_id,
                "pipeline_status": "failed",
                "step1": {},
                "step2": {},
                "stepx": {},
                "step3": {},
                "step4": {},
                "step5": {},
                "statistics": {},
                "memory_content": {}
            }


