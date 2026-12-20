from unittest.mock import patch
from app import gemini
from fastapi import HTTPException
import pytest

def test_embedding_contract():
    with patch.object(gemini, "request", return_value={"embedding":{"values":[1]*768}}) as call:
        assert len(gemini.query_vector("pool")["embeddings"][0])==768
        method,body=call.call_args.args
        assert method=="gemini-embedding-2:embedContent"
        assert body["outputDimensionality"]==768
        assert body["content"]["parts"][0]["text"]=="task: search result | query: pool"

def test_structured_answer():
    msg={"messages":[{"content":"rules"},{"content":"case"}],"format":{"type":"object"}}
    candidate={"finishReason":"STOP","content":{"parts":[{"text":"{}"}]}}
    with patch.object(gemini,"request",return_value={"candidates":[candidate]}) as call:
        assert gemini.generate(msg)["message"]["content"]=="{}"
        assert call.call_args.args[1]["generationConfig"]["responseJsonSchema"]==msg["format"]

def test_missing_key(monkeypatch):
    monkeypatch.delenv("OPSPILOT_GEMINI_KEY",raising=False)
    with pytest.raises(HTTPException) as exc:
        gemini.query_vector("demo")
    assert exc.value.status_code==503

def test_blocked_answer():
    with patch.object(gemini,"request",return_value={"candidates":[]}), pytest.raises(HTTPException):
        gemini.generate({"messages":[{"content":"a"},{"content":"b"}],"format":{}})
