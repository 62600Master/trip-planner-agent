"""
nodes.py — The Agent's "Brain Cells"
======================================
A NODE is just a Python function with the signature:  (state) -> state

LangGraph calls each node in the order the graph defines, always passing the
current shared state in, and merging whatever the node returns back into state.

There are two kinds of nodes in this agent:
  1. LLM nodes    — call a language model to reason/extract/write (planner, itinerary)
  2. Tool nodes    — call a plain Python function from tools.py (flights, weather, hotels)

This file also defines call_llm(), a tiny wrapper so the whole project runs
even if you don't have an API key yet (it falls back to a rule-based mock).
Swap in a real key and it uses Google Gemini's free tier automatically.

NOTE ON MODEL NAME: Gemini's free-tier model lineup changes fairly often
(Flash versions have rotated multiple times through 2026). GEMINI_MODEL below
is a constant specifically so you can update it in one place. Before running,
check which model currently has a free-tier row at:
https://ai.google.dev/gemini-api/docs/pricing
"""

import os
import json
import re
import time
import datetime
from state import TripState
from tools import search_flights, check_weather, search_hotels, estimate_travel_times

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
GEMINI_MODEL = "gemini-3.6-flash"  # <- verify this is still free-tier before use
USE_REAL_LLM = bool(GEMINI_API_KEY)

if USE_REAL_LLM:
    from google import genai
    gemini_client = genai.Client(api_key=GEMINI_API_KEY)


def call_llm(prompt: str) -> str:
    """
    Single choke point for every LLM call in the app.
    Centralizing this makes it trivial to swap models later (Gemini -> Claude
    -> local Ollama) without touching any node logic.

    Retries on transient upstream failures (503 UNAVAILABLE from Gemini being
    overloaded, 429 rate limits, network hiccups) with a short backoff. If it
    still fails after retries, falls back to the offline mock response rather
    than crashing the whole app — every caller already handles the mock
    response gracefully via .get(...) defaults when JSON parsing fails on it.
    """
    if USE_REAL_LLM:
        last_error = None
        for attempt in range(3):
            try:
                response = gemini_client.models.generate_content(
                    model=GEMINI_MODEL, contents=prompt
                )
                return response.text
            except Exception as e:
                last_error = e
                if attempt < 2:
                    time.sleep(2 ** attempt)  # 1s, then 2s before retrying
        # All retries failed — degrade gracefully instead of raising.
        # Printed so it's visible in Streamlit Cloud's "Manage app" logs.
        print(f"[call_llm] Gemini unavailable after 3 attempts: {last_error}")
        return "[MOCK LLM RESPONSE — Gemini was temporarily unavailable]"
    # ---- Offline fallback so beginners can run this with zero API keys ----
    return "[MOCK LLM RESPONSE — set GEMINI_API_KEY to use a real model]"


# ---------------------------------------------------------------------------
# NODE 1: planner_node — an LLM node, now generalized to ANY city + any phrasing
# Reads: state["user_request"]
# Writes: state["destination"], ["start_date"], ["end_date"], ["budget"]
# ---------------------------------------------------------------------------
def planner_node(state: TripState) -> TripState:
    request_text = state["user_request"]

    if USE_REAL_LLM:
        # A real LLM generalizes to ANY phrasing ("weekend getaway to Manali",
        # "5 days in Jaipur, budget 20k") — this is why v2 needs a real model
        # instead of the old hardcoded fallback.
        prompt = f"""Extract trip details from this request as strict JSON
only, no extra text or markdown: {{"destination": str, "days": int, "budget": number}}

Request: {request_text}"""
        raw = call_llm(prompt)
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        parsed = json.loads(match.group()) if match else {}
    else:
        # Regex-based fallback so the project still runs with zero API keys.
        # It's noticeably less flexible than a real LLM — good enough for
        # simple phrasing, but won't handle every way someone might ask.
        parsed = _fallback_parse(request_text)

    destination = parsed.get("destination", "Goa")
    days = int(parsed.get("days", 3))
    budget = float(parsed.get("budget", 15000))

    # Dates are now COMPUTED from "days" rather than hardcoded, so this works
    # for any trip length the user mentions, starting from today.
    start = datetime.date.today()
    end = start + datetime.timedelta(days=days)

    # IMPORTANT: return only the keys this node actually sets, not the whole
    # state object. flights_node/weather_node/hotels_node run in PARALLEL
    # right after this node — if every node returned the full state dict,
    # LangGraph would see multiple parallel writers touching the same keys
    # (like "destination") in the same step and raise an update conflict.
    # Returning a partial dict tells LangGraph "I only touched these fields."
    return {
        "destination": destination,
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "budget": budget,
        "revision_count": 0,
    }


def _fallback_parse(text: str) -> dict:
    """
    Rule-based parser used only when GEMINI_API_KEY isn't set. Handles the
    common pattern "... trip to <City> ... <N> day ... under <amount> ...".
    This is intentionally simple — it's a safety net for zero-setup testing,
    not a substitute for the real LLM path above.
    """
    days_match = re.search(r"(\d+)\s*-?\s*day", text, re.IGNORECASE)
    budget_match = re.search(
        r"(?:under|budget of|for|within)\s*(?:rs\.?|inr|₹)?\s*(\d{3,7})",
        text, re.IGNORECASE,
    )
    dest_match = re.search(
        r"(?:trip to|visit|in)\s+([A-Za-z ]+?)(?:\s+under|\s+for|\s+within|\s*$)",
        text, re.IGNORECASE,
    )
    return {
        "destination": dest_match.group(1).strip() if dest_match else "Goa",
        "days": int(days_match.group(1)) if days_match else 3,
        "budget": float(budget_match.group(1)) if budget_match else 15000,
    }


