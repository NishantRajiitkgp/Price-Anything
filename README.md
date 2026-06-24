# GTA Task Price Predictor

Predicts a **price range** for a free-text task (e.g. _"Need someone to build a landing page"_)
in the **Greater Toronto Area (GTA), Canada** market.

## How it works

The system deliberately splits responsibility between the LLM and a deterministic engine, so
prices are **grounded and consistent** instead of hallucinated:

```
task text ──▶ [Groq LLM] structure the task ──▶ [Pricing engine] rate card math ──▶ price range
              category, skill level,              hours x hourly_rate x
              complexity, effort (hours)          complexity_multiplier
```

- **LLM (Groq):** understands the messy text and extracts `category`, `skill_level`,
  `complexity`, and an effort range in hours. It never outputs a price.
- **Pricing engine:** applies a GTA rate card (`app/pricing/rate_card.py`) you fully control.
  `price = hours × hourly_rate × complexity_multiplier`, returned as a low / typical / high range.

This means you can tune pricing by editing the rate card — no prompt-tweaking, no guesswork.

## Setup

1. Create and activate a virtual environment, then install deps:

**macOS / Linux** (use `python3` / `pip3` — macOS has no `pip`/`python` by default):

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

After activating the venv, `python` and `pip` work directly. Run `deactivate` when you're done.

**Windows:**

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

2. Get a free Groq API key at https://console.groq.com/keys

3. Copy the env template and add your key:

```bash
copy .env.example .env   # Windows
# cp .env.example .env    # macOS/Linux
```

Edit `.env` and set `GROQ_API_KEY`.

## Run

```bash
uvicorn app.main:app --reload
```

Open the interactive docs at http://127.0.0.1:8000/docs

## Example

Request:

```bash
curl -X POST http://127.0.0.1:8000/predict \
  -H "Content-Type: application/json" \
  -d "{\"task\": \"Need someone to build a landing page\"}"
```

Response (shape):

```json
{
  "task": "Need someone to build a landing page",
  "market": "Greater Toronto Area (GTA), Canada",
  "currency": "CAD",
  "price_low": 800,
  "price_typical": 1200,
  "price_high": 1600,
  "confidence": 0.7,
  "deliverables": ["Responsive single-page landing page", "Basic contact form"],
  "assumptions": ["Client provides copy and branding", "No CMS / backend"],
  "explanation": "This looks like a medium web development task ...",
  "breakdown": {
    "category": "web_development",
    "skill_level": "mid",
    "complexity": "medium",
    "hourly_rate": 80,
    "complexity_multiplier": 1.0,
    "hours_min": 10,
    "hours_max": 20
  }
}
```

## Project layout

```
app/
  main.py             FastAPI app + /predict, /health
  config.py           Settings from .env
  schemas.py          Pydantic models (request/response/features)
  llm/parser.py       Groq call: free text -> structured features
  pricing/rate_card.py  GTA rate card (edit this to tune pricing)
  pricing/engine.py   Deterministic price calculation
```

## Next steps / ideas

- **Ground in real data (RAG):** store past quotes / real GTA rates and retrieve similar tasks
  to anchor estimates.
- **Calibrate the rate card** with actual market figures as you collect them.
- **Add a frontend** (the API already has permissive CORS).
- **Swap/!add providers** (e.g. Gemini) behind the same parser interface.
- **Currency/region:** change `MARKET` and `CURRENCY` in `.env` and update the rate card.
"# Price-Anything" 
