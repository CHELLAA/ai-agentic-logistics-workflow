"""Route evaluator agent — finds and scores alternative routes using direct tool calls."""

import asyncio
import json
import time
from concurrent.futures import ThreadPoolExecutor

from state.graph_state import GraphState
from tools.carrier_lookup_tool import carrier_lookup
from tools.route_optimizer_tool import route_optimizer


def _optimize_route_for_carrier(alert: dict, carrier: dict, priority: str) -> tuple[dict | None, dict]:
    """Run route_optimizer for a single carrier. Returns (route_or_None, log_entry)."""
    tool_input = {
        "origin": alert.get("origin", ""),
        "destination": alert.get("destination", ""),
        "carrier_id": carrier["carrier_id"],
        "priority": priority,
    }
    try:
        result = route_optimizer.invoke(tool_input)
        parsed = json.loads(result) if isinstance(result, str) else result
        log_entry = {
            "tool_name": "route_optimizer",
            "tool_input": tool_input,
            "tool_output": parsed,
            "success": not parsed.get("error"),
            "error": parsed.get("error"),
        }
        route = None
        if parsed.get("optimized_route"):
            route = parsed["optimized_route"]
            route["carrier_name"] = carrier["carrier_name"]
            route["carrier_reliability"] = carrier["reliability_score"]
        return route, log_entry
    except Exception as e:
        return None, {
            "tool_name": "route_optimizer",
            "tool_input": tool_input,
            "tool_output": None,
            "success": False,
            "error": str(e),
        }


def route_evaluator_agent(state: GraphState) -> GraphState:
    """Evaluate alternative carriers and routes, scoring and selecting the best option.

    Skips the LLM call entirely — directly invokes carrier_lookup then
    runs route_optimizer for all carriers in parallel via ThreadPoolExecutor.
    """
    start = time.time()
    alert = state["alert"]
    analysis = state.get("analysis_result", {})

    priority = analysis.get("urgency", "NORMAL")
    if priority not in ("NORMAL", "HIGH", "CRITICAL"):
        priority = "NORMAL"

    tool_call_log = []
    alternative_carriers = []
    alternative_routes = []

    # Step 1: Direct carrier lookup (no LLM)
    try:
        result = carrier_lookup.invoke({
            "disrupted_carrier_id": alert.get("carrier_id", ""),
            "required_route": alert.get("route_id", ""),
            "min_reliability": 0.8,
        })
        parsed = json.loads(result) if isinstance(result, str) else result
        tool_call_log.append({
            "tool_name": "carrier_lookup",
            "tool_input": {"disrupted_carrier_id": alert["carrier_id"], "required_route": alert["route_id"]},
            "tool_output": parsed,
            "success": not parsed.get("error"),
            "error": parsed.get("error"),
        })
        if parsed.get("carriers"):
            alternative_carriers = parsed["carriers"]
    except Exception as e:
        tool_call_log.append({
            "tool_name": "carrier_lookup",
            "tool_input": {},
            "tool_output": None,
            "success": False,
            "error": str(e),
        })

    # Step 2: Run route_optimizer for all carriers in PARALLEL
    if alternative_carriers:
        carriers_to_check = alternative_carriers[:3]
        with ThreadPoolExecutor(max_workers=3) as executor:
            futures = [
                executor.submit(_optimize_route_for_carrier, alert, carrier, priority)
                for carrier in carriers_to_check
            ]
            for future in futures:
                route, log_entry = future.result()
                tool_call_log.append(log_entry)
                if route is not None:
                    alternative_routes.append(route)

    # Score each alternative route
    scored_routes = []
    for route in alternative_routes:
        reliability = route.get("carrier_reliability", 0.8)
        cost = route.get("estimated_cost", 100000)
        time_hrs = route.get("estimated_time_hours", 48)

        max_cost = 200000
        max_time = 72
        cost_efficiency = max(0, 1 - cost / max_cost)
        time_efficiency = max(0, 1 - time_hrs / max_time)

        score = reliability * 0.4 + cost_efficiency * 0.3 + time_efficiency * 0.3
        route["composite_score"] = round(score, 4)
        scored_routes.append(route)

    scored_routes.sort(key=lambda r: r["composite_score"], reverse=True)
    selected_route = scored_routes[0] if scored_routes else {}

    duration_ms = round((time.time() - start) * 1000, 2)

    trajectory_entry = {
        "step": "route_evaluation",
        "agent": "route_evaluator_agent",
        "input": {
            "disrupted_carrier": alert.get("carrier_id"),
            "route": alert.get("route_id"),
            "priority": priority,
        },
        "output": {
            "alternatives_found": len(scored_routes),
            "selected_carrier": selected_route.get("carrier_id"),
            "selected_score": selected_route.get("composite_score"),
        },
        "reasoning": (
            f"Found {len(alternative_carriers)} alternative carriers. "
            f"Evaluated {len(scored_routes)} routes. "
            f"Selected {selected_route.get('carrier_id', 'none')} with "
            f"composite score {selected_route.get('composite_score', 0)}."
        ),
        "tool_calls": tool_call_log,
        "timestamp": time.time(),
        "duration_ms": duration_ms,
        "model_name": state["model_name"],
        "success": bool(selected_route),
        "error": None if selected_route else "No suitable routes found",
    }

    trajectory = state.get("trajectory", []) + [trajectory_entry]

    return {
        **state,
        "current_agent": "route_evaluation",
        "alternative_routes": scored_routes,
        "selected_route": selected_route,
        "trajectory": trajectory,
        "error_message": None if selected_route else "No suitable routes found",
    }
