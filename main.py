"""Main entry point for the Autonomous Logistics Disruption Handler."""

import argparse
import json
import sys
import time
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from config.llm_factory import init_cache
from evaluation.model_comparator import ModelComparator
from evaluation.metrics import TrajectoryMetrics
from evaluation.trajectory_logger import TrajectoryLogger
from graph.workflow import build_workflow

# Initialize LLM cache at startup
init_cache()

console = Console(force_terminal=True)


def load_scenarios() -> list[dict]:
    """Load all disruption scenarios from mock_alerts.json."""
    alerts_path = Path(__file__).parent / "data" / "mock_alerts.json"
    with open(alerts_path, "r") as f:
        return json.load(f)


def run_single_scenario(scenario: dict, model_name: str) -> dict:
    """Run a single disruption scenario through the workflow.

    Returns the final state dictionary.
    """
    console.print(Panel(
        f"[bold]Alert:[/bold] {scenario.get('alert_id')}\n"
        f"[bold]Carrier:[/bold] {scenario.get('carrier_name')}\n"
        f"[bold]Route:[/bold] {scenario.get('origin')} -> {scenario.get('destination')}\n"
        f"[bold]Disruption:[/bold] {scenario.get('disruption_type')} ({scenario.get('severity')})\n"
        f"[bold]Model:[/bold] {model_name}",
        title="Logistics Disruption Handler",
        border_style="cyan",
    ))

    initial_state = {
        "alert": scenario,
        "analysis_result": {},
        "alternative_routes": [],
        "selected_route": {},
        "execution_status": "",
        "notification_sent": False,
        "error_message": None,
        "retry_count": 0,
        "trajectory": [],
        "current_agent": "",
        "model_name": model_name,
        "start_time": time.time(),
    }

    app = build_workflow()
    final_state = app.invoke(initial_state)
    return final_state


def print_execution_summary(final_state: dict) -> None:
    """Print a summary of the execution results."""
    # Trajectory table
    logger = TrajectoryLogger()
    logger.load_from_state_trajectory(final_state.get("trajectory", []))
    logger.print_trajectory_table(
        title=f"Trajectory — {final_state.get('model_name', 'unknown').upper()}"
    )

    # Metrics
    metrics = TrajectoryMetrics(trajectory=logger.steps)
    metrics_dict = metrics.to_dict()

    metrics_table = Table(title="Evaluation Metrics", show_lines=True)
    metrics_table.add_column("Metric", style="bold", width=28)
    metrics_table.add_column("Value", style="cyan", width=16, justify="right")

    metrics_table.add_row("Tool Call Accuracy", f"{metrics_dict['tool_call_accuracy']:.1f}%")
    metrics_table.add_row("Reasoning Coherence", f"{metrics_dict['reasoning_coherence_score']:.2f}/5")
    metrics_table.add_row("Error Recovery Rate", f"{metrics_dict['error_recovery_rate']:.1f}%")
    metrics_table.add_row("Step Efficiency", f"{metrics_dict['step_efficiency']:.1f}%")
    metrics_table.add_row("Avg Latency/Step", f"{metrics_dict['avg_latency_per_step_ms']:.1f} ms")
    metrics_table.add_row("Total Execution Time", f"{metrics_dict['total_execution_time_ms']:.1f} ms")
    metrics_table.add_row("Task Completion", f"{metrics_dict['task_completion_rate']:.0f}%")
    metrics_table.add_row("Overall Score", f"{metrics_dict['overall_score']:.1f}")

    console.print(metrics_table)

    # Final status
    status = final_state.get("execution_status", "UNKNOWN")
    color = "green" if status == "SUCCESS" else "red" if "FAIL" in status else "yellow"
    console.print(f"\n[bold {color}]Final Status: {status}[/bold {color}]")

    selected = final_state.get("selected_route", {})
    if selected:
        console.print(f"[dim]Selected Carrier: {selected.get('carrier_id', 'N/A')}[/dim]")
        console.print(f"[dim]Confirmation: {selected.get('confirmation_number', 'N/A')}[/dim]")
        console.print(f"[dim]Estimated Time: {selected.get('estimated_time_hours', 'N/A')} hours[/dim]")
        console.print(f"[dim]Estimated Cost: Rs.{selected.get('estimated_cost', 'N/A')}[/dim]")

    if final_state.get("notification_sent"):
        console.print("[green][OK] Notifications sent to all stakeholders[/green]")


def main():
    parser = argparse.ArgumentParser(
        description="Autonomous Logistics Disruption Handler",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python main.py --scenario 0 --model azure\n"
            "  python main.py --scenario 2 --model gemini\n"
            "  python main.py --scenario 3 --model llama\n"
            "  python main.py --evaluate\n"
        ),
    )
    parser.add_argument(
        "--scenario", type=int, default=0,
        help="Scenario index (0-14) from mock_alerts.json (default: 0)",
    )
    parser.add_argument(
        "--model",
        type=str,
        default="azure",
        choices=["azure", "gemini", "llama", "both", "all"],
        help="Model to use: azure, gemini, llama, both (azure+gemini), or all (default: azure)",
    )
    parser.add_argument(
        "--evaluate", action="store_true",
        help="Run full model comparison evaluation on all scenarios",
    )

    args = parser.parse_args()
    scenarios = load_scenarios()

    if args.evaluate:
        console.print("\n[bold magenta]═══ Full Model Comparison Evaluation ═══[/bold magenta]\n")
        comparator = ModelComparator()
        result = comparator.run_comparison(scenarios)
        comparator.generate_report(result)
        return

    if args.scenario < 0 or args.scenario >= len(scenarios):
        console.print(f"[red]Error: Scenario index must be between 0 and {len(scenarios) - 1}[/red]")
        sys.exit(1)

    scenario = scenarios[args.scenario]

    if args.model in ("both", "all"):
        run_models = ("azure", "gemini") if args.model == "both" else ("azure", "gemini", "llama")
        for model in run_models:
            console.print(f"\n[bold]{'═' * 60}[/bold]")
            final_state = run_single_scenario(scenario, model)
            print_execution_summary(final_state)
    else:
        final_state = run_single_scenario(scenario, args.model)
        print_execution_summary(final_state)


if __name__ == "__main__":
    main()
