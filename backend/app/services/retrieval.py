"""Hybrid retrieval: vector search + keyword search → fusion → re-rank → top K.

Why two searches? Vector search finds passages with the same *meaning* even when
the words differ ("salary" vs "compensation"); keyword search (PostgreSQL full-text)
nails exact terms, names and numbers that embeddings blur. Reciprocal Rank Fusion
merges the two ranked lists without having to compare their incompatible scores,
then a cross-encoder re-reads each (question, passage) pair and picks the best few.
"""

import logging
import re
import uuid
from dataclasses import dataclass

from fastapi.concurrency import run_in_threadpool
from sqlalchemy import Select, Text, cast, func, select, true
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models import Chunk, Document
from app.services.embeddings import get_embedder, get_reranker

logger = logging.getLogger(__name__)
RRF_K = 60  # standard constant: dampens the advantage of the very top ranks


@dataclass
class RetrievedChunk:
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    filename: str
    page_number: int
    content: str
    score: float = 0.0
    # False when no passage looked clearly relevant and these are the best guesses.
    confident: bool = True


def _base_query(
    collection_id: uuid.UUID, document_ids: list[uuid.UUID] | None
) -> Select[tuple[Chunk, str]]:
    query = (
        select(Chunk, Document.filename)
        .join(Document, Document.id == Chunk.document_id)
        .where(Chunk.collection_id == collection_id)
    )
    if document_ids:
        query = query.where(Chunk.document_id.in_(document_ids))
    return query


def reciprocal_rank_fusion(*rankings: list[uuid.UUID]) -> dict[uuid.UUID, float]:
    scores: dict[uuid.UUID, float] = {}
    for ranking in rankings:
        for rank, chunk_id in enumerate(ranking, start=1):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (RRF_K + rank)
    return scores


FALLBACK_K = 4
_REFERS_BACK = re.compile(
    r"\b(it|its|this|that|these|those|they|them|above|previous|more|same|again)\b", re.IGNORECASE
)


def search_text(question: str, context: str | None) -> str:
    """Follow-ups ("and question 2?", "explain it more") are searched together with the
    previous question, since on their own they don't say what they're about."""
    if not context:
        return question
    if len(question.split()) <= 8 or _REFERS_BACK.search(question):
        return f"{context} {question}"
    return question


async def retrieve(
    db: AsyncSession,
    question: str,
    collection_id: uuid.UUID,
    document_ids: list[uuid.UUID] | None = None,
    context: str | None = None,
) -> list[RetrievedChunk]:
    settings = get_settings()
    candidates = settings.retrieval_candidates
    question = search_text(question, context)

    query_vector = await run_in_threadpool(get_embedder().embed_query, question)
    vector_rows = (
        await db.execute(
            _base_query(collection_id, document_ids)
            .where(Chunk.embedding.is_not(None))
            .order_by(Chunk.embedding.cosine_distance(query_vector))
            .limit(candidates)
        )
    ).all()

    # OR the question's words together (plainto_tsquery would AND them, and a natural
    # question rarely has *every* word in one passage). Stop words are dropped.
    tsquery = func.to_tsquery(
        "english",
        func.replace(cast(func.plainto_tsquery("english", question), Text), "&", "|"),
    )
    keyword_rows = (
        await db.execute(
            _base_query(collection_id, document_ids)
            .where(Chunk.search_vector.op("@@")(tsquery))
            .order_by(func.ts_rank_cd(Chunk.search_vector, tsquery).desc())
            .limit(candidates)
        )
    ).all()

    found: dict[uuid.UUID, RetrievedChunk] = {}
    for chunk, filename in [*vector_rows, *keyword_rows]:
        found.setdefault(
            chunk.id,
            RetrievedChunk(chunk.id, chunk.document_id, filename, chunk.page_number, chunk.content),
        )
    if not found:
        return []

    fused = reciprocal_rank_fusion([c.id for c, _ in vector_rows], [c.id for c, _ in keyword_rows])
    shortlist = sorted(found.values(), key=lambda c: fused[c.chunk_id], reverse=True)[:candidates]

    if not settings.reranker_enabled:
        return shortlist[: settings.retrieval_top_k]

    scores = await run_in_threadpool(get_reranker().score, question, [c.content for c in shortlist])
    for chunk, score in zip(shortlist, scores, strict=True):
        chunk.score = score
    ranked = sorted(shortlist, key=lambda c: c.score, reverse=True)
    relevant = [c for c in ranked if c.score >= settings.rerank_min_score]
    logger.info(
        "Retrieval for %r: %d candidates, best score %.2f, %d above cutoff",
        question[:80],
        len(ranked),
        ranked[0].score,
        len(relevant),
    )
    if not relevant:
        # Nothing scored as clearly relevant. Rather than refusing outright (the re-ranker
        # misjudges unusual wording, formulas and tables), give the model the best few
        # passages flagged as uncertain; the prompt makes it say so if they don't answer.
        relevant = ranked[:FALLBACK_K]
        for chunk in relevant:
            chunk.confident = False
    return relevant[: settings.retrieval_top_k]