# ---------------------------------------------------------------------------
# TOOL/LLM NODES — thin wrappers, run in PARALLEL in the graph (see graph.py)
# because none of them depend on each other's output, only on planner's.
# ---------------------------------------------------------------------------
def flights_node(state: TripState) -> TripState:
    # Returns ONLY {"flights": ...} — since weather_node and hotels_node run
    # in this same parallel step, each must touch a distinct key.
    return {
        "flights": search_flights(
            state["destination"], state["start_date"], state["budget"]
        )
    }


def weather_node(state: TripState) -> TripState:
    return {"weather": check_weather(state["destination"], state["start_date"])}


def hotels_node(state: TripState) -> TripState:
    return {"hotels": search_hotels(state["destination"], state["budget"])}


def travel_time_node(state: TripState) -> TripState:
    """
    Reads origin (set directly from user input, not LLM-parsed) and
    destination (set by planner_node). Returns per-mode duration + a mocked
    availability status — see estimate_travel_times() in tools.py for the
    real-distance-but-estimated-duration approach and why availability is
    simulated rather than a real booking check.
    """
    modes = state.get("travel_modes") or ["Flight"]
    return {
        "travel_info": estimate_travel_times(
            state.get("origin", ""),
            state["destination"],
            modes,
            state.get("travel_date"),
        )
    }


def local_info_node(state: TripState) -> TripState:
    """
    An LLM node, not a tool node — "best time of year to visit" and "famous
    local food" are general knowledge questions, not live data, so a real API
    call would be overkill. Same JSON-prompt pattern as planner_node.
    """
    prompt = f"""Answer briefly about {state['destination']}, India. Respond
as strict JSON only, no extra text or markdown:
{{"best_season": "one sentence on the best time of year to visit, mention monsoon timing if relevant",
"local_specialty": "one short sentence on a famous craft, culture, or landmark",
"local_food": "one short sentence naming 2-3 famous local dishes"}}"""

    if USE_REAL_LLM:
        raw = call_llm(prompt)
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        parsed = json.loads(match.group()) if match else {}
    else:
        parsed = {
            "best_season": "October to March generally offers the most pleasant weather in most of India.",
            "local_specialty": f"{state['destination']} has its own notable local culture and landmarks.",
            "local_food": "Try the regional thali and popular local street food.",
        }

    return {
        "best_season": parsed.get("best_season", "n/a"),
        "local_specialty": parsed.get("local_specialty", "n/a"),
        "local_food": parsed.get("local_food", "n/a"),
    }


# ---------------------------------------------------------------------------
# NODE 5: itinerary_node — an LLM node that MERGES all tool results
# Reads: flights, weather, hotels (+ feedback, if this is a revision)
# Writes: state["itinerary"]
# ---------------------------------------------------------------------------
def itinerary_node(state: TripState) -> TripState:
    feedback_note = ""
    if state.get("feedback"):
        feedback_note = f"\nThe user asked for this change: {state['feedback']}\n"

    prompt = f"""Write a short day-by-day itinerary for {state['destination']}
from {state['start_date']} to {state['end_date']}, budget {state['budget']}.
Flights available: {state['flights']}
Weather: {state['weather']}
Hotels available: {state['hotels']}
{feedback_note}
Keep it concise, use markdown headers per day."""

    if USE_REAL_LLM:
        itinerary_text = call_llm(prompt)
    else:
        itinerary_text = (
            f"# Trip to {state['destination']}\n\n"
            f"**Flight:** {state['flights'][0]['airline']} — "
            f"₹{state['flights'][0]['price']}\n\n"
            f"**Weather:** {state['weather']['temperature_c']}°C\n\n"
            f"**Hotel:** {state['hotels'][0]['name']} — "
            f"₹{state['hotels'][0]['price_per_night']}/night\n\n"
            f"*(This is the offline mock itinerary — set GEMINI_API_KEY for a "
            f"real LLM-written version.)*"
        )
    return {"itinerary": itinerary_text}


# ---------------------------------------------------------------------------
# NODE 6: human_review_node — the human-in-the-loop checkpoint
# Reads: state["itinerary"]
# Writes: state["approved"], state["feedback"], increments revision_count
# ---------------------------------------------------------------------------
def human_review_node(state: TripState) -> TripState:
    print("\n" + "=" * 60)
    print(state["itinerary"])
    print("=" * 60)

    revision_count = state.get("revision_count", 0) + 1
    if revision_count >= 3:
        # Safety valve: never loop forever
        return {"revision_count": revision_count, "approved": True}

    answer = input("\nApprove this plan? (yes / or type what to change): ").strip()
    if answer.lower() in ("yes", "y", ""):
        return {"revision_count": revision_count, "approved": True, "feedback": None}
    else:
        return {"revision_count": revision_count, "approved": False, "feedback": answer}


# ---------------------------------------------------------------------------
# ROUTER — not a node, a plain function used on a CONDITIONAL EDGE.
# This is how LangGraph does branching: a function that inspects state and
# returns the NAME of the next node to go to.
# ---------------------------------------------------------------------------
def route_after_review(state: TripState) -> str:
    if state.get("approved"):
        return "end"
    return "revise"