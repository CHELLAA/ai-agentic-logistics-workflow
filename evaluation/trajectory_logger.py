"""Trajectory logger for recording and displaying agent execution steps."""

import time
from rich.console import Console
from rich.table import Table

from storage.sqlite_store import db_uri, insert_trajectory, load_trajectories


class TrajectoryLogger:
    """Logs agent trajectory steps and displays them as a Rich table."""

    def __init__(self):
        self.steps: list[dict] = []
        self.console = Console()

    def log_step(
        self,
        agent_name: str,
        input_data: dict | str,
        output_data: dict | str,
        reasoning: str,
        tool_calls: list[dict],
        duration_ms: float,
        model_name: str,
        success: bool,
        error: str | None = None,
    ) -> dict:
        """Log a single trajectory step."""
        entry = {
            "agent_name": agent_name,
            "input_data": input_data,
            "output_data": output_data,
            "reasoning": reasoning,
            "tool_calls": tool_calls,
            "duration_ms": duration_ms,
            "model_name": model_name,
            "success": success,
            "error": error,
            "timestamp": time.time(),
        }
        self.steps.append(entry)
        return entry

    def save_trajectory(self, scenario_id: str, model_name: str) -> str:
        """Save the current trajectory to SQLite."""

        record = {
            "scenario_id": scenario_id,
            "model_name": model_name,
            "timestamp": time.time(),
            "steps": self.steps,
            "total_steps": len(self.steps),
            "total_duration_ms": sum(s["duration_ms"] for s in self.steps),
        }

        insert_trajectory(record)

        return db_uri()

    def load_trajectory(self, scenario_id: str, model_name: str) -> list[dict]:
        """Load trajectory entries for a specific scenario and model."""
        return load_trajectories(scenario_id, model_name)

    def print_trajectory_table(self, title: str = "Agent Trajectory") -> None:
        """Print a Rich table showing the trajectory of execution."""
        table = Table(title=title, show_lines=True)
        table.add_column("Step", style="cyan", width=6, justify="center")
        table.add_column("Agent", style="magenta", width=22)
        table.add_column("Status", style="bold", width=10, justify="center")
        table.add_column("Duration", style="yellow", width=12, justify="right")
        table.add_column("Tool Calls", style="blue", width=12, justify="center")
        table.add_column("Reasoning Preview", style="white", width=50)

        for i, step in enumerate(self.steps, 1):
            status = "[green]✓ OK[/green]" if step["success"] else "[red]✗ FAIL[/red]"
            duration = f"{step['duration_ms']:.1f} ms"
            tool_count = str(len(step.get("tool_calls", [])))
            reasoning = step.get("reasoning", "")
            if len(reasoning) > 47:
                reasoning = reasoning[:47] + "..."

            table.add_row(str(i), step["agent_name"], status, duration, tool_count, reasoning)

        self.console.print(table)

    def load_from_state_trajectory(self, trajectory: list[dict]) -> None:
        """Load trajectory steps from the graph state trajectory list."""
        self.steps = []
        for entry in trajectory:
            self.steps.append({
                "agent_name": entry.get("agent", entry.get("step", "unknown")),
                "input_data": entry.get("input", {}),
                "output_data": entry.get("output", {}),
                "reasoning": entry.get("reasoning", ""),
                "tool_calls": entry.get("tool_calls", []),
                "duration_ms": entry.get("duration_ms", 0),
                "model_name": entry.get("model_name", "unknown"),
                "success": entry.get("success", True),
                "error": entry.get("error"),
                "timestamp": entry.get("timestamp", time.time()),
            })
