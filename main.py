from __future__ import annotations


import os
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
INDEX_FILE = STATIC_DIR / "index.html"

OWM_KEY = os.getenv("OPENWEATHER_API_KEY", "")
GEO_URL = "http://api.openweathermap.org/geo/1.0/direct"
WEATHER_URL = "https://api.openweathermap.org/data/2.5/weather"
ZIP_GEO_URL = "http://api.openweathermap.org/geo/1.0/zip"

app = FastAPI(
    title="EcoSphere AI – Climate Risk API",
    description="Real-time climate risk assessment powered by OpenWeatherMap",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── Models ───────────────────────────────────────────────────────────────────

class RiskRequest(BaseModel):
    location: str
    property_type: str


class RiskFactor(BaseModel):
    score: float          # 0-1
    level: str            # low / medium / high / critical
    label: str
    icon: str
    description: str


class WeatherSnapshot(BaseModel):
    temperature: float
    feels_like: float
    humidity: int
    wind_speed: float
    wind_direction: int
    description: str
    visibility: int        # metres
    cloud_cover: int       # percent


class RiskResponse(BaseModel):
    location_resolved: str
    country: str
    lat: float
    lon: float
    overall_score: float
    overall_level: str
    overall_label: str
    weather: WeatherSnapshot
    risk_factors: dict[str, RiskFactor]
    recommendations: list[str]
    property_type: str


# ─── Geocoding ────────────────────────────────────────────────────────────────

async def _geocode(location: str) -> tuple[float, float, str, str]:
    """Return (lat, lon, display_name, country).  Raises HTTPException on failure."""
    location = location.strip()
    if not OWM_KEY:
        raise HTTPException(status_code=503, detail="Weather API key not configured.")

    async with httpx.AsyncClient(timeout=10) as client:
        # Try ZIP code first (US format: "40002" or "40002,US")
        if location.replace(",", "").replace(" ", "").replace("-", "").isdigit():
            r = await client.get(ZIP_GEO_URL, params={"zip": location, "appid": OWM_KEY})
            if r.status_code == 200:
                d = r.json()
                return d["lat"], d["lon"], d.get("name", location), d.get("country", "")

        # Generic city / address search
        r = await client.get(
            GEO_URL,
            params={"q": location, "limit": 1, "appid": OWM_KEY},
        )
        if r.status_code != 200 or not r.json():
            raise HTTPException(
                status_code=404,
                detail=f"Location '{location}' not found. Try a city name or ZIP code.",
            )
        d = r.json()[0]
        name = d.get("local_names", {}).get("en") or d.get("name", location)
        state = d.get("state", "")
        country = d.get("country", "")
        display = f"{name}{', ' + state if state else ''}{', ' + country if country else ''}"
        return d["lat"], d["lon"], display, country


# ─── Weather fetch ─────────────────────────────────────────────────────────────

async def _fetch_weather(lat: float, lon: float) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=10) as client:
        r = await client.get(
            WEATHER_URL,
            params={"lat": lat, "lon": lon, "appid": OWM_KEY, "units": "metric"},
        )
    if r.status_code != 200:
        raise HTTPException(status_code=502, detail="Weather service unavailable.")
    return r.json()


# ─── Risk engine ──────────────────────────────────────────────────────────────

def _level(score: float) -> str:
    if score < 0.25:   return "low"
    if score < 0.50:   return "medium"
    if score < 0.75:   return "high"
    return "critical"


def _label(score: float) -> str:
    return {"low": "Low Risk", "medium": "Moderate Risk",
            "high": "High Risk", "critical": "Critical Risk"}[_level(score)]


def _flood_risk(w: dict, prop: str) -> float:
    """Flood / heavy-rain risk (0-1)."""
    weather_id = w["weather"][0]["id"]
    humidity = w["main"]["humidity"]
    rain_1h = w.get("rain", {}).get("1h", 0.0)

    score = 0.0
    # Weather code: 2xx=thunder, 3xx=drizzle, 5xx=rain
    if 200 <= weather_id < 300:   score += 0.55   # thunderstorm
    elif 300 <= weather_id < 400: score += 0.20   # drizzle
    elif 500 <= weather_id < 600: score += 0.40   # rain
    elif 600 <= weather_id < 700: score += 0.25   # snow/ice → runoff

    score += (humidity / 100) * 0.15
    score += min(rain_1h / 50.0, 0.30)  # up to 30 pts for rainfall mm/h

    prop_mult = {"residential": 1.0, "commercial": 1.1,
                 "industrial": 0.9, "agricultural": 1.3}.get(prop, 1.0)
    return min(score * prop_mult, 1.0)


