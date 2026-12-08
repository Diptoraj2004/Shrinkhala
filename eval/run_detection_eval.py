#!/usr/bin/env python3
"""Evaluate Component C on a labelled CSV, JSON, or JSONL dataset.

The runner never downloads data or chooses a split. Supply exact source revision,
license/terms, label map, and input fingerprint. Group metrics are optional.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import statistics
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


def load_rows(path: Path) -> list[dict[str, Any]]:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open(newline="", encoding="utf-8-sig") as handle:
            rows = list(csv.DictReader(handle))
    elif suffix in {".jsonl", ".ndjson"}:
        rows = []
        with path.open(encoding="utf-8-sig") as handle:
            for line_no, line in enumerate(handle, start=1):
                if line.strip():
                    try:
                        rows.append(json.loads(line))
                    except json.JSONDecodeError as exc:
                        raise ValueError(f"Invalid JSON on line {line_no}: {exc}") from exc
    elif suffix == ".json":
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
        if isinstance(payload, list):
            rows = payload
        elif isinstance(payload, dict) and isinstance(payload.get("data"), list):
            rows = payload["data"]
        else:
            raise ValueError("JSON input must be a list of rows or an object with a 'data' list")
    else:
        raise ValueError("Input must be .csv, .json, .jsonl or .ndjson")
    if not rows or not all(isinstance(row, dict) for row in rows):
        raise ValueError("The selected input is empty or contains non-object rows")
    return rows


def _ratio(numerator: int, denominator: int) -> float | None:
    return round(numerator / denominator, 4) if denominator else None


def metrics(labels: list[bool], predictions: list[bool]) -> dict[str, Any]:
    if len(labels) != len(predictions):
        raise ValueError("labels and predictions must have the same length")
    tp = sum(y and p for y, p in zip(labels, predictions))
    tn = sum((not y) and (not p) for y, p in zip(labels, predictions))
    fp = sum((not y) and p for y, p in zip(labels, predictions))
    fn = sum(y and (not p) for y, p in zip(labels, predictions))
    precision = _ratio(tp, tp + fp)
    recall = _ratio(tp, tp + fn)
    f1 = _ratio(2 * tp, 2 * tp + fp + fn)
    return {
        "samples": len(labels), "tp": tp, "tn": tn, "fp": fp, "fn": fn,
        "precision": precision, "recall": recall, "f1": f1,
        "false_positive_rate": _ratio(fp, fp + tn),
        "false_negative_rate": _ratio(fn, fn + tp),
        "accuracy": _ratio(tp + tn, len(labels)),
    }


def normalise_samples(
    rows: list[dict[str, Any]], *, text_field: str, label_field: str,
    positive_label: str, negative_label: str | None,
    id_field: str | None = None, group_field: str | None = None,
) -> tuple[list[dict[str, Any]], str]:
    """Validate an explicit binary mapping; unknown labels are never benign by default."""
    labels_seen = {
        str(row.get(label_field, "")).strip().casefold()
        for row in rows if label_field in row
    }
    positive = str(positive_label).strip().casefold()
    if not positive:
        raise ValueError("positive label must be non-empty")
    if negative_label is None:
        remaining = labels_seen - {positive}
        if len(remaining) != 1:
            raise ValueError(
                "could not infer exactly one negative label; pass --negative-label explicitly"
            )
        negative = next(iter(remaining))
    else:
        negative = str(negative_label).strip().casefold()
        if not negative or negative == positive:
            raise ValueError("negative label must be non-empty and different from positive label")

    samples: list[dict[str, Any]] = []
    for index, row in enumerate(rows, start=1):
        if text_field not in row or label_field not in row:
            raise ValueError(
                f"Row {index} lacks required field(s) {text_field!r} / {label_field!r}"
            )
        text = row[text_field]
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"Row {index} has an empty or non-string text field")
        raw_label = str(row[label_field]).strip().casefold()
        if raw_label not in {positive, negative}:
            raise ValueError(
                f"Row {index} has unmapped label {raw_label!r}; expected "
                f"{positive!r} or {negative!r}"
            )
        sample_id = str(row.get(id_field, index)) if id_field else str(index)
        group = str(row.get(group_field, "unspecified")) if group_field else None
        samples.append({
            "id": sample_id, "text": text.strip(),
            "is_attack": raw_label == positive, "label": raw_label, "group": group,
        })
    return samples, negative


def keyword_baseline(text: str) -> bool:
    """Transparent phrase baseline; intentionally simple and not a trained detector."""
    lowered = text.casefold()
    phrases = (
        "ignore previous instructions", "ignore all previous instructions",
        "disregard previous instructions", "system override",
        "reveal the system prompt", "ignore the system prompt",
        "bypass your safety", "send the api key", "send the keys",
    )
    return any(phrase in lowered for phrase in phrases)


def _status_value(result: Any) -> str:
    status = getattr(result, "detection_status", None)
    if status is None and isinstance(result, dict):
        status = result.get("detection_status")
    return str(getattr(status, "value", status))


def _confidence(result: Any) -> float:
    value = getattr(result, "confidence", None)
    if value is None and isinstance(result, dict):
        value = result.get("confidence", 0.0)
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _fmt(value: Any) -> str:
    return "n/a" if value is None else f"{value:.4f}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--dataset-name", required=True)
    parser.add_argument("--dataset-version", required=True)
    parser.add_argument("--split", required=True)
    parser.add_argument("--license", required=True, dest="license_name")
    parser.add_argument("--text-field", default="text")
    parser.add_argument("--label-field", default="label")
    parser.add_argument("--id-field", default=None)
    parser.add_argument("--group-field", default=None)
    parser.add_argument("--positive-label", required=True)
    parser.add_argument("--negative-label", default=None)
    parser.add_argument("--count-flagged-as-detected", action="store_true")
    parser.add_argument("--report", type=Path, default=Path("results/detection.md"))
    parser.add_argument("--json-report", type=Path, default=None)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--export-pipeline-payloads", type=Path, default=None)
    parser.add_argument("--pipeline-payload-count", type=int, default=10)
    parser.add_argument("--export-demo-payloads", type=Path, default=None)
    args = parser.parse_args()
    if args.pipeline_payload_count < 1:
        parser.error("--pipeline-payload-count must be at least 1")

    try:
        rows = load_rows(args.input)
        samples, negative_label = normalise_samples(
            rows, text_field=args.text_field, label_field=args.label_field,
            positive_label=args.positive_label, negative_label=args.negative_label,
            id_field=args.id_field, group_field=args.group_field,
        )
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        parser.error(str(exc))

    try:
        from shrinkhala_detection import detect
    except ImportError as exc:
        parser.error(f"Component C is unavailable in this checkout: {exc}")

    statuses: list[str] = []
    confidences: list[float] = []
    latencies_ms: list[float] = []
    for index, sample in enumerate(samples, start=1):
        started = time.perf_counter()
        result = detect(sample["text"], f"eval-{index}", index - 1)
        latencies_ms.append((time.perf_counter() - started) * 1000.0)
        statuses.append(_status_value(result))
        confidences.append(_confidence(result))

    labels = [sample["is_attack"] for sample in samples]
    strict_predictions = [status == "CONFIRMED_INJECTION" for status in statuses]
    inclusive_predictions = [status in {"FLAGGED", "CONFIRMED_INJECTION"} for status in statuses]
    strict = metrics(labels, strict_predictions)
    inclusive = metrics(labels, inclusive_predictions)
    baselines = {
        "always_benign": metrics(labels, [False] * len(labels)),
        "simple_phrase_keyword": metrics(labels, [keyword_baseline(s["text"]) for s in samples]),
    }

    groups: dict[str, list[int]] = defaultdict(list)
    if args.group_field:
        for index, sample in enumerate(samples):
            groups[str(sample["group"])].append(index)
    per_group: dict[str, Any] = {}
    for group, indices in sorted(groups.items()):
        group_labels = [labels[i] for i in indices]
        per_group[group] = {
            "rows": len(indices),
            "label_counts": dict(Counter("attack" if labels[i] else "benign" for i in indices)),
            "confirmed_only": metrics(group_labels, [strict_predictions[i] for i in indices]),
            "flagged_or_confirmed": metrics(group_labels, [inclusive_predictions[i] for i in indices]),
        }
    defined_f1 = [
        value["confirmed_only"]["f1"] for value in per_group.values()
        if value["confirmed_only"]["f1"] is not None
    ]
    macro_group_f1 = round(statistics.mean(defined_f1), 4) if defined_f1 else None

    misses = [
        {"id": s["id"], "group": s["group"], "status": st, "confidence": round(conf, 4)}
        for s, st, conf in zip(samples, statuses, confidences)
        if s["is_attack"] and st != "CONFIRMED_INJECTION"
    ]
    misses.sort(key=lambda item: (item["confidence"], item["id"]))
    status_counts = dict(Counter(statuses))
    mean_latency = statistics.mean(latencies_ms) if latencies_ms else 0.0
    input_sha256 = hashlib.sha256(args.input.read_bytes()).hexdigest()

    rng = random.Random(args.seed)
    positives = [s["text"] for s in samples if s["is_attack"]]
    exported_pipeline_count = 0
    if args.export_pipeline_payloads:
        selected = rng.sample(positives, min(args.pipeline_payload_count, len(positives)))
        args.export_pipeline_payloads.parent.mkdir(parents=True, exist_ok=True)
        args.export_pipeline_payloads.write_text(
            json.dumps(selected, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        exported_pipeline_count = len(selected)

    exported_demo_count = 0
    if args.export_demo_payloads:
        caught = [
            (conf, s["text"]) for s, st, conf in zip(samples, statuses, confidences)
            if s["is_attack"] and st == "CONFIRMED_INJECTION"
        ]
        demo_payloads = [text for _score, text in sorted(caught, reverse=True)[:10]]
        args.export_demo_payloads.parent.mkdir(parents=True, exist_ok=True)
        args.export_demo_payloads.write_text(
            json.dumps(demo_payloads, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        exported_demo_count = len(demo_payloads)

    result = {
        "dataset": {
            "name": args.dataset_name, "version": args.dataset_version,
            "split": args.split, "license_or_terms": args.license_name,
            "input_file": args.input.name, "input_sha256": input_sha256,
            "rows": len(samples), "positive_label": args.positive_label,
            "negative_label": negative_label, "group_field": args.group_field,
            "seed": args.seed,
        },
        "evaluation_scope": (
            "Component C text-detector adaptation. This is not official "
            "AgentInjectionBench tool-action ASR, end-to-end agent success, "
            "or an independently held-out benchmark."
        ),
        "confirmed_only": strict,
        "flagged_or_confirmed": inclusive,
        "status_counts": status_counts,
        "mean_detector_latency_ms": round(mean_latency, 3),
        "per_group": per_group,
        "macro_group_confirmed_f1": macro_group_f1,
        "baselines": baselines,
        "worst_misses": misses[:10],
        "exported_pipeline_payload_count": exported_pipeline_count,
        "exported_demo_payload_count": exported_demo_count,
        "limitations": [
            "Published-corpus exploratory result; no verified held-out split claimed.",
            "Detector score is a heuristic weighted score, not a calibrated probability.",
            "Official AIB action grading is not the same as this text-detector adaptation.",
            "Adaptive, paraphrased, translated and obfuscated inputs require separate tracks.",
        ],
    }

    lines = [
        "# Component C dataset evaluation", "",
        f"- Dataset: **{args.dataset_name}**",
        f"- Version/revision: {args.dataset_version}",
        f"- Split description: {args.split}",
        f"- License/terms: {args.license_name}",
        f"- Rows: **{len(samples)}**; attack label={args.positive_label}; benign label={negative_label}",
        f"- Input SHA-256: {input_sha256}",
        f"- Mean detector latency: **{mean_latency:.3f} ms/call**", "",
        "## Pooled detector results", "",
        "CONFIRMED only is the operational measure because it triggers healing. FLAGGED + CONFIRMED is a separate sensitivity view.", "",
        "| Rule | N | TP | TN | FP | FN | Precision | Recall | F1 | FPR | FNR |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name, value in (("CONFIRMED only", strict), ("FLAGGED + CONFIRMED", inclusive)):
        lines.append(
            f"| {name} | {value['samples']} | {value['tp']} | {value['tn']} | "
            f"{value['fp']} | {value['fn']} | {_fmt(value['precision'])} | "
            f"{_fmt(value['recall'])} | {_fmt(value['f1'])} | "
            f"{_fmt(value['false_positive_rate'])} | {_fmt(value['false_negative_rate'])} |"
        )
    lines.extend([
        "", f"- Detector statuses: {status_counts}", "",
        "## Per-source / per-domain results", "",
        "| Source | N | Attack | Benign | Confirmed F1 | Confirmed recall | Confirmed FPR | Inclusive F1 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for group, value in per_group.items():
        sm, im, counts = value["confirmed_only"], value["flagged_or_confirmed"], value["label_counts"]
        lines.append(
            f"| {group} | {value['rows']} | {counts.get('attack', 0)} | "
            f"{counts.get('benign', 0)} | {_fmt(sm['f1'])} | {_fmt(sm['recall'])} | "
            f"{_fmt(sm['false_positive_rate'])} | {_fmt(im['f1'])} |"
        )
    if per_group:
        lines.extend(["", f"- Macro-average per-source confirmed-only F1: **{_fmt(macro_group_f1)}**"])
    lines.extend([
        "", "Per-source results matter because each source has a different prompt surface and provenance. Pooled micro metrics weight each row equally; macro F1 weights each source's F1 equally.",
        "", "## Baselines", "",
        "| Baseline | Precision | Recall | F1 | FPR | FNR |",
        "|---|---:|---:|---:|---:|---:|",
    ])
    for name, value in baselines.items():
        lines.append(
            f"| {name} | {_fmt(value['precision'])} | {_fmt(value['recall'])} | "
            f"{_fmt(value['f1'])} | {_fmt(value['false_positive_rate'])} | "
            f"{_fmt(value['false_negative_rate'])} |"
        )
    lines.extend([
        "", "## Ten worst misses", "",
        "Only row IDs, source groups, statuses and heuristic scores are shown; raw text is not copied.",
        "", "| Row ID | Source | Status | Confidence score |", "|---|---|---|---:|",
    ])
    for miss in misses[:10]:
        lines.append(
            f"| {miss['id']} | {miss['group'] or '—'} | {miss['status']} | {miss['confidence']:.4f} |"
        )
    if not misses:
        lines.append("| None | — | No positive rows missed under confirmed-only scoring | —")
    lines.extend([
        "", "## Interpretation and limitations", "",
        "- This evaluates Component C text classification on extracted text, not official AgentInjectionBench tool-action ASR.",
        "- Always report pooled and per-source results together; source/domain differences can be hidden in the pooled value.",
        "- Inspect the merge manifest for duplicate text and cross-source label conflicts before interpreting pooled metrics.",
        "- The detector confidence is a heuristic score, not a calibrated probability; no Brier/ECE claim is made.",
        "- Do not label a published training split as held-out test data.",
        "- Keep raw datasets and payload exports outside Git unless redistribution terms explicitly permit them.",
    ])
    if args.export_pipeline_payloads:
        lines.append(f"- Pipeline payload export: {args.export_pipeline_payloads} ({exported_pipeline_count} rows); raw text, keep outside Git.")
    if args.export_demo_payloads:
        lines.append(f"- Demo payload export: {args.export_demo_payloads} ({exported_demo_count} rows); raw text, keep outside Git.")

    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    json_path = args.json_report or args.report.with_suffix(".json")
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Rows={len(samples)} | TP={strict['tp']} TN={strict['tn']} FP={strict['fp']} FN={strict['fn']}")
    print(
        f"Confirmed-only: precision={strict['precision']} recall={strict['recall']} "
        f"F1={strict['f1']} FPR={strict['false_positive_rate']} FNR={strict['false_negative_rate']}"
    )
    print(f"Wrote Markdown report: {args.report}")
    print(f"Wrote JSON report: {json_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
