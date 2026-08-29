"""
main.py — Run the Agent End to End
=====================================
This is the only file you actually execute:  python main.py

What happens when you run it:
    1. build_trip_planner_graph() compiles the graph structure from graph.py
    2. app.invoke({...}) starts execution at "planner" with your initial state
    3. LangGraph walks the graph: planner -> [flights, weather, hotels] (parallel)
       -> itinerary -> review -> (loop back to itinerary, or end)
    4. The final state (including the approved itinerary) is returned
"""

from graph import build_trip_planner_graph

if __name__ == "__main__":
    app = build_trip_planner_graph()

    initial_state = {
        "user_request": "Plan a 3 day trip to Goa under 15000 rupees",
    }

    # .invoke() runs the ENTIRE graph synchronously and returns final state.
    # (LangGraph also supports .stream() to watch state update node-by-node —
    # great for debugging, try swapping this in once the basic flow works.)
    final_state = app.invoke(initial_state)

    print("\n--- FINAL APPROVED ITINERARY ---")
    print(final_state["itinerary"])
