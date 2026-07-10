"""Tool for calculating optimized routes between Indian cities."""

import json
import math
from pathlib import Path

from langchain_core.tools import tool

# Mock distance matrix (km) between major Indian cities
DISTANCE_MATRIX: dict[str, dict[str, float]] = {
    "Mumbai": {
        "Delhi": 1400, "Bangalore": 980, "Chennai": 1330, "Kolkata": 2050,
        "Hyderabad": 710, "Kochi": 1350, "Jaipur": 1150, "Nagpur": 850,
        "Bhubaneswar": 1700, "Ahmedabad": 530,
    },
    "Delhi": {
        "Mumbai": 1400, "Bangalore": 2150, "Chennai": 2200, "Kolkata": 1530,
        "Hyderabad": 1550, "Kochi": 2700, "Jaipur": 280, "Nagpur": 1100,
        "Bhubaneswar": 1800, "Ahmedabad": 940,
    },
    "Bangalore": {
        "Mumbai": 980, "Delhi": 2150, "Chennai": 350, "Kolkata": 1870,
        "Hyderabad": 570, "Kochi": 530, "Jaipur": 2100, "Nagpur": 900,
        "Bhubaneswar": 1550, "Ahmedabad": 1500,
    },
    "Chennai": {
        "Mumbai": 1330, "Delhi": 2200, "Bangalore": 350, "Kolkata": 1670,
        "Hyderabad": 630, "Kochi": 700, "Jaipur": 2150, "Nagpur": 1100,
        "Bhubaneswar": 1250, "Ahmedabad": 1800,
    },
    "Kolkata": {
        "Mumbai": 2050, "Delhi": 1530, "Bangalore": 1870, "Chennai": 1670,
        "Hyderabad": 1490, "Kochi": 2350, "Jaipur": 1800, "Nagpur": 1100,
        "Bhubaneswar": 440, "Ahmedabad": 2000,
    },
    "Hyderabad": {
        "Mumbai": 710, "Delhi": 1550, "Bangalore": 570, "Chennai": 630,
        "Kolkata": 1490, "Kochi": 1050, "Jaipur": 1500, "Nagpur": 500,
        "Bhubaneswar": 1050, "Ahmedabad": 1200,
    },
    "Kochi": {
        "Mumbai": 1350, "Delhi": 2700, "Bangalore": 530, "Chennai": 700,
        "Kolkata": 2350, "Hyderabad": 1050, "Jaipur": 2650, "Nagpur": 1500,
        "Bhubaneswar": 2000, "Ahmedabad": 1900,
    },
    "Jaipur": {
        "Mumbai": 1150, "Delhi": 280, "Bangalore": 2100, "Chennai": 2150,
        "Kolkata": 1800, "Hyderabad": 1500, "Kochi": 2650, "Nagpur": 1050,
        "Bhubaneswar": 1750, "Ahmedabad": 660,
    },
    "Nagpur": {
        "Mumbai": 850, "Delhi": 1100, "Bangalore": 900, "Chennai": 1100,
        "Kolkata": 1100, "Hyderabad": 500, "Kochi": 1500, "Jaipur": 1050,
        "Bhubaneswar": 750, "Ahmedabad": 950,
    },
    "Bhubaneswar": {
        "Mumbai": 1700, "Delhi": 1800, "Bangalore": 1550, "Chennai": 1250,
        "Kolkata": 440, "Hyderabad": 1050, "Kochi": 2000, "Jaipur": 1750,
        "Nagpur": 750, "Ahmedabad": 1900,
    },
    "Ahmedabad": {
        "Mumbai": 530, "Delhi": 940, "Bangalore": 1500, "Chennai": 1800,
        "Kolkata": 2000, "Hyderabad": 1200, "Kochi": 1900, "Jaipur": 660,
        "Nagpur": 950, "Bhubaneswar": 1900,
    },
}

# Map route IDs to city pairs
ROUTE_CITY_MAP: dict[str, tuple[str, str]] = {
    "RT-MUM-DEL": ("Mumbai", "Delhi"),
    "RT-CHE-BLR": ("Chennai", "Bangalore"),
    "RT-MUM-KOC": ("Mumbai", "Kochi"),
    "RT-KOL-HYD": ("Kolkata", "Hyderabad"),
    "RT-DEL-JAI": ("Delhi", "Jaipur"),
    "RT-DEL-KOL": ("Delhi", "Kolkata"),
}


@tool
def route_optimizer(
    origin: str, destination: str, carrier_id: str, priority: str = "NORMAL"
) -> str:
    """Calculate an optimized route between two cities for a given carrier.

    Args:
        origin: Origin city name (e.g. Mumbai).
        destination: Destination city name (e.g. Delhi).
        carrier_id: The carrier ID to use for this route.
        priority: Priority level - NORMAL, HIGH, or CRITICAL.

    Returns:
        JSON string with optimized route details including time, cost, and confidence.
    """
    if origin not in DISTANCE_MATRIX:
        return json.dumps({"error": f"Unknown origin city: {origin}"})
    if destination not in DISTANCE_MATRIX.get(origin, {}):
        return json.dumps({"error": f"No route data between {origin} and {destination}"})

    direct_distance = DISTANCE_MATRIX[origin][destination]

    # Find intermediate waypoints for routes > 800km
    waypoints = [origin]
    if direct_distance > 800:
        best_mid = None
        best_total = direct_distance
        for mid_city in DISTANCE_MATRIX[origin]:
            if mid_city in (origin, destination):
                continue
            leg1 = DISTANCE_MATRIX[origin].get(mid_city, math.inf)
            leg2 = DISTANCE_MATRIX.get(mid_city, {}).get(destination, math.inf)
            total = leg1 + leg2
            if total < best_total * 1.15:  # allow up to 15% longer for a waypoint
                best_mid = mid_city
                best_total = total
        if best_mid:
            waypoints.append(best_mid)
    waypoints.append(destination)

    # Load carrier data for cost/time calculation
    db_path = Path(__file__).parent.parent / "data" / "carrier_database.json"
    cost_per_km = 40.0
    avg_speed_kmh = 50.0
    load_factor = 0.6

    try:
        with open(db_path, "r") as f:
            carriers = json.load(f)
        for c in carriers:
            if c["carrier_id"] == carrier_id:
                cost_per_km = c["cost_per_km"]
                avg_speed_kmh = direct_distance / c["avg_delivery_time_hours"]
                load_factor = c["current_load_percentage"] / 100.0
                break
    except FileNotFoundError:
        pass

    # Priority multipliers
    priority_speed = {"NORMAL": 1.0, "HIGH": 1.15, "CRITICAL": 1.3}
    priority_cost = {"NORMAL": 1.0, "HIGH": 1.2, "CRITICAL": 1.5}

    speed_mult = priority_speed.get(priority, 1.0)
    cost_mult = priority_cost.get(priority, 1.0)

    estimated_time_hours = round(direct_distance / (avg_speed_kmh * speed_mult), 1)
    estimated_cost = round(direct_distance * cost_per_km * cost_mult, 2)

    # Confidence score based on load factor and distance
    confidence = round(max(0.5, min(1.0, 1.0 - load_factor * 0.3 - direct_distance / 10000)), 2)

    return json.dumps(
        {
            "error": None,
            "optimized_route": {
                "origin": origin,
                "destination": destination,
                "carrier_id": carrier_id,
                "distance_km": direct_distance,
                "waypoints": waypoints,
                "estimated_time_hours": estimated_time_hours,
                "estimated_cost": estimated_cost,
                "confidence_score": confidence,
                "priority": priority,
            },
        }
    )
