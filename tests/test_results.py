from leanrules.results import all_failed, all_passed, append_jsonl, parse_junit, read_jsonl

JUNIT = """<?xml version="1.0" encoding="utf-8"?>
<testsuites><testsuite name="pytest" errors="0" failures="1" skipped="1" tests="4">
<testcase classname="test_hidden" name="test_a" time="0.001"/>
<testcase classname="test_hidden" name="test_b"><failure message="assert 1 == 2">boom</failure></testcase>
<testcase classname="test_hidden" name="test_c"><error message="fixture">err</error></testcase>
<testcase classname="test_hidden" name="test_d"><skipped message="skip"/></testcase>
</testsuite></testsuites>"""

COLLECTION_ERROR = """<?xml version="1.0" encoding="utf-8"?>
<testsuites><testsuite name="pytest" errors="1" failures="0" skipped="0" tests="1">
<testcase classname="" name="test_hidden"><error message="collection failure">ImportError</error></testcase>
</testsuite></testsuites>"""


def test_parse_junit_counts_each_status():
    r = parse_junit(JUNIT)
    assert (r["tests"], r["passed"], r["failed"], r["errors"], r["skipped"]) == (4, 1, 1, 1, 1)
    assert r["cases"]["test_hidden::test_b"] == "failed"
    assert not all_passed(r) and not all_failed(r)


def test_parse_junit_collection_error_is_a_failure():
    r = parse_junit(COLLECTION_ERROR)
    assert r["errors"] == 1 and not all_passed(r) and all_failed(r)


def test_empty_or_broken_xml_counts_as_zero_tests_never_a_pass():
    for text in ["", "   ", "<not-xml"]:
        r = parse_junit(text)
        assert r["tests"] == 0 and not all_passed(r)


def test_all_passed():
    xml = '<testsuite errors="0"><testcase classname="c" name="a"/><testcase classname="c" name="b"/></testsuite>'
    assert all_passed(parse_junit(xml))


def test_jsonl_round_trip_skips_half_written_line(tmp_path):
    path = tmp_path / "r.jsonl"
    append_jsonl(path, {"a": 1, "text": "₹ ok"})
    append_jsonl(path, {"a": 2})
    with open(path, "a", encoding="utf-8") as f:
        f.write('{"a": 3, "trunc')  # simulates a run killed in the middle of a write
    assert read_jsonl(path) == [{"a": 1, "text": "₹ ok"}, {"a": 2}]
    assert read_jsonl(tmp_path / "missing.jsonl") == []
