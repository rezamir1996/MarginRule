"""Direct-mode tests for MarginRule. No network, no Studio: the GenVM runs in memory.

ASCII only.
"""

import pytest

PROMPT = r"(?s).*the one that states the revenue.*"

# s1 revenue 800,000 / s2 cost 600,000 / s3 the percentage
MARGIN = (
    "Group revenue for the year was 800,000. "
    "Cost of sales was 600,000. "
    "Gross margin came to 25 percent."
)

MARKUP = (
    "Group revenue for the year was 800,000. "
    "Cost of sales was 600,000. "
    "Gross margin came to 33 percent."
)

WRONG = (
    "Group revenue for the year was 800,000. "
    "Cost of sales was 600,000. "
    "Gross margin came to 40 percent."
)


def _helpers():
    """Load the pure helpers without the GenVM, so the arithmetic is tested directly."""
    import pathlib

    source = pathlib.Path("contracts/margin_rule.py").read_text()
    head = source.split("# ------------------------------------------------------------------- contract")[0]
    head = head.split("from genlayer import *")[1]
    namespace = {}
    exec(compile(head, "margin_rule_helpers", "exec"), namespace)
    return namespace


def _run(direct_deploy, label="pricing"):
    return direct_deploy("contracts/margin_rule.py", label)


def _say(revenue, cost, percent):
    return (
        '{"revenue": '
        + str(revenue)
        + ', "cost": '
        + str(cost)
        + ', "percent": '
        + str(percent)
        + "}"
    )


# ------------------------------------------------------------------ helpers only
def test_a_percentage_is_rounded_with_integers_only():
    _rounded_percent = _helpers()["_rounded_percent"]

    assert _rounded_percent(200000, 800000) == 25
    assert _rounded_percent(200000, 600000) == 33
    assert _rounded_percent(334, 1000) == 33
    assert _rounded_percent(-500, 500) == -100
    assert _rounded_percent(1, 8) == 13
    assert _rounded_percent(5, 0) == 0


def test_figures_are_read_whole_and_signed():
    _figures = _helpers()["_figures"]

    assert _figures("revenue was 800,000") == ([800000], False)
    assert _figures("the loss was -12,000 in the year") == ([-12000], False)
    assert _figures("margin was 12.5 percent") == ([], True)
    assert _figures("no numbers here") == ([], False)


def test_a_year_is_recognised_but_a_small_amount_is_not():
    _is_year = _helpers()["_is_year"]

    assert _is_year(2026) is True
    assert _is_year(1900) is True
    assert _is_year(1200) is False
    assert _is_year(999) is False
    assert _is_year(2100) is True
    assert _is_year(2101) is False


def test_a_minus_after_a_word_is_kept_as_a_sign():
    _flat = _helpers()["_flat"]

    assert _flat("the loss was -12,000") == "the loss was -12,000"
    assert _flat("the - and the 4,000") == "the and the 4,000"


# ------------------------------------------------------------- the declared base
def test_a_true_margin_matches_the_revenue_basis(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3))

    assert gate.check("m1", MARGIN, "revenue") == "MATCH"
    assert gate.is_on_basis("m1") is True
    assert gate.basis_of("m1") == "revenue"
    assert gate.actual_of("m1") == "revenue"
    assert gate.stated_of("m1") == "25"
    assert gate.revenue_of("m1") == "25|r1:800000"
    assert gate.cost_of("m1") == "33|c2:600000"
    assert gate.counts_of("m1") == "25,33,0"
    assert gate.unit_count_of("m1") == 3


def test_the_same_report_under_the_other_basis_is_wrong(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3))

    assert gate.check("m2", MARGIN, "cost") == "WRONG_BASE"
    assert gate.is_on_basis("m2") is False
    assert gate.basis_of("m2") == "cost"
    assert gate.actual_of("m2") == "revenue"
    assert gate.counts_of("m2") == "25,33,8"


def test_a_markup_is_named_as_the_cost_base(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3))

    assert gate.check("m3", MARKUP, "revenue") == "WRONG_BASE"
    assert gate.is_on_basis("m3") is False
    assert gate.actual_of("m3") == "cost"
    assert gate.stated_of("m3") == "33"


def test_a_markup_under_a_cost_policy_matches(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3))

    assert gate.check("m4", MARKUP, "cost") == "MATCH"
    assert gate.is_on_basis("m4") is True
    assert gate.actual_of("m4") == "cost"


def test_a_percentage_that_follows_neither_base_is_off(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3))

    assert gate.check("m5", WRONG, "revenue") == "OFF"
    assert gate.is_on_basis("m5") is False
    assert gate.actual_of("m5") == ""
    assert gate.counts_of("m5") == "25,33,15"


