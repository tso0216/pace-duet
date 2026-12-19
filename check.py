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


def screen_errors(ans, user):
    """screen：src 是題目裡、不是原 PO 的回應；quote 是那一則裡連續的一段（不計空白）。"""
    parts = re.split(r"^\[([cr]\d+)\] ", user, flags=re.M)
    said = dict(zip(parts[1::2], parts[2::2]))
    out = []
    for x in ans["loose"]:
        if x["src"] not in said:
            out.append(f"沒有 {x['src']} 這則回應")
        elif said[x["src"]].startswith("[原PO]"):
            out.append(f"{x['src']} 是原 PO 的話")
        elif not x["quote"].strip() or "".join(x["quote"].split()) not in "".join(said[x["src"]].split()):
            out.append(f"{x['src']} 的 quote 不是原文裡連續的一段")
    return out


def sample_errors(ans, user):
    """samples：每個時刻標記剛好一筆；pairs 剛好是同一天相鄰的時刻；地點編號都存在。"""
    marks = re.findall(r"⟦(t\d+) ", user)
    got = [t["t"] for t in ans["times"]]
    out = [f"times 缺 {t}" for t in marks if t not in got] + [f"times 多出 {t}" for t in got if t not in marks]
    out += [f"times {t} 重複" for t in sorted(set(got)) if got.count(t) > 1]
    by = {t["t"]: t for t in ans["times"]}
    for t in ans["times"]:
        if t["clock"] is None and (t["day"] is not None or t["event"] is not None):
            out.append(f"{t['t']} clock 是 null，day 和 event 也要是 null")
        if t["clock"] is not None and not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", t["clock"]):
            out.append(f"{t['t']} clock 要寫成 HH:MM（24 小時制）")
    line = [t for t in marks if t in by and by[t]["clock"] and by[t]["day"] is not None]
    want = [(a, b) for a, b in zip(line, line[1:]) if by[a]["day"] == by[b]["day"]]
    pairs = [(p["a"], p["b"]) for p in ans["pairs"]]
    out += [f"pairs 缺 {a}-{b}" for a, b in want if (a, b) not in pairs]
    out += [f"pairs {a}-{b} 不是同一天相鄰的時刻" for a, b in pairs if (a, b) not in want]
    out += [f"pairs {a}-{b} 重複" for a, b in sorted(set(pairs)) if pairs.count((a, b)) > 1]
    pids = [p["pid"] for p in ans["places"]]
    out += [f"places {x} 重複" for x in sorted(set(pids)) if pids.count(x) > 1]
    for p in ans["pairs"]:
        need = {"stay": ["place"], "move": ["from", "to"], "other": []}[p["kind"]]
        out += [f"{p['a']}-{p['b']} 的 {k} 不在 places" for k in need if p[k] not in pids]
        if p["kind"] == "move" and p["from"] == p["to"]:
            out.append(f"{p['a']}-{p['b']} 起點和終點相同")
    return out


def main():
    for stage in ("screen", "extract", "labels", "plan", "pick", "samples"):
        d = ROOT / stage
        if not (d / "schema.json").exists():
            continue
        schema = json.loads((d / "schema.json").read_text(encoding="utf-8"))
        req = d / "requests.jsonl"
        users = {r["key"]: r["user"] for r in map(json.loads, filter(str.strip, req.read_text(encoding="utf-8").splitlines()))} if req.exists() else {}
        ok, skip, bad = {}, {}, {}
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
            for x in (lambda k: ok.pop(k, None), lambda k: skip.pop(k, None), lambda k: bad.pop(k, None)):   # 同一題以最後一行為準
                x(key)
            if "answer" not in r:
                skip[key] = r.get("skip", "")
                continue
            e = errors(r["answer"], schema)
            if stage == "extract" and not e and r["answer"]["is_itinerary"] and not r["answer"]["days"]:
                e = ["is_itinerary 是 true，days 卻是空的"]
            if stage in ("plan", "pick") and not e and key in users:
                e = ref_errors(stage, r["answer"], users[key])
            if stage == "screen" and not e and key in users:
                e = screen_errors(r["answer"], users[key])
            if stage == "samples" and not e and key in users:
                e = sample_errors(r["answer"], users[key])
            if e:
                bad[key] = e[:3]
            else:
                ok[key] = r["answer"]
        todo = [k for k in users if k not in ok and k not in skip and k not in bad]
        print(f"{stage}：合格 {len(ok)}、跳過 {len(skip)}、格式錯 {len(bad)}、待答 {len(todo)}" +
              (f"；有鬆 {sum(bool(a['loose']) for a in ok.values())} 篇" if stage == "screen" else "") +
              (f"；停留 {sum(p['kind'] == 'stay' for a in ok.values() for p in a['pairs'])} 組、移動 "
               f"{sum(p['kind'] == 'move' for a in ok.values() for p in a['pairs'])} 組" if stage == "samples" else ""))
        for k, e in bad.items():
            print(f"  格式錯 {k}：{'；'.join(e)}")


if __name__ == "__main__":
    main()
