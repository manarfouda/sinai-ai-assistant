
import os

from qdrant_client.models import FieldCondition, Filter, MatchValue
from sentence_transformers import SentenceTransformer
from backend.vector_store import client, COLLECTION_NAME

MODEL_PATH = (
    r"D:\University_Regulations_Assistant\models\huggingface\hub"
    r"\models--intfloat--multilingual-e5-small\snapshots"
    r"\614241f622f53c4eeff9890bdc4f31cfecc418b3"
)

if os.path.isdir(MODEL_PATH):
    model = SentenceTransformer(MODEL_PATH)
else:
    model = SentenceTransformer(
        "intfloat/multilingual-e5-small",
        revision="614241f622f53c4eeff9890bdc4f31cfecc418b3"
    )


def search_regulation(question, regulation_type="old", limit=5):

    if regulation_type not in ["old", "new"]:
        raise ValueError("regulation_type must be 'old' or 'new'")

    query_vector = model.encode(
        "query: " + question,
        normalize_embeddings=True
    ).tolist()

    results = client.query_points(
        collection_name=COLLECTION_NAME,
        query=query_vector,
        query_filter=Filter(
            must=[
                FieldCondition(
                    key="regulation_version",
                    match=MatchValue(value=regulation_type)
                )
            ]
        ),
        limit=limit,
        with_payload=True
    ).points

    retrieved_chunks = []

    for point in results:
        retrieved_chunks.append({
            "text": point.payload["text"],
            "page": point.payload["page"],
            "score": point.score
        })

    return retrieved_chunks


if __name__ == "__main__":

    question = input("Enter your question: ")
    regulation_type = input("Choose regulation (old/new): ").strip().lower()

    chunks = search_regulation(question, regulation_type)

    for chunk in chunks:
        print("\nPage:", chunk["page"])
        print("Score:", chunk["score"])
        print("Text:", chunk["text"])
