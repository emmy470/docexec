import json
from importlib import resources

from docexec.baseline import write_baseline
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


def load_schema(name: str) -> dict[str, object]:
    text = resources.files("docexec").joinpath("schemas", name).read_text(encoding="utf-8")
    return json.loads(text)


def test_packaged_schemas_have_expected_versions() -> None:
    report = load_schema("report-v2.schema.json")
    baseline = load_schema("baseline-v1.schema.json")
    links = load_schema("links-v1.schema.json")

    assert report["properties"]["schema_version"] == {"const": 2}
    assert baseline["properties"]["version"] == {"const": 1}
    assert links["properties"]["schema_version"] == {"const": 1}
    assert JSON_SCHEMA_VERSION == 2


def test_report_v2_payload_matches_packaged_schema() -> None:
    block = DocBlock(
        file="README.md",
        line=3,
        lang="bash",
        code="echo ok\n",
        code_start_line=4,
    )
    fingerprint = "sha256:" + "a" * 64
    stale = BaselineEntry(
        file="README.md",
        lang="bash",
        fingerprint="sha256:" + "b" * 64,
        occurrence=1,
        reason="stale",
    )
    report = Report(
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
                    baseline=BaselineMatch(fingerprint=fingerprint, reason="known"),
                ),
            )
        ],
        duration_ms=2,
        ignored_paths=[IgnoredPath(path="draft.md", kind="file", pattern="draft.md")],
        baseline=BaselineReport(
            path="docexec-baseline.json",
            loaded=True,
            entries=2,
            stale=[stale],
        ),
    )
    payload = json.loads(render_json(report))
    schema = load_schema("report-v2.schema.json")
    properties = schema["properties"]

    assert set(payload) == set(properties)
    assert set(payload["summary"]) == set(properties["summary"]["properties"])
    assert set(payload["baseline"]) == set(properties["baseline"]["properties"])
    assert set(payload["baseline"]["stale"][0]) == set(
        schema["$defs"]["baseline_entry"]["properties"]
    )
    assert set(payload["ignored_paths"][0]) == set(schema["$defs"]["ignored_path"]["properties"])
    assert set(payload["blocks"][0]) == set(properties["blocks"]["items"]["properties"])
    assert set(payload["blocks"][0]["baseline"]) == set(
        properties["blocks"]["items"]["properties"]["baseline"]["oneOf"][1]["properties"]
    )


def test_baseline_and_links_payloads_match_packaged_schemas(tmp_path) -> None:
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

    assert set(baseline_payload) == set(baseline_schema["properties"])
    assert set(baseline_payload["entries"][0]) == set(
        baseline_schema["properties"]["entries"]["items"]["properties"]
    )

    links_payload = json.loads(
        render_links_json(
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
    )
    links_schema = load_schema("links-v1.schema.json")

    assert set(links_payload) == set(links_schema["properties"])
    assert set(links_payload["summary"]) == set(links_schema["properties"]["summary"]["properties"])
    assert set(links_payload["links"][0]) == set(
        links_schema["properties"]["links"]["items"]["properties"]
    )
    assert set(links_payload["ignored_paths"][0]) == set(
        links_schema["properties"]["ignored_paths"]["items"]["properties"]
    )
