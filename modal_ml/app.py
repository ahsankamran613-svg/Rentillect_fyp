"""
Rentillect — 2-Stage Pakistani Legal ML Microservice (Phase 5B / Modal.com)

Hosts the two fine-tuned Hugging Face models behind an authenticated FastAPI
ASGI app on Modal.com (CPU container + cached HF Volume, scales to zero):
  - Stage 1 Bi-Encoder (`BI_ENCODER_REPO`): `intfloat/multilingual-e5-base`
    fine-tuned on 248 Pakistani statutory sections (768-dim L2-normalized vectors).
    Enforces mandatory E5 `"query: "` and `"passage: "` prefixes.
  - Stage 2 Cross-Encoder (`RERANKER_REPO`): `BAAI/bge-reranker-v2-m3`
    fine-tuned on cross-jurisdiction hard negatives (raw query/passage pairs).

Security:
  - Every POST request must supply `X-Modal-Secret` matching `MODAL_API_SECRET`
    stored in the Modal secret bundle `rentillect-ml-secret`.

Deployment:
  modal secret create rentillect-ml-secret \
      MODAL_API_SECRET=<shared-secret> \
      HF_TOKEN=<hf-read-token> \
      BI_ENCODER_REPO=<your-hf-user>/rentillect-pak-legal-e5-base \
      RERANKER_REPO=<your-hf-user>/rentillect-pak-legal-reranker

  modal deploy modal_ml/app.py
"""

from __future__ import annotations

import hmac
import os
from typing import Literal

import modal
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

APP_NAME = "rentillect-ml-api"
CACHE_DIR = "/cache/huggingface"

hf_volume = modal.Volume.from_name("rentillect-hf-cache", create_if_missing=True)

image = (
    modal.Image.debian_slim(python_version="3.11")
    .pip_install(
        "fastapi>=0.115.0",
        "pydantic>=2.9.0",
        "torch>=2.4.0",
        "sentence-transformers>=4.1.0,<6.0.0",
        "transformers>=4.48.0,<5.0.0",
        "huggingface-hub>=0.28.0",
        "sentencepiece>=0.2.0",
    )
    .env(
        {
            "HF_HOME": CACHE_DIR,
            "SENTENCE_TRANSFORMERS_HOME": CACHE_DIR,
            "TOKENIZERS_PARALLELISM": "false",
        }
    )
)

app = modal.App(name=APP_NAME, image=image)


class EmbedRequest(BaseModel):
    """Batch embedding payload enforcing E5 query vs passage prefix mode."""

    texts: list[str] = Field(..., min_length=1, max_length=128)
    mode: Literal["query", "passage"] = "query"


class EmbedResponse(BaseModel):
    """768-dimensional L2-normalized embedding vectors."""

    embeddings: list[list[float]]
    dimension: int
    model: str


class RerankRequest(BaseModel):
    """Cross-encoder reranking request for Stage 2 legal precision."""

    query: str = Field(..., min_length=1)
    passages: list[str] = Field(..., min_length=1, max_length=50)
    top_k: int = Field(default=3, ge=1, le=50)


class RerankItem(BaseModel):
    """Single reranked candidate pointing back to its original passage index."""

    index: int
    score: float


class RerankResponse(BaseModel):
    """Top-K reranked indices sorted by descending sigmoid relevance score."""

    results: list[RerankItem]
    model: str


def _verify_secret(x_modal_secret: str | None) -> None:
    """Reject unauthenticated callers using constant-time secret comparison."""
    expected = os.environ.get("MODAL_API_SECRET", "")
    if not expected:
        raise HTTPException(status_code=500, detail="MODAL_API_SECRET is not configured")
    if not x_modal_secret or not hmac.compare_digest(x_modal_secret, expected):
        raise HTTPException(status_code=401, detail="Invalid X-Modal-Secret header")


