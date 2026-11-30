"""Phase 1: one tiny real call that proves (a) the key works, (b) function calling works,
(c) usage metadata comes back. Goes through the budget guard, so it is counted in the ledger."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from google.genai import types  # noqa: E402

from leanrules.gemini import GeminiClient  # noqa: E402

gc = GeminiClient()
tool = types.Tool(function_declarations=[types.FunctionDeclaration(
    name="add",
    description="Add two integers.",
    parameters_json_schema={"type": "object",
                            "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}},
                            "required": ["a", "b"]},
)])
cfg = types.GenerateContentConfig(
    tools=[tool],
    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
    thinking_config=types.ThinkingConfig(thinking_level="low"),
)
resp, usage = gc.generate("Use the add tool to add 2 and 40.", cfg, purpose="phase1_smoke")
print("model:", gc.model)
print("function calls:", [(fc.name, dict(fc.args)) for fc in (resp.function_calls or [])])
print("usage:", usage.to_dict())
print("budget so far:", gc.guard.summary())
