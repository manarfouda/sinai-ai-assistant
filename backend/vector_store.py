
import json
import os
from pathlib import Path

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

COLLECTION_NAME = "university_regulations"
EXPORT_FILE = Path(__file__).resolve().parent.parent / "data" / "qdrant_export.json"


def load_export():
    """Build an in-memory Qdrant from the exported vectors (no re-ingestion)."""
    memory = QdrantClient(":memory:")
    memory.create_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=VectorParams(size=384, distance=Distance.COSINE)
    )
    points = json.loads(EXPORT_FILE.read_text(encoding="utf-8"))
    memory.upsert(
        collection_name=COLLECTION_NAME,
        points=[PointStruct(**point) for point in points]
    )
    return memory


if os.getenv("APP_MODE") == "cloud":
    client = load_export()
else:
    # Connect to local Qdrant
    client = QdrantClient(url="http://localhost:6333")


def create_collection():
    if client.collection_exists(COLLECTION_NAME):
        print("Collection already exists!")
        return

    client.create_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=VectorParams(
            size=384,
            distance=Distance.COSINE
        )
    )

    print("Collection created successfully!")


if __name__ == "__main__":
    create_collection()
