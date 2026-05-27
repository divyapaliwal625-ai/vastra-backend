from enum import Enum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, HttpUrl, field_validator


class Gender(str, Enum):
    female = "female"
    male = "male"
    non_binary = "non_binary"
    prefer_not_to_say = "prefer_not_to_say"


class EthnicOrWestern(str, Enum):
    ethnic = "ethnic"
    western = "western"
    fusion = "fusion"


class Formality(str, Enum):
    casual = "casual"
    smart_casual = "smart_casual"
    semi_formal = "semi_formal"
    formal = "formal"
    festive = "festive"


class RecommendationRequest(BaseModel):
    gender: Gender
    age: int = Field(..., ge=13, le=100)
    body_type: str = Field(..., min_length=2, max_length=80)
    occasion: str = Field(..., min_length=2, max_length=120)
    weather: str = Field(..., min_length=2, max_length=80)
    style: str = Field(..., min_length=2, max_length=120)
    color_preference: str = Field(..., min_length=2, max_length=120)
    ethnic_or_western: EthnicOrWestern
    formality: Formality

    @field_validator("body_type", "occasion", "weather", "style", "color_preference")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()


class SearchPlan(BaseModel):
    queries: list[str] = Field(..., min_length=3, max_length=8)
    categories: list[str] = Field(..., min_length=3, max_length=12)
    avoid_terms: list[str] = Field(default_factory=list)


class Product(BaseModel):
    id: str
    title: str
    brand: str
    price: str
    image: HttpUrl
    product_url: HttpUrl
    category: str


class ApiError(BaseModel):
    detail: str | dict[str, Any]


class UserCreate(BaseModel):
    id: UUID | None = None
    email: str | None = Field(default=None, max_length=255)
    full_name: str | None = Field(default=None, max_length=120)


class UserRecord(UserCreate):
    id: UUID
    created_at: str | None = None


class PreferenceUpsert(BaseModel):
    user_id: UUID
    gender: Gender | None = None
    age: int | None = Field(default=None, ge=13, le=100)
    body_type: str | None = Field(default=None, max_length=80)
    preferred_style: str | None = Field(default=None, max_length=120)
    color_preference: str | None = Field(default=None, max_length=120)
    ethnic_or_western: EthnicOrWestern | None = None
    formality: Formality | None = None
    weather_preference: str | None = Field(default=None, max_length=80)


class PreferenceRecord(PreferenceUpsert):
    id: UUID
    updated_at: str | None = None


class WardrobeItemCreate(BaseModel):
    user_id: UUID
    clothing_type: str = Field(..., min_length=2, max_length=80)
    color: str = Field(..., min_length=2, max_length=80)
    fabric: str | None = Field(default=None, max_length=80)
    brand: str | None = Field(default=None, max_length=120)
    image_url: HttpUrl | str | None = None
    notes: str | None = Field(default=None, max_length=500)


class WardrobeItemRecord(WardrobeItemCreate):
    id: UUID
    created_at: str | None = None


class SavedOutfitCreate(BaseModel):
    user_id: UUID
    outfit_name: str = Field(..., min_length=2, max_length=160)
    products: list[Product] = Field(default_factory=list)
    occasion: str | None = Field(default=None, max_length=120)
    weather: str | None = Field(default=None, max_length=80)
    image_url: HttpUrl | str | None = None


class SavedOutfitRecord(SavedOutfitCreate):
    id: UUID
    saved_at: str | None = None


class ChatHistoryCreate(BaseModel):
    user_id: UUID
    message: str = Field(..., min_length=1, max_length=2000)
    ai_reply: str = Field(..., min_length=1, max_length=4000)


class ChatHistoryRecord(ChatHistoryCreate):
    id: UUID
    created_at: str | None = None


class StylistMessage(BaseModel):
    role: str = Field(..., pattern="^(user|assistant)$")
    content: str = Field(..., min_length=1, max_length=4000)


class StylistChatRequest(BaseModel):
    user_id: UUID
    messages: list[StylistMessage] = Field(..., min_length=1, max_length=40)
    profile: dict[str, Any] | None = None


class StylistChatResponse(BaseModel):
    reply: str


class AiScanCreate(BaseModel):
    user_id: UUID
    scan_type: str = Field(..., min_length=2, max_length=80)
    result: dict[str, Any] = Field(default_factory=dict)
    image_url: HttpUrl | str | None = None


class AiScanRecord(AiScanCreate):
    id: UUID
    created_at: str | None = None


class ScanValidationResponse(BaseModel):
    status: str
    reason: str
    image_url: str | None = None


class ImageUploadResponse(BaseModel):
    image_url: HttpUrl