def _fire_risk(w: dict, prop: str) -> float:
    """Wildfire / fire risk (0-1)."""
    temp = w["main"]["temp"]
    humidity = w["main"]["humidity"]
    wind = w["wind"]["speed"]
    weather_id = w["weather"][0]["id"]

    # Rain suppresses fire
    if 200 <= weather_id < 700:
        return 0.02

    score = 0.0
    score += max(0.0, (temp - 20) / 40) * 0.40   # high temp contributes
    score += (1 - humidity / 100) * 0.35           # low humidity is dangerous
    score += min(wind / 20.0, 0.25)                # wind spreads fire

    prop_mult = {"residential": 1.0, "commercial": 0.8,
                 "industrial": 1.2, "agricultural": 1.5}.get(prop, 1.0)
    return min(score * prop_mult, 1.0)


def _wind_risk(w: dict, prop: str) -> float:
    """Wind / storm risk (0-1). Wind speed in m/s."""
    wind = w["wind"]["speed"]
    gust = w["wind"].get("gust", wind)
    weather_id = w["weather"][0]["id"]

    score = 0.0
    # Beaufort-inspired: 0-3 calm, >14 gale, >32 hurricane
    score += min(max(wind - 3, 0) / 30.0, 0.55)
    score += min(max(gust - wind, 0) / 15.0, 0.15)
    if 200 <= weather_id < 300: score += 0.30    # thunderstorm bonus

    prop_mult = {"residential": 1.0, "commercial": 1.1,
                 "industrial": 0.9, "agricultural": 1.2}.get(prop, 1.0)
    return min(score * prop_mult, 1.0)


def _heat_risk(w: dict, prop: str) -> float:
    """Extreme heat / cold risk (0-1)."""
    temp = w["main"]["temp"]
    feels = w["main"]["feels_like"]
    humidity = w["main"]["humidity"]

    # Heat index stress
    if feels >= 40:   score = 0.90
    elif feels >= 35: score = 0.70
    elif feels >= 30: score = 0.45
    elif feels <= -10: score = 0.65
    elif feels <= 0:  score = 0.35
    else:             score = max(0.0, (feels - 20) / 20 * 0.30)

    # Humidity magnifies heat stress
    if temp > 28:
        score += (humidity / 100) * 0.10

    prop_mult = {"residential": 1.0, "commercial": 0.9,
                 "industrial": 1.1, "agricultural": 1.2}.get(prop, 1.0)
    return min(score * prop_mult, 1.0)


def _drought_risk(w: dict, prop: str) -> float:
    """Drought / water-stress risk (0-1)."""
    humidity = w["main"]["humidity"]
    rain = w.get("rain", {}).get("1h", 0)
    weather_id = w["weather"][0]["id"]

    # Active rain → low drought
    if rain > 2 or 200 <= weather_id < 600:
        return 0.05

    score = (1 - humidity / 100) * 0.60
    score += max(0.0, (w["main"]["temp"] - 25) / 40) * 0.40

    prop_mult = {"residential": 0.8, "commercial": 0.7,
                 "industrial": 0.9, "agricultural": 1.6}.get(prop, 1.0)
    return min(score * prop_mult, 1.0)


_FACTOR_META = {
    "flood":   ("Flood & Rain",       "🌊", "fa-cloud-showers-heavy"),
    "fire":    ("Fire & Drought Heat","🔥", "fa-fire"),
    "wind":    ("Wind & Storm",       "💨", "fa-wind"),
    "heat":    ("Extreme Temperature","🌡️",  "fa-temperature-high"),
    "drought": ("Drought & Dryness",  "☀️",  "fa-sun"),
}

_RECS: dict[str, dict[str, list[str]]] = {
    "flood": {
        "critical": ["Evacuate low-lying areas immediately", "Move valuables to upper floors", "Avoid driving through flooded roads"],
        "high":     ["Check flood barriers and drainage", "Keep sandbags ready", "Monitor local flood alerts"],
        "medium":   ["Clear gutters and drains", "Check insurance flood coverage", "Monitor weather updates"],
        "low":      ["Routine drainage maintenance recommended"],
    },
    "fire": {
        "critical": ["Immediate fire risk — avoid open flames", "Clear dry vegetation 30m around property", "Have evacuation route ready"],
        "high":     ["No outdoor burning permitted", "Ensure smoke detectors are working", "Trim dry vegetation around structure"],
        "medium":   ["Reduce combustible materials near building", "Check fire extinguisher readiness"],
        "low":      ["Maintain standard fire safety protocols"],
    },
    "wind": {
        "critical": ["Secure or bring inside all loose outdoor items", "Stay indoors — gale-force conditions possible", "Inspect roof and structural integrity"],
        "high":     ["Secure signage and temporary structures", "Park vehicles away from trees"],
        "medium":   ["Check roof fastenings and external fittings"],
        "low":      ["Monitor weather for wind escalation"],
    },
    "heat": {
        "critical": ["Avoid outdoor work during peak hours (11am–3pm)", "Ensure cooling systems are operational", "Provide hydration stations"],
        "high":     ["Limit outdoor activities", "Check on elderly and vulnerable occupants", "Increase ventilation"],
        "medium":   ["Stay hydrated", "Use sunscreen and light clothing"],
        "low":      ["Routine heat preparedness is sufficient"],
    },
    "drought": {
        "critical": ["Implement water rationing immediately", "Review irrigation systems for agricultural assets"],
        "high":     ["Restrict non-essential water use", "Inspect water storage capacity"],
        "medium":   ["Monitor water usage and conservation plans"],
        "low":      ["Standard water conservation practices"],
    },
}


