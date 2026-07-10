"""Execution agent — simulates executing the reroute with self-healing capabilities."""

import json
import time
import uuid
from datetime import datetime, timezone

from state.graph_state import GraphState
from storage.sqlite_store import db_uri, insert_execution
from tools.carrier_lookup_tool import carrier_lookup


def execution_agent(state: GraphState) -> GraphState:
    """Execute the reroute: verify carrier, generate confirmation, update records.

    Includes self-healing logic — if the primary carrier execution fails,
    automatically attempts the next alternative from the list.
    """
    start = time.time()
    selected_route = state.get("selected_route", {})
    alternatives = state.get("alternative_routes", [])
    retry_count = state.get("retry_count", 0)

    execution_steps = []
    success = False
    error = None
    confirmation_number = None

    # Determine which carrier to try based on retry count
    route_to_execute = selected_route
    if retry_count > 0 and retry_count < len(alternatives):
        route_to_execute = alternatives[retry_count]
        execution_steps.append({
            "action": "self_healing",
            "detail": f"Primary carrier failed. Trying alternative #{retry_count + 1}: {route_to_execute.get('carrier_id')}",
        })

    if not route_to_execute:
        duration_ms = round((time.time() - start) * 1000, 2)
        trajectory_entry = _build_trajectory(
            state, execution_steps, False, "No route to execute", duration_ms, None
        )
        trajectory = state.get("trajectory", []) + [trajectory_entry]
        return {
            **state,
            "current_agent": "execution",
            "execution_status": "FAILED_MAX_RETRIES",
            "error_message": "No route available for execution",
            "trajectory": trajectory,
        }

    carrier_id = route_to_execute.get("carrier_id", "")

    # Step 1: Verify carrier availability
    try:
        verify_result = carrier_lookup.invoke({
            "disrupted_carrier_id": state["alert"].get("carrier_id", ""),
            "required_route": state["alert"].get("route_id", ""),
            "min_reliability": 0.7,
        })
        parsed = json.loads(verify_result) if isinstance(verify_result, str) else verify_result
        available_ids = [c["carrier_id"] for c in parsed.get("carriers", [])]

        if carrier_id in available_ids:
            execution_steps.append({
                "action": "verify_carrier",
                "carrier_id": carrier_id,
                "result": "AVAILABLE",
            })
        else:
            # Carrier no longer available — simulate failure
            execution_steps.append({
                "action": "verify_carrier",
                "carrier_id": carrier_id,
                "result": "UNAVAILABLE",
            })
            raise RuntimeError(f"Carrier {carrier_id} no longer available")
    except RuntimeError:
        raise
    except Exception as e:
        execution_steps.append({
            "action": "verify_carrier",
            "carrier_id": carrier_id,
            "result": "ERROR",
            "error": str(e),
        })
        # Continue with execution despite verification error

    # Step 2: Generate reroute confirmation
    confirmation_number = f"RR-{uuid.uuid4().hex[:12].upper()}"
    execution_steps.append({
        "action": "generate_confirmation",
        "confirmation_number": confirmation_number,
    })

    # Step 3: Update shipment records (mock — write to SQLite DB)
    shipment_ids = state["alert"].get("affected_shipments", [])

    record = {
        "confirmation_number": confirmation_number,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "original_carrier": state["alert"].get("carrier_id"),
        "new_carrier": carrier_id,
        "route": f"{route_to_execute.get('origin')} → {route_to_execute.get('destination')}",
        "shipment_ids": shipment_ids,
        "estimated_time_hours": route_to_execute.get("estimated_time_hours"),
        "estimated_cost": route_to_execute.get("estimated_cost"),
        "model_name": state.get("model_name", "unknown"),
    }

    insert_execution(record)

    execution_steps.append({
        "action": "update_shipment_records",
        "shipments_updated": len(shipment_ids),
        "log_file": db_uri(),
    })

    success = True
    execution_status = "SUCCESS"

    duration_ms = round((time.time() - start) * 1000, 2)

    trajectory_entry = _build_trajectory(
        state, execution_steps, success, error, duration_ms, confirmation_number
    )
    trajectory = state.get("trajectory", []) + [trajectory_entry]

    return {
        **state,
        "current_agent": "execution",
        "execution_status": execution_status,
        "selected_route": {**route_to_execute, "confirmation_number": confirmation_number},
        "trajectory": trajectory,
        "error_message": None,
    }


def _build_trajectory(state, execution_steps, success, error, duration_ms, confirmation):
    """Build a trajectory log entry for the execution agent."""
    return {
        "step": "execution",
        "agent": "execution_agent",
        "input": {
            "carrier_id": state.get("selected_route", {}).get("carrier_id"),
            "retry_count": state.get("retry_count", 0),
        },
        "output": {
            "execution_status": "SUCCESS" if success else "FAILED",
            "confirmation_number": confirmation,
            "steps_completed": len(execution_steps),
        },
        "reasoning": (
            f"Executed reroute with {len(execution_steps)} steps. "
            f"{'Success' if success else 'Failed'}: "
            + "; ".join(s.get("action", "") for s in execution_steps)
        ),
        "execution_steps": execution_steps,
        "self_healing_attempts": [
            s for s in execution_steps if s.get("action") == "self_healing"
        ],
        "tool_calls": [
            s for s in execution_steps if s.get("action") == "verify_carrier"
        ],
        "timestamp": time.time(),
        "duration_ms": duration_ms,
        "model_name": state.get("model_name", "unknown"),
        "success": success,
        "error": error,
    }
