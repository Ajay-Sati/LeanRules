"""A minimal coding agent: Gemini + function calling + tools that run inside the task's container.

The context file (full / trimmed / none / ablation) goes into the system prompt. Everything else
(prompt, tools, step limit, thinking level) is identical across conditions.
"""
from __future__ import annotations

import json
import posixpath
import time
from dataclasses import dataclass, field

from google.genai import types

from .pricing import Usage

REPO = "/repo"

BASE_SYSTEM_PROMPT = """\
You are an autonomous coding agent working on a Python repository located at /repo inside a Linux
container (no internet access). Complete the user's task by inspecting and editing files with the tools
provided. Paths are relative to /repo. You can call several tools in one turn (for example to read
several files at once). Make the change, check that it works, and then call the `finish` tool with a
one-sentence summary. Do not ask the user questions; nobody will answer them.
"""

CONTEXT_WRAPPER = """
The repository contains an instruction file for coding agents. Its full content follows.
<instructions file="CLAUDE.md">
{context}
</instructions>
"""

NUDGE = "Continue working on the task using the tools. When you are completely done, call `finish`."


def _obj(props: dict, required: list[str]) -> dict:
    return {"type": "object", "properties": props, "required": required}


TOOL_SPECS = [
    ("list_files", "List files under a directory of the repository (recursive).",
     _obj({"path": {"type": "string", "description": "Directory relative to /repo. Default '.'."}}, [])),
    ("read_file", "Read a text file from the repository.",
     _obj({"path": {"type": "string"}}, ["path"])),
    ("write_file", "Create or overwrite a file with the given full content.",
     _obj({"path": {"type": "string"}, "content": {"type": "string"}}, ["path", "content"])),
    ("edit_file", "Replace one exact occurrence of old_text with new_text in a file. old_text must "
                  "match the file exactly (including indentation) and occur exactly once.",
     _obj({"path": {"type": "string"}, "old_text": {"type": "string"},
           "new_text": {"type": "string"}}, ["path", "old_text", "new_text"])),
    ("run_command", "Run a shell command in /repo (for example to run tests) and return its output.",
     _obj({"command": {"type": "string"}}, ["command"])),
    ("finish", "Call this when the task is complete.",
     _obj({"summary": {"type": "string"}}, ["summary"])),
]


def tool_declarations() -> list[types.Tool]:
    return [types.Tool(function_declarations=[
        types.FunctionDeclaration(name=n, description=d, parameters_json_schema=s)
        for n, d, s in TOOL_SPECS])]


def build_system_prompt(context: str) -> str:
    if not context.strip():
        return BASE_SYSTEM_PROMPT
    return BASE_SYSTEM_PROMPT + CONTEXT_WRAPPER.format(context=context.strip())


def resolve_path(path: str | None) -> str:
    """Map a user path to an absolute path inside /repo; refuse anything that escapes it."""
    path = (path or ".").strip() or "."
    full = posixpath.normpath(path if path.startswith("/") else posixpath.join(REPO, path))
    if full != REPO and not full.startswith(REPO + "/"):
        raise PermissionError(f"path {path!r} is outside /repo")
    return full


def truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    half = limit // 2
    return f"{text[:half]}\n... [{len(text) - limit} characters cut] ...\n{text[-half:]}"


