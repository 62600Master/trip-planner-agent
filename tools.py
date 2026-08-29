"""
tools.py — The Agent's "Hands"
===============================
These are plain Python functions. They are NOT LangGraph-specific — they don't
know they're being used by an agent. That separation is intentional: you should
always be able to test a tool by calling it directly in a Python shell, with no
LLM or graph involved.

Each function's signature mimics what a real API would look like, so swapping
a mock for a real integration later is a drop-in replacement:
    search_flights()  -> would become an Amadeus / Skyscanner API call
    check_weather()   -> is REAL here (Open-Meteo is free, no API key needed)
    search_hotels()   -> would become a Booking.com / Google Hotels API call
"""

import random
import requests


def search_flights(destination: str, start_date: str, budget: float) -> list[dict]:
    """
    MOCKED. A real version would call an airline/aggregator API and return
    actual flight options. We fake it here so you can learn the AGENT PATTERN
    without needing paid API access.
    """
    catalog = [
        {"airline": "IndiGo", "price": 4500, "duration": "2h 10m", "stops": 0},
        {"airline": "Air India", "price": 6200, "duration": "2h 45m", "stops": 1},
        {"airline": "SpiceJet", "price": 3900, "duration": "2h 30m", "stops": 0},
        {"airline": "Vistara", "price": 7800, "duration": "2h 05m", "stops": 0},
    ]
    # Simulate an API "filtering by budget" like a real flight search would
    affordable = [f for f in catalog if f["price"] <= budget]
    return affordable if affordable else catalog[:1]  # always return something


def check_weather(destination: str, start_date: str) -> dict:
    """
    REAL API CALL. Open-Meteo is completely free and needs no API key —
    good for learning because you get to see a genuine external call work
    inside your agent, not just mocked data.
    """
    # Hardcoded lat/lon lookup for a few demo cities (a real app would geocode)
    coords = {
        "goa": (15.2993, 74.1240),
        "paris": (48.8566, 2.3522),
        "tokyo": (35.6762, 139.6503),
    }
    lat, lon = coords.get(destination.lower(), (15.2993, 74.1240))

    try:
        resp = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={"latitude": lat, "longitude": lon, "current_weather": True},
            timeout=5,
        )
        data = resp.json()
        current = data.get("current_weather", {})
        return {
            "temperature_c": current.get("temperature", "n/a"),
            "windspeed_kmh": current.get("windspeed", "n/a"),
        }
    except requests.RequestException:
        # Networked tools WILL fail sometimes — always have a fallback
        return {"temperature_c": "unavailable", "windspeed_kmh": "unavailable"}


def search_hotels(destination: str, budget: float) -> list[dict]:
    """
    MOCKED. A real version would call Booking.com, Google Hotels, etc.
    """
    catalog = [
        {"name": "Seaside Inn", "price_per_night": 1800, "rating": 4.2},
        {"name": "Budget Stay", "price_per_night": 900, "rating": 3.6},
        {"name": "Palm Resort", "price_per_night": 3500, "rating": 4.7},
    ]
    nightly_budget = budget / 3  # rough assumption: 1/3 of budget on lodging
    affordable = [h for h in catalog if h["price_per_night"] <= nightly_budget]
    return affordable if affordable else [min(catalog, key=lambda h: h["price_per_night"])]
