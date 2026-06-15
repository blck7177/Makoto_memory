#!/usr/bin/env python3
"""
Hot Reload Memory Pipeline Test Runner
优雅地展示整个图的测试过程

User ID: 8f38b01d-fed5-4ddd-80bd-4474f8f12163
"""

import asyncio
import json
import os
import sys
import time
from datetime import datetime
from typing import Dict, Any
try:
    from rich.console import Console
    from rich.table import Table
    from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TimeElapsedColumn
    from rich.panel import Panel
    from rich.layout import Layout
    from rich.live import Live
    from rich.text import Text
    from rich import box
except ImportError:
    print("Installing rich library...")
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "rich"])
    from rich.console import Console
    from rich.table import Table
    from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TimeElapsedColumn
    from rich.panel import Panel
    from rich.layout import Layout
    from rich.live import Live
    from rich.text import Text
    from rich import box

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

# Set API keys
os.environ.setdefault('OPENAI_API_KEY', os.getenv('OPENAI_API_KEY', ''))
os.environ.setdefault('GEMINI_API_KEY', os.getenv('GEMINI_API_KEY', ''))

from hot_reload_graph_v2 import HotReloadMemoryGraph

# Initialize Rich console
console = Console()

# Hard-coded user ID
USER_ID = "8f38b01d-fed5-4ddd-80bd-4474f8f12163"


class PipelineVisualizer:
    """Beautiful visualization for the pipeline execution"""
    
    def __init__(self):
        self.console = Console()
        self.steps = [
            {"name": "Step 1: Conversation Extraction", "status": "pending", "result": None},
            {"name": "Step 2: Keyword Extraction", "status": "pending", "result": None},
            {"name": "Step 3: Keyword Unification", "status": "pending", "result": None},
            {"name": "Step 4: Node Collection", "status": "pending", "result": None},
            {"name": "Step 5: Summary Generation", "status": "pending", "result": None},
            {"name": "Step 6: Finalization", "status": "pending", "result": None}
        ]
        self.current_step = 0
        self.start_time = None
        
    def start(self):
        """Start the pipeline visualization"""
        self.start_time = time.time()
        self.console.print("\n")
        self.console.print(Panel.fit(
            f"[bold cyan]🚀 HOT RELOAD MEMORY PIPELINE[/bold cyan]\n"
            f"[yellow]User ID:[/yellow] {USER_ID}\n"
            f"[yellow]Started:[/yellow] {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            border_style="cyan",
            box=box.ROUNDED
        ))
        self.console.print("\n")
    
    def update_step(self, step_index: int, status: str, result: Dict[str, Any] = None):
        """Update step status and result"""
        if step_index < len(self.steps):
            self.steps[step_index]["status"] = status
            if result:
                self.steps[step_index]["result"] = result
    
    def display_progress(self):
        """Display current progress"""
        # Create progress table
        table = Table(title="Pipeline Progress", box=box.ROUNDED, border_style="blue")
        table.add_column("Step", style="cyan", width=35)
        table.add_column("Status", width=15)
        table.add_column("Details", width=40)
        
        for i, step in enumerate(self.steps):
            status_display = self._get_status_display(step["status"])
            details = self._get_step_details(i, step)
            
            # Highlight current step
            if i == self.current_step and step["status"] == "running":
                table.add_row(
                    f"[bold]{step['name']}[/bold]",
                    status_display,
                    details,
                    style="yellow"
                )
            else:
                table.add_row(step["name"], status_display, details)
        
        self.console.print(table)
    
    def _get_status_display(self, status: str) -> str:
        """Get formatted status display"""
        status_map = {
            "pending": "[dim]⏳ Pending[/dim]",
            "running": "[yellow]🔄 Running...[/yellow]",
            "completed": "[green]✅ Completed[/green]",
            "failed": "[red]❌ Failed[/red]"
        }
        return status_map.get(status, status)
    
    def _get_step_details(self, index: int, step: Dict) -> str:
        """Get step details for display"""
        if step["result"] is None:
            return "[dim]-[/dim]"
        
        result = step["result"]
        
        if index == 0:  # Conversation Extraction
            count = result.get("conversation_count", 0)
            messages = result.get("total_messages", 0)
            return f"{count} conversations, {messages} messages"
        
        elif index == 1:  # Keyword Extraction
            all_count = result.get("all_keyword_count", 0)
            last5_count = result.get("last5_keyword_count", 0)
            return f"{all_count} all, {last5_count} last5 keywords"
        
        elif index == 2:  # StepX Determination
            should_continue = result.get("should_continue", True)
            new_count = result.get("new_unique_count", 0)
            reason = result.get("reason", "")
            if should_continue:
                return f"✅ Continue ({new_count} new keywords)"
            else:
                return f"⏭️ Skip ({reason})"
        
        elif index == 3:  # Keyword Unification
            unified = result.get("unified_count", 0)
            total_jumps = result.get("total_jumps_allocated", 0)
            return f"{unified} unified, {total_jumps} jumps allocated"
        
        elif index == 4:  # Node Collection
            collected = result.get("total_collected", 0)
            required = result.get("total_required", 0)
            rate = result.get("collection_rate", 0) * 100
            return f"{collected}/{required} nodes ({rate:.1f}%)"
        
        elif index == 5:  # Summary Generation
            summary_length = result.get("summary_length", 0)
            target_chars = result.get("target_chars", 0)
            return f"{summary_length}/{target_chars} chars"
        
        elif index == 6:  # Finalization
            nodes = result.get("memory_content", {}).get("node_count", 0)
            return f"{nodes} nodes in memory"
        
        return ""
    
    def display_final_results(self, result: Dict[str, Any]):
        """Display final results"""
        elapsed = time.time() - self.start_time
        
        if result.get("error"):
            self.console.print(Panel(
                f"[red]❌ Pipeline Failed[/red]\n"
                f"Error: {result.get('error_message', 'Unknown error')}",
                border_style="red",
                box=box.ROUNDED
            ))
        else:
            # Success panel
            stats = result.get("statistics", {})
            
            # Create statistics table
            stats_table = Table(box=box.SIMPLE, show_header=False)
            stats_table.add_column("Metric", style="cyan")
            stats_table.add_column("Value", style="yellow")
            
            stats_table.add_row("Conversations", str(stats.get("conversations", 0)))
            stats_table.add_row("Keywords", str(stats.get("keywords", 0)))
            stats_table.add_row("Unified Keywords", str(stats.get("unified_keywords", 0)))
            stats_table.add_row("Nodes Collected", str(stats.get("nodes_collected", 0)))
            stats_table.add_row("Collection Rate", f"{stats.get('collection_rate', 0)*100:.1f}%")
            stats_table.add_row("Pipeline Duration", f"{result.get('pipeline_duration_ms', 0):.2f} ms")
            stats_table.add_row("Total Time", f"{elapsed:.2f} seconds")
            
            self.console.print("\n")
            self.console.print(Panel(
                stats_table,
                title="[bold green]✅ Pipeline Completed Successfully[/bold green]",
                border_style="green",
                box=box.ROUNDED
            ))
    
    def display_sample_nodes(self, nodes: list):
        """Display sample nodes from the result"""
        if not nodes:
            return
        
        self.console.print("\n")
        self.console.print(Panel.fit(
            "[bold cyan]📝 Sample Collected Nodes (First 3)[/bold cyan]",
            border_style="cyan"
        ))
        
        for i, node in enumerate(nodes[:3], 1):
            self.console.print(f"\n[yellow]{i}.[/yellow] [bold]{node.get('label', 'No label')}[/bold]")
            self.console.print(f"   Schema: {node.get('schema', 'N/A')}")
            self.console.print(f"   Topic: {node.get('topic', 'N/A')}")
            self.console.print(f"   Type: {node.get('node_type', 'N/A')}")


