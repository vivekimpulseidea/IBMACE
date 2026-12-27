"""
scripts/extract_patterns.py
----------------------------
One-time, offline tool: mines a real IBM ACE / IIB project tree for complete
ESQL compute modules and small XSD schemas, sanitizes them with the same
redaction rules Layer 1 applies to user input, deduplicates near-identical
boilerplate, and writes a curated pattern library to
src/layer5_generators/patterns/real_patterns.json.

This script is NOT part of the runtime pipeline and has no dependency on
any external project path once it has been run once. seed_demo_patterns()
only reads the JSON file this script produces.

Usage:
  python scripts/extract_patterns.py --source "D:\\path\\to\\ace\\project" [--max-per-app 6] [--max-total 60]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from src.layer1_input.redaction import REDACTION_RULES  # noqa: E402

OUTPUT_PATH = REPO_ROOT / "src" / "layer5_generators" / "patterns" / "real_patterns.json"

SKIP_DIR_NAMES = {"acesecret", ".git", ".metadata", "__pycache__"}

MAX_DOC_CHARS = 6000
MAX_XSD_LINES = 300  # excludes large shared type libraries (xsd:include targets)

ESQL_MODULE_RE = re.compile(
    r"CREATE\s+\w+\s+MODULE\s+\w+.*?END\s+MODULE\s*;",
    re.IGNORECASE | re.DOTALL,
)

# Extra, stricter check on top of REDACTION_RULES: flags (does not silently
# redact) any quoted literal assigned to a variable whose name suggests a
# real secret, e.g. DECLARE pwd CHARACTER 'hunter2'. In this corpus every
# password/secret reference turned out to be a field name or an
# environment-variable lookup, never a literal -- this is a safety net,
# not an expected hit.
SUSPECT_LITERAL_RE = re.compile(
    r"\b(?:password|passwd|pwd|secret|api[_-]?key|token)\w*\s*(?:CHARACTER)?\s*[:=]?\s*'([^']{4,})'",
    re.IGNORECASE,
)
SUSPECT_ALLOW_VALUES = {"", "true", "false"}

# XML comments in these XSDs are exclusively editor/tool metadata (e.g.
# "<!-- edited with XMLSpy v2008 by <real-username> (<team>) -->") -- never
# load-bearing schema content -- so they're stripped outright rather than
# pattern-matched for names, which would be a losing game of whack-a-mole.
XML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)


@dataclass
class Candidate:
    kind: str  # "esql_pattern" | "schema_pattern"
    source_app: str
    source_file: str
    text: str
    flagged: Optional[str] = None


def iter_source_files(source_root: Path) -> Iterable[Path]:
    for path in source_root.rglob("*"):
        if path.suffix.lower() not in (".esql", ".xsd"):
            continue
        if any(part in SKIP_DIR_NAMES for part in path.parts):
            continue
        yield path


def extract_esql_module(text: str) -> Optional[str]:
    match = ESQL_MODULE_RE.search(text)
    return match.group(0).strip() if match else None


def redact(text: str) -> str:
    redacted = text
    for pattern, replacement in REDACTION_RULES:
        redacted = re.sub(pattern, replacement, redacted, flags=re.IGNORECASE)
    return redacted


def find_suspect_literal(text: str) -> Optional[str]:
    for match in SUSPECT_LITERAL_RE.finditer(text):
        value = match.group(1)
        if value.lower() not in SUSPECT_ALLOW_VALUES:
            return match.group(0)
    return None


def source_app_for(path: Path, source_root: Path) -> str:
    rel = path.relative_to(source_root)
    return rel.parts[0] if rel.parts else "root"


def normalize_for_dedup(text: str) -> str:
    normalized = re.sub(r"\b\w*MsgFlow\w*\b", "FLOW", text)
    normalized = re.sub(r"\s+", " ", normalized).strip().lower()
    return normalized


def collect_candidates(source_root: Path) -> tuple[list[Candidate], list[Candidate]]:
    candidates: list[Candidate] = []
    flagged: list[Candidate] = []

    for path in iter_source_files(source_root):
        source_app = source_app_for(path, source_root)
        rel_file = str(path.relative_to(source_root)).replace("\\", "/")
        raw = path.read_text(encoding="utf-8", errors="ignore")

        if path.suffix.lower() == ".esql":
            module_text = extract_esql_module(raw)
            if module_text is None:
                continue
            kind = "esql_pattern"
            body = module_text
        else:
            if raw.count("\n") > MAX_XSD_LINES:
                continue
            kind = "schema_pattern"
            body = XML_COMMENT_RE.sub("", raw).strip()

        if not body or len(body) > MAX_DOC_CHARS:
            continue

        cleaned = redact(body)
        candidate = Candidate(kind=kind, source_app=source_app, source_file=rel_file, text=cleaned)

        suspect = find_suspect_literal(cleaned)
        if suspect:
            candidate.flagged = suspect
            flagged.append(candidate)
            continue

        candidates.append(candidate)

    return candidates, flagged


def dedupe(candidates: list[Candidate]) -> list[Candidate]:
    seen: set[str] = set()
    deduped: list[Candidate] = []
    for candidate in candidates:
        key = hashlib.sha256(normalize_for_dedup(candidate.text).encode("utf-8")).hexdigest()
        if key in seen:
            continue
        seen.add(key)
        deduped.append(candidate)
    return deduped


def curate_one_kind(candidates: list[Candidate], max_per_app: int, target: int) -> list[Candidate]:
    """Round-robins across source apps *within one kind* so a kind that lives in
    only a couple of folders (e.g. schema_pattern in SchemaLibrary/IFX_APILib)
    isn't starved by kind-agnostic per-app balancing."""
    by_app: dict[str, list[Candidate]] = {}
    for candidate in candidates:
        by_app.setdefault(candidate.source_app, []).append(candidate)

    selected: list[Candidate] = []
    per_app_count: dict[str, int] = {app: 0 for app in by_app}
    apps_cycle = list(by_app.keys())
    remaining = {app: list(items) for app, items in by_app.items()}
    idx = 0
    stall_limit = len(apps_cycle) * (max_per_app + 1) if apps_cycle else 0

    while len(selected) < target and any(remaining.values()) and idx < stall_limit:
        app = apps_cycle[idx % len(apps_cycle)]
        idx += 1
        if remaining[app] and per_app_count[app] < max_per_app:
            selected.append(remaining[app].pop(0))
            per_app_count[app] += 1

    return selected


