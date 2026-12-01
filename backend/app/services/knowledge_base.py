import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import List

from app.schemas.routing import RetrievedDocument

_TOKEN_PATTERN = re.compile(r"[a-z0-9]{2,}")


@dataclass(frozen=True)
class KnowledgeDocument:
    id: str
    title: str
    content: str


DEFAULT_KNOWLEDGE_BASE: List[KnowledgeDocument] = [
    KnowledgeDocument(
        id="nr-arch-01",
        title="NeuroRoute Architecture Overview",
        content=(
            "NeuroRoute is an AI inference routing platform that classifies incoming queries "
            "by complexity (EASY, MEDIUM, HARD) and dispatches them to specialized execution "
            "routes: Lightweight for simple lookups, Retrieval for grounded synthesis, and "
            "Advanced Reasoning for deep multi-constraint problems."
        ),
    ),
    KnowledgeDocument(
        id="nr-rag-02",
        title="Retrieval-Augmented Generation (RAG) Best Practices",
        content=(
            "Retrieval-Augmented Generation grounds language model responses in external "
            "documents. Effective RAG pipelines tokenize queries, score candidate chunks "
            "using lexical or vector similarity, inject top-k context, and instruct the "
            "model to cite or adhere to retrieved facts."
        ),
    ),
    KnowledgeDocument(
        id="nr-dist-03",
        title="Distributed Systems & Active-Active Replication",
        content=(
            "Multi-region active-active databases balance availability and consistency. "
            "Conflict resolution strategies include Last-Write-Wins (LWW), CRDTs, and "
            "consensus protocols like Raft or Paxos, while bounded staleness limits "
            "replication lag across regions."
        ),
    ),
    KnowledgeDocument(
        id="nr-perf-04",
        title="LLM Latency, Throughput, and Token Optimization",
        content=(
            "Inference latency depends on time-to-first-token (TTFT) and inter-token "
            "latency. Routing simple queries to smaller flash-lite models reduces cost "
            "and latency, whereas reserving larger models for complex reasoning preserves "
            "answer quality."
        ),
    ),
    KnowledgeDocument(
        id="nr-py-05",
        title="Python Asyncio & FastAPI Concurrency",
        content=(
            "FastAPI uses ASGI and Starlette to handle concurrent HTTP requests. "
            "CPU-bound or blocking I/O operations should be isolated or run in threadpools "
            "so the event loop remains responsive."
        ),
    ),
]


def _tokenize(text: str) -> List[str]:
    return _TOKEN_PATTERN.findall(text.lower())


class LocalKnowledgeBase:
    """In-memory TF-IDF lexical retriever over local technical documents."""

    def __init__(self, documents: List[KnowledgeDocument] | None = None) -> None:
        self._documents = documents if documents is not None else DEFAULT_KNOWLEDGE_BASE
        self._doc_tokens = [_tokenize(f"{d.title} {d.content}") for d in self._documents]
        self._idf = self._compute_idf()

    def _compute_idf(self) -> dict[str, float]:
        num_docs = len(self._documents)
        if num_docs == 0:
            return {}
        df: Counter[str] = Counter()
        for tokens in self._doc_tokens:
            df.update(set(tokens))
        return {
            term: math.log((num_docs + 1) / (freq + 1)) + 1.0
            for term, freq in df.items()
        }

    def search(
        self, query: str, top_k: int = 3, min_score: float = 0.05
    ) -> List[RetrievedDocument]:
        """Retrieve top-k relevant documents using TF-IDF cosine-like scoring."""
        query_tokens = _tokenize(query)
        if not query_tokens or not self._documents:
            return []

        query_tf = Counter(query_tokens)
        scored: List[RetrievedDocument] = []

        for doc, doc_tokens in zip(self._documents, self._doc_tokens):
            if not doc_tokens:
                continue
            doc_tf = Counter(doc_tokens)
            doc_len = len(doc_tokens)
            score = 0.0
            for term, q_count in query_tf.items():
                if term in doc_tf:
                    tf = doc_tf[term] / doc_len
                    score += tf * self._idf.get(term, 1.0) * q_count

            if score >= min_score:
                scored.append(
                    RetrievedDocument(
                        id=doc.id,
                        title=doc.title,
                        score=round(score, 4),
                        snippet=doc.content,
                    )
                )

        scored.sort(key=lambda item: item.score, reverse=True)
        return scored[:top_k]
