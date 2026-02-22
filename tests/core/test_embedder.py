"""Tests for the Embedder class."""

import numpy as np
import pytest

from ideaflow.core.embedder import Embedder


def test_embed_returns_384_floats():
    """Test that embed returns a list of 384 floats."""
    embedder = Embedder()
    result = embedder.embed("Hello world")

    assert isinstance(result, list)
    assert len(result) == 384
    assert all(isinstance(x, float) for x in result)


def test_embed_different_texts_differ():
    """Test that different texts produce different embeddings."""
    embedder = Embedder()

    vec1 = embedder.embed("The cat sat on the mat")
    vec2 = embedder.embed("Quantum physics is fascinating")

    assert vec1 != vec2


def test_embed_similar_texts_close():
    """Test that similar texts have high cosine similarity."""
    embedder = Embedder()

    vec1 = embedder.embed("I love programming")
    vec2 = embedder.embed("I enjoy coding")
    vec3 = embedder.embed("The weather is nice today")

    # Convert to numpy arrays for cosine similarity calculation
    v1 = np.array(vec1)
    v2 = np.array(vec2)
    v3 = np.array(vec3)

    # Cosine similarity (vectors are already normalized)
    sim_12 = np.dot(v1, v2)
    sim_13 = np.dot(v1, v3)

    # Similar texts should have higher similarity than unrelated texts
    assert sim_12 > sim_13
    assert sim_12 > 0.5  # Similar texts should have decent similarity
