import hashlib
import json
import re
from typing import Any

import httpx
from fastapi import HTTPException, status

from models import Product, RecommendationRequest, SearchPlan


EXCLUDED_TERMS = {
    "shoe",
    "shoes",
    "sneaker",
    "sneakers",
    "sandal",
    "sandals",
    "boot",
    "boots",
    "bag",
    "bags",
    "handbag",
    "purse",
    "belt",
    "belts",
    "watch",
    "watches",
    "accessory",
    "accessories",
    "jewelry",
    "jewellery",
    "earring",
    "earrings",
    "necklace",
    "bracelet",
    "ring",
    "rings",
    "perfume",
    "fragrance",
    "wallet",
    "sunglasses",
}

CLOTHING_HINTS = {
    "shirt",
    "t-shirt",
    "tee",
    "top",
    "blouse",
    "kurta",
    "kurti",
    "saree",
    "sari",
    "lehenga",
    "dress",
    "gown",
    "jacket",
    "blazer",
    "coat",
    "sweater",
    "hoodie",
    "jeans",
    "trouser",
    "trousers",
    "pants",
    "skirt",
    "shorts",
    "suit",
    "sherwani",
    "nehru",
    "anarkali",
    "salwar",
    "churidar",
    "co-ord",
    "jumpsuit",
}


def _settings() -> dict[str, str]:
    from .settings import get_settings

    settings = get_settings()
    return {
        "groq_api_key": settings.groq_api_key,
        "groq_model": settings.groq_model,
        "gemini_api_key": settings.gemini_api_key or "",
        "gemini_model": settings.gemini_model,
        "serpapi_key": settings.serpapi_key,
    }


def _contains_any(text: str, terms: set[str]) -> bool:
    normalized = text.lower()
    return any(re.search(rf"\b{re.escape(term)}\b", normalized) for term in terms)


def _stable_id(title: str, url: str) -> str:
    return hashlib.sha256(f"{title}|{url}".encode("utf-8")).hexdigest()[:16]


def _extract_json_object(text: str) -> dict[str, Any]:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if not match:
            raise
        return json.loads(match.group(0))


async def build_search_plan(payload: RecommendationRequest) -> SearchPlan:
    settings = _settings()
    prompt = f"""
Create a product-search plan for an AI fashion app named VastraAI.
Return strict JSON only with keys: queries, categories, avoid_terms.

User:
- gender: {payload.gender.value}
- age: {payload.age}
- body_type: {payload.body_type}
- occasion: {payload.occasion}
- weather: {payload.weather}
- style: {payload.style}
- color_preference: {payload.color_preference}
- ethnic_or_western: {payload.ethnic_or_western.value}
- formality: {payload.formality.value}

Rules:
- Search queries must be for clothing products only.
- Include weather, style, formality, and color preference where useful.
- Do not include shoes, bags, belts, watches, accessories, jewelry, perfumes, wallets, or sunglasses.
- Prefer specific clothing terms such as kurta, dress, blazer, shirt, trousers, saree, jacket, co-ord set.
- Return 3 to 8 shopping search queries.
"""

    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {settings['groq_api_key']}",
                "Content-Type": "application/json",
            },
            json={
                "model": settings["groq_model"],
                "messages": [
                    {
                        "role": "system",
                        "content": "You are a fashion shopping planner. Return valid JSON only.",
                    },
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.4,
                "response_format": {"type": "json_object"},
            },
        )

    if not response.is_success:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Groq recommendation planning failed.",
        )

    content = response.json()["choices"][0]["message"]["content"]
    try:
        plan = SearchPlan(**_extract_json_object(content))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Groq returned an invalid recommendation plan.",
        ) from exc

    plan.avoid_terms = sorted(set(plan.avoid_terms) | EXCLUDED_TERMS)
    return plan


async def search_serpapi_products(query: str, api_key: str) -> list[dict[str, Any]]:
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.get(
            "https://serpapi.com/search.json",
            params={
                "engine": "google_shopping",
                "q": query,
                "api_key": api_key,
                "num": 20,
            },
        )

    if not response.is_success:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="SerpAPI product search failed.",
        )

    data = response.json()
    return data.get("shopping_results") or data.get("product_results") or []


def normalize_product(raw: dict[str, Any], category: str) -> Product | None:
    title = str(raw.get("title") or "").strip()
    url = str(raw.get("product_link") or raw.get("link") or "").strip()
    image = str(raw.get("thumbnail") or raw.get("image") or "").strip()
    price = str(raw.get("price") or raw.get("extracted_price") or "").strip()
    brand = str(raw.get("source") or raw.get("brand") or "Unknown").strip()

    if not title or not url or not image:
        return None
    if not url.startswith("https://") or not image.startswith("https://"):
        return None
    if _contains_any(title, EXCLUDED_TERMS):
        return None
    if not _contains_any(title, CLOTHING_HINTS) and not _contains_any(category, CLOTHING_HINTS):
        return None

    return Product(
        id=_stable_id(title.lower(), url.lower()),
        title=title,
        brand=brand,
        price=price or "Price unavailable",
        image=image,
        product_url=url,
        category=category,
    )


async def recommend_products(payload: RecommendationRequest) -> list[Product]:
    settings = _settings()
    plan = await build_search_plan(payload)

    products: list[Product] = []
    seen: set[tuple[str, str]] = set()

    for index, query in enumerate(plan.queries):
        category = plan.categories[index % len(plan.categories)]
        rows = await search_serpapi_products(query, settings["serpapi_key"])

        for row in rows:
            product = normalize_product(row, category)
            if not product:
                continue

            key = (product.title.lower(), str(product.product_url).lower())
            if key in seen:
                continue

            seen.add(key)
            products.append(product)

            if len(products) >= 12:
                return products[:12]

    raise HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail="Could not find 12 unique clothing products with valid HTTPS images. Try broader preferences or check SerpAPI coverage.",
    )


async def generate_chat_reply(messages: list[dict[str, str]], profile: dict[str, Any] | None = None) -> str:
    settings = _settings()
    system_prompt = (
        "You are VastraAI, a warm premium AI fashion stylist. Give concise, specific, useful styling advice. "
        "Focus on outfits, clothing, fabrics, colors, body type, weather, occasions, and Indian shopping context when relevant. "
        "Do not recommend shoes, bags, watches, jewelry, perfumes, or accessories unless the user explicitly asks."
    )
    if profile:
        system_prompt += f"\nUser profile: {json.dumps(profile, ensure_ascii=False)}"

    if settings["gemini_api_key"]:
        gemini_messages = [
            {"role": "user", "parts": [{"text": f"{system_prompt}\n\nUser conversation:\n{json.dumps(messages, ensure_ascii=False)}"}]}
        ]
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{settings['gemini_model']}:generateContent",
                params={"key": settings["gemini_api_key"]},
                json={"contents": gemini_messages, "generationConfig": {"temperature": 0.75}},
            )

        if not response.is_success:
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Gemini chat request failed.")

        candidates = response.json().get("candidates", [])
        text = candidates[0].get("content", {}).get("parts", [{}])[0].get("text") if candidates else None
        if text:
            return text

    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {settings['groq_api_key']}",
                "Content-Type": "application/json",
            },
            json={
                "model": settings["groq_model"],
                "messages": [{"role": "system", "content": system_prompt}, *messages],
                "temperature": 0.75,
            },
        )

    if not response.is_success:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Groq chat request failed.")

    return response.json()["choices"][0]["message"]["content"]
