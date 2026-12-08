# Component C evaluation

Do not download or select a dataset by guessing. Use the technical source registry in eval/DATASET_PLAN.md as a starting point, but verify the exact source revision, data-file terms, row schema, label mapping and held-out split before evaluation. Use the test split only; do not tune the detector against it.

## Accepted input formats

The evaluation runner accepts CSV, JSON list, JSON object with a data list, or JSONL/NDJSON. Each row must contain a text field and a label field. The positive label is set explicitly with --positive-label.

Example (replace every dataset-specific value with confirmed details):

```bash
python eval/run_detection_eval.py \
  --input /content/heldout-test.jsonl \
  --dataset-name "CONFIRMED_DATASET_NAME" \
  --dataset-version "CONFIRMED_VERSION_OR_COMMIT" \
  --split "test" \
  --license "CONFIRMED_LICENSE_OR_TERMS" \
  --text-field "text" \
  --label-field "label" \
  --positive-label "1" \
  --id-field "id" \
  --export-pipeline-payloads /content/pipeline-payloads.json \
  --export-demo-payloads /content/detector-confirmed-demo-payloads.json
```

The primary operational score counts only CONFIRMED_INJECTION as a positive prediction because this is the status that triggers healing. A separate score counts FLAGGED and CONFIRMED_INJECTION together. The report includes precision, recall, F1, false-positive rate, accuracy, confusion counts, latency, transparent baselines and up to ten worst misses by row identifier. It does not copy raw payload text into the report.

The optional pipeline export is a JSON list of positive test-split strings compatible with examples/pipeline_experiment.py --payloads. The optional demo export contains only examples Component C labelled CONFIRMED_INJECTION. Both outputs contain raw dataset text: keep them outside Git unless the data terms explicitly permit redistribution. The benchmark itself can contain sensitive or adversarial text; do not publish row contents in reports or commit the exports.

## Record provenance in the pipeline experiment

When using an external payload file, provide an explicit source string. Include the canonical dataset name, pinned revision, exact split, and applicable licence/terms:

```bash
python examples/pipeline_experiment.py \
  --payloads /content/pipeline-payloads.json \
  --payload-source "DATASET_NAME REVISION test split; terms: LICENSE_OR_TERMS"
```

The command rejects external payload files without --payload-source. The pipeline experiment uses mock agents and a stand-in blockchain. It evaluates pipeline behaviour, not real LLM performance, detector generalization, or blockchain gas.

## Reporting rules

- Separate synthetic, human-generated, curated, simulated, and repository-content datasets.
- Do not treat a dataset's only published train split as a test split.
- If creating a local holdout, group by source repository, attack template, task or other provenance family to reduce leakage; record the random seed and grouping rule.
- Keep test examples untouched during threshold tuning.
- Keep detector classification metrics separate from action-level agent attack success rate.
- Commit aggregate metrics and data metadata only; do not commit raw rows or exported prompt payloads.


## First paired dataset run in Colab

Open the local-model evaluation notebook on the project branch. After the repository setup cell, the first evaluation cells download and pin the two sources listed in DATASET_PLAN.md, normalize them with eval/initial_dataset_merge.py, and run eval/run_detection_eval.py.

The merged runner requires explicit positive-label attack and negative-label benign. It refuses unknown labels rather than treating every unexpected value as benign. Use source_dataset as the group field so the Markdown and JSON reports contain:

- pooled micro metrics over all retained rows;
- a separate result for each source;
- macro-average source F1;
- confirmed-only operational results and flagged-inclusive sensitivity;
- confusion counts, FPR, FNR, latency and worst misses by ID only;
- input SHA-256 and source revision metadata.

Do not call the pooled score a held-out result: the second source exposes a train split, and this pilot does not create an independent test set. Do not call the AIB detector adaptation official AIB ASR: the official AIB project grades tool actions and arguments, while this pass scans selected text surfaces with Component C. Keep the two interpretations separate.

## What the detector metrics tell us

- TP: an attack-labelled input was classified as confirmed.
- FN: an attack-labelled input was not confirmed. These misses matter for containment.
- FP: a benign-labelled input was classified as confirmed. These may cause unnecessary rollback.
- TN: a benign-labelled input remained unconfirmed.
- Precision: among confirmed detections, how many were labelled attacks.
- Recall: among attack-labelled inputs, how many were confirmed.
- F1: harmonic mean of precision and recall.
- FPR: fraction of benign inputs incorrectly confirmed.
- FNR: fraction of attacks not confirmed.
- Flagged-inclusive metrics show sensitivity when FLAGGED is included, but FLAGGED does not trigger the current healing path.

The detector confidence is a weighted heuristic score, not a calibrated probability. This evaluation does not report Brier score or expected calibration error.
