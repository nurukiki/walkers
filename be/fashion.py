import asyncio
import base64
import os

import httpx
from fastapi import HTTPException
from pydantic import BaseModel, Field


class Quality(BaseModel):
    passed: bool
    message: str


class Evaluation(BaseModel):
    summary: str = Field(min_length=1)
    recommendations: list[str] = Field(min_length=1)


def key():
    return os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")


async def evaluate(image, mime, prompt, output):
    if not key():
        raise HTTPException(503, "API 연결 필요")
    model = os.getenv("GEMINI_MODEL", "gemini-3.1-flash-lite")
    parts = [{"text": prompt}, {"inlineData": {"mimeType": mime, "data": base64.b64encode(image).decode()}}]
    payload = {"contents": [{"parts": parts}], "generationConfig": {
        "responseMimeType": "application/json", "responseJsonSchema": output.model_json_schema()}}
    try:
        async with asyncio.timeout(45), httpx.AsyncClient(timeout=40) as client:
            response = await client.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                headers={"x-goog-api-key": key()}, json=payload)
            response.raise_for_status()
            parts = response.json()["candidates"][0]["content"]["parts"]
            return output.model_validate_json("".join(p.get("text", "") for p in parts if not p.get("thought")))
    except (TimeoutError, httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
        raise HTTPException(503, "API 연결 필요") from None