def test_a_loss_is_a_negative_percentage(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = "Revenue was 100. Total cost was 150. The margin was -50 percent."
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3))

    assert gate.check("m6", text, "revenue") == "MATCH"
    assert gate.stated_of("m6") == "-50"
    assert gate.counts_of("m6") == "-50,-33,0"


def test_a_rounded_percentage_is_accepted(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = "Revenue for the quarter was 1,000. Cost of sales was 666. Margin was 33 percent."
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3))

    assert gate.check("m7", text, "revenue") == "MATCH"
    assert gate.counts_of("m7") == "33,50,0"


def test_one_figure_on_both_bases_matches_either_policy(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = "Revenue was 500. Cost was 500. The margin was 0 percent."
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3))

    assert gate.check("m8", text, "revenue") == "MATCH"
    assert gate.actual_of("m8") == "both"
    assert gate.check("m9", text, "cost") == "MATCH"


def test_a_zero_revenue_leaves_that_base_undefined(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = "Revenue was 0 in the year. Cost of sales was 500. The margin was -100 percent."
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3))

    assert gate.check("m10", text, "cost") == "MATCH"
    assert gate.revenue_of("m10") == ""
    assert gate.actual_of("m10") == "cost"


def test_a_zero_revenue_under_a_revenue_policy_is_wrong(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = "Revenue was 0 in the year. Cost of sales was 500. The margin was -100 percent."
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3))

    assert gate.check("m11", text, "revenue") == "WRONG_BASE"
    assert gate.is_on_basis("m11") is False


def test_a_zero_cost_leaves_the_cost_base_undefined(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = "Revenue was 100. Cost of sales was 0 for the year. The margin was 100 percent."
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3))

    assert gate.check("m12", text, "revenue") == "MATCH"
    assert gate.cost_of("m12") == ""
    assert gate.counts_of("m12") == "100,0,0"


def test_a_year_in_a_sentence_is_not_an_amount(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = "Revenue for 2026 was 800,000. Cost of sales in 2026 was 600,000. Margin 25 percent."
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3))

    assert gate.check("m13", text, "revenue") == "MATCH"
    assert gate.revenue_of("m13") == "25|r1:800000"


# ---------------------------------------------------------------- the silence
def test_no_cost_sentence_is_no_figures(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = "Group revenue for the year was 800,000. Gross margin came to 25 percent."
    direct_vm.mock_llm(PROMPT, _say(1, 0, 2))

    assert gate.check("m14", text, "revenue") == "NO_FIGURES"
    assert gate.is_on_basis("m14") is False
    assert gate.counts_of("m14") == "0,0,0"


def test_no_percentage_sentence_is_no_figures(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = "Group revenue was 800,000. Cost of sales was 600,000. The board met in March."
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3))

    assert gate.check("m15", text, "revenue") == "NO_FIGURES"
    assert gate.actual_of("m15") == ""


def test_a_revenue_sentence_without_a_figure_is_no_figures(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = "Revenue was as stated above. Cost of sales was 600,000. Margin 25 percent."
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3))

    assert gate.check("m16", text, "revenue") == "NO_FIGURES"


# ---------------------------------------------------------------- unusable reads
def test_two_figures_in_one_sentence_are_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = "Revenue was 800,000 against 700,000 last year. Cost 600,000. Margin 25 percent."
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3))

    assert gate.check("u1", text, "revenue") == "UNUSABLE"


def test_a_decimal_in_the_revenue_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = "Revenue was 800,000.50 for the year. Cost was 600,000. Margin 25 percent."
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3))

    assert gate.check("u2", text, "revenue") == "UNUSABLE"
    assert gate.counts_of("u2") == "0,0,0"


def test_a_percentage_outside_the_range_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    text = "Revenue was 800,000. Cost was 600,000. The margin was 150 percent."
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3))

    assert gate.check("u3", text, "revenue") == "UNUSABLE"


def test_prose_instead_of_findings_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, "The first line is revenue, then cost, then the percentage.")

    assert gate.check("u4", MARGIN, "revenue") == "UNUSABLE"


def test_a_missing_slot_is_read_as_no_sentence(direct_vm, direct_deploy):
    """An omitted slot means the model named no sentence, which is silence, not nonsense."""
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, '{"revenue": 1, "cost": 2}')

    assert gate.check("u5", MARGIN, "revenue") == "NO_FIGURES"
    assert gate.is_on_basis("u5") is False


def test_a_slot_given_as_text_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, '{"revenue": "1", "cost": 2, "percent": 3}')

    assert gate.check("u6", MARGIN, "revenue") == "UNUSABLE"