class MockStateMonitor:
    """Monitor state changes during pipeline execution"""
    
    def __init__(self, visualizer: PipelineVisualizer):
        self.visualizer = visualizer
        self.step_mapping = {
            "step1": 0,
            "step2": 1,
            "stepx": 2,
            "step3": 3,
            "step4": 4,
            "step5": 5,
            "finalize": 6
        }
    
    async def monitor_pipeline(self, graph: HotReloadMemoryGraph):
        """Hook into the graph execution to monitor progress"""
        # This is a simplified monitor - in production you'd hook into actual graph events
        
        # Override graph methods to add monitoring
        original_step1 = graph._step1_wrapper
        original_step2 = graph._step2_wrapper
        original_stepx = graph._stepx_wrapper
        original_step3 = graph._step3_wrapper
        original_step4 = graph._step4_wrapper
        original_step5 = graph._step5_wrapper
        original_finalize = graph._finalize
        
        async def monitored_step1(state):
            self.visualizer.current_step = 0
            self.visualizer.update_step(0, "running")
            self.visualizer.display_progress()
            
            result_state = await original_step1(state)
            
            if result_state.get("step1"):
                self.visualizer.update_step(0, "completed", result_state["step1"])
            else:
                self.visualizer.update_step(0, "failed")
            
            return result_state
        
        async def monitored_step2(state):
            self.visualizer.current_step = 1
            self.visualizer.update_step(1, "running")
            self.visualizer.display_progress()
            
            result_state = await original_step2(state)
            
            if result_state.get("step2"):
                self.visualizer.update_step(1, "completed", result_state["step2"])
            else:
                self.visualizer.update_step(1, "failed")
            
            return result_state
        
        async def monitored_stepx(state):
            self.visualizer.current_step = 2
            self.visualizer.update_step(2, "running")
            self.visualizer.display_progress()
            
            result_state = await original_stepx(state)
            
            if result_state.get("stepx"):
                self.visualizer.update_step(2, "completed", result_state["stepx"])
            else:
                self.visualizer.update_step(2, "failed")
            
            return result_state
        
        async def monitored_step3(state):
            self.visualizer.current_step = 3
            self.visualizer.update_step(3, "running")
            self.visualizer.display_progress()
            
            result_state = await original_step3(state)
            
            if result_state.get("step3"):
                self.visualizer.update_step(3, "completed", result_state["step3"])
            else:
                self.visualizer.update_step(3, "failed")
            
            return result_state
        
        async def monitored_step4(state):
            self.visualizer.current_step = 4
            self.visualizer.update_step(4, "running")
            self.visualizer.display_progress()
            
            result_state = await original_step4(state)
            
            if result_state.get("step4"):
                self.visualizer.update_step(4, "completed", result_state["step4"])
            else:
                self.visualizer.update_step(4, "failed")
            
            return result_state
        
        async def monitored_step5(state):
            self.visualizer.current_step = 5
            self.visualizer.update_step(5, "running")
            self.visualizer.display_progress()
            
            result_state = await original_step5(state)
            
            if result_state.get("step5"):
                self.visualizer.update_step(5, "completed", result_state["step5"])
            else:
                self.visualizer.update_step(5, "failed")
            
            return result_state
        
        async def monitored_finalize(state):
            self.visualizer.current_step = 6
            self.visualizer.update_step(6, "running")
            self.visualizer.display_progress()
            
            result_state = await original_finalize(state)
            
            if result_state.get("hot_reload_memory"):
                # For finalization, we just track the memory content
                memory_content = result_state["hot_reload_memory"].get("memory_content", {})
                self.visualizer.update_step(6, "completed", {"memory_content": memory_content})
            else:
                self.visualizer.update_step(6, "failed")
            
            return result_state
        
        # Replace methods with monitored versions
        graph._step1_wrapper = monitored_step1
        graph._step2_wrapper = monitored_step2
        graph._stepx_wrapper = monitored_stepx
        graph._step3_wrapper = monitored_step3
        graph._step4_wrapper = monitored_step4
        graph._step5_wrapper = monitored_step5
        graph._finalize = monitored_finalize


