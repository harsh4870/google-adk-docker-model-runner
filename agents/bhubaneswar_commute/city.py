import json
import math
import random
import re
import urllib.request
from datetime import datetime

CITY = (20.2961, 85.8245)

PLACES = {
    "patia": ("Patia", 20.3537, 85.8260),
    "kiit": ("KIIT Square", 20.3533, 85.8193),
    "infocity": ("Infocity", 20.3427, 85.8063),
    "chandrasekharpur": ("Chandrasekharpur", 20.3227, 85.8186),
    "nandankanan": ("Nandankanan Zoo", 20.3955, 85.8177),
    "jaydev vihar": ("Jaydev Vihar", 20.2990, 85.8178),
    "nayapalli": ("Nayapalli", 20.2905, 85.8098),
    "acharya vihar": ("Acharya Vihar", 20.2967, 85.8303),
    "vani vihar": ("Vani Vihar", 20.2997, 85.8417),
    "utkal": ("Utkal University", 20.3003, 85.8436),
    "saheed nagar": ("Saheed Nagar", 20.2880, 85.8443),
    "esplanade": ("Esplanade One, Rasulgarh", 20.2931, 85.8617),
    "rasulgarh": ("Rasulgarh", 20.2938, 85.8580),
    "kalinga stadium": ("Kalinga Stadium", 20.2887, 85.8226),
    "master canteen": ("Master Canteen", 20.2685, 85.8427),
    "railway station": ("Bhubaneswar Railway Station", 20.2669, 85.8430),
    "airport": ("Biju Patnaik Airport", 20.2444, 85.8178),
    "lingaraj": ("Lingaraj Temple", 20.2382, 85.8338),
    "old town": ("Old Town", 20.2400, 85.8350),
    "khandagiri": ("Khandagiri Caves", 20.2560, 85.7790),
    "dhauli": ("Dhauli Shanti Stupa", 20.1920, 85.8418),
    "cuttack": ("Cuttack", 20.4625, 85.8830),
}

DEFAULT_FROM = "infocity"
DEFAULT_TO = "lingaraj"

HOTSPOTS = [
    "Vani Vihar Square",
    "Rasulgarh Square",
    "Jaydev Vihar Square",
    "Acharya Vihar Square",
    "Master Canteen Square",
    "Patia Square",
    "Kalpana Square",
]

WEATHER_SCENARIOS = {
    "clear": {"conditions": "clear sky", "temperature_c": 27, "rain_mm": 0.0, "wind_kmh": 9},
    "rain": {"conditions": "monsoon downpour", "temperature_c": 26, "rain_mm": 18.0, "wind_kmh": 30},
    "heat": {"conditions": "heatwave", "temperature_c": 44, "rain_mm": 0.0, "wind_kmh": 12},
    "cyclone": {"conditions": "cyclone alert", "temperature_c": 25, "rain_mm": 60.0, "wind_kmh": 95},
}

SCENARIO_WORDS = {
    "cyclone": "cyclone",
    "storm": "cyclone",
    "rain": "rain",
    "monsoon": "rain",
    "heat": "heat",
    "hot": "heat",
}


def _find_places(text):
    hits = []
    for key in PLACES:
        for m in re.finditer(r"\b" + re.escape(key) + r"\b", text):
            hits.append((m.start(), key))
    return [key for _, key in sorted(hits)]


def parse_trip(text):
    text = (text or "").lower()
    places = list(dict.fromkeys(_find_places(text)))
    m_from = re.search(r"\bfrom\s+(.+?)(?:\bto\b|$)", text)
    m_to = re.search(r"\bto\s+(.+)$", text)
    origin = next(iter(_find_places(m_from.group(1))), None) if m_from else None
    dest = next(iter(_find_places(m_to.group(1))), None) if m_to else None
    rest = [p for p in places if p not in (origin, dest)]
    origin = origin or (rest.pop(0) if rest else DEFAULT_FROM)
    dest = dest or (rest.pop(0) if rest else DEFAULT_TO)
    if origin == dest:
        dest = DEFAULT_TO if origin != DEFAULT_TO else DEFAULT_FROM
    scenario = next((v for k, v in SCENARIO_WORDS.items() if k in text), None)
    knee = any(w in text for w in ("knee", "injury", "tired", "elderly", "luggage", "pregnant"))
    return {"origin": origin, "destination": dest, "scenario": scenario, "needs_comfort": knee}


def distance_km(a, b):
    _, lat1, lon1 = PLACES[a]
    _, lat2, lon2 = PLACES[b]
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * 6371 * math.asin(math.sqrt(h)) * 1.35, 1)


