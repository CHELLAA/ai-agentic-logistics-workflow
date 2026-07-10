"""Ingestion agent — parses and validates incoming disruption alerts."""

import time

from state.graph_state import GraphState


def ingestion_agent(state: GraphState) -> GraphState:
    """Parse and validate the incoming disruption alert.

    Extracts key disruption details, assesses initial severity,
    and prepares the alert data for downstream agents.
    """
    start = time.time()
    alert = state["alert"]

    # Validate required fields
    required_fields = [
        "alert_id", "carrier_id", "carrier_name", "route_id",
        "origin", "destination", "disruption_type", "severity",
        "affected_shipments", "estimated_delay_hours", "message",
    ]
    missing = [f for f in required_fields if f not in alert]
    if missing:
        duration_ms = round((time.time() - start) * 1000, 2)
        trajectory_entry = {
            "step": "ingestion",
            "agent": "ingestion_agent",
            "input": str(alert),
            "output": {"error": f"Missing fields: {missing}"},
            "reasoning": f"Alert validation failed. Missing required fields: {missing}",
            "tool_calls": [],
            "timestamp": time.time(),
            "duration_ms": duration_ms,
            "model_name": state.get("model_name", "unknown"),
            "success": False,
            "error": f"Missing fields: {missing}",
        }
        trajectory = state.get("trajectory", []) + [trajectory_entry]
        return {
            **state,
            "current_agent": "ingestion",
            "trajectory": trajectory,
            "error_message": f"Missing fields: {missing}",
        }

    # Assess severity weight
    severity_weights = {"LOW": 1, "MEDIUM": 2, "HIGH": 3, "CRITICAL": 4}
    disruption_weights = {"DELAY": 1, "BREAKDOWN": 2, "WEATHER": 3, "PORT_CLOSURE": 4}

    severity_score = severity_weights.get(alert["severity"], 2)
    disruption_score = disruption_weights.get(alert["disruption_type"], 2)
    shipment_count = len(alert.get("affected_shipments", []))
    delay_hours = alert.get("estimated_delay_hours", 0)

    # Composite urgency score
    urgency_score = (severity_score * 2 + disruption_score + shipment_count * 0.5 + delay_hours * 0.1)

    parsed_result = {
        "alert_id": alert["alert_id"],
        "carrier_id": alert["carrier_id"],
        "carrier_name": alert["carrier_name"],
        "route_id": alert["route_id"],
        "origin": alert["origin"],
        "destination": alert["destination"],
        "disruption_type": alert["disruption_type"],
        "severity": alert["severity"],
        "affected_shipments": alert["affected_shipments"],
        "shipment_count": shipment_count,
        "estimated_delay_hours": delay_hours,
        "urgency_score": round(urgency_score, 2),
        "requires_immediate_action": urgency_score >= 8,
        "message": alert["message"],
    }

    duration_ms = round((time.time() - start) * 1000, 2)

    trajectory_entry = {
        "step": "ingestion",
        "agent": "ingestion_agent",
        "input": {
            "alert_id": alert["alert_id"],
            "disruption_type": alert["disruption_type"],
            "severity": alert["severity"],
        },
        "output": parsed_result,
        "reasoning": (
            f"Parsed alert {alert['alert_id']} from {alert['carrier_name']}. "
            f"Disruption type: {alert['disruption_type']}, severity: {alert['severity']}. "
            f"Affects {shipment_count} shipment(s) with estimated {delay_hours}h delay. "
            f"Computed urgency score: {urgency_score:.2f}. "
            f"{'Requires immediate action.' if urgency_score >= 8 else 'Standard processing.'}"
        ),
        "tool_calls": [],
        "timestamp": time.time(),
        "duration_ms": duration_ms,
        "model_name": state.get("model_name", "unknown"),
        "success": True,
        "error": None,
    }

    trajectory = state.get("trajectory", []) + [trajectory_entry]

    return {
        **state,
        "current_agent": "ingestion",
        "alert": alert,
        "analysis_result": state.get("analysis_result", {}),
        "trajectory": trajectory,
        "error_message": None,
    }
