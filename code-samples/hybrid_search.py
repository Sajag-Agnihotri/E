"""
Hybrid Search — BM25 + Vector Fusion with Intent-Aware Weighting

This is the core search algorithm that powers E's food discovery.
When a user says "something spicy and cheesy" or "paneer butter masala",
this pipeline finds the best matches across hundreds of restaurants.

Two retrieval signals are combined:
  1. BM25 (keyword) — great for exact dish names ("paneer butter masala")
  2. ChromaDB vectors (semantic) — great for vibes ("something comforting")

The weights shift dynamically based on the classified query intent.
"""

from enum import Enum
from dataclasses import dataclass
from typing import List, Dict, Any, Optional


# --- Intent Classification ---

class QueryIntent(Enum):
    SPECIFIC_DISH = "specific_dish"      # "paneer butter masala"
    CUISINE_BASED = "cuisine_based"      # "something North Indian"
    ATTRIBUTE_BASED = "attribute_based"  # "spicy and cheesy"
    EXPLORATORY = "exploratory"          # "I'm hungry, surprise me"
    MEAL_TYPE = "meal_type"              # "something for breakfast"


@dataclass
class DeconstructedIntent:
    """Result of analyzing a user query before search."""
    original_query: str
    expanded_query: str          # Synonym-expanded + cleaned
    search_terms: List[str]      # Individual searchable terms
    query_intent: QueryIntent = QueryIntent.EXPLORATORY


# --- BM25 Keyword Search ---

def bm25_search(query: str, bm25_index, item_corpus: list, n_results: int = 100):
    """
    Standard BM25 ranking over tokenized menu item text.
    Each item's searchable text = "{name} {description} {cuisine_tags}".
    """
    query_tokens = normalize_and_tokenize(query)
    if not query_tokens:
        return []

    scores = bm25_index.get_scores(query_tokens)

    results = []
    for idx, score in enumerate(scores):
        if score > 0:
            item = item_corpus[idx].copy()
            item["bm25_score"] = float(score)
            results.append(item)

    results.sort(key=lambda x: x["bm25_score"], reverse=True)
    return results[:n_results]


# --- Vector Similarity Search ---

def vector_search(query: str, collection, embedding_model, n_results: int = 100):
    """
    Semantic search via ChromaDB.
    Encodes the query into an embedding, then finds nearest neighbors.
    """
    query_embedding = embedding_model.encode([query])[0].tolist()
    results = collection.query(query_embeddings=[query_embedding], n_results=n_results)

    items = []
    for i, item_id in enumerate(results["ids"][0]):
        distance = results["distances"][0][i]
        score = 1.0 / (1.0 + distance)  # Convert distance to similarity
        items.append({"id": item_id, "semantic_score": score})

    return items


# --- Hybrid Fusion ---

def hybrid_search(
    query: str,
    intent: DeconstructedIntent,
    bm25_index,
    item_corpus: list,
    chroma_collection,
    embedding_model,
    item_lookup: dict,
    n_results: int = 100,
) -> List[Dict[str, Any]]:
    """
    Fuses BM25 + vector results with intent-aware weighting.

    Weight strategy:
      - Specific dish ("paneer butter masala") → 90% BM25, 10% semantic
        (exact name match is king)
      - Cuisine/vibe ("North Indian", "something cozy") → 30% BM25, 70% semantic
        (meaning matters more than keywords)
      - Everything else → 50/50 balanced fusion
    """

    # Dynamic weight selection based on classified intent
    if intent.query_intent == QueryIntent.SPECIFIC_DISH:
        bm25_w, sem_w = 0.9, 0.1
    elif intent.query_intent == QueryIntent.CUISINE_BASED:
        bm25_w, sem_w = 0.3, 0.7
    else:
        bm25_w, sem_w = 0.5, 0.5

    # Run both retrievers
    bm25_results = bm25_search(query, bm25_index, item_corpus, n_results)
    bm25_map = {item["id"]: item.get("bm25_score", 0) for item in bm25_results}

    semantic_results = vector_search(
        intent.expanded_query, chroma_collection, embedding_model, n_results
    )
    sem_map = {item["id"]: item.get("semantic_score", 0) for item in semantic_results}

    # Union of all candidate IDs
    all_ids = set(bm25_map.keys()) | set(sem_map.keys())

    # Normalize scores to [0, 1]
    max_bm25 = max(bm25_map.values()) if bm25_map else 1.0
    max_sem = max(sem_map.values()) if sem_map else 1.0

    # Fuse scores
    hybrid_results = []
    for item_id in all_ids:
        item_data = item_lookup.get(item_id)
        if not item_data:
            continue

        b_score = bm25_map.get(item_id, 0) / max_bm25
        s_score = sem_map.get(item_id, 0) / max_sem
        item_data = item_data.copy()
        item_data["hybrid_score"] = (bm25_w * b_score) + (sem_w * s_score)
        hybrid_results.append(item_data)

    hybrid_results.sort(key=lambda x: x["hybrid_score"], reverse=True)
    return hybrid_results[:n_results]


# --- Tokenizer (food-domain aware) ---

SYNONYM_MAP = {
    "panner": "paneer", "biriyani": "biryani",
    "chiken": "chicken", "daal": "dal", "masla": "masala",
}

FOOD_STOPWORDS = {"a", "an", "the", "is", "are", "was", "for", "of", "at", "by", "to"}
# We deliberately preserve "with", "without", "and", "not" — they carry food intent

def normalize_and_tokenize(text: str) -> List[str]:
    """Food-aware tokenizer: fixes typos, preserves meaningful prepositions."""
    tokens = text.lower().split()
    normalized = []
    for t in tokens:
        t = SYNONYM_MAP.get(t, t)  # Fix common food typos
        if t not in FOOD_STOPWORDS:
            normalized.append(t)
    return normalized