def _build_recommendations(factors: dict[str, RiskFactor]) -> list[str]:
    recs: list[str] = []
    for name, factor in sorted(factors.items(), key=lambda x: -x[1].score):
        if factor.level in ("critical", "high", "medium"):
            recs.extend(_RECS[name].get(factor.level, []))
    return list(dict.fromkeys(recs))[:8]   # deduplicate, max 8


def _compute_overall(factors: dict[str, RiskFactor]) -> float:
    weights = {"flood": 0.30, "fire": 0.25, "wind": 0.20, "heat": 0.15, "drought": 0.10}
    return round(sum(factors[k].score * weights[k] for k in weights), 3)


# ─── API routes ────────────────────────────────────────────────────────────────

@app.get("/health")
def health() -> dict:
    return {"status": "ok", "api_key_set": bool(OWM_KEY)}


@app.post("/api/climate-risk", response_model=RiskResponse)
async def climate_risk(req: RiskRequest) -> RiskResponse:
    if not req.location.strip():
        raise HTTPException(status_code=400, detail="location is required")
    if not req.property_type.strip():
        raise HTTPException(status_code=400, detail="property_type is required")

    prop = req.property_type.strip().lower()
    if prop == "agricultural":
        prop = "agricultural"   # normalise

    # 1. Geocode
    lat, lon, display, country = await _geocode(req.location)

    # 2. Fetch real weather
    w = await _fetch_weather(lat, lon)

    # 3. Compute individual risk factors
    raw_scores = {
        "flood":   _flood_risk(w, prop),
        "fire":    _fire_risk(w, prop),
        "wind":    _wind_risk(w, prop),
        "heat":    _heat_risk(w, prop),
        "drought": _drought_risk(w, prop),
    }

    factors: dict[str, RiskFactor] = {}
    for name, score in raw_scores.items():
        score = round(score, 3)
        label, emoji, _ = _FACTOR_META[name]
        desc_map = {
            "flood":   f"Humidity {w['main']['humidity']}% | Rain {w.get('rain',{}).get('1h',0):.1f} mm/h",
            "fire":    f"Temp {w['main']['temp']:.1f}°C | Humidity {w['main']['humidity']}%",
            "wind":    f"Wind {w['wind']['speed']:.1f} m/s | Gust {w['wind'].get('gust', w['wind']['speed']):.1f} m/s",
            "heat":    f"Feels like {w['main']['feels_like']:.1f}°C | Actual {w['main']['temp']:.1f}°C",
            "drought": f"Humidity {w['main']['humidity']}% | Temp {w['main']['temp']:.1f}°C",
        }
        factors[name] = RiskFactor(
            score=score,
            level=_level(score),
            label=label,
            icon=emoji,
            description=desc_map[name],
        )

    overall = _compute_overall(factors)

    weather_snap = WeatherSnapshot(
        temperature=round(w["main"]["temp"], 1),
        feels_like=round(w["main"]["feels_like"], 1),
        humidity=w["main"]["humidity"],
        wind_speed=round(w["wind"]["speed"], 1),
        wind_direction=w["wind"]["deg"],
        description=w["weather"][0]["description"].capitalize(),
        visibility=w.get("visibility", 10000),
        cloud_cover=w["clouds"]["all"],
    )

    return RiskResponse(
        location_resolved=display,
        country=country,
        lat=round(lat, 4),
        lon=round(lon, 4),
        overall_score=overall,
        overall_level=_level(overall),
        overall_label=_label(overall),
        weather=weather_snap,
        risk_factors=factors,
        recommendations=_build_recommendations(factors),
        property_type=prop,
    )


@app.get("/")
def home() -> FileResponse:
    if not INDEX_FILE.exists():
        raise HTTPException(status_code=404, detail="static/index.html not found")
    return FileResponse(INDEX_FILE)


if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
