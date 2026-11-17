"""Proves the migrated schema supports what retrieval will need in Phase 4:
cosine-distance vector search and full-text search on the same chunks table.
Runs inside a transaction that is rolled back, so it leaves no data behind.
"""

import uuid
from collections.abc import Iterator

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.constants import EMBEDDING_DIM
from app.db.session import get_sync_engine
from app.models import Chunk, Collection, Document, DocumentStatus, User


@pytest.fixture
def db() -> Iterator[Session]:
    with get_sync_engine().connect() as connection:
        transaction = connection.begin()
        session = Session(bind=connection, join_transaction_mode="create_savepoint")
        try:
            yield session
        finally:
            session.close()
            transaction.rollback()


def _unit_vector(position: int) -> list[float]:
    vector = [0.0] * EMBEDDING_DIM
    vector[position] = 1.0
    return vector


def test_chunks_support_vector_and_full_text_search(db: Session) -> None:
    user = User(id=uuid.uuid4(), email="schema-test@example.com")
    collection = Collection(id=uuid.uuid4(), user=user, name="Schema test")
    document = Document(
        collection=collection,
        user_id=user.id,
        filename="notes.txt",
        content_type="text/plain",
        size_bytes=10,
        storage_key="test/notes.txt",
    )
    db.add_all([user, collection, document])
    db.add_all(
        [
            Chunk(
                document=document,
                collection_id=collection.id,
                page_number=1,
                chunk_index=0,
                content="Photosynthesis converts sunlight into chemical energy.",
                token_count=8,
                embedding=_unit_vector(0),
            ),
            Chunk(
                document=document,
                collection_id=collection.id,
                page_number=2,
                chunk_index=1,
                content="Mitochondria are the powerhouse of the cell.",
                token_count=8,
                embedding=_unit_vector(1),
            ),
        ]
    )
    db.flush()

    assert document.status == DocumentStatus.QUEUED

    # Vector search: nearest chunk to a query vector by cosine distance.
    nearest = db.scalars(
        select(Chunk).order_by(Chunk.embedding.cosine_distance(_unit_vector(1))).limit(1)
    ).one()
    assert nearest.page_number == 2

    # Full-text search: the generated tsvector column matches stemmed words.
    query = func.websearch_to_tsquery("english", "sunlight energy")
    matches = db.scalars(select(Chunk).where(Chunk.search_vector.op("@@")(query))).all()
    assert [chunk.page_number for chunk in matches] == [1]
