import hashlib
import json
import math
import re
import time
from typing import Any, Dict, List, Optional
import uuid

import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.system import AIUsageLog


class EmbeddingProvider:
    """Provider abstraction for BGE-small-en-v1.5 (384-dim) and OpenAI-compatible embeddings."""

    def __init__(self):
        self.dim = settings.EMBEDDING_DIMENSION
        self.model_name = settings.EMBEDDING_MODEL

    def embed_text(self, text: str, db: Optional[Session] = None, user_id: Optional[uuid.UUID] = None) -> List[float]:
        started = time.perf_counter()
        cleaned = (text or "").strip()
        if not cleaned:
            return [0.0] * self.dim

        provider_used = "local_bge_projection"
        vec: Optional[List[float]] = None

        mode = settings.EMBEDDING_PROVIDER.lower()
        api_key = settings.LLM_API_KEY or settings.OPENAI_API_KEY
        if mode in ("openai", "auto") and api_key and settings.LLM_BASE_URL:
            try:
                vec = self._call_remote_embeddings(cleaned, api_key)
                provider_used = "remote_embeddings"
            except Exception:
                vec = None

        if vec is None:
            vec = self._deterministic_384_embedding(cleaned)

        if db is not None:
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            db.add(
                AIUsageLog(
                    user_id=user_id,
                    operation="embedding",
                    provider=provider_used,
                    model_name=self.model_name,
                    tokens_estimated=max(1, len(cleaned) // 4),
                    latency_ms=elapsed_ms,
                    success=True,
                )
            )
        return vec

    def _call_remote_embeddings(self, text: str, api_key: str) -> List[float]:
        url = f"{settings.LLM_BASE_URL.rstrip('/')}/embeddings"
        model = "text-embedding-3-small" if "openai.com" in url else self.model_name
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(
                url,
                headers={"Authorization": f"Bearer {api_key}"},
                json={"model": model, "input": text[:6000]},
            )
            resp.raise_for_status()
            data = resp.json()
            emb = data["data"][0]["embedding"]
            if len(emb) != self.dim:
                # Truncate or pad to configured 384 dims and L2 normalize
                emb = (emb[: self.dim] + [0.0] * max(0, self.dim - len(emb)))
            return self._normalize(emb)

    def _deterministic_384_embedding(self, text: str) -> List[float]:
        """Fast L2-normalized 384-dim semantic token + bigram projection fallback."""
        tokens = re.findall(r"[a-z0-9\+\#\.]{2,}", text.lower())
        if not tokens:
            return [0.0] * self.dim
        vec = [0.0] * self.dim
        ngrams = list(tokens) + [f"{tokens[i]}_{tokens[i+1]}" for i in range(len(tokens) - 1)]
        for idx_tok, tok in enumerate(ngrams):
            weight = 1.0 if idx_tok < len(tokens) else 0.7
            digest = hashlib.blake2b(tok.encode("utf-8"), digest_size=16).digest()
            bucket1 = int.from_bytes(digest[:4], "little") % self.dim
            bucket2 = int.from_bytes(digest[4:8], "little") % self.dim
            sign1 = 1.0 if (digest[8] & 1) == 0 else -1.0
            sign2 = 1.0 if (digest[9] & 1) == 0 else -1.0
            vec[bucket1] += sign1 * weight
            vec[bucket2] += sign2 * weight * 0.5
        return self._normalize(vec)

    @staticmethod
    def _normalize(vec: List[float]) -> List[float]:
        norm = math.sqrt(sum(v * v for v in vec))
        if norm == 0:
            return [0.0] * len(vec)
        return [round(v / norm, 6) for v in vec]

    @staticmethod
    def cosine_similarity(a: Optional[List[float]], b: Optional[List[float]]) -> float:
        if not a or not b or len(a) != len(b):
            return 0.0
        dot = sum(x * y for x, y in zip(a, b))
        na = math.sqrt(sum(x * x for x in a))
        nb = math.sqrt(sum(y * y for y in b))
        if na == 0 or nb == 0:
            return 0.0
        return max(0.0, min(1.0, dot / (na * nb)))


class LLMProvider:
    """Provider abstraction for Qwen2.5 Instruct, OpenAI-compatible APIs, and safe deterministic fallback."""

    def active_provider_info(self) -> Dict[str, str]:
        mode = settings.LLM_PROVIDER.lower()
        if mode in ("qwen_compatible", "auto") and settings.LLM_API_KEY:
            return {"provider": "qwen_compatible", "model": settings.LLM_MODEL}
        if mode in ("openai", "auto") and settings.OPENAI_API_KEY:
            return {"provider": "openai", "model": settings.OPENAI_MODEL}
        return {"provider": "grounded_template_engine", "model": "ping-deterministic-v1"}

    def chat_json(
        self,
        system_prompt: str,
        user_prompt: str,
        operation: str,
        db: Optional[Session] = None,
        user_id: Optional[uuid.UUID] = None,
    ) -> Optional[Dict[str, Any]]:
        started = time.perf_counter()
        info = self.active_provider_info()
        if info["provider"] == "grounded_template_engine":
            return None

        api_key = settings.LLM_API_KEY if info["provider"] == "qwen_compatible" else settings.OPENAI_API_KEY
        base_url = settings.LLM_BASE_URL if info["provider"] == "qwen_compatible" else "https://api.openai.com/v1"

        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.post(
                    f"{base_url.rstrip('/')}/chat/completions",
                    headers={"Authorization": f"Bearer {api_key}"},
                    json={
                        "model": info["model"],
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                        "temperature": 0.3,
                        "response_format": {"type": "json_object"},
                    },
                )
                resp.raise_for_status()
                content = resp.json()["choices"][0]["message"]["content"]
                parsed = json.loads(content)
                if db is not None:
                    db.add(
                        AIUsageLog(
                            user_id=user_id,
                            operation=operation,
                            provider=info["provider"],
                            model_name=info["model"],
                            tokens_estimated=max(1, (len(system_prompt) + len(user_prompt) + len(content)) // 4),
                            latency_ms=int((time.perf_counter() - started) * 1000),
                            success=True,
                        )
                    )
                return parsed
        except Exception:
            if db is not None:
                db.add(
                    AIUsageLog(
                        user_id=user_id,
                        operation=operation,
                        provider=info["provider"],
                        model_name=info["model"],
                        tokens_estimated=0,
                        latency_ms=int((time.perf_counter() - started) * 1000),
                        success=False,
                    )
                )
            return None

    def log_local_ai_op(
        self,
        db: Optional[Session],
        operation: str,
        user_id: Optional[uuid.UUID],
        input_len: int,
        latency_ms: int,
    ) -> None:
        if db is None:
            return
        db.add(
            AIUsageLog(
                user_id=user_id,
                operation=operation,
                provider="grounded_template_engine",
                model_name="ping-deterministic-v1",
                tokens_estimated=max(1, input_len // 4),
                latency_ms=latency_ms,
                success=True,
            )
        )


embedding_provider = EmbeddingProvider()
llm_provider = LLMProvider()
