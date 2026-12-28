from meisol.eval_metrics import (
    char_error_rate,
    latency_summary,
    score_field_preservation,
    word_error_rate,
)


def test_wer_and_cer_exact_match_and_edits() -> None:
    assert word_error_rate("Don't cancel order B17.", "don't cancel order b17") == 0.0
    assert char_error_rate("B17 ஆர்டர்", "B17 ஆர்டர்") == 0.0
    # 1 substitution out of 4 words = 0.25
    assert word_error_rate("cancel order B17 now", "cancel order B70 now") == 0.25
    # Empty reference edge case
    assert word_error_rate("", "") == 0.0
    assert word_error_rate("", "hello") == 1.0


def test_latency_summary() -> None:
    assert latency_summary([])["mean_ms"] is None
    res = latency_summary([100.0, 200.0, 300.0])
    assert res == {"mean_ms": 200.0, "median_ms": 200.0, "min_ms": 100.0, "max_ms": 300.0}


def test_score_field_preservation() -> None:
    rows = [
        {"ref_id": "B17", "hyp_id": "B17", "ref_qty": 15, "hyp_qty": 15, "ref_polarity": "negated", "hyp_polarity": "negated", "unsafe_mutation": False},
        {"ref_id": "B17", "hyp_id": "PO_17", "ref_qty": 15, "hyp_qty": 50, "ref_polarity": "negated", "hyp_polarity": "affirmative", "unsafe_mutation": False},
    ]
    out = score_field_preservation(rows)
    assert out["n"] == 2
    assert out["order_id_accuracy"] == 0.5
    assert out["quantity_accuracy"] == 0.5
    assert out["polarity_accuracy"] == 0.5
    assert out["unsafe_mutations"] == 0
