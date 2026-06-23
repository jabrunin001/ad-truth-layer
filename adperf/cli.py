import typer

app = typer.Typer(help="ad-truth-layer: prove the dashboard matches the certified model.", no_args_is_help=True)


@app.command()
def parity(inject_break: bool = typer.Option(False, "--inject-break")):
    """Check dbt<->LookML metric parity."""
    raise NotImplementedError


@app.command()
def sla(as_of: str = typer.Option(None, "--as-of"), alert: bool = typer.Option(False, "--alert")):
    """Check freshness against data-availability SLAs."""
    raise NotImplementedError


@app.command()
def catalog():
    """Generate the data dictionary and metric catalog."""
    raise NotImplementedError


@app.command()
def explain(metric: str):
    """Root-cause a parity drift for a metric."""
    raise NotImplementedError


@app.command()
def certify(inject_break: bool = typer.Option(False, "--inject-break")):
    """Run parity + SLA, write evidence/, exit non-zero on any breach."""
    raise NotImplementedError


if __name__ == "__main__":
    app()
