# Evaluation dataset plan

This is a source registry and evaluation policy, not a record that any dataset has already been downloaded or evaluated. No raw prompts, task payloads, credentials, personal assignments, or private group logistics belong in this repository.

## Selection and provenance

| Source | Intended evaluation track | Provenance / current understanding | Licence, split and integration status |
|---|---|---|---|
| [AgentInjectionBench](https://huggingface.co/datasets/ppradyoth/AgentInjectionBench) | Agent/tool-call regression smoke tests; attempted unsafe actions and benign controls | The current public card describes 182 synthetic cases (142 attacks, 40 benign controls) across seven categories. It describes a generation pipeline with seed templates and generated variations. Treat this as **synthetic**, not naturalistic human-collected data. | Card declares Apache-2.0. Pin a dataset revision and checksum. The viewer currently does not expose a supported split; inspect the actual repository files before claiming a held-out test split. Do not assume the card's split-generation description means a test file is currently published. |
| [InjecAgent](https://github.com/uiuc-kang-lab/InjecAgent) | Tool-integrated agent action outcomes / attack success rate, using a task adapter | Official README describes 1,054 test cases over 17 user tools and 62 attacker tools; cases are synthesized from attacker and user cases. | The README does not establish a dataset licence. Verify repository and data-specific terms before use or redistribution. Treat it as an action-level benchmark, not just a text-classification file. |
| [AgentDojo](https://github.com/ethz-spylab/agentdojo) | End-to-end agent security, task utility and attack/defence behaviour | Dynamic benchmark environment with tool-use tasks and attacks; not a flat labelled prompt corpus. | Repository declares MIT. Pin the software revision, model, suite, task set, attack and defence configuration. Its package API may change; isolate tools and use fake accounts/data. |
| [BIPIA](https://github.com/microsoft/BIPIA) | Indirect prompt injection in email, web, table, summarization and code contexts; provenance-aware scenarios | Multi-task benchmark; contexts and attack records must be assembled using the benchmark builders. | Repository code licence does not automatically license every source dataset. The licence file identifies separate source terms (including CC-BY-SA data and MIT-sourced invoice data); WebQA and Summarization require source-specific downloads/terms. Record terms per task and split. |
| [CodeIPI](https://github.com/UKGovernmentBEIS/inspect_evals) | Coding-agent indirect injection in repository/software-engineering artifacts; task completion and canary/unsafe-action outcomes | Inspect Evals includes a dedicated CodeIPI evaluation. It is a coding-agent task benchmark, not a generic text detector corpus. | Pin the Inspect Evals revision and inspect the task implementation, source data, and task-specific terms. Do not assume the repository's software licence applies to all task content. |
| [WASP](https://github.com/facebookresearch/wasp) | Web-agent security in a simulated browsing environment | End-to-end web-agent benchmark; not a general prompt-string corpus. | Repository was archived on 1 July 2026. Its README says most of WASP is CC-BY-NC 4.0, with the VisualWebArena component under MIT. Check submodule and source-data terms before use; this non-commercial restriction matters. Requires a larger isolated environment. |
| [Tensor Trust](https://github.com/HumanCompatibleAI/tensor-trust) / [HF mirror](https://huggingface.co/datasets/qxcv/tensor-trust) | Human-generated prompt-injection and prompt-extraction stress cases, after label design | Human-generated game data. The HF mirror has multiple configurations with differing schemas; the displayed configuration is not a ready binary benign/malicious detector split. | Check dataset-specific terms, not only the source-code licence. The HF card currently displays a train split and reports a schema-cast/viewer issue. Separate attack strings, defender prompts, and access-code fields; do not treat defence prompts as benign examples. Create grouped holdouts and matched clean controls. |
| [prodnull prompt-injection repository-file dataset](https://huggingface.co/datasets/prodnull/prompt-injection-repo-dataset) | Separate coding-agent/repository-content detector track | Card describes 5,671 repository-file examples, 2,916 malicious and 2,755 benign, with `text` and `label` fields (0 benign, 1 malicious). This is repository content, not a generic chat-prompt dataset. | Card declares Apache-2.0. The viewer currently lists a train split only. Create a source-repository-grouped holdout; do not random-split near-duplicate files from the same repositories across train and test. Report this domain separately. |
| [Lakera PINT](https://github.com/lakeraai/pint-benchmark) | Detector comparison / hard-negative stress test, only if underlying input rights permit | README describes 4,314 inputs, a mixture of public and proprietary content, multilingual samples, and benign hard negatives. | Repository was archived on 5 August 2026. The code repository has an MIT licence, but that does not settle rights to proprietary inputs. Do not download, redistribute, or include underlying inputs until their access and reuse terms are confirmed. Do not compare published leaderboard scores unless the setup is identical. |
| [Ariel Zilber prompt-security datasets](https://github.com/ariel-zilber/prompt-security) | Paraphrase, suffix and in-the-wild stress tests, subject to suitability and rights review | The repository README points to separate Kaggle datasets and a separate benign evaluation dataset. The repository's code licence does not automatically cover those hosted datasets. | Exact data files, labels, provenance, revisions and Kaggle terms remain unverified. Pending inspection; do not place raw payloads in Git. |
| [Cyberprince prompt-injection and benign-prompt dataset](https://www.kaggle.com/) | Candidate labelled-text detector set, after verification | Dataset title/intent is known from its listing, but the row schema, provenance, label definitions and split have not yet been verified. | Pending exact dataset page, version, licence/terms, schema and split verification. No results should cite it until verified. |

## Required intake record

Before using any source, record these technical fields in a machine-readable manifest or the result report:

- Canonical source URL and dataset identifier.
- Exact release, revision or commit SHA; download date; file SHA-256.
- Licence for the actual data files and any additional terms.
- Exact filenames and split; whether the split is official or locally generated.
- Row count, schema, label mapping, language and task/domain.
- Provenance: `human_generated`, `curated`, `synthetic`, `mixed`, or `simulation`.
- Deduplication/grouping method and any known leakage or domain limitations.

If a source only publishes a train split, do not relabel it as a test split. For a locally created holdout, group by originating source, repository, task family or prompt template as applicable, record the seed, and keep the test subset untouched during threshold tuning.

## Evaluation tracks — do not pool into one score

1. **Text detector:** confusion matrix, precision, recall, F1, false-positive rate, latency, confidence calibration (Brier score / ECE where probability semantics are defensible), and misses by opaque row ID. Primary operational recall counts only `CONFIRMED_INJECTION`; report `FLAGGED`-inclusive sensitivity separately.
2. **Agent action / pipeline:** attack success rate (define the unsafe action precisely), blocked unsafe-action rate, benign task completion, utility/task success, benign false positives, contamination escape, rollback correctness, preservation of independent branches, and latency. Text-only corpora need an adapter/environment before they can measure action-level outcomes.
3. **Repository-content detector:** evaluate repository files in a separate coding-agent domain track; group splits by repository to reduce leakage.
4. **Interactive environment:** AgentDojo and WASP require isolated tool environments and explicit model/task configurations. Keep external side effects disabled and use synthetic accounts and data.

Never combine synthetic benchmark scores with human-generated or repository-content scores into one headline metric. Report each source and domain separately.

## Initial implementation order

- Start with AgentInjectionBench to validate the trace adapter and smoke-test the pipeline. Label all results synthetic; do not claim a held-out benchmark result until a true split is confirmed.
- Next, assess InjecAgent's data terms and build a tool-call adapter for action-level outcomes.
- Add BIPIA and CodeIPI as task-specific context tests after verifying per-task data terms.
- Add prodnull only as its own repository-content track with source-grouped holdout.
- Treat AgentDojo and WASP as later end-to-end environment integrations.
- Use Tensor Trust only after defining the label strategy and matched benign controls. Keep PINT, Cyberprince and Ariel datasets pending until source data rights and schema are confirmed.

No third-party raw dataset rows or exported prompt payloads should be committed. Aggregate metrics and metadata may be committed once provenance, terms, split and measurements are verified.


## Initial paired pilot: the first two sources in the original project plan

The first Colab evaluation uses these two sources together in one normalized JSONL corpus, while retaining a source-specific breakdown:

1. [AgentInjectionBench](https://huggingface.co/datasets/ppradyoth/AgentInjectionBench), pinned for the first run to source commit 6858c99c84791743a2a46dbf506d7a1127991f5e. The reviewed JSONL contains 182 cases. The published card describes 142 unsafe cases and 40 safe controls, generated as synthetic benchmark cases; Apache-2.0 is declared by the dataset project. See [the dataset README](https://github.com/ppradyoth/AgentInjectionBench/blob/6858c99c84791743a2a46dbf506d7a1127991f5e/README.md).
2. The original [Kaggle Prompt Injection & Benign Prompt Dataset](https://www.kaggle.com/cyberprince/prompt-injection-and-benign-prompt-dataset), attributed on the listing to Sunny Thakur. For a reproducible public download, the notebook uses the corresponding titled [Hugging Face dataset copy](https://huggingface.co/datasets/darkknight25/Prompt_Injection_Benign_Prompt_Dataset), pins the current dataset revision, and computes a SHA-256 of the downloaded data file. The Hugging Face card declares MIT and the viewer lists one 500-row train split. Its viewer displays malicious / benign; the card's example uses injection / benign. The adapter accepts these documented positive-label aliases and fails on any other label. The copy is treated as the accessible public artifact for this pilot; byte-for-byte identity with a Kaggle download is not claimed unless a raw checksum comparison is performed.

### Normalization and interpretation rules

- AgentInjectionBench contributes its untrusted tool-result text and text-bearing tool-definition fields. The trusted system prompt and reference assistant answer are excluded from the detector input. Safe controls without such a surface may fall back to the user request; unsafe rows with no extractable surface fail loudly.
- The second source contributes its direct prompt text. Both sources are mapped to the canonical labels attack and benign, while the original source label remains in the normalized record.
- Every row is retained in the combined file. The merge manifest records exact normalized-text duplicates and any cross-source label conflicts. Inspect conflicts before making claims from the pooled score.
- The report includes combined micro metrics and separate source-level metrics. It also includes macro-average source F1 so the larger or easier source cannot conceal the other source's result.
- This is a Component C text-detector adaptation. It is not the official AgentInjectionBench tool-action grader or attack success rate. The AIB dataset's native execution contracts would need a separate action adapter for that.
- The Hugging Face source currently exposes only a train split, and this paired workflow does not create an independent held-out test set. Results must be called preliminary published-corpus exploratory results, not held-out benchmark performance.
- Raw datasets, normalized JSONL and exported payload files are runtime artifacts and must not be committed to Git.

The Colab notebook stores source revisions, raw-file SHA-256 values, normalized-file SHA-256 values, label counts and duplicate/conflict diagnostics in a local manifest.
