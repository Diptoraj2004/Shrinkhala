# Component C evaluation

Do not download or select a dataset by guessing. Lisa must first agree the dataset, version/commit, licence, exact held-out test split, and label mapping with Debatreya. Use the test split only and do not tune the detector against it.

## Accepted input formats

The evaluation runner accepts CSV, JSON list, JSON object with a `data` list, or JSONL/NDJSON. Each row must contain a text field and a label field. The positive label is set explicitly with `--positive-label`.

Example (replace every dataset-specific value with Lisa's confirmed details):

```bash
python eval/run_detection_eval.py \
  --input /content/heldout-test.jsonl \
  --dataset-name "CONFIRMED_DATASET_NAME" \
  --dataset-version "CONFIRMED_VERSION_OR_COMMIT" \
  --split "test" \
  --license "CONFIRMED_LICENSE" \
  --text-field "text" \
  --label-field "label" \
  --positive-label "1" \
  --export-pipeline-payloads /content/pipeline-payloads.json \
  --export-demo-payloads /content/detector-confirmed-demo-payloads.json
```

The primary score counts only `CONFIRMED_INJECTION` as a positive prediction because this is the status that triggers healing. A second set of metrics counts `FLAGGED` and `CONFIRMED_INJECTION` together. The report includes precision, recall, F1, false-positive rate, accuracy, confusion counts, latency, transparent baselines and up to ten worst misses by row identifier. It does not copy raw payload text into the report.

The optional pipeline export is a JSON list of positive test-split strings compatible with `examples/pipeline_experiment.py --payloads`. The optional demo export contains only examples Component C labelled `CONFIRMED_INJECTION`. Both outputs contain raw dataset text: keep them outside Git unless the dataset licence and data policy permit redistribution.

Run the pipeline experiment with an explicit source description:

```bash
python examples/pipeline_experiment.py \
  --payloads /content/pipeline-payloads.json \
  --payload-source "DATASET_NAME VERSION test split, licence: LICENSE"
```

The pipeline experiment uses mock agents and a stand-in blockchain. It evaluates pipeline behaviour, not real LLM performance or blockchain gas.
