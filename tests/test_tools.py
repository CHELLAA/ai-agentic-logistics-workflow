"""Tests for tool functions."""

import json

import pytest

from tools.carrier_lookup_tool import carrier_lookup
from tools.route_optimizer_tool import route_optimizer
from tools.notification_tool import send_notification


class TestCarrierLookup:
    def test_valid_lookup(self):
        result = carrier_lookup.invoke({
            "disrupted_carrier_id": "CAR-101",
            "required_route": "RT-MUM-DEL",
            "min_reliability": 0.8,
        })
        parsed = json.loads(result)
        assert parsed["error"] is None
        assert len(parsed["carriers"]) > 0
        assert len(parsed["carriers"]) <= 3
        # Sorted by reliability descending
        scores = [c["reliability_score"] for c in parsed["carriers"]]
        assert scores == sorted(scores, reverse=True)

    def test_invalid_route(self):
        result = carrier_lookup.invoke({
            "disrupted_carrier_id": "CAR-101",
            "required_route": "RT-NONEXISTENT",
            "min_reliability": 0.8,
        })
        parsed = json.loads(result)
        assert parsed["error"] is not None
        assert parsed["carriers"] == []

    def test_high_reliability_threshold(self):
        result = carrier_lookup.invoke({
            "disrupted_carrier_id": "CAR-101",
            "required_route": "RT-MUM-DEL",
            "min_reliability": 0.99,
        })
        parsed = json.loads(result)
        # No carrier has 0.99 reliability
        assert parsed["carriers"] == [] or all(
            c["reliability_score"] >= 0.99 for c in parsed["carriers"]
        )

    def test_excludes_disrupted_carrier(self):
        result = carrier_lookup.invoke({
            "disrupted_carrier_id": "CAR-201",
            "required_route": "RT-MUM-DEL",
            "min_reliability": 0.5,
        })
        parsed = json.loads(result)
        carrier_ids = [c["carrier_id"] for c in parsed["carriers"]]
        assert "CAR-201" not in carrier_ids


class TestRouteOptimizer:
    def test_valid_route(self):
        result = route_optimizer.invoke({
            "origin": "Mumbai",
            "destination": "Delhi",
            "carrier_id": "CAR-201",
            "priority": "NORMAL",
        })
        parsed = json.loads(result)
        assert parsed["error"] is None
        route = parsed["optimized_route"]
        assert route["origin"] == "Mumbai"
        assert route["destination"] == "Delhi"
        assert route["estimated_time_hours"] > 0
        assert route["estimated_cost"] > 0
        assert 0 <= route["confidence_score"] <= 1

    def test_unknown_origin(self):
        result = route_optimizer.invoke({
            "origin": "Atlantis",
            "destination": "Delhi",
            "carrier_id": "CAR-201",
        })
        parsed = json.loads(result)
        assert parsed["error"] is not None

    def test_priority_affects_cost(self):
        normal = json.loads(route_optimizer.invoke({
            "origin": "Mumbai",
            "destination": "Delhi",
            "carrier_id": "CAR-201",
            "priority": "NORMAL",
        }))
        critical = json.loads(route_optimizer.invoke({
            "origin": "Mumbai",
            "destination": "Delhi",
            "carrier_id": "CAR-201",
            "priority": "CRITICAL",
        }))
        assert critical["optimized_route"]["estimated_cost"] > normal["optimized_route"]["estimated_cost"]

    def test_waypoints_for_long_route(self):
        result = json.loads(route_optimizer.invoke({
            "origin": "Mumbai",
            "destination": "Delhi",
            "carrier_id": "CAR-201",
            "priority": "NORMAL",
        }))
        waypoints = result["optimized_route"]["waypoints"]
        assert waypoints[0] == "Mumbai"
        assert waypoints[-1] == "Delhi"


class TestNotificationTool:
    def test_valid_notification(self):
        result = send_notification.invoke({
            "recipient_type": "STAKEHOLDER",
            "message": "Test notification",
            "shipment_ids": ["SHP-001"],
            "priority": "NORMAL",
        })
        parsed = json.loads(result)
        assert parsed["error"] is None
        assert parsed["status"] == "SENT"
        assert parsed["notification_id"].startswith("NTF-")
        assert parsed["recipient_count"] > 0

    def test_invalid_recipient_type(self):
        result = send_notification.invoke({
            "recipient_type": "INVALID",
            "message": "Test",
            "shipment_ids": [],
            "priority": "NORMAL",
        })
        parsed = json.loads(result)
        assert parsed["status"] == "FAILED"

    def test_all_recipient_types(self):
        for rtype in ("STAKEHOLDER", "CARRIER", "INTERNAL"):
            result = json.loads(send_notification.invoke({
                "recipient_type": rtype,
                "message": f"Test for {rtype}",
                "shipment_ids": ["SHP-001"],
                "priority": "HIGH",
            }))
            assert result["status"] == "SENT"
