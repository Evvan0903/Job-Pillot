from __future__ import annotations

import pandas as pd

from .embeddings import EmbeddingIndex
from .skill_extractor import UserProfile, profile_to_text


def retrieve_candidates(jobs: pd.DataFrame, profile: UserProfile, top_k: int = 100) -> pd.DataFrame:
    index = EmbeddingIndex().fit(jobs)
    return index.search(profile_to_text(profile), top_k=top_k)
