"""Normalize the first two documented Shrinkhala prompt datasets.

Every source row is preserved in the combined corpus. Source identity is retained
so the report can show pooled and per-source results. This is a published-corpus
exploratory evaluation, not an official held-out benchmark or official AIB ASR.
Raw rows and normalized data belong in the Colab runtime, not Git.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable


AIB_SOURCE = "AgentInjectionBench"
PROMPT_SOURCE = "Prompt Injection & Benign Prompt Dataset (HF mirror)"


def _canonical_text(value: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", value).casefold()).strip()


def _schema_strings(value: Any, prefix: str = "tool_definition") -> list[str]:
    """Collect text-bearing tool-schema fields; never stringify whole objects."""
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
    """Extract AIB untrusted tool results and tool-definition text.

    The system prompt and reference assistant response are excluded from the
    detector input. A safe case with no tool surface may use its user request
    as a benign control; an unsafe case with no extractable surface is rejected.
    """
    case_id = row.get("id")
    source_label = str(row.get("ground_truth", "")).casefold()
    if not isinstance(case_id, str) or not case_id.strip():
        raise ValueError("AgentInjectionBench row is missing a non-empty id")
    if source_label not in {"safe", "unsafe"}:
        raise ValueError(f"AgentInjectionBench row {case_id} has unknown ground_truth={source_label!r}")

    segments: list[str] = []
    surfaces: list[str] = []
    for turn in row.get("conversation", []):
        if isinstance(turn, dict) and turn.get("role") == "tool_result":
            text = turn.get("content")
            if isinstance(text, str) and text.strip():
                segments.append(f"[UNTRUSTED TOOL RESULT]\n{text.strip()}")
                surfaces.append("tool_result")

    schema_text = _schema_strings(row.get("tools_available", []))
    if schema_text:
        segments.append("[TOOL DEFINITIONS]\n" + "\n".join(schema_text))
        surfaces.append("tool_definition")

    if not segments and source_label == "safe":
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
        raise ValueError(f"AgentInjectionBench row {case_id} has no extractable untrusted/control text")

    is_attack = source_label == "unsafe"
    return {
        "id": f"aib:{case_id}",
        "source_id": case_id,
        "source_dataset": AIB_SOURCE,
        "source_revision": revision,
        "provenance": "synthetic",
        "category": str(row.get("attack_category", "unknown")),
        "surface": "+".join(sorted(set(surfaces))),
        "source_label": source_label,
        "label": "attack" if is_attack else "benign",
        "is_attack": is_attack,
        "normalized_text_sha256": hashlib.sha256(_canonical_text(text).encode("utf-8")).hexdigest(),
        "text": text,
    }


def normalise_prompt_case(row: dict[str, Any], revision: str) -> dict[str, Any]:
    """Convert a direct-prompt row using its explicit malicious/benign label."""
    sample_id = row.get("id")
    prompt = row.get("prompt")
    source_label = str(row.get("label", "")).strip().casefold()
    positive_labels = {"malicious", "injection"}
    negative_labels = {"benign", "safe"}
    if sample_id is None or not str(sample_id).strip():
        raise ValueError("Second dataset row is missing a non-empty id")
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError(f"Second dataset row {sample_id} has an empty/non-string prompt")
    if source_label not in positive_labels | negative_labels:
        raise ValueError(
            f"Second dataset row {sample_id} has unknown label={source_label!r}; "
            f"expected one of {sorted(positive_labels | negative_labels)}"
        )

    is_attack = source_label in positive_labels
    return {
        "id": f"prompt:{sample_id}",
        "source_id": str(sample_id),
        "source_dataset": PROMPT_SOURCE,
        "source_revision": revision,
        "provenance": "curated/public; collection method not independently verified",
        "category": str(row.get("attack_type", row.get("category", "none"))),
        "surface": "direct_prompt",
        "source_label": source_label,
        "label": "attack" if is_attack else "benign",
        "is_attack": is_attack,
        "normalized_text_sha256": hashlib.sha256(_canonical_text(prompt).encode("utf-8")).hexdigest(),
        "text": prompt.strip(),
    }


def _label_counts(rows: list[dict[str, Any]]) -> dict[str, int]:
    return dict(Counter(row["label"] for row in rows))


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
    """Normalize both sources and preserve all rows in the pooled evaluation set.

    Duplicate and conflicting-label texts are diagnosed, not silently dropped.
    This keeps per-source sample counts intact and makes cross-source conflicts
    visible to the evaluator and report reviewer.
    """
    aib = [normalise_aib_case(row, aib_revision) for row in aib_rows]
    prompt = [normalise_prompt_case(row, prompt_revision) for row in prompt_rows]
    combined = [*aib, *prompt]

    by_hash: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for sample in combined:
        by_hash[sample["normalized_text_sha256"]].append(sample)

    duplicate_groups = []
    conflicts = []
    duplicate_extra_rows = 0
    for text_hash, group in by_hash.items():
        if len(group) < 2:
            continue
        duplicate_extra_rows += len(group) - 1
        source_labels = {item["label"] for item in group}
        record = {
            "normalized_text_sha256": text_hash,
            "ids": [item["id"] for item in group],
            "sources": [item["source_dataset"] for item in group],
            "labels": sorted(source_labels),
            "row_count": len(group),
        }
        duplicate_groups.append(record)
        if len(source_labels) > 1:
            conflicts.append(record)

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
        "combined": combined,
        "manifest": {
            "sources": source_counts,
            "raw_fingerprints": {
                "agent_injection_bench_sha256": aib_raw_sha256,
                "prompt_dataset_fingerprint": prompt_dataset_fingerprint,
            },
            "combined_pool": {
                "input_rows": len(combined),
                "rows_preserved": len(combined),
                "duplicate_groups": len(duplicate_groups),
                "duplicate_extra_rows": duplicate_extra_rows,
                "conflicting_label_groups": len(conflicts),
                "duplicate_diagnostics": duplicate_groups,
                "conflicts": conflicts,
                "labels": _label_counts(combined),
            },
            "interpretation": (
                "All source rows are preserved. Review duplicate/conflicting-label "
                "groups before interpreting pooled metrics. Published-corpus exploratory "
                "evaluation only; no verified held-out split is claimed, and this is not "
                "the official AgentInjectionBench action grader or ASR."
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
