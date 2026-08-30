"""
app.py — Streamlit Frontend for the Trip Planner Agent
==========================================================
Run with:  streamlit run app.py

This does NOT reimplement any agent logic — it only calls what already
exists in graph.py / nodes.py:
    - build_planning_graph() runs planner -> [flights, weather, hotels]
      -> itinerary, exactly like main.py, just without the terminal-based
      review loop.
    - "Request changes" re-invokes the SAME full graph with the original
      request plus the user's feedback appended, so planner_node re-parses
      destination/dates/budget from scratch and every tool node re-fetches
      data for whatever comes out of that — not just a re-written itinerary
      text while the destination/flights/weather/hotels stay stale.

Streamlit re-runs this entire script top-to-bottom on every interaction
(every button click, every text entry). st.session_state is what survives
between those re-runs — it plays the same role "state" plays inside
LangGraph, just at the UI layer instead of the graph layer.
"""

import os
import streamlit as st

# IMPORTANT: this must run BEFORE "from graph import ..." below.
# nodes.py reads GEMINI_API_KEY / tools.py reads GOOGLE_PLACES_API_KEY at
# import time (os.environ.get(...) at module level). Locally, you set these
# with `export` / `$env:`. On Streamlit Community Cloud there is no terminal
# — instead you paste keys into the app's "Secrets" settings panel as TOML,
# and st.secrets reads them. This loop copies st.secrets into os.environ so
# the exact same nodes.py/tools.py code works in both places unchanged.
for _key in ("GEMINI_API_KEY", "GOOGLE_PLACES_API_KEY"):
    if _key in st.secrets:
        os.environ[_key] = st.secrets[_key]

from graph import build_planning_graph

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
                if st.button("Regenerate plan"):
                    # IMPORTANT: this re-runs the WHOLE graph from planner
                    # onward — not just itinerary_node. Feedback might change
                    # the destination, budget, or dates (e.g. "change to
                    # Ujjain instead"), and only planner_node re-parses those
                    # fields, only flights_node/weather_node/hotels_node
                    # re-fetch data for whatever city comes out of that. If we
                    # only re-ran itinerary_node, the LLM-written TEXT would
                    # mention the new city, but the header/cards above it
                    # would keep showing the OLD city's flights/weather/hotels
                    # — that mismatch was exactly the bug being fixed here.
                    combined_request = f"{state['user_request']}. Update: {feedback}"
                    with st.spinner("Re-checking flights, weather, and hotels..."):
                        updated_state = app.invoke({"user_request": combined_request})
                    st.session_state.trip_state = updated_state
                    st.rerun()

    else:  # stage == "done"
        st.success("Trip approved! Have a great journey. 🎉")
        st.balloons()
        if st.button("Plan another trip"):
            st.session_state.stage = "input"
            st.session_state.trip_state = None
            st.rerun()