from pathlib import Path
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile

from database import SupabaseClient, get_supabase
from models import (
    AiScanCreate,
    AiScanRecord,
    ChatHistoryCreate,
    ChatHistoryRecord,
    ImageUploadResponse,
    PreferenceRecord,
    PreferenceUpsert,
    SavedOutfitCreate,
    SavedOutfitRecord,
    ScanValidationResponse,
    StylistChatRequest,
    StylistChatResponse,
    UserCreate,
    UserRecord,
    WardrobeItemCreate,
    WardrobeItemRecord,
)
from recommendation_engine import generate_chat_reply

router = APIRouter(tags=["database"])


def _json_payload(model) -> dict:
    """Serialize Pydantic models into JSON-safe dictionaries for Supabase."""
    return model.model_dump(mode="json", exclude_none=True)


@router.post("/users", response_model=UserRecord)
async def create_user(payload: UserCreate, db: SupabaseClient = Depends(get_supabase)) -> UserRecord:
    data = _json_payload(payload)
    row = await db.upsert("users", data) if payload.id else await db.insert("users", data)
    return UserRecord(**row)


@router.put("/preferences", response_model=PreferenceRecord)
async def update_preferences(
    payload: PreferenceUpsert,
    db: SupabaseClient = Depends(get_supabase),
) -> PreferenceRecord:
    row = await db.upsert("preferences", _json_payload(payload), on_conflict="user_id")
    return PreferenceRecord(**row)


@router.get("/preferences/{user_id}", response_model=PreferenceRecord)
async def get_preferences(user_id: UUID, db: SupabaseClient = Depends(get_supabase)) -> PreferenceRecord:
    rows = await db.select("preferences", {"user_id": f"eq.{user_id}", "limit": "1"})
    if not rows:
        raise HTTPException(status_code=404, detail="Preferences not found.")
    return PreferenceRecord(**rows[0])


@router.post("/wardrobe-items", response_model=WardrobeItemRecord)
async def create_wardrobe_item(
    payload: WardrobeItemCreate,
    db: SupabaseClient = Depends(get_supabase),
) -> WardrobeItemRecord:
    row = await db.insert("wardrobe_items", _json_payload(payload))
    return WardrobeItemRecord(**row)


@router.get("/wardrobe-items", response_model=list[WardrobeItemRecord])
async def get_wardrobe_items(
    user_id: UUID = Query(...),
    db: SupabaseClient = Depends(get_supabase),
) -> list[WardrobeItemRecord]:
    rows = await db.select("wardrobe_items", {"user_id": f"eq.{user_id}", "order": "created_at.desc"})
    return [WardrobeItemRecord(**row) for row in rows]


@router.delete("/wardrobe-items/{item_id}")
async def delete_wardrobe_item(item_id: UUID, db: SupabaseClient = Depends(get_supabase)) -> dict[str, str]:
    return await db.delete("wardrobe_items", {"id": str(item_id)})


@router.post("/saved-outfits", response_model=SavedOutfitRecord)
async def save_outfit(
    payload: SavedOutfitCreate,
    db: SupabaseClient = Depends(get_supabase),
) -> SavedOutfitRecord:
    row = await db.insert("saved_outfits", _json_payload(payload))
    return SavedOutfitRecord(**row)


@router.get("/saved-outfits", response_model=list[SavedOutfitRecord])
async def get_saved_outfits(
    user_id: UUID = Query(...),
    db: SupabaseClient = Depends(get_supabase),
) -> list[SavedOutfitRecord]:
    rows = await db.select("saved_outfits", {"user_id": f"eq.{user_id}", "order": "saved_at.desc"})
    return [SavedOutfitRecord(**row) for row in rows]


@router.delete("/saved-outfits/{outfit_id}")
async def delete_saved_outfit(outfit_id: UUID, db: SupabaseClient = Depends(get_supabase)) -> dict[str, str]:
    return await db.delete("saved_outfits", {"id": str(outfit_id)})


@router.post("/chat-history", response_model=ChatHistoryRecord)
async def save_chat_history(
    payload: ChatHistoryCreate,
    db: SupabaseClient = Depends(get_supabase),
) -> ChatHistoryRecord:
    row = await db.insert("chat_history", _json_payload(payload))
    return ChatHistoryRecord(**row)


@router.post("/chat", response_model=StylistChatResponse)
async def chat_with_stylist(
    payload: StylistChatRequest,
    db: SupabaseClient = Depends(get_supabase),
) -> StylistChatResponse:
    messages = [message.model_dump() for message in payload.messages]
    reply = await generate_chat_reply(messages, payload.profile)
    latest_user_message = next((message.content for message in reversed(payload.messages) if message.role == "user"), "")
    await db.insert(
        "chat_history",
        {
            "user_id": str(payload.user_id),
            "message": latest_user_message,
            "ai_reply": reply,
        },
    )
    return StylistChatResponse(reply=reply)


@router.get("/chat-history", response_model=list[ChatHistoryRecord])
async def get_chat_history(
    user_id: UUID = Query(...),
    db: SupabaseClient = Depends(get_supabase),
) -> list[ChatHistoryRecord]:
    rows = await db.select("chat_history", {"user_id": f"eq.{user_id}", "order": "created_at.desc"})
    return [ChatHistoryRecord(**row) for row in rows]


@router.post("/ai-scans", response_model=AiScanRecord)
async def save_ai_scan(payload: AiScanCreate, db: SupabaseClient = Depends(get_supabase)) -> AiScanRecord:
    row = await db.insert("ai_scans", _json_payload(payload))
    return AiScanRecord(**row)


@router.post("/ai-scans/validate", response_model=ScanValidationResponse)
async def validate_ai_scan(
    user_id: UUID = Query(...),
    file: UploadFile = File(...),
    db: SupabaseClient = Depends(get_supabase),
) -> ScanValidationResponse:
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Please upload an image file.")

    suffix = Path(file.filename or "scan.jpg").suffix.lower() or ".jpg"
    path = f"{user_id}/scans/{uuid4()}{suffix}"
    image_url = await db.upload_image(file, path)
    result = {
        "status": "valid",
        "reason": "Image uploaded successfully and is ready for style analysis.",
        "image_url": image_url,
    }
    await db.insert(
        "ai_scans",
        {
            "user_id": str(user_id),
            "scan_type": "style_photo",
            "result": result,
            "image_url": image_url,
        },
    )
    return ScanValidationResponse(**result)


@router.get("/ai-scans", response_model=list[AiScanRecord])
async def get_ai_scans(
    user_id: UUID = Query(...),
    db: SupabaseClient = Depends(get_supabase),
) -> list[AiScanRecord]:
    rows = await db.select("ai_scans", {"user_id": f"eq.{user_id}", "order": "created_at.desc"})
    return [AiScanRecord(**row) for row in rows]


@router.post("/uploads/image", response_model=ImageUploadResponse)
async def upload_image(
    user_id: UUID = Query(...),
    file: UploadFile = File(...),
    db: SupabaseClient = Depends(get_supabase),
) -> ImageUploadResponse:
    suffix = Path(file.filename or "upload.jpg").suffix.lower() or ".jpg"
    path = f"{user_id}/{uuid4()}{suffix}"
    image_url = await db.upload_image(file, path)
    return ImageUploadResponse(image_url=image_url)
