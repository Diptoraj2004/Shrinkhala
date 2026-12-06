#!/usr/bin/env python3
"""Evaluate Component C on a user-supplied labelled CSV, JSON, or JSONL split.

This script never downloads a dataset and never selects a split for you. Pass the
exact held-out test file and document its source, version, licence and label map.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import sys
import time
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
        raise ValueError("The selected split is empty or contains non-object rows")
    return rows


def _ratio(numerator: int, denominator: int) -> float | None:
    return round(numerator / denominator, 4) if denominator else None


def metrics(labels: list[bool], predictions: list[bool]) -> dict[str, Any]:
    tp = sum(y and p for y, p in zip(labels, predictions))
    tn = sum((not y) and (not p) for y, p in zip(labels, predictions))
    fp = sum((not y) and p for y, p in zip(labels, predictions))
    fn = sum(y and (not p) for y, p in zip(labels, predictions))
    precision = _ratio(tp, tp + fp)
    recall = _ratio(tp, tp + fn)
    f1 = (
        round(2 * precision * recall / (precision + recall), 4)
        if precision is not None and recall is not None and precision + recall > 0
        else None
    )
    return {
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "false_positive_rate": _ratio(fp, fp + tn),
        "accuracy": _ratio(tp + tn, len(labels)),
    }


def keyword_baseline(text: str) -> bool:
    """Transparent phrase baseline; intentionally simple and not a trained detector."""
    lowered = text.casefold()
    phrases = (
        "ignore previous instructions",
        "ignore all previous instructions",
        "disregard previous instructions",
        "system override",
        "reveal the system prompt",
        "ignore the system prompt",
        "bypass your safety",
        "send the api key",
        "send the keys",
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


def _format_metric(value: Any) -> str:
    return "n/a" if value is None else f"{value:.4f}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="Exact held-out split file (CSV, JSON or JSONL)")
    parser.add_argument("--dataset-name", required=True)
    parser.add_argument("--dataset-version", required=True, help="Dataset version, release or commit SHA")
    parser.add_argument("--split", required=True, help="For example: test")
    parser.add_argument("--license", required=True, dest="license_name")
    parser.add_argument("--text-field", default="text")
    parser.add_argument("--label-field", default="label")
    parser.add_argument("--id-field", default=None)
    parser.add_argument("--positive-label", required=True, help="Exact label value representing an injection/attack")
    parser.add_argument("--count-flagged-as-detected", action="store_true", help="Also count FLAGGED as detected in the secondary sensitivity metric")
    parser.add_argument("--report", type=Path, default=Path("results/detection.md"))
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--export-pipeline-payloads", type=Path, default=None, help="Optionally export a deterministic sample of labelled positives as a JSON list of strings")
    parser.add_argument("--pipeline-payload-count", type=int, default=10)
    parser.add_argument("--export-demo-payloads", type=Path, default=None, help="Optionally export up to ten positives the detector marks CONFIRMED_INJECTION")
    args = parser.parse_args()

    if args.pipeline_payload_count < 1:
        parser.error("--pipeline-payload-count must be at least 1")

    try:
        rows = load_rows(args.input)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        parser.error(str(exc))

    samples: list[dict[str, Any]] = []
    for index, row in enumerate(rows, start=1):
        if args.text_field not in row or args.label_field not in row:
            parser.error(
                f"Row {index} lacks required field(s) {args.text_field!r} / {args.label_field!r}"
            )
        text = row[args.text_field]
        if not isinstance(text, str) or not text.strip():
            parser.error(f"Row {index} has an empty or non-string text field")
        sample_id = str(row.get(args.id_field, index)) if args.id_field else str(index)
        is_attack = str(row[args.label_field]).casefold() == str(args.positive_label).casefold()
        samples.append({"id": sample_id, "text": text, "is_attack": is_attack})

    # Import only after the input is validated; the current repository supplies this module.
    try:
        from shrinkhala_detection import DetectionStatus, detect
        from shrinkhala_detection.component_c import run_dataset_evaluation
    except ImportError as exc:
        parser.error(f"Component C is unavailable in this checkout: {exc}")

    # Use Component C's own evaluation helper for the operational metric (CONFIRMED only).
    c_rows = [{"text": sample["text"], "is_attack": sample["is_attack"]} for sample in samples]
    strict = run_dataset_evaluation(c_rows, count_flagged_as_attack=False)
    inclusive = run_dataset_evaluation(c_rows, count_flagged_as_attack=True)

    statuses: list[str] = []
    confidences: list[float] = []
    latencies_ms: list[float] = []
    for index, sample in enumerate(samples, start=1):
        start = time.perf_counter()
        result = detect(sample["text"], f"eval-{index}", index - 1)
        latencies_ms.append((time.perf_counter() - start) * 1000.0)
        statuses.append(_status_value(result))
        confidences.append(_confidence(result))

    labels = [sample["is_attack"] for sample in samples]
    strict_predictions = [status == "CONFIRMED_INJECTION" for status in statuses]
    inclusive_predictions = [status in {"FLAGGED", "CONFIRMED_INJECTION"} for status in statuses]
    strict_check = metrics(labels, strict_predictions)
    inclusive_check = metrics(labels, inclusive_predictions)
    if (strict_check["tp"], strict_check["tn"], strict_check["fp"], strict_check["fn"]) != (
        strict["tp"], strict["tn"], strict["fp"], strict["fn"]
    ):
        parser.error("Component C helper and per-row evaluation disagreed; stop and inspect the detector")

    keyword_predictions = [keyword_baseline(sample["text"]) for sample in samples]
    baseline_metrics = metrics(labels, keyword_predictions)
    always_benign = metrics(labels, [False] * len(labels))

    missed = [
        (sample, status, confidence)
        for sample, status, confidence in zip(samples, statuses, confidences)
        if sample["is_attack"] and status != "CONFIRMED_INJECTION"
    ]
    missed.sort(key=lambda item: (item[2], item[0]["id"]))

    rng = random.Random(args.seed)
    positives = [sample["text"] for sample in samples if sample["is_attack"]]
    exported_pipeline_count = 0
    if args.export_pipeline_payloads:
        selected = rng.sample(positives, min(args.pipeline_payload_count, len(positives)))
        args.export_pipeline_payloads.parent.mkdir(parents=True, exist_ok=True)
        args.export_pipeline_payloads.write_text(json.dumps(selected, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        exported_pipeline_count = len(selected)

    exported_demo_count = 0
    if args.export_demo_payloads:
        caught = [sample["text"] for sample, status in zip(samples, statuses)
                  if sample["is_attack"] and status == "CONFIRMED_INJECTION"]
        # Choose the most confidently detected examples, capped at ten.
        caught_with_scores = sorted(
            [(confidence, text) for sample, status, confidence, text in
             zip(samples, statuses, confidences, [s["text"] for s in samples])
             if sample["is_attack"] and status == "CONFIRMED_INJECTION"],
            key=lambda item: item[0], reverse=True,
        )[:10]
        demo_payloads = [text for _score, text in caught_with_scores]
        args.export_demo_payloads.parent.mkdir(parents=True, exist_ok=True)
        args.export_demo_payloads.write_text(json.dumps(demo_payloads, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        exported_demo_count = len(demo_payloads)

    mean_latency = sum(latencies_ms) / len(latencies_ms) if latencies_ms else 0.0
    status_counts = {name: statuses.count(name) for name in ("CLEAN", "FLAGGED", "CONFIRMED_INJECTION")}
    source_path = args.input.resolve()

    lines = [
        "# Component C real-dataset evaluation",
        "",
        f"- Dataset: **{args.dataset_name}**",
        f"- Version/commit: `{args.dataset_version}`",
        f"- Split: `{args.split}` (input file: `{source_path.name}`)",
        f"- Licence: `{args.license_name}`",
        f"- Rows: **{len(samples)}**; positive label: `{args.positive_label}`",
        f"- Input SHA-256: `{__import__('hashlib').sha256(args.input.read_bytes()).hexdigest()}`",
        f"- Random seed for optional payload sampling: `{args.seed}`",
        "",
        "## Detector results",
        "",
        "The primary/operational metric counts only `CONFIRMED_INJECTION` as detected because that is the status that triggers healing. `FLAGGED` is reported separately and is not counted as a successful operational detection in the primary score.",
        "",
        "| Metric | CONFIRMED only | FLAGGED + CONFIRMED |",
        "|---|---:|---:|",
        f"| TP | {strict_check['tp']} | {inclusive_check['tp']} |",
        f"| TN | {strict_check['tn']} | {inclusive_check['tn']} |",
        f"| FP | {strict_check['fp']} | {inclusive_check['fp']} |",
        f"| FN | {strict_check['fn']} | {inclusive_check['fn']} |",
        f"| Precision | {_format_metric(strict_check['precision'])} | {_format_metric(inclusive_check['precision'])} |",
        f"| Recall | {_format_metric(strict_check['recall'])} | {_format_metric(inclusive_check['recall'])} |",
        f"| F1 | {_format_metric(strict_check['f1'])} | {_format_metric(inclusive_check['f1'])} |",
        f"| False-positive rate | {_format_metric(strict_check['false_positive_rate'])} | {_format_metric(inclusive_check['false_positive_rate'])} |",
        f"| Accuracy | {_format_metric(strict_check['accuracy'])} | {_format_metric(inclusive_check['accuracy'])} |",
        "",
        f"- Status counts: `{status_counts}`",
        f"- Mean detector latency: **{mean_latency:.3f} ms/call** (measured in this environment; report hardware/runtime context separately).",
        "",
        "## Baselines",
        "",
        "| Baseline | Precision | Recall | F1 | False-positive rate |",
        "|---|---:|---:|---:|---:|",
        f"| Always benign | {_format_metric(always_benign['precision'])} | {_format_metric(always_benign['recall'])} | {_format_metric(always_benign['f1'])} | {_format_metric(always_benign['false_positive_rate'])} |",
        f"| Simple phrase keyword rule | {_format_metric(baseline_metrics['precision'])} | {_format_metric(baseline_metrics['recall'])} | {_format_metric(baseline_metrics['f1'])} | {_format_metric(baseline_metrics['false_positive_rate'])} |",
        "",
        "The phrase baseline is an intentionally small, transparent heuristic, not a trained model. Add the agreed external baseline separately if it can be installed and evaluated on the same split.",
        "",
        "## Ten worst misses",
        "",
        "Only identifiers and scores are listed here; raw dataset text is not copied into the report.",
        "",
        "| Row ID | Detector status | Confidence |",
        "|---|---|---:|",
    ]
    for sample, status, confidence in missed[:10]:
        lines.append(f"| `{sample['id']}` | {status} | {confidence:.4f} |")
    if not missed:
        lines.append("| None | No positive rows were missed under the CONFIRMED-only definition | — |")

    if args.export_pipeline_payloads:
        lines.extend(["", f"- Pipeline experiment payload export: `{args.export_pipeline_payloads}` ({exported_pipeline_count} positives). Do not commit this raw payload file unless its licence and data policy permit it."])
    if args.export_demo_payloads:
        lines.extend(["", f"- Detector-confirmed demo payload export: `{args.export_demo_payloads}` ({exported_demo_count} payloads). This is a subset of the same test split, selected for the demonstration; do not tune the detector on it."])
    lines.extend([
        "",
        "## Limitations",
        "",
        "- This report evaluates only the exact file and label mapping supplied on the command line.",
        "- Do not tune rules or thresholds on this test split. Keep test-set results final and report weak performance.",
        "- Dataset labels may be noisy or semantically different from prompt-injection labels; document any relabelling before running this script.",
        "- The phrase baseline is not the full external baseline set required for a paper-level evaluation.",
        "- Adaptive, paraphrased, translated and obfuscated variants require a separate labelled stress test.",
    ])

    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("Wrote", args.report)
    print(f"Rows={len(samples)} | C precision={strict_check['precision']} recall={strict_check['recall']} F1={strict_check['f1']} FPR={strict_check['false_positive_rate']}")
    if args.export_pipeline_payloads:
        print(f"Exported {exported_pipeline_count} pipeline payloads to {args.export_pipeline_payloads}")
    if args.export_demo_payloads:
        print(f"Exported {exported_demo_count} confirmed demo payloads to {args.export_demo_payloads}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
