"""Tests for all agent functions."""

import time
from unittest.mock import MagicMock, patch

import pytest

from agents.ingestion_agent import ingestion_agent
from agents.execution_agent import execution_agent


# ────────────────────────────────────────────────
# Fixtures
# ────────────────────────────────────────────────

def _base_state(model_name: str = "azure") -> dict:
    return {
        "alert": {
            "alert_id": "ALT-TEST-001",
            "timestamp": "2024-11-15T08:30:00Z",
            "carrier_id": "CAR-101",
            "carrier_name": "TestCarrier",
            "route_id": "RT-MUM-DEL",
            "origin": "Mumbai",
            "destination": "Delhi",
            "disruption_type": "BREAKDOWN",
            "severity": "HIGH",
            "affected_shipments": ["SHP-001", "SHP-002"],
            "estimated_delay_hours": 18,
            "location_lat": 21.14,
            "location_lon": 79.08,
            "message": "Test disruption alert message",
        },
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


# ────────────────────────────────────────────────
# Ingestion Agent Tests
# ────────────────────────────────────────────────

class TestIngestionAgent:
    def test_valid_alert(self):
        state = _base_state()
        result = ingestion_agent(state)
        assert result["current_agent"] == "ingestion"
        assert len(result["trajectory"]) == 1
        assert result["trajectory"][0]["success"] is True
        assert result["error_message"] is None

    def test_trajectory_logged(self):
        state = _base_state()
        result = ingestion_agent(state)
        entry = result["trajectory"][0]
        assert entry["step"] == "ingestion"
        assert entry["agent"] == "ingestion_agent"
        assert "duration_ms" in entry
        assert entry["model_name"] == "azure"

    def test_malformed_alert_missing_fields(self):
        state = _base_state()
        state["alert"] = {"alert_id": "ALT-BAD"}  # Missing most fields
        result = ingestion_agent(state)
        assert result["trajectory"][0]["success"] is False
        assert result["error_message"] is not None
        assert "Missing fields" in result["error_message"]

    def test_severity_scoring(self):
        state = _base_state()
        state["alert"]["severity"] = "CRITICAL"
        state["alert"]["disruption_type"] = "PORT_CLOSURE"
        result = ingestion_agent(state)
        output = result["trajectory"][0]["output"]
        assert output["urgency_score"] > 8
        assert output["requires_immediate_action"] is True


# ────────────────────────────────────────────────
# Analysis Agent Tests
# ────────────────────────────────────────────────

class TestAnalysisAgent:
    @patch("agents.analysis_agent.get_llm")
    def test_analysis_with_mock_llm(self, mock_get_llm):
        from agents.analysis_agent import analysis_agent, DisruptionAnalysis

        mock_structured = MagicMock()
        mock_analysis = DisruptionAnalysis(
            root_cause="Engine failure",
            business_impact_score=7,
            urgency="HIGH",
            rerouting_necessary=True,
            recommended_action="REROUTE",
            reasoning_steps=["Step 1", "Step 2"],
        )
        mock_structured.invoke.return_value = mock_analysis

        mock_llm = MagicMock()
        mock_llm.with_structured_output.return_value = mock_structured
        mock_get_llm.return_value = mock_llm

        state = _base_state()
        result = analysis_agent(state)

        assert result["current_agent"] == "analysis"
        assert result["analysis_result"]["rerouting_necessary"] is True
        assert result["analysis_result"]["business_impact_score"] == 7
        assert len(result["trajectory"]) == 1
        assert result["trajectory"][0]["success"] is True

    @patch("agents.analysis_agent.get_llm")
    def test_analysis_llm_failure_fallback(self, mock_get_llm):
        from agents.analysis_agent import analysis_agent

        mock_llm = MagicMock()
        mock_llm.with_structured_output.side_effect = Exception("LLM error")
        mock_llm.invoke.side_effect = Exception("Total failure")
        mock_get_llm.return_value = mock_llm

        state = _base_state()
        result = analysis_agent(state)

        # Should fall back to defaults
        assert result["analysis_result"]["rerouting_necessary"] is True
        assert result["trajectory"][0]["success"] is False


# ────────────────────────────────────────────────
# Execution Agent Tests
# ────────────────────────────────────────────────

class TestExecutionAgent:
    def test_successful_execution(self):
        state = _base_state()
        state["selected_route"] = {
            "carrier_id": "CAR-201",
            "origin": "Mumbai",
            "destination": "Delhi",
            "estimated_time_hours": 28,
            "estimated_cost": 63000,
        }
        state["alternative_routes"] = [state["selected_route"]]

        result = execution_agent(state)
        assert result["execution_status"] == "SUCCESS"
        assert "confirmation_number" in result["selected_route"]
        assert result["selected_route"]["confirmation_number"].startswith("RR-")

    def test_no_route_fails(self):
        state = _base_state()
        state["selected_route"] = {}
        state["alternative_routes"] = []

        result = execution_agent(state)
        assert result["execution_status"] == "FAILED_MAX_RETRIES"


# ────────────────────────────────────────────────
# Notification Agent Tests
# ────────────────────────────────────────────────

class TestNotificationAgent:
    def test_notifications_sent(self):
        from agents.notification_agent import notification_agent

        state = _base_state()
        state["selected_route"] = {
            "carrier_id": "CAR-201",
            "carrier_name": "SafeExpress",
            "confirmation_number": "RR-TEST123",
        }
        state["execution_status"] = "SUCCESS"

        result = notification_agent(state)
        assert result["notification_sent"] is True
        assert result["current_agent"] == "notification"
        # 3 notifications: STAKEHOLDER, CARRIER, INTERNAL
        notif_output = result["trajectory"][0]["output"]
        assert notif_output["notifications_sent"] == 3


# ────────────────────────────────────────────────
# Route Evaluator Agent Tests
# ────────────────────────────────────────────────

class TestRouteEvaluatorAgent:
    def test_route_evaluation(self):
        from agents.route_evaluator_agent import route_evaluator_agent

        state = _base_state()
        state["analysis_result"] = {"urgency": "HIGH", "rerouting_necessary": True}

        result = route_evaluator_agent(state)
        assert result["current_agent"] == "route_evaluation"
        assert len(result["alternative_routes"]) > 0
        assert "composite_score" in result["selected_route"]
