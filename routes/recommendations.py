from fastapi import APIRouter

from models import Product, RecommendationRequest
from recommendation_engine import recommend_products

router = APIRouter(tags=["recommendations"])


@router.post("/recommend", response_model=list[Product])
async def recommend(payload: RecommendationRequest) -> list[Product]:
    return await recommend_products(payload)
