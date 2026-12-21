"""The chart rejects values that its schema and template guards forbid."""

import json
import os
import subprocess
from pathlib import Path

import pytest

from tools.maintenance import chart_check

ROOT = Path(__file__).resolve().parents[2]
CHART = ROOT / "deploy" / "helm" / "narwhal"

pytestmark = pytest.mark.slow


def helm() -> Path:
    """Return the pinned Helm, skipping unless `make check` requires it."""
    path = ROOT / "local" / "bin" / "helm"
    if not path.is_file():
        if "helm" in os.environ.get("NARWHAL_REQUIRE_TOOLS", "").split(","):
            pytest.fail("local/bin/helm is required; run `make chart-tools`")
        pytest.skip("local/bin/helm is not installed; run `make chart-tools`")
    return path


def render(tmp_path: Path, document: dict) -> subprocess.CompletedProcess[str]:
    """Render the chart with `document` as its only values file."""
    values = tmp_path / "values.json"
    values.write_text(json.dumps(document), encoding="utf-8")
    return subprocess.run(
        [str(helm()), "template", "narwhal", str(CHART), "--values", str(values)],
        capture_output=True,
        text=True,
        check=False,
    )


def assert_rejected(tmp_path: Path, document: dict, expected: str) -> None:
    """Assert that rendering `document` fails and names `expected`."""
    result = render(tmp_path, document)
    output = result.stdout + result.stderr
    assert result.returncode != 0, output
    assert expected in output


@pytest.mark.parametrize("field", ["narwhal", "host", "haproxy"])
def test_the_chart_rejects_an_image_tag_without_a_digest(tmp_path: Path, field: str) -> None:
    document = chart_check.values()
    document["images"][field] = "registry.example.com/narwhal:latest"
    assert_rejected(tmp_path, document, f"images/{field}")


def test_the_chart_rejects_an_unknown_top_level_key(tmp_path: Path) -> None:
    document = chart_check.values()
    document["unknownTopLevelKey"] = True
    assert_rejected(tmp_path, document, "unknownTopLevelKey")


def test_the_chart_rejects_an_unknown_model_volume_source(
    tmp_path: Path,
) -> None:
    document = chart_check.values()
    document["modelVolumeSources"] = ["unknown-source"]
    assert_rejected(tmp_path, document, "modelVolumeSources")


def test_the_chart_rejects_a_relative_model_host_path_prefix(
    tmp_path: Path,
) -> None:
    document = chart_check.values()
    document["modelHostPathPrefixes"] = ["relative/models"]
    assert_rejected(tmp_path, document, "modelHostPathPrefixes")


def test_the_chart_rejects_an_inference_pool_gateway_without_peers(
    tmp_path: Path,
) -> None:
    document = chart_check.inference_pool()
    document["gateway"]["peers"] = []
    document["networkPolicy"] = {"enabled": True}
    assert_rejected(tmp_path, document, "gateway.peers")
