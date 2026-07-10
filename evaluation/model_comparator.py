"""Model comparator for side-by-side evaluation of Azure, Gemini, and Llama."""

import json
import time
from datetime import datetime, timezone
from pathlib import Path

from rich.console import Console
from rich.table import Table

from evaluation.metrics import TrajectoryMetrics
from evaluation.trajectory_logger import TrajectoryLogger


class ComparisonResult:
    """Holds comparison results across evaluated models."""

    def __init__(self):
        self.scenario_results: list[dict] = []
        self.azure_aggregate: dict = {}
        self.gemini_aggregate: dict = {}
        self.llama_aggregate: dict = {}

    def add_scenario(
        self,
        scenario_id: str,
        azure_metrics: dict,
        gemini_metrics: dict,
        llama_metrics: dict,
    ):
        self.scenario_results.append({
            "scenario_id": scenario_id,
            "azure": azure_metrics,
            "gemini": gemini_metrics,
            "llama": llama_metrics,
        })

    def compute_aggregates(self):
        """Compute average metrics across all scenarios for each model."""
        if not self.scenario_results:
            return

        metric_keys = [
            "tool_call_accuracy", "reasoning_coherence_score", "error_recovery_rate",
            "step_efficiency", "avg_latency_per_step_ms", "total_execution_time_ms",
            "task_completion_rate", "overall_score",
        ]

        for model_key in ("azure", "gemini", "llama"):
            agg = {}
            for key in metric_keys:
                values = [r[model_key].get(key, 0) for r in self.scenario_results]
                agg[key] = round(sum(values) / len(values), 2) if values else 0
            if model_key == "azure":
                self.azure_aggregate = agg
            elif model_key == "gemini":
                self.gemini_aggregate = agg
            else:
                self.llama_aggregate = agg


class ModelComparator:
    """Compare Azure GPT-5.1, Google Gemini, and Llama on the same scenarios."""

    def __init__(self):
        self.console = Console()

    def run_comparison(self, scenarios: list[dict]) -> ComparisonResult:
        """Run all scenarios through both models and collect metrics."""
        from graph.workflow import build_workflow

        result = ComparisonResult()

        for i, scenario in enumerate(scenarios):
            scenario_id = scenario.get("alert_id", f"scenario_{i}")
            self.console.print(f"\n[bold cyan]═══ Scenario {i + 1}/{len(scenarios)}: {scenario_id} ═══[/bold cyan]")

            model_metrics = {}

            for model_name in ("azure", "gemini", "llama"):
                self.console.print(f"\n  [yellow]▶ Running with {model_name}...[/yellow]")
                logger = TrajectoryLogger()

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

                try:
                    app = build_workflow()
                    final_state = app.invoke(initial_state)
                    trajectory = final_state.get("trajectory", [])
                    logger.load_from_state_trajectory(trajectory)
                    logger.save_trajectory(scenario_id, model_name)

                    metrics = TrajectoryMetrics(trajectory=logger.steps)
                    model_metrics[model_name] = metrics.to_dict()

                    self.console.print(f"    [green]✓ Completed ({metrics.total_execution_time_ms:.0f} ms)[/green]")
                except Exception as e:
                    self.console.print(f"    [red]✗ Failed: {e}[/red]")
                    model_metrics[model_name] = {
                        "tool_call_accuracy": 0, "reasoning_coherence_score": 0,
                        "error_recovery_rate": 0, "step_efficiency": 0,
                        "avg_latency_per_step_ms": 0, "total_execution_time_ms": 0,
                        "task_completion_rate": 0, "overall_score": 0,
                    }

            result.add_scenario(
                scenario_id,
                model_metrics.get("azure", {}),
                model_metrics.get("gemini", {}),
                model_metrics.get("llama", {}),
            )

        result.compute_aggregates()
        return result

    def generate_report(self, comparison_result: ComparisonResult) -> str:
        """Print a Rich comparison table and save results to JSON."""
        azure = comparison_result.azure_aggregate
        gemini = comparison_result.gemini_aggregate
        llama = comparison_result.llama_aggregate

        table = Table(title="Model Comparison: Azure GPT-5.1 vs Gemini vs Llama", show_lines=True)
        table.add_column("Metric", style="bold", width=28)
        table.add_column("Azure GPT-5.1", style="cyan", width=16, justify="center")
        table.add_column("Gemini 2.5 Flash", style="green", width=16, justify="center")
        table.add_column("Llama 3.1 8B", style="yellow", width=16, justify="center")
        table.add_column("Winner", style="bold magenta", width=18, justify="center")

        metrics_display = [
            ("Tool Call Accuracy", "tool_call_accuracy", "%", True),
            ("Reasoning Coherence", "reasoning_coherence_score", "/5", True),
            ("Error Recovery Rate", "error_recovery_rate", "%", True),
            ("Step Efficiency", "step_efficiency", "%", True),
            ("Avg Latency/Step", "avg_latency_per_step_ms", " ms", False),  # Lower is better
            ("Total Execution Time", "total_execution_time_ms", " ms", False),
            ("Task Completion Rate", "task_completion_rate", "%", True),
            ("Overall Score", "overall_score", "", True),
        ]

        for display_name, key, suffix, higher_is_better in metrics_display:
            a_val = azure.get(key, 0)
            g_val = gemini.get(key, 0)
            l_val = llama.get(key, 0)

            if key == "reasoning_coherence_score":
                a_str = f"{a_val:.1f}/5"
                g_str = f"{g_val:.1f}/5"
                l_str = f"{l_val:.1f}/5"
            elif suffix == " ms":
                a_str = f"{a_val:.1f}{suffix}"
                g_str = f"{g_val:.1f}{suffix}"
                l_str = f"{l_val:.1f}{suffix}"
            elif suffix == "%":
                a_str = f"{a_val:.1f}{suffix}"
                g_str = f"{g_val:.1f}{suffix}"
                l_str = f"{l_val:.1f}{suffix}"
            else:
                a_str = f"{a_val:.1f}"
                g_str = f"{g_val:.1f}"
                l_str = f"{l_val:.1f}"

            model_values = {
                "Azure GPT-5.1": a_val,
                "Gemini": g_val,
                "Llama": l_val,
            }
            if higher_is_better:
                max_val = max(model_values.values())
                winners = [name for name, value in model_values.items() if value == max_val]
            else:
                min_val = min(model_values.values())
                winners = [name for name, value in model_values.items() if value == min_val]

            winner = "Tie" if len(winners) > 1 else winners[0]

            table.add_row(display_name, a_str, g_str, l_str, winner)

        self.console.print("\n")
        self.console.print(table)

        # Save to JSON
        results_dir = Path("evaluation/results")
        results_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        report_path = results_dir / f"comparison_{timestamp}.json"

        report_data = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "scenarios_count": len(comparison_result.scenario_results),
            "azure_aggregate": azure,
            "gemini_aggregate": gemini,
            "llama_aggregate": llama,
            "per_scenario": comparison_result.scenario_results,
        }

        with open(report_path, "w") as f:
            json.dump(report_data, f, indent=2)

        self.console.print(f"\n[dim]Report saved to: {report_path}[/dim]")
        return str(report_path)
