"""
state.py — The Agent's Shared Memory
=====================================
LangGraph works by passing ONE shared object (the "state") between every node
in the graph. Each node:
    1. Reads the fields it needs from state
    2. Does its work (call an LLM, call a tool, run logic)
    3. Returns an updated state dict
    4. LangGraph merges that back into the shared state before the next node runs

This is the single most important concept in LangGraph: nodes don't call each
other directly and don't pass arguments to each other. They all read/write the
same shared "state" object. The graph decides the ORDER; the state carries the DATA.
"""

from typing import TypedDict, List, Dict, Optional


class TripState(TypedDict, total=False):
    # ---- Input: set once at the start, from the user's raw message ----
    user_request: str          # e.g. "Plan a 3 day trip to Goa under 15000 rupees"

    # ---- Parsed by planner_node (extracted from user_request via LLM) ----
    destination: str
    start_date: str
    end_date: str
    budget: float

    # ---- Populated by the three parallel tool nodes ----
    flights: List[Dict]
    weather: Dict
    hotels: List[Dict]

    # ---- Populated by itinerary_node (an LLM call that merges everything) ----
    itinerary: str

    # ---- Human-in-the-loop control fields ----
    feedback: Optional[str]    # non-empty if the human asked for changes
    approved: bool             # True once the human accepts the plan

    # ---- Bookkeeping ----
    revision_count: int        # prevents infinite revise loops
