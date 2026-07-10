"""Tool for sending notifications to stakeholders, carriers, and internal teams."""

import json
import uuid
from datetime import datetime, timezone

from langchain_core.tools import tool
from storage.sqlite_store import insert_notification


@tool
def send_notification(
    recipient_type: str, message: str, shipment_ids: list[str], priority: str = "NORMAL"
) -> str:
    """Send a notification to stakeholders, carriers, or internal teams.

    Args:
        recipient_type: One of STAKEHOLDER, CARRIER, or INTERNAL.
        message: The notification message body.
        shipment_ids: List of affected shipment IDs.
        priority: Notification priority - NORMAL, HIGH, or CRITICAL.

    Returns:
        JSON string with notification ID, timestamp, status, and recipient count.
    """
    valid_types = {"STAKEHOLDER", "CARRIER", "INTERNAL"}
    if recipient_type not in valid_types:
        return json.dumps(
            {
                "error": f"Invalid recipient_type: {recipient_type}. Must be one of {valid_types}",
                "notification_id": None,
                "status": "FAILED",
            }
        )

    recipient_counts = {"STAKEHOLDER": 5, "CARRIER": 2, "INTERNAL": 8}
    notification_id = f"NTF-{uuid.uuid4().hex[:8].upper()}"
    timestamp = datetime.now(timezone.utc).isoformat()

    log_entry = {
        "notification_id": notification_id,
        "timestamp": timestamp,
        "recipient_type": recipient_type,
        "priority": priority,
        "shipment_ids": shipment_ids,
        "message": message,
        "recipient_count": recipient_counts[recipient_type],
        "status": "SENT",
    }

    # Persist notification to SQLite
    insert_notification(log_entry)

    return json.dumps(
        {
            "error": None,
            "notification_id": notification_id,
            "timestamp": timestamp,
            "status": "SENT",
            "recipient_count": recipient_counts[recipient_type],
        }
    )
