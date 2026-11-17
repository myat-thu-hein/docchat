"""Values that are baked into the database schema.

EMBEDDING_DIM must match the embedding model's output size. The default model
(BAAI/bge-small-en-v1.5) produces 384-dimensional vectors. Changing the model to
one with a different size requires a new Alembic migration that alters the
`chunks.embedding` column and re-embeds existing documents.
"""

EMBEDDING_DIM = 384
