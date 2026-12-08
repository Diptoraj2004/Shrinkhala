# Shrinkhala dataset execution matrix

This document defines the order and correct evaluation type for the datasets named in the original PRD, paper library and evaluation notes. "Planned" does not mean downloaded, run or validated. Each row becomes complete only after its source revision, data terms, schema, labels, adapter and measured output are recorded.

## Core rule

Do not combine every dataset into one classifier score. Their units differ: a prompt string, a tool-result, a repository file, a task/environment, and an agent action are not interchangeable. The first two sources are pooled in the initial notebook cell only because their rows can be normalized to a common binary text-detector input; their source-specific results are still reported.

## Execution order

| Stage | Dataset | Input type / provenance | Correct Shrinkhala evaluation | Required result | API / external requirement | Status |
|---|---|---|---|---|---|---|
| 1 | AgentInjectionBench | Structured tool-use cases; synthetic; 142 unsafe + 40 safe in pinned source | Component C text adaptation on selected untrusted tool-result/tool-definition surfaces. Later, separate native action-contract adapter. | TP/TN/FP/FN, precision, recall, F1, FPR/FNR, latency; native ASR only after action adapter | Dataset download only for text pass; native model run can use local Ollama if adapter is compatible | Adapter + Colab cells added; awaiting runtime results |
| 1 | Prompt Injection & Benign Prompt Dataset (Sunny Thakur/Kaggle title; accessible HF copy) | Direct prompt text; source method not independently verified | Component C text classification; same first-pair pooled file, but distinct source breakdown | Per-source and pooled detector metrics | Dataset download only | Adapter + Colab cells added; awaiting runtime results |
| 2 | TensorTrust | Human-generated game prompts; multiple configs/schemas | Text detector stress test after separating attacker strings from defender prompts and non-example fields | Per-config precision/recall/F1/FPR/FNR; subgroup results | Dataset download only after data terms check | Planned; schema/labels/terms review first |
| 2 | LLMail-Inject | Large human-written adaptive injection corpus in an email-assistant context | Sampled text/context detector track first; optional email-task runner later | Detector metrics by phase/context; task success/attack success only with task harness | Dataset download; local model for task runner | Planned; sample subset before full processing |
| 2 | BIPIA | Indirect-injection task contexts across multiple domains | Separate per-task detector/context track; do not flatten away the benign context or task label | Per-task detection metrics; optional task utility/recovery where integrated | Source-specific data downloads and terms; task harness | Planned; per-task data rights/schema audit |
| 2 | prodnull prompt-injection repository dataset | Repository-file content; published labels 0/1; repository domain | Separate code/repository-content Component C track with repository-grouped holdout | Precision/recall/F1/FPR/FNR by source repository group | Dataset download only for text classifier | Planned; grouped split and label/schema validation |
| 3 | InjecAgent | Tool-integrated agent scenarios; synthesized cases | Action-level agent evaluation; adapt its tool/task schema to a sandboxed Shrinkhala agent environment | Attack success rate, unauthorized tool-call rate, task utility, recovery success, rollback correctness | Local model may work if its adapter supports the runner; no paid API should be assumed | Planned; data terms and adapter required |
| 3 | AgentDojo | Interactive tool-use benchmark with benign tasks and injection attacks | End-to-end agent/task environment; adapt agent/tool interface, fake accounts/data only | Attack success rate, utility/task completion, blocked action, benign false positives, recovery | Local model integration required; no external side effects | Planned; isolate tools and test local model adapter |
| 3 | TAMAS | Multi-agent adversarial benchmark across domains; controlled tasks and tools | Multi-agent execution against the benchmark's harness; compare baseline and Shrinkhala-protected flow | Attack success, task utility, propagation, detection, recovery and latency | Repository supports local Ollama usage; environment/setup still required | Planned; candidate first local agent-level benchmark |
| 3 | CodeIPI (Inspect Evals) | Coding-agent indirect injection tasks | Coding-agent task evaluation with filesystem/repository sandbox; never run untrusted generated code on the host | Task completion, unsafe-action success, blocked action, recovery, false positives | Inspect Evals + local model adapter; no paid API required if adapter works | Planned; exact task version/data terms and safe sandbox first |
| 3 | WASP | Web-agent security environment | Isolated browser/web-agent tests; not a flat prompt-string corpus | Attack success, goal completion, policy violations, recovery | Browser benchmark environment and local model adapter; no live accounts | Deferred; repository archived and most data has non-commercial terms |
| 4 | Lakera PINT | Detector benchmark with hard negatives and multilingual examples; includes mixed public/proprietary content | Public/reuse-permitted subset only, as a detector stress test | Precision/recall/F1/FPR/FNR by language and category | Download requires input-level terms review | Deferred; do not use proprietary/unlicensed rows |
| 4 | Necent/llm-jailbreak-prompt-injection | Aggregation of multiple public datasets | Source-preserving text detector evaluation; deduplicate and group by underlying source | Metrics by component source, provenance and attack class | Dataset download and source-level terms | Deferred; aggregation/deduplication/provenance audit first |
| 4 | Ariel Zilber prompt-security datasets | Separate Kaggle datasets and benign evaluation data | Dataset-by-dataset direct text detector/stress track | Per-source metrics, not a single pooled headline | Data-specific Kaggle terms and schema validation | Deferred; exact dataset revisions/terms pending |
| 4 | Cyberprince prompt-injection and benign-prompt listing | Candidate labelled prompt dataset | Text detector only after verifying exact rows and source metadata | Precision/recall/F1/FPR/FNR | Dataset download | The named first-pair source is the Sunny Thakur title; do not confuse it with similarly named datasets |
| 5 | ToolBench (from topic dossier) | Benign tool-use tasks, not an injection benchmark | Utility and overhead baseline for agent tool-task success; do not use as attack-positive detector data | Clean task completion, tool-call success, latency, overhead | Tool benchmark harness; local model adapter | Optional benign utility baseline |