class RepoTools:
    """Executes the agent's tool calls inside a container."""

    def __init__(self, container, max_chars: int = 6000, timeout: int = 120):
        self.c = container
        self.max_chars = max_chars
        self.timeout = timeout

    def list_files(self, path: str = ".") -> str:
        root = resolve_path(path)
        code, out = self.c.exec(
            f"find '{root}' -type f -not -path '*/.git/*' -not -path '*/__pycache__/*' "
            f"-not -path '*/.pytest_cache/*' | sed 's#^{REPO}/##' | sort | head -400")
        return out if code == 0 else f"ERROR: {out}"

    def read_file(self, path: str) -> str:
        return self.c.read_file(resolve_path(path))

    def write_file(self, path: str, content: str) -> str:
        self.c.write_file(resolve_path(path), content)
        return f"wrote {len(content)} characters to {path}"

    def edit_file(self, path: str, old_text: str, new_text: str) -> str:
        full = resolve_path(path)
        text = self.c.read_file(full)
        count = text.count(old_text)
        if count != 1:
            return (f"ERROR: old_text occurs {count} times in {path}; it must occur exactly once. "
                    "Read the file and copy the text exactly.")
        self.c.write_file(full, text.replace(old_text, new_text, 1))
        return f"edited {path}"

    def run_command(self, command: str) -> str:
        code, out = self.c.exec(command, timeout=self.timeout)
        return f"exit code {code}\n{out}"

    def call(self, name: str, args: dict) -> str:
        if name == "finish":
            return "ok"
        fn = getattr(self, name, None)
        if fn is None or name.startswith("_") or name == "call":
            return f"ERROR: unknown tool {name!r}"
        try:
            return truncate(fn(**args), self.max_chars)
        except TypeError as e:
            return f"ERROR: bad arguments for {name}: {e}"
        except (OSError, PermissionError) as e:
            return f"ERROR: {e}"


@dataclass
class AgentResult:
    steps: int = 0                 # model calls
    tool_calls: int = 0
    stop_reason: str = ""          # finish | step_limit | text_only | budget
    summary: str = ""
    usage: Usage = field(default_factory=Usage)
    seconds: float = 0.0
    transcript: list[dict] = field(default_factory=list)


def run_agent(task_statement: str, context: str, tools: RepoTools, gemini, *, max_steps: int,
              thinking_level: str, temperature: float = 1.0, purpose: str = "agent") -> AgentResult:
    """Run the agent loop. BudgetExceeded is propagated to the caller."""
    config = types.GenerateContentConfig(
        system_instruction=build_system_prompt(context),
        tools=tool_declarations(),
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        thinking_config=types.ThinkingConfig(thinking_level=thinking_level),
        temperature=temperature,
    )
    contents: list[types.Content] = [types.Content(role="user", parts=[types.Part(text=task_statement)])]
    result = AgentResult()
    t0 = time.time()
    nudged = False
    while result.steps < max_steps:
        resp, usage = gemini.generate(contents, config, purpose=purpose)
        result.steps += 1
        result.usage.add(usage)
        cand = resp.candidates[0] if resp.candidates else None
        content = cand.content if cand is not None else None
        parts = (content.parts or []) if content is not None else []
        calls = [p.function_call for p in parts if p.function_call]
        text = "".join(p.text for p in parts if p.text and not p.thought)
        result.transcript.append({"step": result.steps, "text": text[:2000],
                                  "finish_reason": str(getattr(cand, "finish_reason", None)),
                                  "calls": [{"name": c.name, "args": dict(c.args or {})} for c in calls],
                                  "usage": usage.to_dict()})
        if not calls:
            # A text-only (or empty) answer. Nudge once, then accept it as the end of the run.
            if content is not None and parts:
                contents.append(content)
            if nudged:
                result.stop_reason = "text_only"
                result.summary = text[:500]
                break
            nudged = True
            contents.append(types.Content(role="user", parts=[types.Part(text=NUDGE)]))
            continue
        # Keep the model's own Content object: it carries Gemini 3 "thought signatures" that must be
        # sent back on the next turn, otherwise multi-step function calling fails.
        contents.append(content)
        responses = []
        finished = False
        for call in calls:
            args = dict(call.args or {})
            output = tools.call(call.name, args)
            result.tool_calls += 1
            result.transcript[-1].setdefault("outputs", []).append(output[:1500])
            if call.name == "finish":
                finished = True
                result.summary = str(args.get("summary", ""))[:500]
            responses.append(types.Part.from_function_response(name=call.name, response={"result": output}))
        contents.append(types.Content(role="user", parts=responses))
        if finished:
            result.stop_reason = "finish"
            break
    else:
        result.stop_reason = "step_limit"
    result.seconds = time.time() - t0
    return result


def transcript_json(result: AgentResult) -> str:
    return "\n".join(json.dumps(t, ensure_ascii=False, default=str) for t in result.transcript)
