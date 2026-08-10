"""Pure unit tests for chunking/hashing — no DB, no network call.

These are the cheapest possible tests: chunk_text and content_hash are plain
string functions, so there's no reason to spin up Postgres or spend an
OpenRouter token to verify them.
"""
from __future__ import annotations

from app.services.embeddings import chunk_text, content_hash, estimate_tokens


def test_content_hash_is_stable():
    assert content_hash("hello world") == content_hash("hello world")


def test_content_hash_ignores_surrounding_whitespace():
    # ingest.py hashes the exact text it will store; stray leading/trailing
    # whitespace shouldn't cause a false "changed" detection and a wasted
    # re-embed (CLAUDE.md RULE 7: cache embeddings).
    assert content_hash("hello world") == content_hash("  hello world  ")


def test_content_hash_changes_with_content():
    assert content_hash("hello world") != content_hash("hello there")


def test_chunk_text_short_text_is_one_chunk():
    text = "A short product description."
    assert chunk_text(text, size=500) == [text]


def test_chunk_text_empty_string_returns_no_chunks():
    assert chunk_text("", size=500) == []


def test_chunk_text_splits_long_text():
    # Long enough to force at least two chunks at a small chunk size.
    text = " ".join(f"Sentence number {i}." for i in range(100))
    chunks = chunk_text(text, size=200, overlap=40)
    assert len(chunks) > 1
    # Every chunk should actually contain text, never an empty fragment.
    assert all(chunk.strip() for chunk in chunks)


def test_chunk_text_overlap_preserves_boundary_content():
    # The single most common RAG bug: a fact that straddles a chunk boundary
    # becomes unretrievable. Overlap should mean the tail of one chunk
    # reappears at the head of the next.
    text = " ".join(f"Word{i}" for i in range(200))
    chunks = chunk_text(text, size=100, overlap=30)
    assert len(chunks) > 1
    tail_of_first = chunks[0][-15:]
    assert any(tail_of_first[:5] in chunk for chunk in chunks[1:])


def test_estimate_tokens_scales_with_length():
    short = estimate_tokens("hi")
    long = estimate_tokens("hi " * 1000)
    assert long > short
    assert short >= 1  # never zero/negative even for tiny input
