"""Build the trimmed file and the ablation files from labelled rules."""
from __future__ import annotations

from .labeller import Label, RuleLabel
from .splitter import ParsedDoc, render

# The trimmed file keeps only these labels. overview, duplicate, obvious_from_code and other are dropped.
KEEP_IN_TRIMMED = {Label.non_standard_practice, Label.command_or_tooling}


def trimmed_ids(doc: ParsedDoc, labels: dict[str, RuleLabel]) -> set[str]:
    return {r.id for r in doc.rules if labels[r.id].label in KEEP_IN_TRIMMED}


def minus_group_ids(doc: ParsedDoc, labels: dict[str, RuleLabel], group: Label) -> set[str]:
    """FULL minus one label group. Duplicates that repeat a removed rule are removed too, otherwise a
    short reminder such as "Remember: money is cents" would leak the removed group back in."""
    removed = {r.id for r in doc.rules if labels[r.id].label == group}
    for r in doc.rules:
        lab = labels[r.id]
        if lab.label == Label.duplicate and lab.duplicate_of in removed:
            removed.add(r.id)
    return {r.id for r in doc.rules} - removed


def build_contexts(doc: ParsedDoc, labels: dict[str, RuleLabel]) -> dict[str, str]:
    """All context files used in the experiment, keyed by condition name."""
    all_ids = {r.id for r in doc.rules}
    return {
        "full": render(doc, all_ids),
        "trimmed": render(doc, trimmed_ids(doc, labels)),
        "none": "",
        "minus_overview": render(doc, minus_group_ids(doc, labels, Label.overview)),
        "minus_nonstandard": render(doc, minus_group_ids(doc, labels, Label.non_standard_practice)),
        "minus_commands": render(doc, minus_group_ids(doc, labels, Label.command_or_tooling)),
    }
