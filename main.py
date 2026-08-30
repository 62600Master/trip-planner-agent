"""
main.py (v3) — Run the Agent End to End, with ANY user query
================================================================
Change from v2: also asks for your starting location and travel mode(s), so
travel_time_node and local_info_node (in nodes.py) have what they need.
"""

from graph import build_trip_planner_graph

if __name__ == "__main__":
    app = build_trip_planner_graph()

    origin = input("Where are you traveling from? (e.g. 'Indore')\n> ").strip()
    user_query = input(
        "Where would you like to go? "
        "(e.g. 'Plan a 4 day trip to Jaipur under 15000 rupees')\n> "
    ).strip()
    modes_raw = input(
        "How are you open to traveling? Comma-separated "
        "(Flight, Train, Bus, Car)\n> "
    ).strip()
    travel_modes = [m.strip().title() for m in modes_raw.split(",") if m.strip()] or ["Flight"]

    initial_state = {
        "user_request": user_query,
        "origin": origin,
        "travel_modes": travel_modes,
    }

    # .invoke() runs the ENTIRE graph synchronously and returns final state.
    final_state = app.invoke(initial_state)

    print(f"\n--- {origin} -> {final_state['destination']}: TRAVEL OPTIONS ---")
    for mode, info in final_state["travel_info"].items():
        print(f"{mode}: {info['duration']} ({info['availability']})")

    print(f"\n--- BEST TIME TO VISIT ---\n{final_state['best_season']}")
    print(f"\n--- LOCAL SPECIALTY ---\n{final_state['local_specialty']}")
    print(f"\n--- LOCAL FOOD ---\n{final_state['local_food']}")

    print("\n--- FINAL APPROVED ITINERARY ---")
    print(final_state["itinerary"])