def get_weather(scenario=None):
    if scenario:
        return {**WEATHER_SCENARIOS[scenario], "source": f"what-if scenario: {scenario}"}
    url = (
        "https://api.open-meteo.com/v1/forecast?latitude=%s&longitude=%s"
        "&current=temperature_2m,precipitation,wind_speed_10m,weather_code" % CITY
    )
    try:
        with urllib.request.urlopen(url, timeout=3) as r:
            cur = json.load(r)["current"]
        code = cur["weather_code"]
        conditions = "rain" if code >= 51 else "cloudy" if code >= 2 else "clear sky"
        return {
            "conditions": conditions,
            "temperature_c": cur["temperature_2m"],
            "rain_mm": cur["precipitation"],
            "wind_kmh": cur["wind_speed_10m"],
            "source": "live Open-Meteo",
        }
    except Exception:
        return {**WEATHER_SCENARIOS["clear"], "source": "offline fallback"}


def is_peak(hour):
    return 8 <= hour <= 11 or 17 <= hour <= 20


def get_traffic(origin, destination, weather, hour=None):
    hour = datetime.now().hour if hour is None else hour
    level = 2 if is_peak(hour) else 1
    if weather["rain_mm"] > 5:
        level += 1
    level = min(level + random.choice([0, 0, 1]), 4)
    names = ["free flow", "light", "moderate", "heavy", "standstill"]
    return {
        "congestion": names[level],
        "level": level,
        "hotspots": random.sample(HOTSPOTS, k=min(level, 3)),
        "peak_hour": is_peak(hour),
    }


def get_mo_bus(weather):
    crowding = random.choice(["low", "moderate", "high"])
    delay = random.choice([0, 0, 5, 10])
    if weather["rain_mm"] > 5:
        delay += 10
    return {
        "operator": "Mo Bus (CRUT)",
        "next_bus_min": random.randint(3, 15),
        "delay_min": delay,
        "crowding": crowding,
        "ac": random.choice([True, False]),
        "running": weather["wind_kmh"] < 70,
    }


def get_city_events(month=None):
    month = month or datetime.now().month
    events = {
        2: "Dhauli Mahotsav near Dhauli, evening traffic on the Puri road",
        6: "Rath Yatra season, heavy traffic towards Puri",
        7: "Rath Yatra season, heavy traffic towards Puri",
        10: "Durga Puja pandals around Saheed Nagar and Unit 4",
        11: "Bali Jatra in Cuttack, crowds near the Mahanadi",
        12: "Hockey and year end events near Kalinga Stadium",
    }
    return {"today": events.get(month, "No major city events"), "month": month}


def plan_modes(dist, weather, traffic, bus, needs_comfort):
    slow = 1 + 0.25 * traffic["level"]
    modes = {
        "Mo Bus": round(dist / 18 * 60 * slow + bus["next_bus_min"] + bus["delay_min"]),
        "Auto rickshaw": round(dist / 22 * 60 * slow + 3),
        "Cab (Ola/Uber/Rapido)": round(dist / 25 * 60 * slow + 6),
        "Scooter": round(dist / 28 * 60 * slow),
    }
    if dist <= 6:
        modes["Mo Cycle"] = round(dist / 12 * 60)
    if dist <= 2:
        modes["Walk"] = round(dist / 4.5 * 60)
    if not bus["running"]:
        modes.pop("Mo Bus")
    if weather["rain_mm"] > 5 or weather["temperature_c"] >= 40 or needs_comfort:
        for m in ("Scooter", "Mo Cycle", "Walk"):
            modes.pop(m, None)
    best = min(modes, key=modes.get)
    if needs_comfort and "Cab (Ola/Uber/Rapido)" in modes:
        best = "Cab (Ola/Uber/Rapido)"
    return best, modes


def risk_route(weather):
    if weather["wind_kmh"] >= 70 or weather["rain_mm"] >= 40:
        return "cyclone"
    return "normal"


if __name__ == "__main__":
    t = parse_trip("How do I go from Patia to Lingaraj Temple? my knee hurts")
    assert (t["origin"], t["destination"], t["needs_comfort"]) == ("patia", "lingaraj", True)
    t = parse_trip("cyclone tomorrow, KIIT to the airport")
    assert (t["origin"], t["destination"], t["scenario"]) == ("kiit", "airport", "cyclone")
    assert parse_trip("hello")["origin"] == DEFAULT_FROM
    assert risk_route(WEATHER_SCENARIOS["cyclone"]) == "cyclone"
    assert risk_route(WEATHER_SCENARIOS["rain"]) == "normal"
    d = distance_km("infocity", "lingaraj")
    assert 15 < d < 20, d
    best, modes = plan_modes(d, WEATHER_SCENARIOS["rain"], {"level": 3}, get_mo_bus(WEATHER_SCENARIOS["clear"]), False)
    assert "Scooter" not in modes and best in modes
    print("city.py ok", d, best, modes)
