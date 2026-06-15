"""
Hot Reload Memory State Definition V2
重新设计的 state 结构，确保每个步骤独立返回结果

Core Principles:
1. Graph entry point only needs user_id
2. Each step returns independent dict, doesn't modify state
3. Graph manages adding step results to state
"""

from typing import TypedDict, List, Dict, Any, Optional
from datetime import datetime


class HotReloadState(TypedDict):
    """
    主 State 定义 - 图的完整状态
    
    Entry point: 只需要 user_id
    Each step adds its result under stepN key
    """
    # ========== ENTRY POINT ==========
    user_id: str  # The ONLY required input
    
    # ========== STEP RESULTS ==========
    # Each step returns a dict that gets stored here
    step1: Optional[Dict[str, Any]]  # Conversation extraction result
    step2: Optional[Dict[str, Any]]  # Keyword extraction result
    stepx: Optional[Dict[str, Any]]  # Determination result (continue/skip)
    step3: Optional[Dict[str, Any]]  # Keyword unification result
    step4: Optional[Dict[str, Any]]  # Spread collection result
    step5: Optional[Dict[str, Any]]  # Summary generation result
    
    # ========== INTERMEDIATE DATA ==========
    # Data passed between steps (extracted from step results)
    conversations: Optional[List[Dict[str, Any]]]  # From step1
    keywords: Optional[List[Dict[str, Any]]]      # From step2, updated by step3
    jump_allocations: Optional[List[int]]          # From step3 (via lookup table)
    collected_nodes: Optional[List[Dict[str, Any]]]  # From step4
    
    # ========== FINAL OUTPUT ==========
    hot_reload_memory: Optional[Dict[str, Any]]  # Final structured memory
    
    # ========== METADATA ==========
    pipeline_started_at: Optional[str]
    pipeline_completed_at: Optional[str]
    pipeline_status: Optional[str]  # "running", "completed", "failed"
    error_message: Optional[str]


# ========== STEP RESULT SCHEMAS ==========

class Step1Result(TypedDict):
    """Step 1: Conversation Extraction Result"""
    conversations: List[Dict[str, Any]]
    conversation_count: int
    total_messages: int
    time_range: Dict[str, str]  # start_time, end_time
    extraction_method: str  # "database" or "mock"
    executed_at: str
    execution_time_ms: float
    

class Step2Result(TypedDict):
    """Step 2: Keyword Extraction Result"""
    keywords: List[Dict[str, Any]]  # List of keyword objects
    keyword_count: int
    score_distribution: Dict[int, int]  # score -> count
    extraction_model: str
    token_usage: Dict[str, int]  # prompt_tokens, completion_tokens, total_tokens
    executed_at: str
    execution_time_ms: float


class Step3Result(TypedDict):
    """Step 3: Keyword Unification Result"""
    keywords: List[Dict[str, Any]]  # Updated keyword list with entities
    jump_allocations: List[int]  # Jump counts from lookup table
    unified_count: int
    unmatched_count: int
    similarity_threshold: float
    executed_at: str
    execution_time_ms: float


class Step4Result(TypedDict):
    """Step 4: Spread Collection Result"""
    spread_results: List[Dict[str, Any]]  # Detailed spread results
    collected_nodes: List[Dict[str, Any]]  # All collected nodes
    total_required: int
    total_collected: int
    collection_rate: float
    stopped_early_count: int
    executed_at: str
    execution_time_ms: float


class StepXResult(TypedDict):
    """Step X: Determination Result"""
    should_continue: bool  # Whether to continue the pipeline
    reason: str  # Reason for the decision
    new_keywords_count: int  # Number of new keywords from last 5 conversations
    new_unique_count: int  # Number of unique new keywords
    cached_keywords_count: int  # Number of cached keywords
    overlap_count: int  # Number of overlapping keywords
    comparison_details: Dict[str, Any]  # Detailed comparison data
    executed_at: str
    execution_time_ms: float


class Step5Result(TypedDict):
    """Step 5: Summary Generation Result"""
    summary: str  # The generated summary
    summary_length: int  # Length in characters
    node_count: int  # Number of nodes processed
    target_chars: int  # Target character count
    token_usage: Dict[str, int]  # Token usage stats
    model_used: str
    provider: str
    executed_at: str
    execution_time_ms: float


# ========== STEP INTERFACE ==========

class StepInterface:
    """
    统一的步骤接口
    每个步骤都应该实现这个接口
    """
    
    async def execute(self, user_id: str, dependencies: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute the step with minimal dependencies
        
        Args:
            user_id: User identifier
            dependencies: Required data from previous steps
                        (e.g., conversations, keywords, etc.)
        
        Returns:
            Independent result dict for this step
        """
        raise NotImplementedError


# ========== HELPER FUNCTIONS ==========

def create_initial_state(user_id: str) -> HotReloadState:
    """Create initial state with only user_id"""
    return HotReloadState(
        user_id=user_id,
        step1=None,
        step2=None,
        stepx=None,
        step3=None,
        step4=None,
        step5=None,
        conversations=None,
        keywords=None,
        jump_allocations=None,
        collected_nodes=None,
        hot_reload_memory=None,
        pipeline_started_at=datetime.now().isoformat(),
        pipeline_completed_at=None,
        pipeline_status="running",
        error_message=None
    )


def extract_dependencies(state: HotReloadState, step_name: str) -> Dict[str, Any]:
    """
    Extract required dependencies for a specific step
    
    This centralizes the logic for what each step needs
    """
    dependencies = {"user_id": state["user_id"]}
    
    if step_name == "step1":
        # Step 1 only needs user_id
        pass
        
    elif step_name == "step2":
        # Step 2 needs conversations from step1
        if state["step1"]:
            dependencies["conversations"] = state["step1"]["conversations"]
            
    elif step_name == "stepx":
        # StepX needs step2 result for last5_keywords
        if state["step2"]:
            dependencies["step2"] = state["step2"]
            
    elif step_name == "step3":
        # Step 3 needs keywords from step2
        if state["step2"]:
            dependencies["keywords"] = state["step2"]["keywords"]
            
    elif step_name == "step4":
        # Step 4 needs unified keywords and jump allocations from step3
        if state["step3"]:
            dependencies["keywords"] = state["step3"]["keywords"]
            dependencies["jump_allocations"] = state["step3"]["jump_allocations"]
            
    elif step_name == "step5":
        # Step 5 needs the final memory content (nodes)
        if state.get("hot_reload_memory"):
            dependencies["memory_content"] = state["hot_reload_memory"].get("memory_content", {})
    
    return dependencies


def update_state_with_result(state: HotReloadState, step_name: str, result: Dict[str, Any]) -> HotReloadState:
    """
    Update state with step result
    Graph calls this after each step execution
    """
    # Store the complete result
    state[step_name] = result
    
    # Extract key data for easy access by other steps
    if step_name == "step1" and result:
        state["conversations"] = result.get("conversations", [])
        
    elif step_name == "step2" and result:
        state["keywords"] = result.get("keywords", [])
        
    elif step_name == "stepx" and result:
        # StepX doesn't update intermediate data, just records decision
        pass
        
    elif step_name == "step3" and result:
        state["keywords"] = result.get("keywords", [])  # Updated keywords
        state["jump_allocations"] = result.get("jump_allocations", [])
        
    elif step_name == "step4" and result:
        state["collected_nodes"] = result.get("collected_nodes", [])
    
    return state