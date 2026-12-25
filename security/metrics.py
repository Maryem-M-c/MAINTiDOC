"""Indicateurs agrégés du journal actif et des rotations locales."""
import json
from collections import Counter
from security.audit import LOG_DIR

def audit_summary():
    counters = Counter()
    for f in sorted(LOG_DIR.glob("audit.jsonl*")):
        if not f.is_file():
            continue
        try:
            with f.open(encoding="utf-8") as stream:
                for line in stream:
                    try:
                        row = json.loads(line)
                        counters[(row["event"], row["status"])] += 1
                    except (ValueError, KeyError, TypeError):
                        continue
        except OSError:
            continue
    return {"events": [{"event": e, "status": s, "count": n}
                       for (e,s),n in sorted(counters.items())],
            "total": sum(counters.values())}
