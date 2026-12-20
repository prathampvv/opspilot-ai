"""Gemini adapter for the investigation graph. Local mode does not call it."""
import os
import httpx
from fastapi import HTTPException

MODEL = "gemini-3.1-flash-lite"
BASE = "https://generativelanguage.googleapis.com/v1beta/models/"

def request(method, body):
    key = os.getenv("OPSPILOT_GEMINI_KEY", "").strip()
    if not key:
        raise HTTPException(503, "Missing OpsPilot Gemini key")
    try:
        with httpx.Client(timeout=60, trust_env=False) as client:
            r = client.post(BASE + method, headers={"x-goog-api-key": key}, json=body)
        if r.status_code == 429:
            raise HTTPException(429, "Gemini quota or rate limit reached")
        if r.status_code != 200:
            raise HTTPException(502, f"Gemini HTTP {r.status_code}. Check model access and API key.")
        return r.json()
    except httpx.TimeoutException:
        raise HTTPException(504, "Gemini timed out") from None
    except (httpx.RequestError, ValueError):
        raise HTTPException(502, "Gemini unavailable or invalid response") from None

def query_vector(q):
    data = request("gemini-embedding-2:embedContent", {
        "content": {"parts": [{"text": "task: search result | query: " + q}]},
        "outputDimensionality": 768})
    try:
        return {"embeddings": [data["embedding"]["values"]]}
    except (KeyError, TypeError):
        raise HTTPException(502, "Invalid embedding response") from None

def generate(payload):
    system, user = payload["messages"]
    data = request(MODEL + ":generateContent", {
        "systemInstruction": {"parts": [{"text": system["content"]}]},
        "contents": [{"role": "user", "parts": [{"text": user["content"]}]}],
        "generationConfig": {"responseMimeType": "application/json",
                             "responseJsonSchema": payload["format"]}})
    try:
        candidate = data["candidates"][0]
        if candidate.get("finishReason") != "STOP":
            raise ValueError
        result = "".join(p["text"] for p in candidate["content"]["parts"] if not p.get("thought"))
        if not result.strip():
            raise ValueError
        return {"message": {"content": result}}
    except (KeyError, IndexError, TypeError, ValueError, AttributeError):
        raise HTTPException(502, "Gemini returned no complete answer") from None
