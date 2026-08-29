# Trip Planner Agent — LangGraph End-to-End Example

## Files and what each one teaches

| File | Concept | 
|---|---|
| `state.py` | The shared "memory" object passed between every node |
| `tools.py` | Plain Python functions the agent can call — no LangGraph code at all |
| `nodes.py` | Functions with signature `(state) -> state`, wrapping tools/LLM calls |
| `graph.py` | The actual LangGraph wiring: nodes, edges, conditional edges |
| `main.py` | Compiles the graph and runs it |

## Setup

```bash
pip install langgraph langchain-groq requests
```

To use a real LLM (free tier): get a key at https://console.groq.com and run:
```bash
export GROQ_API_KEY="your-key-here"
```
Without a key, everything still runs — `nodes.py` falls back to mock/rule-based
logic so you can see the graph execute even with zero setup.

## Run it

```bash
python main.py
```

You'll see the itinerary printed, then a prompt:
```
Approve this plan? (yes / or type what to change):
```
Type `yes` to finish, or type feedback (e.g. `"make it cheaper"`) to loop back —
watch how `itinerary_node` re-runs with your feedback included in the prompt.

## The execution path (matches the diagram from earlier)

```
planner
  ├──> flights   ─┐
  ├──> weather   ─┼──> itinerary ──> review ──(approved?)──> END
  └──> hotels    ─┘         ▲                    │
                             └────────(no, revise)┘
```

- **planner → [flights, weather, hotels]**: LangGraph detects these three nodes
  only depend on `planner`'s output, not on each other, so it runs them as a
  parallel fan-out.
- **[flights, weather, hotels] → itinerary**: a fan-in — LangGraph waits for
  all three before continuing.
- **review → itinerary or END**: a *conditional edge*. `route_after_review()`
  inspects `state["approved"]` and returns a string naming the next node.
  This is how LangGraph expresses "if/else" and loops in the graph itself,
  rather than in your Python control flow.

## Swapping mocks for real APIs later

Every tool function in `tools.py` has the exact input/output shape a real API
would have. `check_weather()` already calls a real, free API (Open-Meteo) so
you can see what a genuine external call looks like inside a node. To go
further: replace `search_flights()`'s body with an Amadeus API call — nothing
else in the project needs to change, because `flights_node()` just calls
whatever `search_flights()` returns.
