from __future__ import annotations

from typing import List

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct

from config.settings import QDRANT_URL, QDRANT_COLLECTION
from src.layer2_nlp.embedding import embed_text

EMBEDDING_DIM = 384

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

def seed_demo_patterns() -> None:
    client = get_client()
    ensure_collection()

    docs = [
        {
            "id": 1,
            "text": "CREATE COMPUTE MODULE XmlToJsonTransform CREATE FUNCTION Main() RETURNS BOOLEAN BEGIN RETURN TRUE; END; END MODULE;",
            "kind": "esql_pattern",
        },
        {
            "id": 2,
            "text": "DECLARE inRef REFERENCE TO InputRoot.XMLNSC; CREATE LASTCHILD OF OutputRoot DOMAIN('JSON') NAME 'JSON';",
            "kind": "esql_pattern",
        },
        {
            "id": 3,
            "text": "SET OutputRoot.JSON.Data.accountId = InputRoot.XMLNSC.Account.Id;",
            "kind": "esql_pattern",
        },
        {
            "id": 4,
            "text": "<xsd:schema xmlns:xsd='http://www.w3.org/2001/XMLSchema'><xsd:element name='Customer'/></xsd:schema>",
            "kind": "schema_pattern",
        },
    ]

    points = [
        PointStruct(
            id=doc["id"],
            vector=embed_text(doc["text"]),
            payload={"text": doc["text"], "kind": doc["kind"]},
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