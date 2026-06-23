from typer.testing import CliRunner
from adperf.cli import app

def test_cli_help_lists_commands():
    result = CliRunner().invoke(app, ["--help"])
    assert result.exit_code == 0
    for cmd in ("parity", "sla", "catalog", "explain", "certify"):
        assert cmd in result.output
