"""檢查 answers/（抽取）和 checked/（檢查後）的格式與進度。只用標準函式庫。用法：python3 onepass3/check.py [開始編號 結束編號]"""
import re
import sys
import unicodedata
from pathlib import Path
R = Path(__file__).resolve().parent
CLS = set('寺社、古蹟、公園、自然、博物館、動物園、樂園、展望、溫泉、體驗、正餐、小吃、購物、市場、街區、住宿、機場、車站、其他'.split('、'))
T = re.compile(r'([01]\d|2[0-3]):[0-5]\d')
nz = lambda s: re.sub(r'[\s　・·\-－()（）「」、,.]', '', s).lower()
N = '零一二三四五六七八九十'
def ch(k): return N[k] if k <= 10 else '十' + N[k - 10] if k < 20 else '二十' + (N[k - 20] if k > 20 else '')
def intext(t, b):
    h, m = int(t[:2]), t[3:]; hs = {str(h), f'{h:02d}', ch(h)}
    if h > 12: hs |= {str(h - 12), f'{h - 12:02d}', ch(h - 12)}
    if h == 0: hs |= {'12', '24', '十二'}
    if h % 12 == 2: hs.add('兩')
    for x in hs:
        if re.search(rf'(?<!\d){x}\s*[:：點時.;]?\s*{m}', b): return True
        if m == '00' and re.search(rf'(?<!\d){x}\s*(點|時|[apAP]\.?[mM]|[~\-～–])', b): return True
        if m == '30' and re.search(rf'{x}\s*[點時]\s*半', b): return True
    return False
lo, hi = sys.argv[1:3] if len(sys.argv) > 2 else ('D000', 'D999')
Q = [q for q in sorted((R / 'questions').glob('D*.txt')) if lo <= q.stem <= hi]
for D, name in (('answers', '第一步 抽取'), ('checked', '第二步 檢查')):
    todo = []; err = []; warn = []
    for q in Q:
        a = R / D / q.name; k = q.stem
        if not a.exists(): todo.append(k); continue
        src = unicodedata.normalize('NFKC', q.read_text(encoding='utf-8')); L = [l.strip() for l in a.read_text(encoding='utf-8').split('\n') if l.strip()]
        h = [x.strip() for x in L[0].split('｜')] if L else []
        if len(h) != 3 or not re.fullmatch(r'\?|\d{4}-\d\d(-\d\d)?', h[0]) or h[1] not in ('?', '小孩', '長輩', '小孩+長輩') or h[2] not in ('?', '自駕', '大眾運輸'): err.append(f'{k} 第一行格式不對：{L[0] if L else "（空檔）"}')
        last = 0
        for l in L[1:]:
            c = [x.strip() for x in l.split('｜')]
            if len(c) != 8: err.append(f'{k} 不是 8 欄：{l}'); continue
            if not c[0].isdigit() or int(c[0]) < 1: err.append(f'{k} 第幾天不是正整數：{l}'); continue
            if int(c[0]) < last: err.append(f'{k} 天數倒退：{l}')
            last = int(c[0])
            if not c[1] or '' in c: err.append(f'{k} 有空欄，沒有就填 ?：{l}')
            if c[4] not in CLS: err.append(f'{k} 類別不在清單：{l}')
            if any(x != '?' and not T.fullmatch(x) for x in c[5:7]): err.append(f'{k} 時刻要是 HH:MM 或 ?：{l}')
            elif any(x != '?' and not intext(x, src) for x in c[5:7]): warn.append(f'{k} 時刻在原文找不到：{l}')
            if c[7] != '?' and not c[7].isdigit(): err.append(f'{k} 停留要是分鐘整數或 ?：{l}')
            if c[1] != '機場' and nz(unicodedata.normalize('NFKC', c[1])) not in nz(src): warn.append(f'{k} 名稱在原文找不到：{l}')
    print(f'#### {name}')
    for n, x in (('錯誤', err), ('請再看一次', warn)):
        print(f'== {n} {len(x)}'); print('\n'.join(x)) if x else None
    print(f'== 進度 {len(Q) - len(todo)}/{len(Q)}，待答：{" ".join(todo[:20])}{" …" if len(todo) > 20 else ""}')
