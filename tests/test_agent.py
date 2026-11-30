"""Agent tools and loop with a fake container and a fake Gemini client (mocks: unit tests only)."""
from types import SimpleNamespace

import pytest

from leanrules.agent import (RepoTools, build_system_prompt, resolve_path, run_agent, tool_declarations,
                             truncate)
from leanrules.pricing import Usage


def test_resolve_path_stays_inside_repo():
    assert resolve_path("ledgerlite/money.py") == "/repo/ledgerlite/money.py"
    assert resolve_path(".") == "/repo"
    assert resolve_path(None) == "/repo"
    assert resolve_path("/repo/tests/../tools/check.py") == "/repo/tools/check.py"
    for bad in ["../etc/passwd", "/etc/passwd", "/repository", "tests/../../hidden"]:
        with pytest.raises(PermissionError):
            resolve_path(bad)


def test_truncate_keeps_head_and_tail():
    text = "a" * 50 + "b" * 50
    out = truncate(text, 20)
    assert out.startswith("a" * 10) and out.endswith("b" * 10) and "80 characters cut" in out
    assert truncate("short", 20) == "short"


def test_system_prompt_contains_context_only_when_given():
    assert "<instructions" not in build_system_prompt("")
    assert "<instructions" not in build_system_prompt("   \n")
    p = build_system_prompt("Use money.to_cents()")
    assert "Use money.to_cents()" in p and "<instructions" in p


def test_tool_declarations_names():
    names = [f.name for f in tool_declarations()[0].function_declarations]
    assert names == ["list_files", "read_file", "write_file", "edit_file", "run_command", "finish"]


class FakeContainer:
    def __init__(self, files):
        self.files = dict(files)
        self.commands = []

    def read_file(self, path):
        if path not in self.files:
            raise FileNotFoundError(path)
        return self.files[path]

    def write_file(self, path, content):
        self.files[path] = content

    def exec(self, command, timeout=120, **kw):
        self.commands.append(command)
        return 0, "fake output"


def test_edit_file_requires_exactly_one_match():
    c = FakeContainer({"/repo/a.py": "x = 1\nx = 1\ny = 2\n"})
    tools = RepoTools(c)
    assert "occurs 2 times" in tools.call("edit_file", {"path": "a.py", "old_text": "x = 1", "new_text": "z"})
    assert tools.call("edit_file", {"path": "a.py", "old_text": "y = 2", "new_text": "y = 3"}) == "edited a.py"
    assert c.files["/repo/a.py"].endswith("y = 3\n")


def test_tool_errors_are_returned_not_raised():
    tools = RepoTools(FakeContainer({}))
    assert tools.call("read_file", {"path": "missing.py"}).startswith("ERROR")
    assert tools.call("read_file", {"path": "../../etc/passwd"}).startswith("ERROR")
    assert tools.call("read_file", {}).startswith("ERROR: bad arguments")
    assert tools.call("delete_everything", {}).startswith("ERROR: unknown tool")
    assert tools.call("_audit", {}).startswith("ERROR: unknown tool")


def part(text=None, call=None):
    fc = SimpleNamespace(name=call[0], args=call[1]) if call else None
    return SimpleNamespace(text=text, thought=False, function_call=fc)


def response(*parts):
    content = SimpleNamespace(role="model", parts=list(parts))
    return SimpleNamespace(candidates=[SimpleNamespace(content=content, finish_reason="STOP")])


class FakeGemini:
    def __init__(self, responses):
        self.responses = list(responses)
        self.seen = []

    def generate(self, contents, config, purpose):
        self.seen.append(list(contents))
        return self.responses.pop(0), Usage(calls=1, input_tokens=100, output_tokens=10, total_tokens=110)


def test_agent_loop_executes_tools_and_stops_on_finish():
    c = FakeContainer({"/repo/a.py": "old\n"})
    fake = FakeGemini([
        response(part(call=("edit_file", {"path": "a.py", "old_text": "old", "new_text": "new"}))),
        response(part(text="done"), part(call=("finish", {"summary": "changed a.py"}))),
    ])
    res = run_agent("task", "ctx", RepoTools(c), fake, max_steps=10, thinking_level="low")
    assert c.files["/repo/a.py"] == "new\n"
    assert (res.steps, res.tool_calls, res.stop_reason, res.summary) == (2, 2, "finish", "changed a.py")
    assert res.usage.calls == 2 and res.usage.total_tokens == 220
    # history: user task, model call, tool response -> second model call sees 3 contents
    assert len(fake.seen[1]) == 3


def test_agent_nudges_once_then_stops_on_text_only():
    fake = FakeGemini([response(part(text="I think it's fine")), response(part(text="Still fine"))])
    res = run_agent("task", "", RepoTools(FakeContainer({})), fake, max_steps=10, thinking_level="low")
    assert res.stop_reason == "text_only" and res.steps == 2


def test_agent_step_limit():
    fake = FakeGemini([response(part(call=("list_files", {}))) for _ in range(3)])
    res = run_agent("task", "", RepoTools(FakeContainer({})), fake, max_steps=3, thinking_level="low")
    assert res.stop_reason == "step_limit" and res.steps == 3 and res.tool_calls == 3