async def main():
    """Main test runner with beautiful visualization"""
    
    # Initialize visualizer
    visualizer = PipelineVisualizer()
    visualizer.start()
    
    try:
        # Initialize graph
        console.print("[cyan]Initializing Hot Reload Memory Graph...[/cyan]")
        graph = HotReloadMemoryGraph()
        
        # Set up monitoring
        monitor = MockStateMonitor(visualizer)
        await monitor.monitor_pipeline(graph)
        
        # Display initial state
        visualizer.display_progress()
        
        # Run the pipeline
        console.print("\n[cyan]Starting pipeline execution...[/cyan]\n")
        result = await graph.generate_memory(USER_ID)
        
        # Display final results
        visualizer.display_final_results(result)
        
        # Save results to file
        # Use /tmp directory in container to avoid permission issues
        output_dir = "/tmp/hot_reload_test"
        os.makedirs(output_dir, exist_ok=True)
        output_file = f"{output_dir}/hot_reload_result_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
        try:
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
            console.print(f"\n[green]📁 Results saved to:[/green] {output_file}")
        except PermissionError:
            # If still permission error, save to /tmp directly
            output_file = f"/tmp/hot_reload_result_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
            console.print(f"\n[green]📁 Results saved to:[/green] {output_file}")
        
        # Display sample nodes if available
        if not result.get("error") and result.get("memory_content", {}).get("nodes"):
            visualizer.display_sample_nodes(result["memory_content"]["nodes"])
        
        console.print("\n[bold cyan]🎉 Test completed![/bold cyan]\n")
        
    except Exception as e:
        console.print(f"\n[red]❌ Unexpected error: {e}[/red]")
        import traceback
        console.print(traceback.format_exc())
        
    except KeyboardInterrupt:
        console.print("\n[yellow]⚠️ Test interrupted by user[/yellow]")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        console.print("\n[yellow]Goodbye! 👋[/yellow]")