import json, pathlib
from typer.testing import CliRunner
from adperf.cli import app

runner = CliRunner()
ROOT = pathlib.Path(__file__).resolve().parents[1]

def test_clean_certify_passes_and_writes_evidence():
    result = runner.invoke(app, ["certify"])
    assert result.exit_code == 0
    data = json.loads((ROOT / "evidence" / "parity_results.json").read_text())
    assert all(r["ok"] for r in data)

def test_broken_certify_fails():
    result = runner.invoke(app, ["certify", "--inject-break"])
    assert result.exit_code == 1
    assert "roas" in result.output
