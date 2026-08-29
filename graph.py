"""
graph.py — Wiring the Framework Structure
============================================
This is the file that is actually "LangGraph" — everywhere else is just plain
Python. Here we:
    1. Create a StateGraph typed to our TripState
    2. Register every node function under a name
    3. Draw EDGES between nodes (defines execution order)
    4. Draw a CONDITIONAL EDGE (defines branching / looping logic)
    5. Compile it into a runnable graph object

Key LangGraph concepts used here:
    - add_node(name, fn)        -> registers a node
    - add_edge(a, b)            -> "after a finishes, always go to b"
    - add_conditional_edges     -> "after a finishes, call router_fn(state) to
                                     decide which node to go to next"
    - Fan-out (one node -> many): add_edge("planner", "flights"),
                                   add_edge("planner", "weather"),
                                   add_edge("planner", "hotels")
      LangGraph runs flights/weather/hotels IN PARALLEL because they all
      only depend on "planner", not on each other.
    - Fan-in (many nodes -> one): add_edge("flights", "itinerary"),
                                   add_edge("weather", "itinerary"),
                                   add_edge("hotels", "itinerary")
      LangGraph automatically WAITS for all three before running "itinerary".
"""

from langgraph.graph import StateGraph, END
from state import TripState
from nodes import (
    planner_node,
    flights_node,
    weather_node,
    hotels_node,
    itinerary_node,
    human_review_node,
    route_after_review,
)


def build_trip_planner_graph():
    graph = StateGraph(TripState)

    # 1. Register every node under a string name
    graph.add_node("planner", planner_node)
    graph.add_node("flights", flights_node)
    graph.add_node("weather", weather_node)
    graph.add_node("hotels", hotels_node)
    graph.add_node("itinerary", itinerary_node)
    graph.add_node("review", human_review_node)

    # 2. Entry point — where execution starts when you invoke the graph
    graph.set_entry_point("planner")

    # 3. Fan-out: planner feeds all three tool nodes, which run in parallel
    graph.add_edge("planner", "flights")
    graph.add_edge("planner", "weather")
    graph.add_edge("planner", "hotels")

    # 4. Fan-in: all three tool nodes must finish before itinerary runs
    graph.add_edge("flights", "itinerary")
    graph.add_edge("weather", "itinerary")
    graph.add_edge("hotels", "itinerary")

    # 5. Straight edge: itinerary always goes to human review next
    graph.add_edge("itinerary", "review")

    # 6. Conditional edge: review branches based on route_after_review(state)
    #    "end"    -> terminate the graph (LangGraph's special END node)
    #    "revise" -> loop back to itinerary with the human's feedback in state
    graph.add_conditional_edges(
        "review",
        route_after_review,
        {
            "end": END,
            "revise": "itinerary",
        },
    )

    # 7. Compile turns the definition into an executable object
    return graph.compile()


def build_planning_graph():
    """
    A trimmed version of the graph, used by the Streamlit app (app.py).

    It stops right after "itinerary" instead of continuing into "review".
    Reason: human_review_node uses Python's input(), which blocks a terminal
    — but there is no terminal in a web browser. In the web app, the SAME
    approve/revise decision is made by the user clicking a button, and
    Streamlit re-calls itinerary_node directly with their feedback. So the
    "human-in-the-loop" concept doesn't disappear — it just moves from a
    graph node into the UI layer, which is the normal thing to do once a
    human decision needs to happen through a browser instead of a terminal.
    """
    graph = StateGraph(TripState)
    graph.add_node("planner", planner_node)
    graph.add_node("flights", flights_node)
    graph.add_node("weather", weather_node)
    graph.add_node("hotels", hotels_node)
    graph.add_node("itinerary", itinerary_node)

    graph.set_entry_point("planner")
    graph.add_edge("planner", "flights")
    graph.add_edge("planner", "weather")
    graph.add_edge("planner", "hotels")
    graph.add_edge("flights", "itinerary")
    graph.add_edge("weather", "itinerary")
    graph.add_edge("hotels", "itinerary")
    graph.add_edge("itinerary", END)

    return graph.compile()