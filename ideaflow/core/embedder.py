"""Lazy-loading wrapper around sentence-transformers for generating embeddings."""

from sentence_transformers import SentenceTransformer


class Embedder:
    """Lazy-loading embedder using sentence-transformers."""

    MODEL_NAME = "all-MiniLM-L6-v2"
    DIMENSIONS = 384

    def __init__(self):
        """Initialize the embedder with lazy loading."""
        self._model = None

    def _load(self):
        """Load the sentence-transformers model if not already loaded."""
        if self._model is None:
            self._model = SentenceTransformer(self.MODEL_NAME)

    def embed(self, text: str) -> list[float]:
        """
        Generate a normalized embedding vector for the given text.

        Args:
            text: The text to embed.

        Returns:
            A list of 384 float values representing the normalized embedding.
        """
        self._load()
        # encode returns numpy array, normalize it, and convert to list
        embedding = self._model.encode(text, normalize_embeddings=True)
        return embedding.tolist()
