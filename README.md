# EcoSphere AI - Climate Risk Platform

EcoSphere AI is a FastAPI + static frontend application that provides live climate risk analysis for a given location and property type.

It uses OpenWeatherMap geocoding and weather APIs to compute a multi-factor risk profile and returns actionable recommendations.

---

## What This Project Does

Given a location (city, ZIP, etc.) and property type, EcoSphere AI:

- resolves the location into latitude and longitude
- fetches live weather conditions
- computes 5 risk factors:
  - flood and rain
  - fire and heat stress
  - wind and storm
  - extreme temperature
  - drought and dryness
- calculates a weighted overall risk score
- returns recommendations based on highest risk factors

The web UI includes:

- modern responsive dashboard layout
- dark mode toggle
- animated score gauge
- per-factor risk bars
- live weather strip

---

## Tech Stack

- Backend: FastAPI
- Frontend: static HTML/CSS/JS (`static/index.html`)
- HTTP client: `httpx`
- Config loading: `python-dotenv`
- Deployment target: Vercel (Python serverless)

---

## Project Structure

```text
Sphere/
+-- api/
¦   +-- index.py             # Vercel serverless entrypoint (imports main.app)
+-- static/
¦   +-- index.html           # Frontend UI
+-- main.py                  # FastAPI app + risk engine + routes
+-- api.py                   # Compatibility import (main.app)
+-- requirements.txt         # Root dependencies for Vercel/local
+-- vercel.json              # Vercel build + routing config
+-- .vercelignore            # Files/folders excluded from Vercel upload
+-- .env                     # Local environment variables (do not commit)
+-- README.md
```

---

## API Endpoints

### `GET /`
Serves the frontend UI.

### `GET /health`
Health endpoint.

Example response:

```json
{
  "status": "ok",
  "api_key_set": true
}
```

### `POST /api/climate-risk`
Main analysis endpoint.

Request body:

```json
{
  "location": "San Francisco",
  "property_type": "commercial"
}
```

Supported property types:

- `residential`
- `commercial`
- `industrial`
- `agricultural`

Example response (truncated):

```json
{
  "location_resolved": "San Francisco, California, US",
  "country": "US",
  "lat": 37.7749,
  "lon": -122.4194,
  "overall_score": 0.431,
  "overall_level": "medium",
  "overall_label": "Moderate Risk",
  "weather": {
    "temperature": 13.2,
    "feels_like": 12.6,
    "humidity": 81,
    "wind_speed": 4.8,
    "wind_direction": 240,
    "description": "Broken clouds",
    "visibility": 10000,
    "cloud_cover": 75
  },
  "risk_factors": {
    "flood": { "score": 0.33, "level": "medium", "label": "Flood & Rain" },
    "fire": { "score": 0.18, "level": "low", "label": "Fire & Drought Heat" }
  },
  "recommendations": [
    "Clear gutters and drains",
    "Check insurance flood coverage"
  ],
  "property_type": "commercial"
}
```

---

## Local Development

### 1) Prerequisites

- Python 3.10+
- OpenWeatherMap API key ([Get key](https://openweathermap.org/api))

### 2) Create and activate virtual environment

PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3) Install dependencies

```powershell
pip install -r requirements.txt
```

### 4) Configure environment

In `.env`, set at least:

```env
OPENWEATHER_API_KEY=your_real_key_here
```

### 5) Run the app

```powershell
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```

### 6) Open in browser

- App: `http://127.0.0.1:8000/`
- API docs: `http://127.0.0.1:8000/docs`

---

## Vercel Deployment (Production)

This repository is already configured to deploy on Vercel.

### Included Vercel setup

- `api/index.py` exports FastAPI app for Vercel Python runtime
- `vercel.json` defines builds and routes
- `.vercelignore` excludes local/large/private files
- `requirements.txt` at repo root for dependency install

### Deploy via Vercel Dashboard

1. Push this project to GitHub/GitLab/Bitbucket
2. Import project in Vercel
3. In **Project Settings -> Environment Variables**, add:
   - `OPENWEATHER_API_KEY` = your production key
4. Deploy

### Deploy via Vercel CLI

```bash
npm i -g vercel
vercel
vercel --prod
```

Then set env var:

```bash
vercel env add OPENWEATHER_API_KEY production
```

Redeploy after adding env vars.

---

## Vercel Routing Behavior

- `/api/*` -> FastAPI app (`api/index.py`)
- `/health`, `/docs`, `/openapi.json` -> FastAPI app
- `/` and all fallback routes -> FastAPI app
- `/static/*` -> static assets

---

## Troubleshooting

### "This site can't be reached / connection refused" (local)

- Ensure server is running
- Ensure browser port matches running port (e.g. `8000` vs `8001`)

### `Weather API key not configured`

- Missing `OPENWEATHER_API_KEY` in environment
- For local: add to `.env`
- For Vercel: add in Vercel Project Environment Variables

### `Location not found`

- Try city + country (e.g. `Paris, FR`)
- Try ZIP with country where needed (e.g. `10001,US`)

### Vercel deploy succeeds but API fails

- Confirm env var exists in correct environment (`preview` or `production`)
- Redeploy after changing env vars

---

## Security Notes

- Never commit `.env`
- Rotate API keys if exposed
- Consider adding API rate limiting before public launch

---

## Next Recommended Improvements

- Add request caching to reduce external API calls
- Add tests for risk engine scoring functions
- Add structured logging and error tracking
- Add auth and usage limits for public API access

---

## License

Add your preferred license file (`LICENSE`) if this will be shared publicly.
