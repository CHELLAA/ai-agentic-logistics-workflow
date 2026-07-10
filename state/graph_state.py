"""Graph state definition for the logistics disruption handler workflow."""

from typing import TypedDict


class GraphState(TypedDict):
    """State schema for the LangGraph workflow."""

    alert: dict
    analysis_result: dict
    alternative_routes: list
    selected_route: dict
    execution_status: str
    notification_sent: bool
    error_message: str | None
    retry_count: int
    trajectory: list[dict]
    current_agent: str
    model_name: str
    start_time: float
