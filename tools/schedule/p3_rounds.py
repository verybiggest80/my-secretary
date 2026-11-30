#!/usr/bin/env python3
"""血液透析室主治醫師查房時間表(復大查房)→ vsDuty.rounds

用法:
  python tools/schedule/p3_rounds.py <班表.pdf> <查房頁碼> <年> <月> <輸出.json>

輸出 {日: [{shift, region, doctor, f?}]}:
  - 三個班別 A/B/C,各 4 個區域列;合併儲存格 → 區域以「〉和〈」相連
  - 日期前有 F(例:李隆志(1, F8, 29))→ f: 1(總醫師代查)
  - 姓名後的 * 不使用;「8:A1238」→ 當天區域改為 A1238
  - 姓名或日期前後有 X(解釋 CXR)→ x: 1
欄位(W1=週一…W6=週六)與格線取自 PDF 的框線,會檢查星期是否對得上、每班 4 區是否剛好各一位。
"""
import sys, re, json, datetime
import fitz


def cluster(vals, tol=2.0):
    out = []
    for v in sorted(vals):
        if not out or v - out[-1] > tol:
            out.append(v)
    return out


def main():
    pdf, pno, Y, M, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
    p = fitz.open(pdf)[pno - 1]
    words = p.get_text('words')
    rects = []
    for d in p.get_drawings():
        for it in d['items']:
            if it[0] == 're':
                r = it[1]; rects.append((r.x0, r.y0, r.x1, r.y1))
            elif it[0] == 'l':
                a, b = it[1], it[2]; rects.append((min(a.x, b.x), min(a.y, b.y), max(a.x, b.x), max(a.y, b.y)))
    TH = [r for r in rects if r[3] - r[1] <= 2 and r[2] - r[0] > 5]
    TV = [r for r in rects if r[2] - r[0] <= 2 and r[3] - r[1] > 5]
    vx = cluster([(r[0] + r[2]) / 2 for r in TV if r[3] - r[1] > 60])
    hdr = {w[4]: w for w in words if re.fullmatch(r'W[1-6]', w[4])}
    if not hdr:
        sys.exit('找不到 W1~W6 表頭:這頁可能是特殊字型,請改看頁面圖手動整理')
    cols = {}
    for k, w in hdr.items():
        xc = (w[0] + w[2]) / 2
        cols[k] = (max(x for x in vx if x < xc), min(x for x in vx if x > xc))
    w1 = cols['W1'][0]
    lab = (max(x for x in vx if x < w1 - 1), w1)
    hdr_bottom = max(w[3] for w in hdr.values())

    def borders(x0, x1):
        return cluster([(r[1] + r[3]) / 2 for r in TH if r[0] <= x0 + 2 and r[2] >= x1 - 2], 3)

    lb = [y for y in borders(*lab) if y > hdr_bottom - 1]
    top, bot = lb[0], lb[-1]
    rows = list(zip(lb[:-1], lb[1:]))
    if len(rows) != 12:
        sys.exit(f'區域列數量是 {len(rows)},預期 12(3 班 × 4 區),請檢查格線')

    def text_in(x0, y0, x1, y1):
        ws = sorted([w for w in words if x0 <= (w[0] + w[2]) / 2 <= x1 and y0 <= (w[1] + w[3]) / 2 <= y1],
                    key=lambda w: ((w[1] + w[3]) / 2, w[0]))
        lines = []
        for w in ws:
            yc = (w[1] + w[3]) / 2
            if lines and abs(lines[-1][0] - yc) < 2.5:
                lines[-1][1].append(w)
            else:
                lines.append([yc, [w]])
        return [' '.join(x[4] for x in sorted(l[1], key=lambda w: w[0])) for l in lines]

    regions = [''.join(text_in(lab[0], a, lab[1], b)).replace(' ', '') for a, b in rows]
    SHIFT = ['A'] * 4 + ['B'] * 4 + ['C'] * 4
    WD = {f'W{i + 1}': i for i in range(6)}
    PAT = r'(X?)\s*([一-鿿]{2,4})\s*(X?)\s*\*?\s*\(([^)]*)\)'
    res, problems = {}, []
    for col, (x0, x1) in sorted(cols.items()):
        bs = [y for y in borders(x0, x1) if top - 1 <= y <= bot + 1]
        for c0, c1 in zip(bs[:-1], bs[1:]):
            idx = [i for i, (a, b) in enumerate(rows) if c0 - 2 <= (a + b) / 2 <= c1 + 2]
            if not idx:
                continue
            if len(set(SHIFT[i] for i in idx)) != 1:
                problems.append(f'{col} 有跨班別的合併格 y={c0:.0f}~{c1:.0f}')
                continue
            shift, region = SHIFT[idx[0]], '〉和〈'.join(regions[i] for i in idx)
            blob = ' '.join(text_in(x0, c0, x1, c1))
            for m in re.finditer(PAT, blob):
                name, inner, name_x = m.group(2), m.group(4), bool(m.group(1) or m.group(3))
                for tok in [t.strip() for t in inner.split(',') if t.strip()]:
                    mm = re.fullmatch(r'([FX]*)\s*(\d{1,2})(?::\s*([A-Z]\d+))?', tok)
                    if not mm:
                        problems.append(f'{col} {name} 看不懂的日期「{tok}」'); continue
                    day = int(mm.group(2))
                    if datetime.date(Y, M, day).weekday() != WD[col]:
                        problems.append(f'{col} {name}({day}) 星期不符')
                    e = {'shift': shift, 'region': mm.group(3) or region, 'doctor': name}
                    if 'F' in mm.group(1):
                        e['f'] = 1
                    if 'X' in mm.group(1) or name_x:
                        e['x'] = 1
                    res.setdefault(day, []).append((idx[0], e))
            left = re.sub(PAT, '', blob).strip()
            if left:
                problems.append(f'{col} y={c0:.0f} 沒解析到的文字「{left}」')
    res = {d: [e for _, e in sorted(res[d], key=lambda t: (t[1]['shift'], t[0]))] for d in sorted(res)}
    for d, es in res.items():
        cov = {}
        for e in es:
            for r in e['region'].split('〉和〈'):
                cov.setdefault(e['shift'], []).append(r)
        for s in 'ABC':
            got = cov.get(s, [])
            std = [r for r in got if r in regions]
            extra = [r for r in got if r not in regions]
            miss = [k + 1 for k, r in enumerate(regions[:4]) if r not in std]
            dup = sorted({regions.index(r) % 4 + 1 for r in std if std.count(r) > 1})
            if (miss and not extra) or dup:
                problems.append(f'{d}日 {s}班 缺第{miss}區 重複第{dup}區')
    json.dump({'regions': regions, 'rounds': res}, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for d, es in res.items():
        print(f'{d:>2}', ' | '.join(f"{e['shift']}:{e['doctor']}{'(F)' if e.get('f') else ''}〈{e['region']}〉" for e in es))
    print('區域:', regions[:4])
    print('問題:', problems or '無')


if __name__ == '__main__':
    main()
