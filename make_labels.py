"""把 extract/answers.jsonl 的行程填進 labels/templates.jsonl，產生 labels/requests.jsonl。只用標準函式庫。

用法（在 repo 根目錄）：python3 make_labels.py
可重複執行：每次都依目前的 extract 答案重寫 labels/requests.jsonl；已經答過的題目（labels/answers.jsonl 有的 key）不會再列出。
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def rows(path):
    path = ROOT / path
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()] if path.exists() else []


def view(ans):
    trip = ans.get("trip") or {}
    v = {k: trip.get(k) for k in ("start_date", "arrival", "departure")}
    v["days"] = [{"day": d["day"], "lodging_end": d.get("lodging_end"), "items": [i["name"] for i in d["items"]]}
                 for d in ans["days"]]
    return json.dumps(v, ensure_ascii=False, indent=1)


def main():
    system = (ROOT / "labels" / "system.md").read_text(encoding="utf-8")
    schema = json.loads((ROOT / "labels" / "schema.json").read_text(encoding="utf-8"))
    sid = hashlib.sha256(system.encode()).hexdigest()[:12]
    answers = {r["key"]: r["answer"] for r in rows("extract/answers.jsonl") if "answer" in r}
    done = {r["key"] for r in rows("labels/answers.jsonl") if "answer" in r}
    asked = {r["key"] for r in rows("extract/requests.jsonl")}   # 有篩選步驟時，templates 包含沒選上的篇
    out, waiting, no_trip = [], 0, 0
    for t in rows("labels/templates.jsonl"):
        ans = answers.get(t["extract_key"])
        if ans is None:
            waiting += t["extract_key"] in asked
            continue
        if not ans["is_itinerary"] or not ans["days"]:
            no_trip += 1
            continue
        user = t["before"] + view(ans) + t["after"]
        key = hashlib.sha256(f"{sid}\n{user}".encode()).hexdigest()[:16]
        if key not in done:
            out.append(dict(key=key, user=user))
    (ROOT / "labels" / "requests.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out), encoding="utf-8")
    print(f"labels 待答 {len(out)} 題；已答 {len(done)}；還沒有 extract 答案 {waiting}；不是行程 {no_trip}")


if __name__ == "__main__":
    main()
