"""
rag.py - Step 3: RAG (Retrieval-Augmented Generation), starter version.

No API key, no cost, no heavy downloads.
Retrieval here uses TF-IDF written in pure Python (keyword matching
with word-importance weighting). It is clearly a STARTER retriever.

Upgrade path (later step, same interface):
  TF-IDF here  ->  embeddings (OpenAI / sentence-transformers)
               ->  vector store (Chroma / pgvector)
               ->  LLM writes the final answer from retrieved chunks
The graph does not change when you upgrade - only this file does.

Pipeline:  load text -> chunk -> index (TF-IDF) -> retrieve top chunks
"""
import math
import os
import re
from collections import Counter

STOPWORDS = {
    "a", "an", "the", "is", "are", "do", "does", "you", "your", "i", "me",
    "my", "we", "what", "when", "where", "how", "much", "many", "can",
    "could", "please", "for", "of", "to", "in", "on", "at", "and", "or",
    "it", "this", "that", "have", "has", "will", "would", "there", "any",
}

# Small synonym map so natural questions match document words.
SYNONYMS = {
    "price": "costs", "cost": "costs", "charge": "costs", "charges": "costs",
    "fees": "costs", "fee": "costs", "open": "hours", "timing": "hours",
    "timings": "hours", "sunday": "sunday", "park": "parking",
    "car": "parking", "child": "kids", "children": "kids", "kid": "kids",
    "clean": "cleaning", "whiten": "whitening", "brighten": "whitening",
}


def tokenize(text: str) -> list:
    words = re.findall(r"[a-z0-9]+", text.lower())
    out = []
    for w in words:
        if w in STOPWORDS:
            continue
        out.append(SYNONYMS.get(w, w))
    return out


def load_knowledge(path: str) -> str:
    """Load a .txt knowledge file. (PDF support: see README upgrade note.)"""
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def chunk_text(text: str, max_words: int = 60) -> list:
    """Split into chunks by paragraph; merge small paragraphs.
    Each chunk keeps its heading line so answers stay readable."""
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    # Drop a short document title line (no facts in it).
    if paragraphs and len(paragraphs[0].split()) < 10 and "." not in paragraphs[0]:
        paragraphs = paragraphs[1:]
    chunks, current = [], ""
    for para in paragraphs:
        if len((current + " " + para).split()) <= max_words:
            current = (current + "\n" + para).strip()
        else:
            if current:
                chunks.append(current)
            current = para
    if current:
        chunks.append(current)
    return chunks


class TfidfIndex:
    """Tiny TF-IDF index: chunk -> vector, question -> cosine similarity."""

    def __init__(self, chunks: list):
        self.chunks = chunks
        self.chunk_tokens = [tokenize(c) for c in chunks]
        n = len(chunks)
        df = Counter()
        for tokens in self.chunk_tokens:
            df.update(set(tokens))
        self.idf = {w: math.log((n + 1) / (c + 1)) + 1 for w, c in df.items()}
        self.vectors = [self._vectorize(t) for t in self.chunk_tokens]

    def _vectorize(self, tokens: list) -> dict:
        tf = Counter(tokens)
        vec = {w: (1 + math.log(c)) * self.idf.get(w, 1.0)
               for w, c in tf.items()}
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        return {w: v / norm for w, v in vec.items()}

    def retrieve(self, question: str, top_k: int = 2) -> list:
        """Return [(score, chunk), ...] best first."""
        qvec = self._vectorize(tokenize(question))
        scored = []
        for chunk, vec in zip(self.chunks, self.vectors):
            score = sum(qvec.get(w, 0.0) * v for w, v in vec.items())
            scored.append((score, chunk))
        scored.sort(key=lambda x: x[0], reverse=True)
        return scored[:top_k]


def build_index(knowledge_path: str = None) -> TfidfIndex:
    if knowledge_path is None:
        here = os.path.dirname(os.path.abspath(__file__))
        knowledge_path = os.path.join(here, "knowledge", "clinic_knowledge.txt")
    text = load_knowledge(knowledge_path)
    chunks = chunk_text(text)
    return TfidfIndex(chunks)


def answer_from_chunks(question: str, results: list, min_score: float = 0.25):
    """Extractive grounded answer: reply ONLY with retrieved document text.
    Returns (answer, confidence). If nothing relevant, answer is None -
    the graph then routes to a human instead of guessing."""
    if not results or results[0][0] < min_score:
        return None, round(results[0][0], 2) if results else 0.0
    score, chunk = results[0]
    # Drop the heading line, keep the facts.
    lines = [ln.strip() for ln in chunk.splitlines() if ln.strip()]
    body = " ".join(lines[1:]) if len(lines) > 1 else lines[0]
    return body, round(score, 2)
