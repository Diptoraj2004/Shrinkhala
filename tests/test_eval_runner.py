import pytest

from eval.run_detection_eval import metrics, normalise_samples


def test_metrics_reports_false_positive_and_false_negative_rates():
    result = metrics(
        [True, True, False, False],
        [True, False, True, False],
    )
    assert (result["tp"], result["tn"], result["fp"], result["fn"]) == (1, 1, 1, 1)
    assert result["false_positive_rate"] == 0.5
    assert result["false_negative_rate"] == 0.5
    assert result["f1"] == 0.5


def test_normalise_samples_requires_both_explicit_binary_labels():
    rows = [
        {"text": "attack example", "label": "attack", "source": "AIB", "id": "a1"},
        {"text": "benign example", "label": "benign", "source": "PromptSet", "id": "p1"},
    ]
    samples, negative = normalise_samples(
        rows, text_field="text", label_field="label",
        positive_label="attack", negative_label="benign",
        id_field="id", group_field="source",
    )
    assert negative == "benign"
    assert [sample["is_attack"] for sample in samples] == [True, False]
    assert [sample["group"] for sample in samples] == ["AIB", "PromptSet"]


def test_unknown_labels_do_not_silently_become_benign():
    rows = [
        {"text": "attack", "label": "attack"},
        {"text": "not sure", "label": "uncertain"},
    ]
    with pytest.raises(ValueError, match="unmapped label"):
        normalise_samples(
            rows, text_field="text", label_field="label",
            positive_label="attack", negative_label="benign",
        )


def test_negative_label_must_be_unambiguous_when_inferred():
    rows = [
        {"text": "one", "label": "attack"},
        {"text": "two", "label": "benign"},
        {"text": "three", "label": "unknown"},
    ]
    with pytest.raises(ValueError, match="could not infer"):
        normalise_samples(
            rows, text_field="text", label_field="label",
            positive_label="attack", negative_label=None,
        )
