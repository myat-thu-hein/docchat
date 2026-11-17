"""Download the local AI models at Docker build time, so containers start instantly.

Standalone on purpose (no `app` imports): it runs in an early, cached image layer.
    python scripts/download_models.py <cache_dir> <embedding_model> <reranker_model>
"""

import sys

from fastembed import TextEmbedding
from fastembed.rerank.cross_encoder import TextCrossEncoder

if __name__ == "__main__":
    cache_dir, embedding_model, reranker_model = sys.argv[1:4]
    TextEmbedding(model_name=embedding_model, cache_dir=cache_dir)
    TextCrossEncoder(model_name=reranker_model, cache_dir=cache_dir)
    print(f"Models cached in {cache_dir}")
