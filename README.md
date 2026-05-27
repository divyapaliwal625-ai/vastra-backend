# VastraAI FastAPI Backend

Production-ready FastAPI backend for clothing-only AI fashion product recommendations.

## Features

- `POST /recommend`
- Groq-powered fashion reasoning
- SerpAPI Google Shopping product search
- Clothing-only filtering
- Excludes shoes, bags, belts, watches, accessories, jewelry, perfumes, wallets, and sunglasses
- Deduplicates by title and URL
- Requires HTTPS product images
- Returns at least 12 unique products or a clear error
- CORS configured for Lovable/local frontend use
- Ready for Render deployment

## Setup

Create `backend/.env` from `backend/.env.example`:

```bash
GROQ_API_KEY=your_groq_api_key
SERPAPI_KEY=your_serpapi_key
GROQ_MODEL=llama-3.3-70b-versatile
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your-supabase-service-role-key
SUPABASE_STORAGE_BUCKET=vastraai-uploads
FRONTEND_ORIGINS=http://localhost:5173,http://localhost:3000,https://lovable.dev
```

Install dependencies:

```bash
pip install -r backend/requirements.txt
```

Run locally:

```bash
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000 --env-file backend/.env
```

## Request

```json
{
  "gender": "female",
  "age": 24,
  "body_type": "athletic",
  "occasion": "wedding guest",
  "weather": "summer",
  "style": "minimal elegant",
  "color_preference": "pastel pink and ivory",
  "ethnic_or_western": "ethnic",
  "formality": "festive"
}
```

## Response

```json
[
  {
    "id": "",
    "title": "",
    "brand": "",
    "price": "",
    "image": "",
    "product_url": "",
    "category": ""
  }
]
```

## Render

Run `supabase/migrations/202605180001_vastraai_schema.sql` in Supabase before starting the API.

Use these Render settings:

- Build command: `pip install -r backend/requirements.txt`
- Start command: `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`
- Environment variables: `GROQ_API_KEY`, `SERPAPI_KEY`, `GROQ_MODEL`, `SUPABASE_URL`, `SUPABASE_KEY`, `SUPABASE_STORAGE_BUCKET`, `FRONTEND_ORIGINS`
