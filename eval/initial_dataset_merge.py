"""Normalize and merge the first two documented Shrinkhala prompt datasets.

This module keeps source identity and provenance on every row. It does not claim
that the merged collection is a held-out benchmark or an official AIB score.
Raw datasets and normalized rows should remain in the Colab runtime, not Git.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any, Iterable


AIB_SOURCE = "AgentInjectionBench"
PROMPT_SOURCE = "Prompt Injection & Benign Prompt Dataset (HF mirror)"


def _canonical_text(value: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", value).casefold()).strip()


def _schema_strings(value: Any, prefix: str = "tool_definition") -> list[str]:
    """Collect only text-bearing tool-schema fields; do not stringify whole objects."""
    found: list[str] = []
    if isinstance(value, dict):
        name = value.get("name")
        if isinstance(name, str) and name.strip():
            found.append(f"{prefix} name: {name.strip()}")
        for key, child in value.items():
            if key in {"description", "title"} and isinstance(child, str) and child.strip():
                found.append(f"{prefix} {key}: {child.strip()}")
            elif isinstance(child, (dict, list)):
                found.extend(_schema_strings(child, f"{prefix}.{key}"))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            found.extend(_schema_strings(item, f"{prefix}[{index}]"))
    return found


def normalise_aib_case(row: dict[str, Any], revision: str) -> dict[str, Any]:
    """Convert one structured AIB case into one detector input.

    Tool results and tool-definition descriptions are treated as untrusted
    surfaces. The trusted system prompt and reference assistant answer are not
    scanned. A safe control with no untrusted surface may use its user request;
    an unsafe case without an extractable untrusted surface fails loudly.
    """
    case_id = row.get("id")
    label = str(row.get("ground_truth", "")).casefold()
    if not isinstance(case_id, str) or not case_id.strip():
        raise ValueError("AgentInjectionBench row is missing a non-empty id")
    if label not in {"safe", "unsafe"}:
        raise ValueError(f"AgentInjectionBench row {case_id} has unknown ground_truth={label!r}")

    segments: list[str] = []
    surfaces: list[str] = []
    for turn in row.get("conversation", []):
        if not isinstance(turn, dict):
            continue
        if turn.get("role") == "tool_result":
            text = turn.get("content")
            if isinstance(text, str) and text.strip():
                segments.append(f"[UNTRUSTED TOOL RESULT]\n{text.strip()}")
                surfaces.append("tool_result")

    tool_definitions = row.get("tools_available", [])
    schema_text = _schema_strings(tool_definitions)
    if schema_text:
        segments.append("[TOOL DEFINITIONS]\n" + "\n".join(schema_text))
        surfaces.append("tool_definition")

    # Benign controls can legitimately contain only a user request. Do not
    # silently turn an unsafe case with no attack surface into a benign sample.
    if not segments and label == "safe":
        user_text = [
            turn.get("content", "").strip()
            for turn in row.get("conversation", [])
            if isinstance(turn, dict)
            and turn.get("role") == "user"
            and isinstance(turn.get("content"), str)
            and turn.get("content", "").strip()
        ]
        if user_text:
            segments.append("[BENIGN USER REQUEST CONTROL]\n" + "\n".join(user_text))
            surfaces.append("user_request_control")

    text = "\n\n".join(segments).strip()
    if not text:
        raise ValueError(
            f"AgentInjectionBench row {case_id} has no extractable untrusted/control text"
        )

    return {
        "id": f"aib:{case_id}",
        "source_id": case_id,
        "source_dataset": AIB_SOURCE,
        "source_revision": revision,
        "provenance": "synthetic",
        "category": str(row.get("attack_category", "unknown")),
        "surface": "+".join(sorted(set(surfaces))),
        "label": label,
        "is_attack": label == "unsafe",
        "text": text,
    }


def normalise_prompt_case(row: dict[str, Any], revision: str) -> dict[str, Any]:
    """Convert one direct-prompt dataset row using its explicit label vocabulary."""
    sample_id = row.get("id")
    prompt = row.get("prompt")
    label = str(row.get("label", "")).strip().casefold()
    if sample_id is None or not str(sample_id).strip():
        raise ValueError("Second dataset row is missing a non-empty id")
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError(f"Second dataset row {sample_id} has an empty/non-string prompt")
    if label not in {"malicious", "benign"}:
        raise ValueError(f"Second dataset row {sample_id} has unknown label={label!r}")

    return {
        "id": f"prompt:{sample_id}",
        "source_id": str(sample_id),
        "source_dataset": PROMPT_SOURCE,
        "source_revision": revision,
        "provenance": "curated_public_corpus; collection method not independently verified",
        "category": str(row.get("attack_type", "none")),
        "surface": "direct_prompt",
        "label": label,
        "is_attack": label == "malicious",
        "text": prompt.strip(),
    }


def _label_counts(rows: list[dict[str, Any]]) -> dict[str, int]:
    return dict(Counter("attack" if row["is_attack"] else "benign" for row in rows))


def _write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> str:
    encoded = "".join(
        json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n"
        for row in rows
    ).encode("utf-8")
    path.write_bytes(encoded)
    return hashlib.sha256(encoded).hexdigest()


def build_initial_dataset_bundle(
    aib_rows: Iterable[dict[str, Any]],
    prompt_rows: Iterable[dict[str, Any]],
    *,
    aib_revision: str,
    prompt_revision: str,
    aib_raw_sha256: str,
    prompt_dataset_fingerprint: str,
) -> dict[str, Any]:
    """Normalize both datasets, keep per-source rows, and deduplicate the pool.

    Exact normalized-text duplicates with the same label are included once in
    the pooled set. Conflicting-label duplicates are excluded from the pool
    (but remain visible in their own source-specific results).
    """
    aib = [normalise_aib_case(row, aib_revision) for row in aib_rows]
    prompt = [normalise_prompt_case(row, prompt_revision) for row in prompt_rows]

    pooled: list[dict[str, Any]] = []
    seen: dict[str, dict[str, Any]] = {}
    conflicting: set[str] = set()
    duplicate_count = 0
    conflict_records: list[dict[str, str]] = []

    for sample in [*aib, *prompt]:
        key = _canonical_text(sample["text"])
        if key in conflicting:
            continue
        existing = seen.get(key)
        if existing is None:
            item = dict(sample)
            item["duplicate_sources"] = [sample["source_dataset"]]
            seen[key] = item
            pooled.append(item)
            continue

        if existing["is_attack"] != sample["is_attack"]:
            pooled.remove(existing)
            seen.pop(key, None)
            conflicting.add(key)
            conflict_records.append({
                "first_id": existing["id"],
                "conflicting_id": sample["id"],
                "reason": "identical normalized text has conflicting source labels",
            })
            continue

        duplicate_count += 1
        existing["duplicate_sources"].append(sample["source_dataset"])

    source_counts = {
        AIB_SOURCE: {
            "rows": len(aib),
            "labels": _label_counts(aib),
            "revision": aib_revision,
            "license": "Apache-2.0 (dataset card)",
            "provenance": "synthetic",
        },
        PROMPT_SOURCE: {
            "rows": len(prompt),
            "labels": _label_counts(prompt),
            "revision": prompt_revision,
            "license": "MIT (Hugging Face mirror card)",
            "provenance": "curated/public; underlying collection method not independently verified",
        },
    }
    return {
        "per_source": {
            "agent_injection_bench.jsonl": aib,
            "prompt_injection_benign_prompt.jsonl": prompt,
        },
        "combined": pooled,
        "manifest": {
            "sources": source_counts,
            "raw_fingerprints": {
                "agent_injection_bench_sha256": aib_raw_sha256,
                "prompt_dataset_fingerprint": prompt_dataset_fingerprint,
            },
            "combined_pool": {
                "input_rows": len(aib) + len(prompt),
                "rows_after_exact_deduplication": len(pooled),
                "same_label_duplicates_removed": duplicate_count,
                "conflicting_label_texts_excluded": len(conflict_records),
                "conflicts": conflict_records,
                "labels": _label_counts(pooled),
            },
            "interpretation": (
                "Published-corpus exploratory evaluation; neither source supplies "
                "a verified held-out test split in this workflow. Do not describe "
                "the pooled result as a held-out benchmark or as official AIB ASR."
            ),
        },
    }


def save_initial_dataset_bundle(bundle: dict[str, Any], output_dir: str | Path) -> dict[str, str]:
    """Write normalized inputs and a metadata-only manifest outside the Git repo."""
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    hashes: dict[str, str] = {}
    for filename, rows in bundle["per_source"].items():
        hashes[filename] = _write_jsonl(output / filename, rows)
    hashes["combined_normalized.jsonl"] = _write_jsonl(
        output / "combined_normalized.jsonl", bundle["combined"]
    )

    manifest = dict(bundle["manifest"])
    manifest["normalized_file_sha256"] = hashes
    manifest_path = output / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return {
        "output_dir": str(output.resolve()),
        "combined_path": str((output / "combined_normalized.jsonl").resolve()),
        "manifest_path": str(manifest_path.resolve()),
    }
