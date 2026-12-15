"""Vector embeddings for semantic skill matching (optional enhancement)."""

from typing import List


class EmbeddingService:
    """Compute and compare embeddings for semantic skill similarity."""

    def __init__(self, model_name: str = "text-embedding-3-small"):
        self.model_name = model_name

    async def embed_texts(self, texts: List[str]) -> List[List[float]]:
        # Wire to OpenAI / sentence-transformers when API keys are set
        raise NotImplementedError("Configure OPENAI_API_KEY to enable embeddings")

    def cosine_similarity(self, a: List[float], b: List[float]) -> float:
        import numpy as np

        va, vb = np.array(a), np.array(b)
        denom = np.linalg.norm(va) * np.linalg.norm(vb)
        if denom == 0:
            return 0.0
        return float(np.dot(va, vb) / denom)
