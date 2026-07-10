"""Tests for the trajectory evaluation metrics."""

import pytest

from evaluation.metrics import TrajectoryMetrics


def _mock_trajectory() -> list[dict]:
    """Create a realistic mock trajectory for testing."""
    return [
        {
            "agent_name": "ingestion_agent",
            "input_data": {"alert_id": "ALT-001", "disruption_type": "BREAKDOWN"},
            "output_data": {"urgency_score": 9.5},
            "reasoning": "Parsed alert ALT-001. Disruption type BREAKDOWN with HIGH severity.",
            "tool_calls": [],
            "duration_ms": 5.2,
            "model_name": "azure",
            "success": True,
            "error": None,
        },
        {
            "agent_name": "analysis_agent",
            "input_data": {"alert_id": "ALT-001", "severity": "HIGH"},
            "output_data": {"rerouting_necessary": True, "urgency": "HIGH"},
            "reasoning": "Alert ALT-001 has HIGH severity. Rerouting is necessary due to BREAKDOWN.",
            "tool_calls": [],
            "duration_ms": 1500.0,
            "model_name": "azure",
            "success": True,
            "error": None,
        },
        {
            "agent_name": "route_evaluator_agent",
            "input_data": {"carrier_id": "CAR-101", "route": "RT-MUM-DEL"},
            "output_data": {"alternatives_found": 3, "selected_carrier": "CAR-201"},
            "reasoning": "Found 3 alternative carriers for route RT-MUM-DEL. Selected CAR-201.",
            "tool_calls": [
                {"tool_name": "carrier_lookup", "tool_input": {}, "tool_output": {"carriers": [1, 2, 3]}, "success": True, "error": None},
                {"tool_name": "route_optimizer", "tool_input": {}, "tool_output": {"route": {}}, "success": True, "error": None},
                {"tool_name": "route_optimizer", "tool_input": {}, "tool_output": None, "success": False, "error": "timeout"},
            ],
            "duration_ms": 2200.0,
            "model_name": "azure",
            "success": True,
            "error": None,
        },
        {
            "agent_name": "execution_agent",
            "input_data": {"carrier_id": "CAR-201"},
            "output_data": {"execution_status": "SUCCESS", "confirmation_number": "RR-ABC123"},
            "reasoning": "Executed reroute with carrier CAR-201. Confirmation RR-ABC123.",
            "tool_calls": [
                {"tool_name": "carrier_lookup", "tool_input": {}, "tool_output": {"carriers": [1]}, "success": True, "error": None},
            ],
            "duration_ms": 150.0,
            "model_name": "azure",
            "success": True,
            "error": None,
        },
        {
            "agent_name": "notification_agent",
            "input_data": {"execution_status": "SUCCESS"},
            "output_data": {"notifications_sent": 3},
            "reasoning": "Sent 3 notifications to STAKEHOLDER, CARRIER, INTERNAL. All successful.",
            "tool_calls": [
                {"tool_name": "send_notification", "tool_input": {}, "tool_output": {"status": "SENT"}, "success": True, "error": None},
                {"tool_name": "send_notification", "tool_input": {}, "tool_output": {"status": "SENT"}, "success": True, "error": None},
                {"tool_name": "send_notification", "tool_input": {}, "tool_output": {"status": "SENT"}, "success": True, "error": None},
            ],
            "duration_ms": 1800.0,
            "model_name": "azure",
            "success": True,
            "error": None,
        },
    ]


class TestTrajectoryMetrics:
    def test_tool_call_accuracy(self):
        metrics = TrajectoryMetrics(trajectory=_mock_trajectory())
        # 6 successful out of 7 total tool calls
        assert metrics.tool_call_accuracy == pytest.approx(85.71, abs=0.1)

    def test_reasoning_coherence_score(self):
        metrics = TrajectoryMetrics(trajectory=_mock_trajectory())
        score = metrics.reasoning_coherence_score
        assert 1.0 <= score <= 5.0

    def test_error_recovery_rate(self):
        metrics = TrajectoryMetrics(trajectory=_mock_trajectory())
        # 1 tool error in route_evaluator, no step-level errors
        rate = metrics.error_recovery_rate
        assert 0 <= rate <= 100

    def test_step_efficiency(self):
        metrics = TrajectoryMetrics(trajectory=_mock_trajectory())
        # 5 steps, optimal is 5 → 100%
        assert metrics.step_efficiency == 100.0

    def test_step_efficiency_with_retries(self):
        traj = _mock_trajectory() + [_mock_trajectory()[2]]  # Extra step
        metrics = TrajectoryMetrics(trajectory=traj)
        assert metrics.step_efficiency < 100.0
        assert metrics.step_efficiency == pytest.approx(83.33, abs=0.1)

    def test_avg_latency(self):
        metrics = TrajectoryMetrics(trajectory=_mock_trajectory())
        expected = (5.2 + 1500.0 + 2200.0 + 150.0 + 1800.0) / 5
        assert metrics.avg_latency_per_step_ms == pytest.approx(expected, abs=0.1)

    def test_total_execution_time(self):
        metrics = TrajectoryMetrics(trajectory=_mock_trajectory())
        expected = 5.2 + 1500.0 + 2200.0 + 150.0 + 1800.0
        assert metrics.total_execution_time_ms == pytest.approx(expected, abs=0.1)

    def test_task_completion_rate(self):
        metrics = TrajectoryMetrics(trajectory=_mock_trajectory())
        # Last agent is notification_agent → completed
        assert metrics.task_completion_rate == 100.0

    def test_task_completion_incomplete(self):
        traj = _mock_trajectory()[:3]  # Ends at route_evaluator
        metrics = TrajectoryMetrics(trajectory=traj)
        assert metrics.task_completion_rate == 0.0

    def test_overall_score(self):
        metrics = TrajectoryMetrics(trajectory=_mock_trajectory())
        score = metrics.overall_score
        assert 0 <= score <= 100

    def test_to_dict_has_all_keys(self):
        metrics = TrajectoryMetrics(trajectory=_mock_trajectory())
        d = metrics.to_dict()
        expected_keys = {
            "tool_call_accuracy", "reasoning_coherence_score", "error_recovery_rate",
            "step_efficiency", "avg_latency_per_step_ms", "total_execution_time_ms",
            "task_completion_rate", "overall_score",
        }
        assert set(d.keys()) == expected_keys

    def test_empty_trajectory(self):
        metrics = TrajectoryMetrics(trajectory=[])
        assert metrics.tool_call_accuracy == 100.0
        assert metrics.step_efficiency == 100.0  # capped at 100%
        assert metrics.task_completion_rate == 0.0
        assert metrics.avg_latency_per_step_ms == 0.0
