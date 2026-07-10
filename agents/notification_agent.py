"""Notification agent — sends template-based notifications to all stakeholders."""

import json
import time

from state.graph_state import GraphState
from tools.notification_tool import send_notification


def _build_notification_messages(alert: dict, selected_route: dict, execution_status: str) -> dict:
    """Build personalized notification messages using templates (no LLM call)."""
    alert_id = alert.get("alert_id", "N/A")
    disruption = alert.get("disruption_type", "UNKNOWN")
    origin = alert.get("origin", "N/A")
    destination = alert.get("destination", "N/A")
    carrier_name = alert.get("carrier_name", "N/A")
    new_carrier = selected_route.get("carrier_id", "N/A")
    new_carrier_name = selected_route.get("carrier_name", new_carrier)
    confirmation = selected_route.get("confirmation_number", "Pending")
    est_time = selected_route.get("estimated_time_hours", "N/A")
    est_cost = selected_route.get("estimated_cost", "N/A")
    shipments = alert.get("affected_shipments", [])

    stakeholder_msg = (
        f"Logistics Update - Alert {alert_id}\n\n"
        f"A {disruption.lower().replace('_', ' ')} has affected shipments on the "
        f"{origin} to {destination} route (carrier: {carrier_name}). "
        f"We have secured an alternative carrier ({new_carrier_name}) and your "
        f"shipment(s) {', '.join(shipments)} are being rerouted. "
        f"Estimated delivery: {est_time} hours. "
        f"Confirmation: {confirmation}. "
        f"Status: {execution_status}. We apologize for any inconvenience."
    )

    carrier_msg = (
        f"New Pickup Assignment - {confirmation}\n\n"
        f"Route: {origin} -> {destination}\n"
        f"Shipments: {', '.join(shipments)}\n"
        f"Priority: {alert.get('severity', 'NORMAL')}\n"
        f"Original carrier {carrier_name} experienced {disruption.lower().replace('_', ' ')}. "
        f"Please confirm pickup readiness. "
        f"Estimated transit time: {est_time} hours."
    )

    internal_msg = (
        f"Disruption Resolution Summary - {alert_id}\n\n"
        f"Type: {disruption} | Severity: {alert.get('severity')}\n"
        f"Route: {origin} -> {destination}\n"
        f"Original: {carrier_name} | Replacement: {new_carrier_name}\n"
        f"Confirmation: {confirmation}\n"
        f"ETA: {est_time}h | Cost: Rs.{est_cost}\n"
        f"Affected shipments: {', '.join(shipments)}\n"
        f"Status: {execution_status}"
    )

    return {
        "STAKEHOLDER": stakeholder_msg,
        "CARRIER": carrier_msg,
        "INTERNAL": internal_msg,
    }


def notification_agent(state: GraphState) -> GraphState:
    """Send template-based notifications to stakeholders, carriers, and internal teams."""
    start = time.time()
    alert = state["alert"]
    selected_route = state.get("selected_route", {})
    execution_status = state.get("execution_status", "UNKNOWN")

    notifications_sent = []
    tool_call_log = []
    recipient_types = ["STAKEHOLDER", "CARRIER", "INTERNAL"]

    # Build all messages from templates (zero LLM latency)
    messages_map = _build_notification_messages(alert, selected_route, execution_status)

    # Determine priority
    severity = alert.get("severity", "MEDIUM")
    priority_map = {"LOW": "NORMAL", "MEDIUM": "NORMAL", "HIGH": "HIGH", "CRITICAL": "CRITICAL"}
    priority = priority_map.get(severity, "NORMAL")

    # Send all 3 notifications with pre-generated messages
    for recipient_type in recipient_types:
        message = messages_map.get(recipient_type, "Notification message unavailable.")
        try:
            result = send_notification.invoke({
                "recipient_type": recipient_type,
                "message": message,
                "shipment_ids": alert.get("affected_shipments", []),
                "priority": priority,
            })
            parsed = json.loads(result) if isinstance(result, str) else result
            tool_call_log.append({
                "tool_name": "send_notification",
                "tool_input": {"recipient_type": recipient_type, "priority": priority},
                "tool_output": parsed,
                "success": parsed.get("status") == "SENT",
                "error": parsed.get("error"),
            })
            notifications_sent.append({
                "recipient_type": recipient_type,
                "notification_id": parsed.get("notification_id"),
                "status": parsed.get("status"),
                "recipient_count": parsed.get("recipient_count"),
            })
        except Exception as e:
            tool_call_log.append({
                "tool_name": "send_notification",
                "tool_input": {"recipient_type": recipient_type},
                "tool_output": None,
                "success": False,
                "error": str(e),
            })

    all_sent = all(n.get("status") == "SENT" for n in notifications_sent)
    duration_ms = round((time.time() - start) * 1000, 2)

    trajectory_entry = {
        "step": "notification",
        "agent": "notification_agent",
        "input": {
            "execution_status": execution_status,
            "recipient_types": recipient_types,
        },
        "output": {
            "notifications_sent": len(notifications_sent),
            "all_successful": all_sent,
            "details": notifications_sent,
        },
        "reasoning": (
            f"Sent {len(notifications_sent)} notifications to "
            + ", ".join(recipient_types)
            + f". All successful: {all_sent}."
        ),
        "tool_calls": tool_call_log,
        "timestamp": time.time(),
        "duration_ms": duration_ms,
        "model_name": state["model_name"],
        "success": all_sent,
        "error": None if all_sent else "Some notifications failed",
    }

    trajectory = state.get("trajectory", []) + [trajectory_entry]

    return {
        **state,
        "current_agent": "notification",
        "notification_sent": True,
        "trajectory": trajectory,
        "error_message": None,
    }
