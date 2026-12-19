import logging
from typing import List, Dict, Any, Optional
import chromadb
from app.core.config import get_settings

logger = logging.getLogger("rag.vectorstore")
logging.basicConfig(level=logging.INFO)


def get_vectorstore_client() -> chromadb.PersistentClient:
    """
    Returns a persistent ChromaDB client using application settings.
    """
    settings = get_settings()
    return chromadb.PersistentClient(path=settings.CHROMA_DB_PATH)


def get_or_create_collection(
    name: Optional[str] = None,
    client: Optional[chromadb.PersistentClient] = None
) -> chromadb.Collection:
    """
    Retrieves or creates a ChromaDB collection.
    """
    settings = get_settings()
    db_client = client or get_vectorstore_client()
    col_name = name or settings.CHROMA_COLLECTION_NAME
    return db_client.get_or_create_collection(name=col_name)


def upsert_chunks(
    documents: List[str],
    ids: List[str],
    metadatas: List[Dict[str, Any]],
    collection_name: Optional[str] = None,
    client: Optional[chromadb.PersistentClient] = None
) -> Dict[str, Any]:
    """
    Upserts document chunks with IDs and metadata into ChromaDB.
    """
    collection = get_or_create_collection(name=collection_name, client=client)
    collection.upsert(
        documents=documents,
        ids=ids,
        metadatas=metadatas
    )
    return {
        "collection": collection.name,
        "count": collection.count()
    }


def delete_chunks_by_document_id(
    document_id: str,
    user_id: Optional[str] = None,
    collection_name: Optional[str] = None,
    client: Optional[chromadb.PersistentClient] = None
) -> int:
    """
    Deletes all vector chunks matching a specific document_id, strictly scoped to user_id if provided.
    """
    collection = get_or_create_collection(name=collection_name, client=client)
    if user_id:
        where_filter = {"$and": [{"document_id": document_id}, {"user_id": user_id}]}
    else:
        where_filter = {"document_id": document_id}

    existing = collection.get(where=where_filter)
    deleted_count = len(existing["ids"]) if existing and "ids" in existing else 0
    if deleted_count > 0:
        collection.delete(where=where_filter)
        logger.info(
            f"Deleted {deleted_count} chunks for document_id '{document_id}' "
            f"(user_id: {user_id or 'global'}) from '{collection.name}'."
        )
    return deleted_count


def get_chunks_by_document_id(
    document_id: str,
    user_id: Optional[str] = None,
    collection_name: Optional[str] = None,
    client: Optional[chromadb.PersistentClient] = None
) -> Dict[str, Any]:
    """
    Retrieves all chunks and metadata for a specific document_id, scoped to user_id if provided.
    """
    collection = get_or_create_collection(name=collection_name, client=client)
    if user_id:
        where_filter = {"$and": [{"document_id": document_id}, {"user_id": user_id}]}
    else:
        where_filter = {"document_id": document_id}
    return collection.get(where=where_filter, include=["metadatas"])


def get_all_metadatas(
    user_id: Optional[str] = None,
    collection_name: Optional[str] = None,
    client: Optional[chromadb.PersistentClient] = None
) -> List[Dict[str, Any]]:
    """
    Retrieves chunk metadatas from the vector collection, filtered by user_id if provided.
    """
    collection = get_or_create_collection(name=collection_name, client=client)
    if user_id:
        data = collection.get(where={"user_id": user_id}, include=["metadatas"])
    else:
        data = collection.get(include=["metadatas"])

    if data and "metadatas" in data and data["metadatas"]:
        return data["metadatas"]
    return []


def retrieve_documents(
    query: str,
    user_id: Optional[str] = None,
    top_k: Optional[int] = None,
    threshold_distance: Optional[float] = None,
    collection_name: Optional[str] = None,
    client: Optional[chromadb.PersistentClient] = None
) -> List[Dict[str, Any]]:
    """
    Retrieves candidate document chunks for a query strictly scoped to user_id.
    Filters out candidates where distance > RETRIEVAL_DISTANCE_THRESHOLD.
    Returns only relevant, authenticated user results.
    """
    settings = get_settings()
    k = top_k if top_k is not None else settings.RETRIEVAL_TOP_K
    threshold = threshold_distance if threshold_distance is not None else settings.RETRIEVAL_DISTANCE_THRESHOLD
    collection = get_or_create_collection(name=collection_name, client=client)

    query_kwargs: Dict[str, Any] = {
        "query_texts": [query],
        "n_results": k,
        "include": ["documents", "metadatas", "distances"]
    }

    if user_id:
        query_kwargs["where"] = {"user_id": user_id}

    results = collection.query(**query_kwargs)

    retrieved = []
    if not results or not results.get("documents") or not results["documents"][0]:
        logger.info(f"Retrieval query: '{query}' (user: {user_id}) -> 0 candidates found.")
        return retrieved

    docs = results["documents"][0]
    metas = results["metadatas"][0] if results.get("metadatas") and results["metadatas"][0] else [None] * len(docs)
    dists = results["distances"][0] if results.get("distances") and results["distances"][0] else [0.0] * len(docs)

    total_candidates = len(docs)
    logger.info(f"Retrieval query: '{query}' (user: {user_id}) -> {total_candidates} candidates retrieved.")

    for doc, meta, dist in zip(docs, metas, dists):
        distance_val = float(dist)
        if distance_val <= threshold:
            formatted_meta = meta if meta is not None else {
                "document_id": "legacy",
                "filename": "resume.pdf",
                "file_type": "pdf",
                "chunk_id": "legacy_chunk",
                "source": "resume.pdf",
                "page_number": 0,
                "user_id": user_id or "legacy"
            }
            retrieved.append({
                "text": doc,
                "metadata": formatted_meta,
                "distance": distance_val
            })
        else:
            logger.info(f"Filtered out chunk (distance {distance_val:.4f} > threshold {threshold:.4f}): '{doc[:50]}...'")

    logger.info(
        f"Relevance filter (threshold {threshold:.4f}): "
        f"{len(retrieved)} / {total_candidates} relevant chunks retained."
    )
    return retrieved

