"""Chroma access for the single PolicyClash document collection."""
import chromadb

from backend.config import CHROMA_PATH
from backend.providers import embed


class ConfigEmbeddingFunction:
    """Use the configured embedding model through the shared provider helper."""
    def __call__(self, input):
        return embed(list(input))

    @staticmethod
    def name():
        return "configured-openai-embedding"


_client = None


def get_collection(name: str = "documents"):
    """Return the named collection with its configured embedding function."""
    global _client
    if name not in {"documents", "clauses"}:
        raise ValueError("Collection must be 'documents' or 'clauses'")
    if _client is None:
        _client = chromadb.PersistentClient(path=CHROMA_PATH)
    return _client.get_or_create_collection(
        name=name, embedding_function=ConfigEmbeddingFunction()
    )
