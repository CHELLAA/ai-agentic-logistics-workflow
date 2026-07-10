"""Tool for looking up alternative carriers from the carrier database."""

import json
from pathlib import Path

from langchain_core.tools import tool


@tool
def carrier_lookup(
    disrupted_carrier_id: str, required_route: str, min_reliability: float = 0.8
) -> str:
    """Look up available alternative carriers for a disrupted route.

    Args:
        disrupted_carrier_id: The carrier ID that has been disrupted.
        required_route: The route ID that needs to be served (e.g. RT-MUM-DEL).
        min_reliability: Minimum reliability score threshold (0-1). Defaults to 0.8.

    Returns:
        JSON string with top 3 available alternative carriers sorted by reliability.
    """
    db_path = Path(__file__).parent.parent / "data" / "carrier_database.json"

    try:
        with open(db_path, "r") as f:
            carriers = json.load(f)
    except FileNotFoundError:
        return json.dumps(
            {"error": "Carrier database not found", "carriers": []}
        )

    alternatives = [
        c
        for c in carriers
        if c["carrier_id"] != disrupted_carrier_id
        and c["is_available"]
        and c["reliability_score"] >= min_reliability
        and required_route in c["supported_routes"]
    ]

    alternatives.sort(key=lambda c: c["reliability_score"], reverse=True)

    if not alternatives:
        return json.dumps(
            {
                "error": f"No available carriers found for route {required_route} with reliability >= {min_reliability}",
                "carriers": [],
            }
        )

    top_carriers = alternatives[:3]
    return json.dumps({"error": None, "carriers": top_carriers})
