from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Any, Iterable

import chromadb
from chromadb.api.models.Collection import Collection


def _tokenize(text: str) -> list[str]:
    return [t for t in re.split(r"[\s\W]+", text.lower()) if t]


class HashEmbeddingFunction:
    def __init__(self, dim: int = 256) -> None:
        self.dim = dim

    def name(self) -> str:
        return f"hash-embed-{self.dim}"

    def get_config(self) -> dict[str, Any]:
        return {"dim": self.dim}

    @classmethod
    def build_from_config(cls, config: dict[str, Any]) -> "HashEmbeddingFunction":
        dim = int(config.get("dim", 256))
        return cls(dim=dim)

    def embed_documents(self, input: Any) -> list[list[float]]:
        if isinstance(input, str):
            return self([input])
        if isinstance(input, list) or isinstance(input, tuple):
            return self([str(x) for x in input])
        return self([str(input)])

    def embed_query(self, input: Any) -> list[list[float]]:
        return self.embed_documents(input)

    def __call__(self, input: Iterable[str]) -> list[list[float]]:
        out: list[list[float]] = []
        for text in input:
            vec = [0.0] * self.dim
            tokens = _tokenize(text)
            if not tokens:
                out.append(vec)
                continue
            for tok in tokens:
                h = hash(tok)
                idx = abs(h) % self.dim
                sign = -1.0 if (h & 1) else 1.0
                vec[idx] += sign
            norm = math.sqrt(sum(v * v for v in vec)) or 1.0
            out.append([v / norm for v in vec])
        return out


@dataclass(frozen=True)
class RetrievedDoc:
    id: str
    text: str
    metadata: dict[str, Any]
    distance: float


class VectorStores:
    def __init__(self, chroma_dir: str) -> None:
        self._client = chromadb.PersistentClient(path=chroma_dir)
        self._embed = HashEmbeddingFunction()
        self.market = self._get_or_create("market")
        self.course = self._get_or_create("course")

    def _get_or_create(self, name: str) -> Collection:
        return self._client.get_or_create_collection(
            name=name,
            embedding_function=self._embed,
            metadata={"hnsw:space": "cosine"},
        )

    def upsert(
        self,
        collection_name: str,
        documents: list[dict[str, Any]],
    ) -> dict[str, Any]:
        if collection_name not in {"market", "course"}:
            raise ValueError("collection_name must be market or course")
        col = self.market if collection_name == "market" else self.course
        ids: list[str] = []
        texts: list[str] = []
        metas: list[dict[str, Any]] = []
        for d in documents:
            doc_id = str(d.get("id") or "")
            text = str(d.get("text") or "")
            if not doc_id or not text:
                raise ValueError("Each document requires non-empty id and text")
            ids.append(doc_id)
            texts.append(text)
            metas.append(dict(d.get("metadata") or {}))
        col.upsert(ids=ids, documents=texts, metadatas=metas)
        return {"upserted": len(ids)}

    def query(self, collection_name: str, query: str, k: int = 4) -> list[RetrievedDoc]:
        if collection_name not in {"market", "course"}:
            raise ValueError("collection_name must be market or course")
        col = self.market if collection_name == "market" else self.course
        res = col.query(query_texts=[query], n_results=k, include=["documents", "metadatas", "distances"])
        docs: list[RetrievedDoc] = []
        ids = res.get("ids", [[]])[0]
        texts = res.get("documents", [[]])[0]
        metas = res.get("metadatas", [[]])[0]
        dists = res.get("distances", [[]])[0]
        for i in range(len(ids)):
            docs.append(
                RetrievedDoc(
                    id=str(ids[i]),
                    text=str(texts[i]),
                    metadata=dict(metas[i] or {}),
                    distance=float(dists[i]),
                )
            )
        return docs

    def export(self, collection_name: str, limit: int = 200, offset: int = 0) -> dict[str, Any]:
        if collection_name not in {"market", "course"}:
            raise ValueError("collection_name must be market or course")
        if limit <= 0 or limit > 5000:
            raise ValueError("limit must be between 1 and 5000")
        if offset < 0:
            raise ValueError("offset must be >= 0")
        col = self.market if collection_name == "market" else self.course
        res = col.get(include=["documents", "metadatas"], limit=limit, offset=offset)
        ids = res.get("ids") or []
        docs = res.get("documents") or []
        metas = res.get("metadatas") or []
        items: list[dict[str, Any]] = []
        for i in range(len(ids)):
            items.append(
                {
                    "id": str(ids[i]),
                    "text": str(docs[i]),
                    "metadata": dict(metas[i] or {}),
                }
            )
        return {"collection_name": collection_name, "limit": limit, "offset": offset, "items": items}
