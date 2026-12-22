"""依 screen/answers.jsonl 的篩選結果，把有「鬆」評價的文章放進 extract/requests.jsonl。只用標準函式庫。

用法（在 repo 根目錄）：python3 make_extract.py
可重複執行：依題目順序取前 TARGET 篇；會印出還差幾篇，夠了就不用再篩。
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TARGET = 320   # 有些篇解析後不是行程、或評價對不到天數，多留一點，最後約 300 篇


def rows(path):
    path = ROOT / path
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()] if path.exists() else []


def main():
    hit = {r["key"]: bool(r["answer"]["loose"]) for r in rows("screen/answers.jsonl") if "answer" in r}
    pool = rows("extract/pool.jsonl")
    found = [r for r in pool if hit.get(r["screen_key"])]
    pick = found[:TARGET]
    (ROOT / "extract" / "requests.jsonl").write_text(
        "".join(json.dumps(dict(key=r["key"], user=r["user"]), ensure_ascii=False) + "\n" for r in pick), encoding="utf-8")
    print(f"有鬆的文章 {len(found)} 篇，目標 {TARGET}；" +
          ("已達目標，不用再篩" if len(found) >= TARGET else f"還差 {TARGET - len(found)} 篇，繼續篩"))
    print(f"extract/requests.jsonl：{len(pick)} 題")


if __name__ == "__main__":
    main()
