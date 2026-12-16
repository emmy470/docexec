from scripts.benchmark import run_benchmark


def test_benchmark_smoke_reports_expected_shape() -> None:
    payload = run_benchmark(documents=5, blocks=2, repeat=1)

    assert payload["schema_version"] == 1
    assert payload["documents"] == 5
    assert payload["blocks"] == 10
    metrics = payload["metrics_ms"]
    assert isinstance(metrics, dict)
    assert set(metrics) == {
        "parse",
        "discover",
        "render_json",
        "baseline_round_trip",
        "extract_links",
    }
    assert all(isinstance(value, float) and value >= 0 for value in metrics.values())
