from __future__ import annotations

import json
import re

from src.layer1_input.redaction import REDACTION_RULES
from src.layer5_generators.vector_db import PATTERNS_PATH

VALID_KINDS = {"esql_pattern", "schema_pattern"}


def _load_docs():
    return json.loads(PATTERNS_PATH.read_text(encoding="utf-8"))


def test_pattern_file_exists_and_parses():
    docs = _load_docs()
    assert len(docs) > 0


def test_pattern_docs_have_required_fields():
    docs = _load_docs()
    for doc in docs:
        assert doc["id"]
        assert doc["kind"] in VALID_KINDS
        assert doc["text"].strip()
        assert doc["source_app"]
        assert doc["source_file"]


def test_pattern_ids_are_unique():
    docs = _load_docs()
    ids = [doc["id"] for doc in docs]
    assert len(ids) == len(set(ids))


def test_both_kinds_represented():
    docs = _load_docs()
    kinds = {doc["kind"] for doc in docs}
    assert kinds == VALID_KINDS


def test_esql_patterns_look_like_complete_modules():
    docs = _load_docs()
    for doc in docs:
        if doc["kind"] == "esql_pattern":
            assert "MODULE" in doc["text"]
            assert "END MODULE" in doc["text"]


def test_schema_patterns_look_like_xsd():
    docs = _load_docs()
    for doc in docs:
        if doc["kind"] == "schema_pattern":
            assert any(
                token in doc["text"] for token in ("xsd:schema", "xs:schema", "xsd:element", "xs:element")
            )


def test_schema_patterns_have_no_editor_comments():
    docs = _load_docs()
    for doc in docs:
        if doc["kind"] == "schema_pattern":
            assert "<!--" not in doc["text"], (
                f"Unstripped XML comment (possible editor/author metadata) in {doc['source_file']}"
            )


def test_no_residual_pii_in_patterns():
    docs = _load_docs()
    for doc in docs:
        for pattern, _replacement in REDACTION_RULES:
            assert not re.search(pattern, doc["text"], flags=re.IGNORECASE), (
                f"Pattern {pattern!r} matched in {doc['source_file']}"
            )