@app.cls(
    gpu="T4",
    cpu=2.0,
    memory=8192,
    scaledown_window=180,
    volumes={CACHE_DIR: hf_volume},
    secrets=[modal.Secret.from_name("rentillect-ml-secret")],
)
class LegalMLService:
    """Warm-cached 2-stage Pakistani Legal ML service on Nvidia T4 GPU (scales to zero when idle)."""

    @modal.enter()
    def load_models(self) -> None:
        """Load private HF weights once per container lifecycle from Modal Volume cache."""
        import torch
        from sentence_transformers import CrossEncoder, SentenceTransformer

        hf_token = os.environ.get("HF_TOKEN") or None
        self.bi_repo = os.environ.get("BI_ENCODER_REPO", "intfloat/multilingual-e5-base")
        self.rr_repo = os.environ.get("RERANKER_REPO", "BAAI/bge-reranker-v2-m3")

        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        model_kwargs = {"torch_dtype": torch.float16} if self.device == "cuda" else {}

        self.bi_encoder = SentenceTransformer(
            self.bi_repo,
            device=self.device,
            token=hf_token,
            model_kwargs=model_kwargs,
        )
        self.bi_encoder.max_seq_length = 512
        self.reranker = CrossEncoder(
            self.rr_repo,
            device=self.device,
            token=hf_token,
            max_length=512,
            model_kwargs=model_kwargs,
        )
        # Persist downloaded HF weights to Modal Volume for fast future cold starts
        hf_volume.commit()

    @modal.asgi_app()
    def web_app(self) -> FastAPI:
        """Expose `/health`, `/embed`, and `/rerank` endpoints."""
        api = FastAPI(title="Rentillect 2-Stage Pakistani Legal ML API")

        @api.get("/health")
        def health() -> dict[str, str]:
            return {
                "status": "ok",
                "device": self.device,
                "bi_encoder": self.bi_repo,
                "reranker": self.rr_repo,
            }

        @api.post("/embed", response_model=EmbedResponse)
        def embed(
            payload: EmbedRequest,
            x_modal_secret: str | None = Header(default=None, alias="X-Modal-Secret"),
        ) -> EmbedResponse:
            import torch

            _verify_secret(x_modal_secret)
            # CRITICAL E5 Rule: always apply "query: " or "passage: " prefix
            prefix = "query: " if payload.mode == "query" else "passage: "
            prefixed = [
                t if t.startswith(prefix) else f"{prefix}{t}" for t in payload.texts
            ]
            with torch.inference_mode():
                vectors = self.bi_encoder.encode(
                    prefixed,
                    normalize_embeddings=True,
                    batch_size=32,
                    convert_to_numpy=True,
                )
            emb_list = vectors.tolist()
            dim = len(emb_list[0]) if emb_list else 768
            return EmbedResponse(embeddings=emb_list, dimension=dim, model=self.bi_repo)

        @api.post("/rerank", response_model=RerankResponse)
        def rerank(
            payload: RerankRequest,
            x_modal_secret: str | None = Header(default=None, alias="X-Modal-Secret"),
        ) -> RerankResponse:
            import torch

            _verify_secret(x_modal_secret)
            pairs = [(payload.query, passage) for passage in payload.passages]
            # Request raw logits via Identity() so sigmoid is applied exactly once
            # regardless of sentence-transformers default_activation_function.
            with torch.inference_mode():
                raw_scores = self.reranker.predict(
                    pairs,
                    batch_size=32,
                    activation_fn=torch.nn.Identity(),
                )
            probs = (
                torch.sigmoid(torch.tensor(raw_scores, dtype=torch.float32).reshape(-1))
                .tolist()
            )

            ranked = sorted(
                enumerate(probs),
                key=lambda item: item[1],
                reverse=True,
            )[: payload.top_k]

            return RerankResponse(
                results=[
                    RerankItem(index=idx, score=round(float(score), 6))
                    for idx, score in ranked
                ],
                model=self.rr_repo,
            )

        return api
