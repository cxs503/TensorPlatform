"""
Duplicate Detector
==================
SimHash/MinHash based duplicate detection for proposals and nodes.

Uses token shingle -> SimHash (threshold 0.72) to detect duplicates.
"""

import hashlib
import math
import re
from dataclasses import dataclass, field
from typing import List, Optional, Tuple


@dataclass
class SimHashResult:
    """Result of SimHash computation."""

    hash_value: int
    signature: str

    def __post_init__(self):
        if not hasattr(self, "signature"):
            self.signature = format(self.hash_value, "064x")


def tokenize(text: str) -> List[str]:
    """Tokenize text into shingles (2-grams)."""
    # Lowercase and extract alphanumeric tokens
    tokens = re.findall(r"\b\w+\b", text.lower())
    # Create 2-grams (shingles)
    shingles = []
    for i in range(len(tokens) - 1):
        shingles.append(f"{tokens[i]} {tokens[i+1]}")
    return shingles if shingles else tokens


def simhash(tokens: List[str], hash_bits: int = 64) -> int:
    """Compute SimHash for a list of tokens."""
    v = [0] * hash_bits
    for token in tokens:
        # Compute hash for token
        h = hashlib.md5(token.encode("utf-8")).hexdigest()
        for i in range(hash_bits):
            # Use different bits of the hash for each dimension
            byte_idx = i // 8
            bit_idx = i % 8
            if byte_idx < len(h) // 2:  # MD5 hex is 32 chars = 16 bytes
                byte_val = int(h[byte_idx*2:byte_idx*2+2], 16)
                if byte_val & (1 << bit_idx):
                    v[i] += 1
                else:
                    v[i] -= 1

    # Compute final hash
    result = 0
    for i in range(hash_bits):
        if v[i] > 0:
            result |= (1 << i)

    return result


def hamming_distance(hash1: int, hash2: int, hash_bits: int = 64) -> int:
    """Compute Hamming distance between two hashes."""
    xor = hash1 ^ hash2
    return bin(xor).count("1")


def similarity(hash1: int, hash2: int, hash_bits: int = 64) -> float:
    """Compute similarity between two hashes (1 - normalized hamming distance)."""
    dist = hamming_distance(hash1, hash2, hash_bits)
    return 1.0 - (dist / hash_bits)


@dataclass
class DuplicateCluster:
    """A cluster of duplicate items."""

    cluster_id: str
    representative: str
    members: List[str] = field(default_factory=list)
    similarity_threshold: float = 0.72

    def to_dict(self) -> dict:
        return {
            "cluster_id": self.cluster_id,
            "representative": self.representative,
            "members": self.members,
            "similarity_threshold": self.similarity_threshold,
        }


class DuplicateDetector:
    """Detect duplicates using SimHash."""

    def __init__(self, threshold: float = 0.72, hash_bits: int = 64):
        self.threshold = threshold
        self.hash_bits = hash_bits
        self.index: List[Tuple[str, int, str]] = []  # (id, hash, text)

    def add(self, item_id: str, text: str):
        """Add an item to the index."""
        tokens = tokenize(text)
        h = simhash(tokens, self.hash_bits)
        self.index.append((item_id, h, text))

    def search(self, text: str, top_k: int = 10) -> List[Tuple[str, float]]:
        """Search for duplicates of a given text."""
        tokens = tokenize(text)
        h = simhash(tokens, self.hash_bits)

        results = []
        for item_id, item_hash, _ in self.index:
            sim = similarity(h, item_hash, self.hash_bits)
            if sim >= self.threshold:
                results.append((item_id, sim))

        results.sort(key=lambda x: x[1], reverse=True)
        return results[:top_k]

    def find_clusters(self) -> List[DuplicateCluster]:
        """Find clusters of duplicates in the index."""
        clusters = []
        visited = set()

        for i, (id1, h1, text1) in enumerate(self.index):
            if id1 in visited:
                continue

            cluster_members = [id1]
            visited.add(id1)

            for j, (id2, h2, text2) in enumerate(self.index):
                if i == j or id2 in visited:
                    continue

                sim = similarity(h1, h2, self.hash_bits)
                if sim >= self.threshold:
                    cluster_members.append(id2)
                    visited.add(id2)

            if len(cluster_members) > 1:
                cluster_id = hashlib.sha256(",".join(sorted(cluster_members)).encode()).hexdigest()[:16]
                clusters.append(DuplicateCluster(
                    cluster_id=cluster_id,
                    representative=cluster_members[0],
                    members=cluster_members,
                    similarity_threshold=self.threshold,
                ))

        return clusters

    def is_duplicate(self, text: str) -> Optional[Tuple[str, float]]:
        """Check if text is a duplicate of any indexed item."""
        results = self.search(text, top_k=1)
        if results:
            return results[0]
        return None
