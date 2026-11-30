"""Parse pytest results (JUnit XML) and store run results as JSONL."""
from __future__ import annotations

import json
import threading
import xml.etree.ElementTree as ET
from pathlib import Path

_write_lock = threading.Lock()


def parse_junit(xml_text: str) -> dict:
    """Return {"tests": n, "passed": n, "failed": n, "errors": n, "skipped": n, "cases": {name: status}}.

    status is one of passed / failed / error / skipped. An empty or broken XML file (for example
    because pytest crashed during collection) is reported as zero tests, which callers treat as a fail.
    """
    out = {"tests": 0, "passed": 0, "failed": 0, "errors": 0, "skipped": 0, "cases": {}}
    if not xml_text or not xml_text.strip():
        return out
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return out
    for case in root.iter("testcase"):
        name = f"{case.get('classname', '')}::{case.get('name', '')}"
        if case.find("failure") is not None:
            status = "failed"
        elif case.find("error") is not None:
            status = "error"
        elif case.find("skipped") is not None:
            status = "skipped"
        else:
            status = "passed"
        out["cases"][name] = status
        out["tests"] += 1
        key = {"passed": "passed", "failed": "failed", "error": "errors", "skipped": "skipped"}[status]
        out[key] += 1
    # Collection errors appear as <testsuite errors="1"> with no testcase in some pytest versions.
    for suite in root.iter("testsuite"):
        suite_errors = int(suite.get("errors", 0))
        if suite_errors > out["errors"]:
            out["errors"] = suite_errors
    return out


def all_passed(parsed: dict) -> bool:
    return parsed["tests"] > 0 and parsed["passed"] == parsed["tests"] and parsed["errors"] == 0


def all_failed(parsed: dict) -> bool:
    """True if pytest found tests and none of them passed (or collection itself failed)."""
    if parsed["tests"] == 0:
        return parsed["errors"] > 0
    return parsed["passed"] == 0


def append_jsonl(path: Path | str, record: dict) -> None:
    path = Path(path)
    with _write_lock:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")


def read_jsonl(path: Path | str) -> list[dict]:
    path = Path(path)
    if not path.exists():
        return []
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    # A run killed mid-write can leave a half line; skip it so resume still works.
                    continue
    return rows
