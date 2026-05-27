from typing import Any

import httpx
from fastapi import HTTPException, UploadFile, status

from settings import get_settings


class SupabaseClient:
    """Small async Supabase REST/Storage client used by FastAPI routes."""

    def __init__(self) -> None:
        settings = get_settings()
        self.url = settings.supabase_url.rstrip("/")
        self.key = settings.supabase_key
        self.bucket = settings.supabase_storage_bucket
        self.headers = {
            "apikey": self.key,
            "Authorization": f"Bearer {self.key}",
            "Content-Type": "application/json",
            "Prefer": "return=representation",
        }

    def table_url(self, table: str) -> str:
        return f"{self.url}/rest/v1/{table}"

    async def insert(self, table: str, payload: dict[str, Any]) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=25) as client:
            response = await client.post(self.table_url(table), headers=self.headers, json=payload)
        return self._one(response)

    async def select(self, table: str, params: dict[str, str] | None = None) -> list[dict[str, Any]]:
        async with httpx.AsyncClient(timeout=25) as client:
            response = await client.get(self.table_url(table), headers=self.headers, params=params)
        return self._many(response)

    async def update(self, table: str, match: dict[str, str], payload: dict[str, Any]) -> dict[str, Any]:
        params = {key: f"eq.{value}" for key, value in match.items()}
        async with httpx.AsyncClient(timeout=25) as client:
            response = await client.patch(self.table_url(table), headers=self.headers, params=params, json=payload)
        return self._one(response)

    async def upsert(self, table: str, payload: dict[str, Any], on_conflict: str = "id") -> dict[str, Any]:
        headers = {**self.headers, "Prefer": "resolution=merge-duplicates,return=representation"}
        async with httpx.AsyncClient(timeout=25) as client:
            response = await client.post(
                self.table_url(table),
                headers=headers,
                params={"on_conflict": on_conflict},
                json=payload,
            )
        return self._one(response)

    async def delete(self, table: str, match: dict[str, str]) -> dict[str, str]:
        params = {key: f"eq.{value}" for key, value in match.items()}
        async with httpx.AsyncClient(timeout=25) as client:
            response = await client.delete(self.table_url(table), headers=self.headers, params=params)
        self._raise_for_supabase(response)
        return {"status": "deleted"}

    async def upload_image(self, file: UploadFile, path: str) -> str:
        if not file.content_type or not file.content_type.startswith("image/"):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only image uploads are supported.")

        content = await file.read()
        if not content:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded image is empty.")

        headers = {
            "apikey": self.key,
            "Authorization": f"Bearer {self.key}",
            "Content-Type": file.content_type,
            "x-upsert": "true",
        }
        storage_url = f"{self.url}/storage/v1/object/{self.bucket}/{path}"
        async with httpx.AsyncClient(timeout=45) as client:
            response = await client.post(storage_url, headers=headers, content=content)
        self._raise_for_supabase(response)
        return f"{self.url}/storage/v1/object/public/{self.bucket}/{path}"

    @staticmethod
    def _raise_for_supabase(response: httpx.Response) -> None:
        if response.is_success:
            return
        try:
            detail = response.json()
        except ValueError:
            detail = response.text
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={"message": "Supabase request failed.", "supabase": detail},
        )

    def _many(self, response: httpx.Response) -> list[dict[str, Any]]:
        self._raise_for_supabase(response)
        data = response.json()
        return data if isinstance(data, list) else [data]

    def _one(self, response: httpx.Response) -> dict[str, Any]:
        rows = self._many(response)
        if not rows:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No matching record found.")
        return rows[0]


def get_supabase() -> SupabaseClient:
    return SupabaseClient()
