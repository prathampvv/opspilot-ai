"""Offline paired audit of OpsPilot 9D. No application or model calls."""
from pathlib import Path
from collections import Counter
import json
import csv

ROOT = Path(__file__).resolve().parent / "evaluation"
LEVELS = ("low", "medium", "high", "critical")


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def percent(a, b):
    return round(100 * a / b, 1) if b else None


def score(rows, field):
    pairs = Counter((r["expected"], r[field]) for r in rows)
    tp = pairs["critical", "critical"]
    fp = sum(pairs[s, "critical"] for s in LEVELS[:-1])
    fn = sum(pairs["critical", s] for s in LEVELS[:-1])
    correct = sum(pairs[s, s] for s in LEVELS)
    return dict(severity_correct=correct, accuracy_pct=percent(correct, len(rows)),
                critical_missed=fn, false_critical=fp,
                critical_precision_pct=percent(tp, tp + fp),
                critical_recall_pct=percent(tp, tp + fn))


def main(root=ROOT):
    base, revised = root / "local", root / "triage_9d"
    cases = [c for c in read(base / "manifest.json")["cases"] if c["expected"]]
    if len(cases) != 50 or len({c["id"] for c in cases}) != 50:
        raise ValueError("Expected 50 unique in-scope cases")
    rows = []
    versions = set()
    for c in cases:
        name = f"case-{c['id']:02d}.json"
        a, b = read(base / name), read(revised / name)
        versions.add(b["version"])
        if not a["ok"] or a["incident"] != c["incident"] or any(
            record[k] != c[k] for record in (a, b) for k in ("id", "category", "severity")
        ):
            raise ValueError(f"Unmatched data in {name}")
        old, new = a["priority"], b["priority"]
        if any(s not in LEVELS for s in (old, new, c["severity"])):
            raise ValueError(f"Unexpected severity in {name}")
        hybrid = "critical" if "critical" in (old, new) else old
        rows.append(dict(id=c["id"], expected=c["severity"], baseline=old,
                         revised=new, hybrid=hybrid, expected_category=c["category"],
                         baseline_category=a["predicted"], revised_category=b["predicted"],
                         revised_false_critical=new == "critical" and c["severity"] != new,
                         revised_severity_error=new != c["severity"]))
    if len(versions) != 1:
        raise ValueError("Mixed revised run versions")
    summary = dict(n=len(rows), unique_descriptions=len({c["incident"]["description"] for c in cases}),
                   severity_disagreements=sum(r["baseline"] != r["revised"] for r in rows))
    saved = read(revised / "summary-50.json")
    for field in ("baseline", "revised", "hybrid"):
        result = score(rows, field)
        summary[field] = result
        if field != "hybrid":
            checks = dict(n=len(rows), severity_correct=result["severity_correct"],
                          critical_missed=result["critical_missed"],
                          critical_total=sum(r["expected"] == "critical" for r in rows),
                          category_correct=sum(r["expected_category"] == r[field+"_category"] for r in rows),
                          predictions=dict(Counter(r[field+"_category"] for r in rows)))
            if any(saved[field][k] != v for k, v in checks.items()):
                raise ValueError(f"{field} differs from summary-50.json")
    with (revised / "audit-9d2.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    report = json.dumps(summary, indent=2)
    (revised / "audit-9d2.json").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, ValueError) as exc:
        raise SystemExit(f"Audit stopped. Check saved 9C and 9D files. {exc}")
