"""Identifier helpers.

Ids derived from inputs are deterministic so replay runs produce identical reports.
Only run ids (and timestamps) differ between runs.
"""

import hashlib
import secrets
from datetime import UTC, datetime


def sha16(*parts: str) -> str:
    """First 16 hex chars of sha256 over the parts joined by a unit separator."""
    return hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()[:16]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def doc_id_from_sha256(sha256_hex: str) -> str:
    return f"doc_{sha256_hex[:16]}"


def stable_id(prefix: str, *parts: str) -> str:
    """e.g. stable_id('rpt', reqset_id, doc_id) -> 'rpt_3f2a...'"""
    return f"{prefix}_{sha16(*parts)}"


def req_id(spec_section: str, paragraph_id: str, n: int) -> str:
    """'26 23 00', '2.2.1', 3 -> '262300/2.2.1#3'"""
    return f"{spec_section.replace(' ', '')}/{paragraph_id}#{n}"


def run_id() -> str:
    return f"run_{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}_{secrets.token_hex(3)}"
