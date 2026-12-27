from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct

from config.settings import QDRANT_URL, QDRANT_COLLECTION
from src.layer2_nlp.embedding import embed_text

EMBEDDING_DIM = 384

PATTERNS_PATH = Path(__file__).parent / "patterns" / "real_patterns.json"

def get_client() -> QdrantClient:
    return QdrantClient(url=QDRANT_URL)

def ensure_collection(vector_size: int = EMBEDDING_DIM) -> None:
    client = get_client()
    collections = client.get_collections().collections
    existing = {c.name for c in collections}

    if QDRANT_COLLECTION not in existing:
        client.create_collection(
            collection_name=QDRANT_COLLECTION,
            vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
        )

def _load_pattern_docs() -> List[Dict[str, Any]]:
    if not PATTERNS_PATH.exists():
        raise FileNotFoundError(
            f"Pattern library not found at {PATTERNS_PATH}. "
            "Run scripts/extract_patterns.py --source <path-to-an-ACE-project> to generate it."
        )
    return json.loads(PATTERNS_PATH.read_text(encoding="utf-8"))


def seed_demo_patterns() -> None:
    client = get_client()
    ensure_collection()

    docs = _load_pattern_docs()

    points = [
        PointStruct(
            id=doc["id"],
            vector=embed_text(doc["text"]),
            payload={"text": doc["text"], "kind": doc["kind"], "source_app": doc.get("source_app")},
        )
        for doc in docs
    ]

    client.upsert(collection_name=QDRANT_COLLECTION, points=points)

def search_examples(query_text: str, kind: str, limit: int = 3) -> List[str]:
    client = get_client()
    query_vector = embed_text(query_text)

    response = client.query_points(
        collection_name=QDRANT_COLLECTION,
        query=query_vector,
        limit=limit,
        query_filter={
            "must": [
                {
                    "key": "kind",
                    "match": {"value": kind}
                }
            ]
        },
    )
    return [r.payload.get("text", "") for r in response.points if r.payload]