# --- Whole-document requests ("summarize", "take notes", "key points"...) ---------------
#
# These aren't lookups: no single passage "matches" the words "take out notes", so the
# relevance filter above would drop everything. Instead, send a sample of passages spread
# evenly across each document in scope, in reading order.

BROAD_REQUEST = re.compile(
    r"\b(summar\w*|overview|notes?|key (points|ideas|takeaways)|main (points|ideas|topics)"
    r"|outline|tl;?dr|recap|highlights?|study guide|cheat ?sheet"
    r"|what (is|are) (this|these|the) (doc\w*|files?|pdfs?|papers?|notes?)( \w+)? about"
    r"|explain (this|these|the) (doc\w*|files?|pdfs?|papers?|homework|assignment|chapter|lecture)"
    r"|what (is|are) (it|this|these) about"
    r"|(solve|answer|do) (all|every|each) (of )?(the )?(questions?|problems?|exercises?|tasks?)"
    r"|(go through|walk me through|break down) (this|these|the)( \w+)?"
    r"|important (points|parts|concepts)|study (notes|guide)|revision)\b",
    re.IGNORECASE,
)
OVERVIEW_CHUNKS = 12


def is_broad_request(question: str) -> bool:
    return bool(BROAD_REQUEST.search(question))


def _spread[T](items: list[T], k: int) -> list[T]:
    """Pick k items spread evenly over the list (always including the first)."""
    if len(items) <= k:
        return items
    step = len(items) / k
    return [items[int(i * step)] for i in range(k)]


async def overview(
    db: AsyncSession,
    question: str,  # unused; same signature as retrieve()
    collection_id: uuid.UUID,
    document_ids: list[uuid.UUID] | None = None,
    context: str | None = None,  # unused
    limit: int = OVERVIEW_CHUNKS,
) -> list[RetrievedChunk]:
    rows = (
        await db.execute(
            select(Chunk.id, Chunk.document_id, Chunk.chunk_index)
            .where(Chunk.collection_id == collection_id)
            .where(Chunk.document_id.in_(document_ids) if document_ids else true())
            .order_by(Chunk.document_id, Chunk.chunk_index)
        )
    ).all()
    if not rows:
        return []
    by_document: dict[uuid.UUID, list[uuid.UUID]] = {}
    for chunk_id, document_id, _ in rows:
        by_document.setdefault(document_id, []).append(chunk_id)
    per_document = max(1, limit // len(by_document))
    picked = [
        chunk_id
        for chunk_ids in by_document.values()
        for chunk_id in _spread(chunk_ids, per_document)
    ][:limit]

    selected = (
        await db.execute(
            select(Chunk, Document.filename)
            .join(Document, Document.id == Chunk.document_id)
            .where(Chunk.id.in_(picked))
            .order_by(Document.filename, Chunk.chunk_index)
        )
    ).all()
    return [
        RetrievedChunk(chunk.id, chunk.document_id, filename, chunk.page_number, chunk.content)
        for chunk, filename in selected
    ]
