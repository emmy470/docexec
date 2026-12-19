import json
from copy import deepcopy
from importlib import resources
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from docexec.baseline import load_baseline, write_baseline
from docexec.links import LinkResult, render_links_json
from docexec.models import (
    BaselineEntry,
    BaselineMatch,
    BaselineReport,
    BlockResult,
    DocBlock,
    IgnoredPath,
    Report,
    ReportItem,
)
from docexec.report.json import JSON_SCHEMA_VERSION, render_json

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "tests" / "fixtures" / "golden"
SCHEMA_FILES = (
    "report-v2.schema.json",
    "baseline-v1.schema.json",
    "links-v1.schema.json",
)


def load_schema(name: str) -> dict[str, Any]:
    text = resources.files("docexec").joinpath("schemas", name).read_text(encoding="utf-8")
    return json.loads(text)


def load_golden(name: str) -> dict[str, Any]:
    return json.loads((GOLDEN / name).read_text(encoding="utf-8"))


def validate(schema: dict[str, Any], payload: object) -> None:
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(payload)


def is_valid(schema: dict[str, Any], payload: object) -> bool:
    return Draft202012Validator(schema).is_valid(payload)


def object_nodes(node: object) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    if isinstance(node, dict):
        if node.get("type") == "object" or "properties" in node:
            found.append(node)
        for value in node.values():
            found.extend(object_nodes(value))
    elif isinstance(node, list):
        for item in node:
            found.extend(object_nodes(item))
    return found


def sample_report() -> Report:
    block = DocBlock(
        file="README.md",
        line=3,
        lang="bash",
        code="echo ok\n",
        code_start_line=4,
    )
    return Report(
        items=[
            ReportItem(
                block=block,
                result=BlockResult(
                    file="README.md",
                    line=3,
                    status="baselined",
                    exit_code=1,
                    duration_ms=2,
                    failures=["expected exit code 0, got 1"],
                    baseline=BaselineMatch(
                        fingerprint="sha256:" + "a" * 64,
                        reason="known",
                    ),
                ),
            )
        ],
        duration_ms=2,
        ignored_paths=[IgnoredPath(path="draft.md", kind="file", pattern="draft.md")],
        baseline=BaselineReport(
            path="docexec-baseline.json",
            loaded=True,
            entries=2,
            stale=[
                BaselineEntry(
                    file="README.md",
                    lang="bash",
                    fingerprint="sha256:" + "b" * 64,
                    occurrence=1,
                    reason="stale",
                )
            ],
        ),
    )


def sample_links() -> str:
    return render_links_json(
        [
            LinkResult(
                file="README.md",
                line=3,
                target="https://example.com",
                kind="remote",
                status="skip",
                message="online checks disabled; pass --online",
            )
        ],
        duration_ms=1,
        ignored_paths=[IgnoredPath(path="draft.md", kind="file", pattern="draft.md")],
    )


def test_packaged_schemas_have_expected_versions() -> None:
    report = load_schema("report-v2.schema.json")
    baseline = load_schema("baseline-v1.schema.json")
    links = load_schema("links-v1.schema.json")

    assert report["properties"]["schema_version"] == {"const": 2}
    assert baseline["properties"]["version"] == {"const": 1}
    assert links["properties"]["schema_version"] == {"const": 1}
    assert JSON_SCHEMA_VERSION == 2


def test_schemas_are_valid_and_allow_additive_optional_fields() -> None:
    for name in SCHEMA_FILES:
        schema = load_schema(name)
        Draft202012Validator.check_schema(schema)
        nodes = object_nodes(schema)
        assert nodes
        for node in nodes:
            assert node.get("additionalProperties", True) is not False, name
        source = ROOT / "src" / "docexec" / "schemas" / name
        assert json.loads(source.read_text(encoding="utf-8")) == schema


def test_report_v2_golden_matches_schema_and_snapshot() -> None:
    payload = json.loads(render_json(sample_report()))
    golden = load_golden("report-v2.json")
    schema = load_schema("report-v2.schema.json")

    assert payload == golden
    validate(schema, payload)

    extended = deepcopy(payload)
    extended["future_top_level"] = {"enabled": True}
    extended["summary"]["future_counter"] = 3
    extended["baseline"]["future_metadata"] = "additive"
    extended["baseline"]["stale"][0]["future_note"] = "additive"
    extended["ignored_paths"][0]["future_flag"] = False
    extended["blocks"][0]["future_detail"] = "additive"
    extended["blocks"][0]["baseline"]["future_reason_code"] = "additive"
    validate(schema, extended)

    missing_required = deepcopy(payload)
    missing_required["blocks"][0].pop("status")
    assert not is_valid(schema, missing_required)

    unknown_status = deepcopy(payload)
    unknown_status["blocks"][0]["status"] = "future-status"
    assert not is_valid(schema, unknown_status)

    wrong_version = deepcopy(payload)
    wrong_version["schema_version"] = 1
    assert not is_valid(schema, wrong_version)


def test_baseline_and_links_golden_match_schemas_and_snapshots(tmp_path) -> None:
    entry = BaselineEntry(
        file="README.md",
        lang="bash",
        fingerprint="sha256:" + "a" * 64,
        occurrence=1,
        reason="known",
    )
    written = write_baseline("docexec-baseline.json", [entry], root=tmp_path)
    baseline_payload = json.loads(written.read_text(encoding="utf-8"))
    baseline_schema = load_schema("baseline-v1.schema.json")

    assert baseline_payload == load_golden("baseline-v1.json")
    validate(baseline_schema, baseline_payload)

    extended_baseline = deepcopy(baseline_payload)
    extended_baseline["future_metadata"] = True
    extended_baseline["entries"][0]["future_note"] = "additive"
    validate(baseline_schema, extended_baseline)

    links_payload = json.loads(sample_links())
    links_schema = load_schema("links-v1.schema.json")

    assert links_payload == load_golden("links-v1.json")
    validate(links_schema, links_payload)

    extended_links = deepcopy(links_payload)
    extended_links["future_metadata"] = True
    extended_links["summary"]["future_counter"] = 1
    extended_links["ignored_paths"][0]["future_flag"] = False
    extended_links["links"][0]["future_detail"] = "additive"
    validate(links_schema, extended_links)

    bad_links = deepcopy(links_payload)
    bad_links["links"][0]["kind"] = "future-kind"
    assert not is_valid(links_schema, bad_links)


def test_baseline_loader_ignores_additive_optional_fields(tmp_path) -> None:
    payload = load_golden("baseline-v1.json")
    payload["future_metadata"] = {"producer": "docexec-next"}
    payload["entries"][0]["future_note"] = "ignored by v1 consumers"
    baseline = tmp_path / "docexec-baseline.json"
    baseline.write_text(json.dumps(payload), encoding="utf-8")

    resolved, entries = load_baseline("docexec-baseline.json", tmp_path)

    assert resolved == baseline.resolve()
    assert entries == [
        BaselineEntry(
            file="README.md",
            lang="bash",
            fingerprint="sha256:" + "a" * 64,
            occurrence=1,
            reason="known",
        )
    ]
