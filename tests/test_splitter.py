from leanrules.config import ROOT
from leanrules.splitter import parse, render, split_sentences

SAMPLE = """# Title

Intro sentence one. Intro sentence two!

## Rules

- First rule.
- Second rule
  continues here.
* Third rule.

```bash
python tools/check.py
```

## Empty section

Final words.
"""


def test_split_sentences():
    assert split_sentences("One. Two? `Three` is code. done.") == ["One.", "Two?", "`Three` is code. done."]


def test_parse_kinds_sections_and_continuations():
    doc = parse(SAMPLE)
    kinds = [(r.kind, r.section, r.text) for r in doc.rules]
    assert kinds[0] == ("sentence", "Title", "Intro sentence one.")
    assert kinds[1] == ("sentence", "Title", "Intro sentence two!")
    assert kinds[2] == ("bullet", "Rules", "First rule.")
    assert kinds[3] == ("bullet", "Rules", "Second rule continues here.")
    assert kinds[4] == ("bullet", "Rules", "Third rule.")
    assert kinds[5][0] == "code" and "python tools/check.py" in kinds[5][2]
    assert kinds[6] == ("sentence", "Empty section", "Final words.")
    assert [r.id for r in doc.rules] == [f"R{i:03d}" for i in range(1, 8)]


def test_render_subset_drops_empty_sections_keeps_title():
    doc = parse(SAMPLE)
    out = render(doc, {"R003", "R005"})
    assert out == "# Title\n\n## Rules\n\n- First rule.\n* Third rule.\n"


def test_render_nothing_gives_title_only_or_empty():
    doc = parse(SAMPLE)
    assert render(doc, set()) == "# Title\n"
    assert render(doc, set(), keep_title=False) == ""


def test_render_all_rules_reproduces_real_claude_md():
    text = (ROOT / "testrepo" / "CLAUDE.md").read_text(encoding="utf-8")
    doc = parse(text)
    assert render(doc, {r.id for r in doc.rules}) == text


def test_crlf_input_is_handled():
    doc = parse(SAMPLE.replace("\n", "\r\n"))
    assert len(doc.rules) == 7
