import json
import pathlib

EVIDENCE = pathlib.Path(__file__).resolve().parents[1] / "evidence"


def write_parity(results) -> None:
    EVIDENCE.mkdir(exist_ok=True)
    payload = [r.model_dump() for r in results]
    (EVIDENCE / "parity_results.json").write_text(json.dumps(payload, indent=2))