def curate(
    candidates: list[Candidate],
    max_per_app_esql: int,
    max_per_app_schema: int,
    max_total: int,
) -> list[Candidate]:
    esql = [c for c in candidates if c.kind == "esql_pattern"]
    xsd = [c for c in candidates if c.kind == "schema_pattern"]

    # Split the total budget evenly between kinds so retrieval has a real
    # pool for both esql_pattern and schema_pattern queries, regardless of
    # how lopsided the raw source corpus is. ESQL genuinely spans ~20 app
    # folders, so a low per-app cap gives real diversity there; almost all
    # XSD in this project legitimately lives in one shared SchemaLibrary
    # folder, so that kind needs a much higher per-app cap or it starves.
    target_each = max_total // 2
    selected_xsd = curate_one_kind(xsd, max_per_app_schema, target_each)
    # Anything the smaller kind couldn't fill rolls over to the other kind.
    leftover = target_each - len(selected_xsd)
    selected_esql = curate_one_kind(esql, max_per_app_esql, target_each + leftover)

    return selected_esql + selected_xsd


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, help="Path to the source ACE/IIB project tree")
    parser.add_argument("--max-per-app", type=int, default=6, help="Per-app cap for esql_pattern")
    parser.add_argument("--max-per-app-schema", type=int, default=30, help="Per-app cap for schema_pattern")
    parser.add_argument("--max-total", type=int, default=60)
    args = parser.parse_args()

    source_root = Path(args.source).resolve()
    if not source_root.is_dir():
        raise SystemExit(f"Source path does not exist: {source_root}")

    candidates, flagged = collect_candidates(source_root)
    print(f"Extracted {len(candidates)} clean candidates, {len(flagged)} flagged for manual review.")

    for c in flagged:
        print(f"  FLAGGED [{c.source_file}]: {c.flagged}")

    deduped = dedupe(candidates)
    print(f"After dedup: {len(deduped)} candidates ({len(candidates) - len(deduped)} near-duplicates dropped).")

    curated = curate(deduped, args.max_per_app, args.max_per_app_schema, args.max_total)
    esql_count = sum(1 for c in curated if c.kind == "esql_pattern")
    xsd_count = sum(1 for c in curated if c.kind == "schema_pattern")
    print(f"Curated: {len(curated)} total ({esql_count} esql_pattern, {xsd_count} schema_pattern).")

    docs = [
        {
            "id": i + 1,
            "kind": c.kind,
            "source_app": c.source_app,
            "source_file": c.source_file,
            "text": c.text,
        }
        for i, c in enumerate(curated)
    ]

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(docs, indent=2), encoding="utf-8")
    print(f"Wrote {len(docs)} patterns to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
