"""Label every rule with Gemini structured output, validated by Pydantic."""
from __future__ import annotations

import json
from enum import Enum

from google.genai import types
from pydantic import BaseModel, Field, field_validator

from .splitter import Rule


class Label(str, Enum):
    overview = "overview"
    non_standard_practice = "non_standard_practice"
    command_or_tooling = "command_or_tooling"
    duplicate = "duplicate"
    obvious_from_code = "obvious_from_code"
    other = "other"


class RuleLabel(BaseModel):
    rule_id: str = Field(description="The id of the rule, e.g. R007.")
    label: Label
    reason: str = Field(description="One short line explaining the label.")
    duplicate_of: str | None = Field(
        default=None, description="For label 'duplicate': the id of the EARLIER rule it repeats.")

    @field_validator("reason")
    @classmethod
    def one_line(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("reason must not be empty")
        return v[:300]


class LabelResponse(BaseModel):
    labels: list[RuleLabel]


LABEL_GUIDE = """\
Labels (choose exactly one per rule):
- overview: background about the project - what it is, history, vision, roadmap, architecture or
  module layout, people. Describes the project; it is not an instruction that changes how code is written.
- non_standard_practice: a project-specific rule or convention that a capable developer would NOT
  reliably infer from the code or from normal Python practice, and that changes how code must be
  written (required helper functions, mandatory conventions, forbidden constructs, formats that tests or
  other code depend on).
- command_or_tooling: how to run tests, checks, linters or builds; project-specific commands, scripts or tools.
- duplicate: says again something already said by an EARLIER rule in the file. Only the later copy is a
  duplicate; set duplicate_of to the earlier rule's id. The earlier copy gets its normal label.
- obvious_from_code: an agent would see this at once from the repository itself (for example the
  language version in pyproject.toml, the test framework, the folder layout, the fact that a class is a
  dataclass), or it is a generic good-practice rule that any competent developer follows anyway.
- other: anything else (greetings, meta text about this file, process notes such as git or code review
  etiquette that do not affect the code).
"""

SYSTEM = (
    "You audit instruction files (CLAUDE.md / AGENTS.md) that coding agents read before every task. "
    "Research shows long overviews in these files raise cost without raising task success, while "
    "genuinely non-standard project rules and commands are useful. Classify each rule carefully. "
    "Judge 'obvious_from_code' against the repository view you are given."
)


def build_prompt(rules: list[Rule], repo_view: str) -> str:
    rule_lines = "\n".join(
        json.dumps({"rule_id": r.id, "section": r.section, "text": r.text}, ensure_ascii=False)
        for r in rules)
    return (f"{LABEL_GUIDE}\n"
            f"=== REPOSITORY VIEW (the instruction file itself is not included) ===\n{repo_view}\n\n"
            f"=== RULES TO LABEL (one JSON object per line, in file order) ===\n{rule_lines}\n\n"
            "Return one label object for every rule_id above, in the same order.")


def parse_label_response(text: str, rule_ids: list[str]) -> dict[str, RuleLabel]:
    """Validate the model's JSON with Pydantic and keep only known ids (first answer wins)."""
    resp = LabelResponse.model_validate_json(text)
    known = set(rule_ids)
    out: dict[str, RuleLabel] = {}
    for item in resp.labels:
        if item.rule_id in known and item.rule_id not in out:
            if item.label != Label.duplicate:
                item.duplicate_of = None
            out[item.rule_id] = item
    return out


def label_rules(rules: list[Rule], repo_view: str, gemini, thinking_level: str = "low",
                max_rounds: int = 3) -> tuple[dict[str, RuleLabel], list]:
    """Label all rules. Rules the model skipped are asked again (up to max_rounds).
    Returns (labels by rule id, list of Usage objects)."""
    config = types.GenerateContentConfig(
        system_instruction=SYSTEM,
        response_mime_type="application/json",
        response_json_schema=LabelResponse.model_json_schema(),
        thinking_config=types.ThinkingConfig(thinking_level=thinking_level),
    )
    labels: dict[str, RuleLabel] = {}
    usages = []
    pending = list(rules)
    for _ in range(max_rounds):
        if not pending:
            break
        resp, usage = gemini.generate(build_prompt(pending, repo_view), config, purpose="label_rules")
        usages.append(usage)
        labels.update(parse_label_response(resp.text, [r.id for r in pending]))
        pending = [r for r in rules if r.id not in labels]
    if pending:
        raise RuntimeError(f"model did not label: {[r.id for r in pending]}")
    # A duplicate must point to an earlier, existing rule; otherwise it is not a valid duplicate.
    order = {r.id: i for i, r in enumerate(rules)}
    for rid, lab in labels.items():
        if lab.label == Label.duplicate and (lab.duplicate_of not in order
                                             or order[lab.duplicate_of] >= order[rid]):
            lab.reason = f"{lab.reason} [duplicate_of invalid: {lab.duplicate_of}]"
            lab.duplicate_of = None
    return labels, usages
