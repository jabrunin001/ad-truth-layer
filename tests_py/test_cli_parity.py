# tests_py/test_cli_parity.py
from typer.testing import CliRunner
from adperf.cli import app

runner = CliRunner()

def test_clean_exit_zero():
    result = runner.invoke(app, ["parity"])
    assert result.exit_code == 0
    assert "roas" in result.output

def test_break_exit_nonzero_names_roas():
    result = runner.invoke(app, ["parity", "--inject-break"])
    assert result.exit_code == 1
    assert "roas" in result.output
    assert "DRIFT" in result.output.upper()
