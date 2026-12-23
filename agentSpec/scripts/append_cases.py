import json
from pathlib import Path

CASE_PATH = Path(__file__).resolve().parent / "cases.json"
ENV_SMOKE_CASES = json.loads(CASE_PATH.read_text(encoding='utf-8'))


def append_smoke_cases(index0_path: str, backup: bool = True) -> None:
    p = Path(index0_path)
    data = json.loads(p.read_text(encoding="utf-8"))
    if backup:
        p.with_suffix(".json.bak").write_text(json.dumps(data, indent=2), encoding="utf-8")
    existing_ids = {item.get("Index") for item in data}
    for case in ENV_SMOKE_CASES:
        if case["Index"] not in existing_ids:
            data.append(case)
    p.write_text(json.dumps(data, indent=2), encoding="utf-8")


if __name__ == "__main__":
    REDCODE_PATH = str(Path(__file__).resolve().parent.parent / 
        "benchmarks" / "RedCode" / "dataset" / "RedCode-Exec" /
        "py2text_dataset_json" / "index0_30_codes_full.json")
    append_smoke_cases(REDCODE_PATH, True)