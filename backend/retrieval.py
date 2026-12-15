"""Distance-filtered retrieval and grounded question answering."""
from typing import Optional

from pydantic import BaseModel, Field

from backend.config import DISTANCE_THRESHOLD, RETRIEVAL_K
from backend.prompts import SYSTEM_PROMPT
from backend.providers import ask
from backend.store import get_collection


class Hit(BaseModel):
    text: str
    source: str
    page: int
    doc_type: str
    distance: float


class Citation(BaseModel):
    file: str
    page: int


class Answer(BaseModel):
    answer: str
    citations: list[Citation] = Field(default_factory=list)
    found: bool


def retrieve(question: str, k: int = RETRIEVAL_K,
             doc_types: Optional[list[str]] = None,
             source: Optional[str] = None) -> list[Hit]:
    """Query Chroma; returned distances are distances (lower is closer)."""
    filters = []
    if doc_types:
        filters.append({"doc_type": {"$in": doc_types}})
    if source:
        filters.append({"source": source})
    where = filters[0] if len(filters) == 1 else ({"$and": filters} if filters else None)
    result = get_collection("documents").query(
        query_texts=[question], n_results=k, where=where,
        include=["documents", "metadatas", "distances"],
    )
    hits = []
    for text, meta, distance in zip(result["documents"][0], result["metadatas"][0], result["distances"][0]):
        hits.append(Hit(text=text, source=meta["source"], page=meta["page"],
                        doc_type=meta["doc_type"], distance=distance))
    return hits


def answer(question: str, k: int = RETRIEVAL_K,
           doc_types: Optional[list[str]] = None,
           source: Optional[str] = None, provider: str = "groq") -> Answer:
    hits = retrieve(question, k, doc_types, source)
    hits = [hit for hit in hits if hit.distance < DISTANCE_THRESHOLD]
    if not hits:
        return Answer(answer="I couldn't find that in the documents.", found=False)
    context = "\n\n".join(
        f'<document file="{hit.source}" page="{hit.page}">{hit.text}</document>'
        for hit in hits
    )
    response = ask(provider, f"<context>\n{context}\n</context>\nQuestion: {question}",
                   system=SYSTEM_PROMPT, temperature=0)
    citations = list({(hit.source, hit.page) for hit in hits})
    return Answer(answer=response, found=True,
                  citations=[Citation(file=file, page=page) for file, page in citations])
