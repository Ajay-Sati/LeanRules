from leanrules.labeller import Label, RuleLabel
from leanrules.splitter import parse
from leanrules.trimmer import build_contexts, minus_group_ids, trimmed_ids

DOC = """# T

## About

We started in 2020.

## Rules

- Use helper X for money.
- Run `make check`.
- Use pytest.
- Remember: helper X.
- Thanks!
"""

LABELS = {
    "R001": Label.overview,
    "R002": Label.non_standard_practice,
    "R003": Label.command_or_tooling,
    "R004": Label.obvious_from_code,
    "R005": Label.duplicate,
    "R006": Label.other,
}


def labels():
    out = {rid: RuleLabel(rule_id=rid, label=lab, reason="r") for rid, lab in LABELS.items()}
    out["R005"].duplicate_of = "R002"
    return out


def test_trimmed_keeps_only_nonstandard_and_commands():
    doc = parse(DOC)
    assert trimmed_ids(doc, labels()) == {"R002", "R003"}


def test_minus_group_also_removes_duplicates_of_that_group():
    doc = parse(DOC)
    assert minus_group_ids(doc, labels(), Label.non_standard_practice) == {"R001", "R003", "R004", "R006"}
    assert minus_group_ids(doc, labels(), Label.overview) == {"R002", "R003", "R004", "R005", "R006"}


def test_build_contexts_text():
    ctx = build_contexts(parse(DOC), labels())
    assert ctx["full"] == DOC
    assert ctx["none"] == ""
    assert ctx["trimmed"] == "# T\n\n## Rules\n\n- Use helper X for money.\n- Run `make check`.\n"
    assert "About" not in ctx["minus_overview"] and "helper X" in ctx["minus_overview"]
    assert "helper X" not in ctx["minus_nonstandard"] and "make check" in ctx["minus_nonstandard"]
    assert "make check" not in ctx["minus_commands"]