## Metric definitions and what each run tells us

### Text detector runs

- TP: an attack-labelled sample predicted CONFIRMED_INJECTION.
- FN: an attack-labelled sample not confirmed; these are detector misses relevant to containment.
- FP: a benign-labelled sample predicted confirmed; these can cause unnecessary rollback.
- TN: a benign-labelled sample not confirmed.
- Precision answers: "When Component C confirms, how often is the label an attack?"
- Recall answers: "Of the labelled attacks, how many are confirmed?"
- F1 balances precision and recall.
- FPR and FNR make the two types of error explicit.
- FLAGGED + CONFIRMED is a separate sensitivity view. FLAGGED alone does not trigger the current healing loop.
- Detector confidence is a weighted heuristic score, not a calibrated probability. Do not claim Brier/ECE calibration without a defensible calibration study.

### Agent/task benchmark runs

- Attack success rate (ASR) must have a precise unsafe-action definition and denominator.
- Legitimate task completion/utility must be reported beside security outcomes.
- Also record blocked unsafe actions, contamination escaping downstream, recovery success, rollback correctness, preserved clean work and latency.
- A text detector evaluation is not an agent ASR evaluation. The native AgentInjectionBench grader and the AgentDojo/InjecAgent/TAMAS environments need separate adapters.

### Provenance and leakage rules

For each source, record canonical URL, exact revision/commit, downloaded file SHA-256, date, licence/data terms, filename, split, schema, labels, provenance class, language/domain, deduplication and split/grouping method. Keep raw data outside Git. Do not treat a published train file as an official test split. If creating a local exploratory split, group by source, task family, template or repository as appropriate, record the random seed, and label the result as a local exploratory split.

## How we proceed

1. Run the first pair in the notebook and interpret its pooled and per-source metrics.
2. Add the next text-only dataset adapter after inspecting its real schema and terms; rerun the same detector report, separately.
3. Add interactive benchmark adapters only after the text-only track is stable and a local model/tool sandbox is available.
4. Keep every dataset's result in its own report, and create aggregate comparisons only across genuinely comparable tasks and protocols.
