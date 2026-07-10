"""LangGraph workflow definition for the logistics disruption handler."""

import time

from langgraph.graph import END, StateGraph

from agents.analysis_agent import analysis_agent
from agents.execution_agent import execution_agent
from agents.ingestion_agent import ingestion_agent
from agents.notification_agent import notification_agent
from agents.route_evaluator_agent import route_evaluator_agent
from state.graph_state import GraphState


def escalation_handler(state: GraphState) -> GraphState:
    """Handle escalation when max retries are exceeded — flags for human intervention."""
    escalation_entry = {
        "step": "escalation",
        "agent": "escalation_handler",
        "input": {
            "execution_status": state.get("execution_status"),
            "retry_count": state.get("retry_count", 0),
            "error_message": state.get("error_message"),
        },
        "output": {
            "escalated": True,
            "escalation_reason": "Maximum retry attempts exceeded",
        },
        "reasoning": (
            f"Execution failed after {state.get('retry_count', 0)} retries. "
            f"Error: {state.get('error_message', 'Unknown')}. "
            "Escalating to human operator for manual intervention."
        ),
        "tool_calls": [],
        "timestamp": time.time(),
        "duration_ms": 0,
        "model_name": state.get("model_name", "unknown"),
        "success": True,
        "error": None,
    }

    trajectory = state.get("trajectory", []) + [escalation_entry]

    return {
        **state,
        "current_agent": "escalation",
        "execution_status": "ESCALATED",
        "trajectory": trajectory,
    }


def _route_after_analysis(state: GraphState) -> str:
    """Determine the next node after analysis."""
    analysis = state.get("analysis_result", {})
    if not analysis.get("rerouting_necessary", True):
        return "notify"
    return "evaluate_routes"


def _route_after_execution(state: GraphState) -> str:
    """Determine the next node after execution."""
    status = state.get("execution_status", "")
    retry_count = state.get("retry_count", 0)

    if status == "SUCCESS":
        return "notify"
    if status == "FAILED_MAX_RETRIES" or retry_count > 2:
        return "escalate"
    # Failed but can retry
    return "evaluate_routes"


def build_workflow() -> StateGraph:
    """Build and return the compiled LangGraph workflow."""
    workflow = StateGraph(GraphState)

    # Add nodes
    workflow.add_node("ingest", ingestion_agent)
    workflow.add_node("analyze", analysis_agent)
    workflow.add_node("evaluate_routes", route_evaluator_agent)
    workflow.add_node("execute", execution_agent)
    workflow.add_node("notify", notification_agent)
    workflow.add_node("escalate", escalation_handler)

    # Set entry point
    workflow.set_entry_point("ingest")

    # Add edges
    workflow.add_edge("ingest", "analyze")
    workflow.add_conditional_edges("analyze", _route_after_analysis, {
        "evaluate_routes": "evaluate_routes",
        "notify": "notify",
    })
    workflow.add_edge("evaluate_routes", "execute")
    workflow.add_conditional_edges("execute", _route_after_execution, {
        "notify": "notify",
        "escalate": "escalate",
        "evaluate_routes": "evaluate_routes",
    })
    workflow.add_edge("notify", END)
    workflow.add_edge("escalate", END)

    return workflow.compile()


# Pre-built compiled app
app = build_workflow()
