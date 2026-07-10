"""Metrics calculation for trajectory-based evaluation."""

from dataclasses import dataclass, field


@dataclass
class TrajectoryMetrics:
    """Calculate evaluation metrics from a trajectory log."""

    trajectory: list[dict] = field(default_factory=list)

    @property
    def tool_call_accuracy(self) -> float:
        """Percentage of tool calls that succeeded and returned useful data."""
        total = 0
        correct = 0
        for step in self.trajectory:
            for tc in step.get("tool_calls", []):
                total += 1
                if tc.get("success", False) and tc.get("tool_output") is not None:
                    correct += 1
        if total == 0:
            return 100.0
        return round((correct / total) * 100, 2)

    @property
    def reasoning_coherence_score(self) -> float:
        """Average coherence score (1-5) based on entity coverage and logical structure."""
        scores = []
        for step in self.trajectory:
            input_data = step.get("input_data", step.get("input", {}))
            reasoning = step.get("reasoning", "")

            if not reasoning:
                scores.append(1.0)
                continue

            # Extract key entities from input data
            entities = set()
            if isinstance(input_data, dict):
                for key in ("carrier_name", "carrier_id", "alert_id",
                            "disruption_type", "origin", "destination",
                            "route", "route_id", "severity",
                            "disrupted_carrier", "carrier", "execution_status"):
                    val = input_data.get(key)
                    if val and isinstance(val, str):
                        entities.add(val.lower())
                # Also grab any string values not yet captured
                for val in input_data.values():
                    if isinstance(val, str) and len(val) > 2:
                        entities.add(val.lower())
            else:
                # Fallback: split string input into tokens
                input_str = str(input_data).lower()
                entities = {
                    w for w in input_str.replace(",", " ").replace(":", " ").split()
                    if len(w) > 3
                }

            reasoning_lower = reasoning.lower()

            # Entity coverage score (0-3)
            if entities:
                found = sum(1 for e in entities if e in reasoning_lower)
                entity_score = (found / len(entities)) * 3.0
            else:
                entity_score = 1.5  # neutral when no entities to check

            # Logical structure score (0-2)
            logical_words = [
                "because", "therefore", "recommend", "impact", "severity",
                "necessary", "required", "reroute", "rerouting", "affected",
                "selected", "found", "alternative", "success", "failed",
                "estimated", "delay", "urgent", "critical", "parsed",
                "disruption", "carrier", "shipment", "notification",
                "executed", "sent", "confirmed", "evaluated",
            ]
            logical_found = sum(1 for w in logical_words if w in reasoning_lower)
            logical_score = min(2.0, logical_found) if logical_found <= 2 else 2.0

            score = min(5.0, max(1.0, entity_score + logical_score))
            scores.append(round(score, 2))

        if not scores:
            return 3.0
        return round(sum(scores) / len(scores), 2)

    @property
    def error_recovery_rate(self) -> float:
        """Percentage of errors that were recovered from."""
        total_errors = 0
        recovered = 0

        for i, step in enumerate(self.trajectory):
            if not step.get("success", True):
                total_errors += 1
                # Check if a subsequent step with the same agent succeeded
                agent = step.get("agent_name", step.get("agent", ""))
                for later in self.trajectory[i + 1:]:
                    later_agent = later.get("agent_name", later.get("agent", ""))
                    if later_agent == agent and later.get("success", False):
                        recovered += 1
                        break
                    # Or if any later step succeeded (recovery via different path)
                    if later.get("success", True):
                        recovered += 1
                        break

            # Also check tool-level errors
            for tc in step.get("tool_calls", []):
                if not tc.get("success", True):
                    total_errors += 1
                    # Check if there's a subsequent successful tool call
                    tool_name = tc.get("tool_name", "")
                    idx = step.get("tool_calls", []).index(tc)
                    remaining = step.get("tool_calls", [])[idx + 1:]
                    for later_tc in remaining:
                        if later_tc.get("tool_name") == tool_name and later_tc.get("success", False):
                            recovered += 1
                            break

        if total_errors == 0:
            return 100.0
        return round((recovered / total_errors) * 100, 2)

    @property
    def step_efficiency(self) -> float:
        """Ratio of optimal steps (5) to actual steps taken, as percentage."""
        optimal_steps = 5
        actual_steps = len(self.trajectory) if self.trajectory else 1
        return round(min(100.0, (optimal_steps / actual_steps) * 100), 2)

    @property
    def avg_latency_per_step_ms(self) -> float:
        """Mean duration across all agent steps in milliseconds."""
        durations = [s.get("duration_ms", 0) for s in self.trajectory]
        if not durations:
            return 0.0
        return round(sum(durations) / len(durations), 2)

    @property
    def total_execution_time_ms(self) -> float:
        """Sum of all agent step durations in milliseconds."""
        return round(sum(s.get("duration_ms", 0) for s in self.trajectory), 2)

    @property
    def task_completion_rate(self) -> float:
        """Whether the workflow reached an end node (notify or escalate). Returns 100 or 0."""
        if not self.trajectory:
            return 0.0
        last_agent = self.trajectory[-1].get("agent_name", self.trajectory[-1].get("agent", ""))
        end_agents = {"notification_agent", "escalation_handler", "notification", "escalation"}
        return 100.0 if last_agent in end_agents else 0.0

    @property
    def overall_score(self) -> float:
        """Weighted composite score across all metrics."""
        score = (
            self.tool_call_accuracy * 0.25
            + self.reasoning_coherence_score * 20.0 * 0.20  # Scale 1-5 → 20-100
            + self.error_recovery_rate * 0.20
            + self.step_efficiency * 0.15
            + self.task_completion_rate * 0.20
        )
        return round(min(100.0, score), 2)

    def to_dict(self) -> dict:
        """Return all metrics as a dictionary."""
        return {
            "tool_call_accuracy": self.tool_call_accuracy,
            "reasoning_coherence_score": self.reasoning_coherence_score,
            "error_recovery_rate": self.error_recovery_rate,
            "step_efficiency": self.step_efficiency,
            "avg_latency_per_step_ms": self.avg_latency_per_step_ms,
            "total_execution_time_ms": self.total_execution_time_ms,
            "task_completion_rate": self.task_completion_rate,
            "overall_score": self.overall_score,
        }
