import typer

app = typer.Typer(help="ad-truth-layer: prove the dashboard matches the certified model.", no_args_is_help=True)


@app.command()
def parity(inject_break: bool = typer.Option(False, "--inject-break")):
    """Check dbt<->LookML metric parity."""
    from adperf.parity import run_parity
    results = run_parity(inject_break=inject_break)
    drifted = [r for r in results if not r.ok]
    for r in results:
        status = "ok" if r.ok else "DRIFT"
        typer.echo(f"{status:5}  {r.metric:16} lookml={r.lookml_value:.5f}  certified={r.certified_value:.5f}  variance={r.variance:+.5f}")
    if drifted:
        names = ", ".join(r.metric for r in drifted)
        typer.echo(f"\nPARITY FAILED: {len(drifted)} metric(s) drifted from source of truth: {names}")
        raise typer.Exit(code=1)
    typer.echo(f"\nPARITY OK: {len(results)} metrics match the certified source of truth.")


@app.command()
def sla(as_of: str = typer.Option(None, "--as-of"), alert: bool = typer.Option(False, "--alert")):
    """Check freshness against data-availability SLAs."""
    raise NotImplementedError


@app.command()
def catalog():
    """Generate the data dictionary and metric catalog."""
    raise NotImplementedError


@app.command()
def explain(metric: str, inject_break: bool = typer.Option(False, "--inject-break")):
    """Root-cause a parity drift for a metric."""
    from adperf.explain import explain_metric
    typer.echo(explain_metric(metric, inject_break=inject_break))


@app.command()
def certify(inject_break: bool = typer.Option(False, "--inject-break")):
    """Run parity + SLA, write evidence/, exit non-zero on any breach."""
    raise NotImplementedError


if __name__ == "__main__":
    app()