def test_a_sentence_outside_the_document_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 9, 3))

    assert gate.check("u7", MARGIN, "revenue") == "UNUSABLE"


def test_a_negative_sentence_number_is_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(-1, 2, 3))

    assert gate.check("u8", MARGIN, "revenue") == "UNUSABLE"


# -------------------------------------------------------------------- validator
def test_validator_agrees_on_the_derived_signal(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3))
    gate.check("v1", MARGIN, "revenue")

    assert direct_vm.run_validator() is True


def test_validator_rejects_a_slot_the_leader_changed(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3))
    gate.check("v2", MARGIN, "revenue")

    assert direct_vm.run_validator(leader_result={"signal": "OK:r=2|c=1|p=3"}) is False


def test_validator_rejects_a_reading_reported_as_unusable(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3))
    gate.check("v3", MARGIN, "revenue")

    assert direct_vm.run_validator(leader_result={"signal": "UNUSABLE"}) is False


def test_validator_rejects_a_payload_without_a_signal(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3))
    gate.check("v4", MARGIN, "revenue")

    assert direct_vm.run_validator(leader_result={"revenue": 1}) is False


def test_validator_rejects_a_leader_that_errored(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3))
    gate.check("v5", MARGIN, "revenue")

    assert direct_vm.run_validator(leader_error=RuntimeError("boom")) is False


# --------------------------------------------------------------------- refusals
def test_an_unknown_case_fails_closed(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    assert gate.is_on_basis("never-seen") is False
    assert gate.verdict_of("never-seen") == ""
    assert gate.basis_of("never-seen") == ""
    assert gate.actual_of("never-seen") == ""
    assert gate.counts_of("never-seen") == ""


def test_both_bases_are_the_only_accepted_values(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    with direct_vm.expect_revert("BAD_BASIS"):
        gate.check("x1", MARGIN, "profit")
    with direct_vm.expect_revert("BAD_BASIS"):
        gate.check("x2", MARGIN, "Revenue")


def test_a_case_is_checked_once(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3))
    gate.check("x3", MARGIN, "revenue")
    with direct_vm.expect_revert("CASE_EXISTS"):
        gate.check("x3", MARGIN, "revenue")


def test_a_case_id_with_spaces_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    with direct_vm.expect_revert("BAD_CASE_ID"):
        gate.check("bad id", MARGIN, "revenue")


def test_a_short_document_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    with direct_vm.expect_revert("BAD_TEXT"):
        gate.check("x4", "too short", "revenue")


def test_a_document_with_no_words_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    with direct_vm.expect_revert("NO_UNITS"):
        gate.check("x5", "." * 24, "revenue")


def test_a_document_with_too_many_sentences_is_refused(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    pieces = []
    for index in range(61):
        pieces.append("Item " + str(index) + " was noted in the review.")
    with direct_vm.expect_revert("TOO_MANY_UNITS"):
        gate.check("x6", " ".join(pieces), "revenue")


# ----------------------------------------------------------------------- views
def test_the_views_describe_the_deployment(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    assert gate.site_name() == "pricing"
    assert gate.case_count() == 0
    assert gate.config() == "pricing|0 cases"


def test_the_sentences_are_readable_after_the_check(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3))
    gate.check("y1", MARKUP, "revenue")

    assert gate.unit_count_of("y1") == 3
    assert gate.unit_text("y1", 1) == "group revenue for the year was 800,000"
    assert gate.unit_text("y1", 3) == "gross margin came to 33 percent"
    assert gate.unit_text("y1", 4) == ""
    assert gate.case_count() == 1
    assert gate.config() == "pricing|1 cases"


def test_two_policies_on_one_deployment_are_independent(direct_vm, direct_deploy):
    gate = _run(direct_deploy)
    direct_vm.mock_llm(PROMPT, _say(1, 2, 3))
    gate.check("y2", MARKUP, "revenue")
    gate.check("y3", MARKUP, "cost")

    assert gate.verdict_of("y2") == "WRONG_BASE"
    assert gate.verdict_of("y3") == "MATCH"
    assert gate.is_on_basis("y2") is False
    assert gate.is_on_basis("y3") is True
    assert gate.case_count() == 2
    assert gate.config() == "pricing|2 cases"


def test_the_site_label_is_the_deployed_value(direct_vm, direct_deploy):
    gate = _run(direct_deploy, "audit")

    assert gate.site_name() == "audit"
    assert gate.config() == "audit|0 cases"


def test_a_short_site_label_is_refused(direct_vm, direct_deploy):
    with pytest.raises(Exception, match="BAD_SITE_LABEL"):
        direct_deploy("contracts/margin_rule.py", "ab")
