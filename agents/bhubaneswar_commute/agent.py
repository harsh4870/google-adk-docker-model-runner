import json
import os
import sys

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "shared"))
sys.path.append(os.path.dirname(__file__))

from config import get_model_config
import city

from google.adk.agents.context import Context
from google.adk.agents.llm_agent import LlmAgent
from google.adk.workflow import DEFAULT_ROUTE, START, JoinNode, Workflow, node


def _text(node_input):
    if isinstance(node_input, str):
        return node_input
    parts = getattr(node_input, "parts", None) or []
    return " ".join(p.text for p in parts if getattr(p, "text", None))


@node
def understand_trip(ctx: Context, node_input):
    trip = city.parse_trip(_text(node_input))
    ctx.state["trip"] = trip
    return trip


@node
def weather(node_input):
    return city.get_weather(node_input["scenario"])


@node
def city_events():
    return city.get_city_events()


@node
def traffic(ctx: Context, node_input):
    trip = ctx.state["trip"]
    return city.get_traffic(trip["origin"], trip["destination"], node_input)


@node
def mo_bus(node_input):
    return city.get_mo_bus(node_input)


gather = JoinNode(name="gather")


@node
def decide(ctx: Context, node_input):
    trip = ctx.state["trip"]
    w = node_input["weather"]
    t = node_input["traffic"]
    bus = node_input["mo_bus"]
    dist = city.distance_km(trip["origin"], trip["destination"])
    best, modes = city.plan_modes(dist, w, t, bus, trip["needs_comfort"])
    facts = {
        "from": city.PLACES[trip["origin"]][0],
        "to": city.PLACES[trip["destination"]][0],
        "distance_km": dist,
        "weather": w,
        "traffic": t,
        "mo_bus": bus,
        "city_event": node_input["city_events"]["today"],
        "needs_comfort": trip["needs_comfort"],
        "recommended_mode": best,
        "minutes_by_mode": modes,
    }
    ctx.state["facts"] = facts
    ctx.route = city.risk_route(w)
    return json.dumps(facts, indent=2)


advisor = LlmAgent(
    name="bhubaneswar_advisor",
    model=get_model_config(temperature=0.2, max_tokens=220),
    instruction="""You are a friendly Bhubaneswar commute guide. Start with "Namaskar!".
The user message is JSON with facts already calculated by tools. Never change the numbers.
Write a short briefing:
1. Best option: recommended_mode with its minutes from minutes_by_mode.
2. Why: weather, traffic congestion and hotspots, Mo Bus status, city_event.
3. Backup: the second fastest mode from minutes_by_mode.
4. One local tip for Bhubaneswar that matches the weather and traffic in the JSON, for example avoid the listed hotspots.
Talk like a local friend. Never mention JSON, data or field names like minutes_by_mode.
Keep it under 120 words.""",
)

cyclone_guard = LlmAgent(
    name="cyclone_safety",
    model=get_model_config(temperature=0.1, max_tokens=160),
    instruction="""You are the Bhubaneswar disaster safety assistant.
The user message is JSON facts and the weather shows a cyclone alert.
Tell the user clearly NOT to travel now. Mention the wind speed and rain from the facts.
Give 3 short safety steps: stay indoors, follow OSDMA and IMD updates, keep phone charged and emergency number 112 ready.
Keep it under 80 words.""",
)

root_agent = Workflow(
    name="bhubaneswar_commute",
    description="Bhubaneswar commute planner built as an ADK 2 graph workflow.",
    edges=[
        (START, understand_trip, weather, (traffic, mo_bus), gather),
        (understand_trip, city_events, gather),
        (weather, gather),
        (gather, decide),
        (decide, {"cyclone": cyclone_guard, DEFAULT_ROUTE: advisor}),
    ],
)
