import pathlib
import duckdb

DB_PATH = str(pathlib.Path(__file__).resolve().parents[1] / "ad_truth.duckdb")
FACT_TABLE = "fct_ad_performance_daily"


def query_str(sql: str) -> str:
    con = duckdb.connect(DB_PATH, read_only=True)
    try:
        return str(con.execute(sql).fetchone()[0])
    finally:
        con.close()


def query_scalar(sql: str) -> float:
    con = duckdb.connect(DB_PATH, read_only=True)
    try:
        return float(con.execute(sql).fetchone()[0])
    finally:
        con.close()


def certified_values() -> dict[str, float]:
    con = duckdb.connect(DB_PATH, read_only=True)
    try:
        rows = con.execute("select metric_name, metric_value from fct_metrics_certified").fetchall()
        return {name: float(value) for name, value in rows}
    finally:
        con.close()
