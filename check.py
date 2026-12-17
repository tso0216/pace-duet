"""檢查各步驟 answers.jsonl 的格式與進度。只用標準函式庫。用法：python3 check.py"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TYPES = {"object": dict, "array": list, "string": str, "integer": int, "boolean": bool, "null": type(None)}


def errors(v, s, at="answer"):
    if "type" in s:
        ts = s["type"] if isinstance(s["type"], list) else [s["type"]]
        if not any(isinstance(v, TYPES[t]) and not (t == "integer" and isinstance(v, bool)) for t in ts):
            return [f"{at} 應為 {ts}"]
    out = []
    if "enum" in s and v not in s["enum"]:
        out.append(f"{at}={v!r} 不在允許的值 {s['enum']}")
    if "minimum" in s and isinstance(v, int) and v < s["minimum"]:
        out.append(f"{at} 小於 {s['minimum']}")
    if isinstance(v, dict):
        out += [f"{at} 缺 {k}" for k in s.get("required", []) if k not in v]
        for k, sub in s.get("properties", {}).items():
            if k in v:
                out += errors(v[k], sub, f"{at}.{k}")
    if isinstance(v, list) and "items" in s:
        for i, x in enumerate(v):
            out += errors(x, s["items"], f"{at}[{i}]")
    return out


def ref_errors(stage, ans, user):
    """plan、pick：題目裡的每個 ref 剛好答一次；pick 的 choice 不超過候選數。"""
    if stage == "plan":
        want = dict.fromkeys(re.findall(r"^  \[([dL]\d+(?:i\d+)?)\] ", user, re.M))
    else:
        want = {r: len(re.findall(r"^\d+\. ", body, re.M))
                for r, body in re.findall(r'<item ref="([^"]+)">(.*?)</item>', user, re.S)}
    got = [x["ref"] for x in ans["items"]]
    out = [f"缺 {r}" for r in want if r not in got] + [f"多出 {r}" for r in got if r not in want]
    out += [f"{r} 重複" for r in set(got) if got.count(r) > 1]
    for x in ans["items"]:
        if stage == "plan" and x["findable"] != bool(x["names"]):
            out.append(f"{x['ref']} findable 和 names 不一致")
        if stage == "pick" and x["ref"] in want and not 0 <= x["choice"] <= want[x["ref"]]:
            out.append(f"{x['ref']} choice 超出候選編號")
    return out


def main():
    for stage in ("extract", "labels", "plan", "pick"):
        d = ROOT / stage
        if not (d / "schema.json").exists():
            continue
        schema = json.loads((d / "schema.json").read_text(encoding="utf-8"))
        req = d / "requests.jsonl"
        users = {r["key"]: r["user"] for r in map(json.loads, filter(str.strip, req.read_text(encoding="utf-8").splitlines()))} if req.exists() else {}
        ok, skip, bad = set(), {}, {}
        path = d / "answers.jsonl"
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines() if path.exists() else [], 1):
            if not line.strip():
                continue
            try:
                r = json.loads(line)
                key = r["key"]
            except (json.JSONDecodeError, KeyError, TypeError):
                print(f"{stage} 第 {n} 行不是合法的 {{key, answer}}")
                continue
            for x in (ok.discard, lambda k: skip.pop(k, None), lambda k: bad.pop(k, None)):   # 同一題以最後一行為準
                x(key)
            if "answer" not in r:
                skip[key] = r.get("skip", "")
                continue
            e = errors(r["answer"], schema)
            if stage == "extract" and not e and r["answer"]["is_itinerary"] and not r["answer"]["days"]:
                e = ["is_itinerary 是 true，days 卻是空的"]
            if stage in ("plan", "pick") and not e and key in users:
                e = ref_errors(stage, r["answer"], users[key])
            if e:
                bad[key] = e[:3]
            else:
                ok.add(key)
        todo = [k for k in users if k not in ok and k not in skip and k not in bad]
        print(f"{stage}：合格 {len(ok)}、跳過 {len(skip)}、格式錯 {len(bad)}、待答 {len(todo)}")
        for k, e in bad.items():
            print(f"  格式錯 {k}：{'；'.join(e)}")


if __name__ == "__main__":
    main()
