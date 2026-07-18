from __future__ import annotations

import hashlib
import os
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.neighbors import NearestNeighbors

from .utils import DATA_DIR


def job_texts(jobs: pd.DataFrame) -> list[str]:
    return (
        jobs["title"].fillna("")
        + " "
        + jobs["company"].fillna("")
        + " "
        + jobs["skills"].fillna("")
        + " "
        + jobs["description"].fillna("")
    ).tolist()


class EmbeddingIndex:
    def __init__(self, use_sentence_transformers: bool | None = None):
        if use_sentence_transformers is None:
            use_sentence_transformers = os.getenv("JOBPILOT_USE_SENTENCE_TRANSFORMERS", "0") == "1"
        self.use_st = bool(use_sentence_transformers)
        self.model = None
        self.vectorizer = None
        self.job_vectors = None
        self.jobs = None

    def fit(self, jobs: pd.DataFrame) -> "EmbeddingIndex":
        self.jobs = jobs.reset_index(drop=True)
        texts = job_texts(self.jobs)
        if self.use_st:
            try:
                from sentence_transformers import SentenceTransformer

                self.model = SentenceTransformer("all-MiniLM-L6-v2")
                self.job_vectors = self.model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
                return self
            except Exception:
                self.use_st = False
        self.vectorizer = TfidfVectorizer(stop_words="english", max_features=5000, ngram_range=(1, 2))
        self.job_vectors = self.vectorizer.fit_transform(texts)
        return self

    def encode_query(self, text: str):
        if self.use_st and self.model is not None:
            return self.model.encode([text], normalize_embeddings=True, show_progress_bar=False)
        return self.vectorizer.transform([text])

    def search(self, profile_text: str, top_k: int = 100) -> pd.DataFrame:
        query = self.encode_query(profile_text)
        n = min(top_k, len(self.jobs))
        if n == 0:
            return self.jobs.copy()
        if self.use_st:
            nn = NearestNeighbors(n_neighbors=n, metric="cosine")
            nn.fit(self.job_vectors)
            distances, indices = nn.kneighbors(query)
            scores = 1 - distances[0]
            idx = indices[0]
        else:
            sims = cosine_similarity(query, self.job_vectors).ravel()
            idx = np.argsort(-sims)[:n]
            scores = sims[idx]
        out = self.jobs.iloc[idx].copy().reset_index(drop=True)
        out["similarity_score"] = scores
        return out


def cache_key(jobs: pd.DataFrame) -> Path:
    signature = hashlib.sha256("|".join(jobs["job_hash"].fillna("").astype(str)).encode()).hexdigest()[:12]
    return DATA_DIR / f"embedding_cache_{signature}.pkl"
