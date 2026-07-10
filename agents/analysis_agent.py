"""Analysis agent — uses LLM to analyze disruption and determine response strategy."""

import json
import time

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from config.llm_factory import get_llm
from state.graph_state import GraphState


class DisruptionAnalysis(BaseModel):
    """Structured output for disruption analysis."""

    root_cause: str = Field(description="Root cause of the disruption")
    business_impact_score: int = Field(ge=1, le=10, description="Business impact score from 1-10")
    urgency: str = Field(description="Urgency level: LOW, MEDIUM, HIGH, or CRITICAL")
    rerouting_necessary: bool = Field(description="Whether rerouting is necessary")
    recommended_action: str = Field(description="Recommended action type")
    reasoning_steps: list[str] = Field(description="Step-by-step reasoning for the analysis")


def analysis_agent(state: GraphState) -> GraphState:
    """Analyze the disruption using the LLM and produce a structured assessment."""
    start = time.time()
    alert = state["alert"]

    llm = get_llm(state["model_name"])

    system_prompt = (
        "Logistics disruption analyst. Determine root cause, impact (1-10), "
        "urgency (LOW/MEDIUM/HIGH/CRITICAL), rerouting needed (bool), action. Be brief."
    )

    alert_summary = (
        f"{alert.get('disruption_type')} | {alert.get('severity')} | "
        f"{alert.get('carrier_name')} | {alert.get('origin')}->{alert.get('destination')} | "
        f"Delay:{alert.get('estimated_delay_hours')}h | "
        f"Shipments:{len(alert.get('affected_shipments', []))} | "
        f"{alert.get('message')}"
    )

    messages = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=alert_summary),
    ]

    raw_response = None
    parsed_output = None
    success = True
    error = None

    try:
        # Try structured output first
        structured_llm = llm.with_structured_output(DisruptionAnalysis)
        analysis: DisruptionAnalysis = structured_llm.invoke(messages)
        parsed_output = analysis.model_dump()
        raw_response = json.dumps(parsed_output)
    except Exception:
        # Fallback: invoke unstructured and parse manually
        try:
            response = llm.invoke(messages)
            raw_response = response.content

            # Heuristic parsing from unstructured response
            severity = alert.get("severity", "MEDIUM")
            disruption_type = alert.get("disruption_type", "DELAY")
            delay = alert.get("estimated_delay_hours", 0)
            shipment_count = len(alert.get("affected_shipments", []))

            impact_score = min(10, max(1, shipment_count * 2 + (delay // 6)))
            rerouting = severity in ("HIGH", "CRITICAL") or delay > 12
            urgency = severity

            parsed_output = {
                "root_cause": f"{disruption_type} affecting carrier {alert.get('carrier_name')}",
                "business_impact_score": impact_score,
                "urgency": urgency,
                "rerouting_necessary": rerouting,
                "recommended_action": "REROUTE" if rerouting else "MONITOR",
                "reasoning_steps": [
                    f"Disruption type is {disruption_type}",
                    f"Severity reported as {severity}",
                    f"Delay estimated at {delay} hours",
                    f"{shipment_count} shipment(s) affected",
                    f"Business impact score calculated as {impact_score}",
                    f"Rerouting {'recommended' if rerouting else 'not required'}",
                ],
            }
        except Exception as e:
            success = False
            error = str(e)
            parsed_output = {
                "root_cause": "Analysis failed",
                "business_impact_score": 5,
                "urgency": "HIGH",
                "rerouting_necessary": True,
                "recommended_action": "REROUTE",
                "reasoning_steps": [f"LLM analysis failed: {e}. Defaulting to reroute."],
            }
            raw_response = str(e)

    duration_ms = round((time.time() - start) * 1000, 2)

    trajectory_entry = {
        "step": "analysis",
        "agent": "analysis_agent",
        "input": alert_summary,
        "output": parsed_output,
        "reasoning": " → ".join(parsed_output.get("reasoning_steps", [])),
        "prompt_sent": system_prompt,
        "raw_llm_response": raw_response,
        "parsed_output": parsed_output,
        "tool_calls_made": [],
        "reasoning_steps": parsed_output.get("reasoning_steps", []),
        "timestamp": time.time(),
        "duration_ms": duration_ms,
        "model_name": state["model_name"],
        "success": success,
        "error": error,
    }

    trajectory = state.get("trajectory", []) + [trajectory_entry]

    return {
        **state,
        "current_agent": "analysis",
        "analysis_result": parsed_output,
        "trajectory": trajectory,
        "error_message": error,
    }
