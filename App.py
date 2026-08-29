"""
app.py — Streamlit Frontend for the Trip Planner Agent
==========================================================
Run with:  streamlit run app.py

This does NOT reimplement any agent logic — it only calls what already
exists in graph.py / nodes.py:
    - build_planning_graph() runs planner -> [flights, weather, hotels]
      -> itinerary, exactly like main.py, just without the terminal-based
      review loop.
    - itinerary_node() is called directly again when the user clicks
      "Request changes" with their feedback, exactly like human_review_node
      would trigger in the CLI version — the human-in-the-loop CONCEPT is
      identical, only the input mechanism changed (button vs terminal text).

Streamlit re-runs this entire script top-to-bottom on every interaction
(every button click, every text entry). st.session_state is what survives
between those re-runs — it plays the same role "state" plays inside
LangGraph, just at the UI layer instead of the graph layer.
"""

import streamlit as st
from graph import build_planning_graph
from nodes import itinerary_node

st.set_page_config(
    page_title="AI Trip Planner",
    page_icon="🧭",
    layout="centered",
)

# ---------------------------------------------------------------------------
# Styling — plain CSS injected into the page. Streamlit has no built-in theme
# editor for this level of customization, so unsafe_allow_html + <style> is
# the standard way to go beyond the default look.
# ---------------------------------------------------------------------------
st.markdown(
    """
    <style>
    .stApp {
        background: linear-gradient(180deg, #0f1220 0%, #1a1f36 100%);
    }
    .hero {
        text-align: center;
        padding: 1.5rem 0 0.5rem 0;
    }
    .hero h1 {
        font-size: 2.3rem;
        background: linear-gradient(90deg, #7dd3fc, #a78bfa, #f472b6);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        font-weight: 800;
        margin-bottom: 0.2rem;
    }
    .hero p {
        color: #9ca3af;
        font-size: 1rem;
    }
    .info-card {
        background: rgba(255,255,255,0.05);
        border: 1px solid rgba(255,255,255,0.08);
        border-radius: 14px;
        padding: 1rem 1.2rem;
        margin-bottom: 0.8rem;
    }
    .info-card h4 {
        margin: 0 0 0.4rem 0;
        color: #a78bfa;
        font-size: 0.95rem;
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }
    .badge {
        display: inline-block;
        background: rgba(167,139,250,0.15);
        color: #c4b5fd;
        border-radius: 999px;
        padding: 0.15rem 0.7rem;
        font-size: 0.8rem;
        margin: 0.15rem 0.3rem 0.15rem 0;
    }
    .itinerary-box {
        background: rgba(255,255,255,0.04);
        border-left: 3px solid #a78bfa;
        border-radius: 10px;
        padding: 1.2rem 1.4rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="hero">
        <h1>🧭 AI Trip Planner</h1>
        <p>Tell it where you want to go — the agent handles flights, weather, and hotels for you.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Session state setup — Streamlit's equivalent of the LangGraph "state" dict,
# but scoped to the browser session instead of one graph run.
# ---------------------------------------------------------------------------
if "trip_state" not in st.session_state:
    st.session_state.trip_state = None   # holds the TripState dict once planned
if "stage" not in st.session_state:
    st.session_state.stage = "input"     # "input" -> "review" -> "done"

app = build_planning_graph()


# ---------------------------------------------------------------------------
# STAGE 1: input — ask the user for a trip request
# ---------------------------------------------------------------------------
if st.session_state.stage == "input":
    example = "Plan a 4 day trip to Jaipur under 15000 rupees"
    user_query = st.text_input("Where would you like to go?", placeholder=example)

    if st.button("✨ Plan my trip", use_container_width=True):
        if not user_query.strip():
            st.warning("Type a trip request first — or try the example above.")
        else:
            with st.spinner("Checking flights, weather, and hotels..."):
                result_state = app.invoke({"user_request": user_query})
            st.session_state.trip_state = result_state
            st.session_state.stage = "review"
            st.rerun()


# ---------------------------------------------------------------------------
# STAGE 2 & 3: review / done — show the plan, let the user approve or revise
# ---------------------------------------------------------------------------
else:
    state = st.session_state.trip_state

    st.markdown(f"### 📍 Trip to {state['destination']}")
    st.markdown(
        f"<span class='badge'>🗓️ {state['start_date']} → {state['end_date']}</span>"
        f"<span class='badge'>💰 Budget ₹{int(state['budget'])}</span>",
        unsafe_allow_html=True,
    )

    col1, col2, col3 = st.columns(3)
    with col1:
        flight = state["flights"][0]
        st.markdown(
            f"""<div class="info-card"><h4>✈️ Flight</h4>
            {flight['airline']}<br>₹{flight['price']} · {flight['duration']}</div>""",
            unsafe_allow_html=True,
        )
    with col2:
        weather = state["weather"]
        st.markdown(
            f"""<div class="info-card"><h4>☀️ Weather</h4>
            {weather['temperature_c']}°C<br>Wind {weather['windspeed_kmh']} km/h</div>""",
            unsafe_allow_html=True,
        )
    with col3:
        hotel = state["hotels"][0]
        hotel_price = hotel.get("price_per_night", hotel.get("price_level", "n/a"))
        st.markdown(
            f"""<div class="info-card"><h4>🏨 Hotel</h4>
            {hotel['name']}<br>{hotel_price}</div>""",
            unsafe_allow_html=True,
        )

    st.markdown("#### 🗺️ Itinerary")
    st.markdown(f"<div class='itinerary-box'>", unsafe_allow_html=True)
    st.markdown(state["itinerary"])
    st.markdown("</div>", unsafe_allow_html=True)

    if st.session_state.stage == "review":
        st.write("")
        approve_col, revise_col = st.columns(2)

        with approve_col:
            if st.button("✅ Looks great", use_container_width=True):
                st.session_state.stage = "done"
                st.rerun()

        with revise_col:
            with st.popover("✏️ Request changes", use_container_width=True):
                feedback = st.text_area("What should change?", key="feedback_box")
                if st.button("Regenerate itinerary"):
                    # This mirrors human_review_node's "revise" path from the
                    # CLI version — same itinerary_node function, just called
                    # directly here instead of via a graph loop-back edge.
                    state["feedback"] = feedback
                    updated = itinerary_node(state)
                    state["itinerary"] = updated["itinerary"]
                    st.session_state.trip_state = state
                    st.rerun()

    else:  # stage == "done"
        st.success("Trip approved! Have a great journey. 🎉")
        st.balloons()
        if st.button("Plan another trip"):
            st.session_state.stage = "input"
            st.session_state.trip_state = None
            st.rerun()