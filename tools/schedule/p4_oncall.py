#!/usr/bin/env python3
"""值班表那一頁 → 每日值班醫師(oncallB)+ 通訊錄核對資料。

用法:
  python tools/schedule/p4_oncall.py <班表.pdf> <值班頁碼(從1起算)> <年> <月> <輸出.json>

值班規則(使用者確認過):
  - 當天有 B 班(B、BC、B+C、B+C1、B+C23…)→ 顯示 B 班醫師
  - 沒有 B 班 → 顯示 A 班醫師(A、A/A1、A/A2、A/S 都算 A 班)
逐字元依座標分到欄位,兩格文字黏在一起(例如「多B+C」)也能分開。
"""
import sys, re, json, calendar
import fitz  # PyMuPDF


def main():
    pdf, pno, Y, M, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
    page = fitz.open(pdf)[pno - 1]
    words = page.get_text('words')
    chars = []
    for b in page.get_text('rawdict')['blocks']:
        for l in b.get('lines', []):
            for s in l['spans']:
                for c in s['chars']:
                    if c['c'].strip():
                        x0, y0, x1, y1 = c['bbox']
                        chars.append(((x0 + x1) / 2, (y0 + y1) / 2, c['c']))

    # 1) 醫師代號列(4 碼:數字或英文+3 碼數字),取同一高度最多的那群
    cand = [w for w in words if re.fullmatch(r'[A-Z]\d{3}|\d{4}', w[4])]
    if not cand:
        sys.exit('找不到醫師代號列:這頁可能是圖片或特殊字型,請改看頁面圖手動整理')
    y0 = max((w[1] for w in cand), key=lambda y: sum(abs(v[1] - y) < 4 for v in cand))
    hdr = sorted((w for w in cand if abs(w[1] - y0) < 4), key=lambda w: w[0])
    code_y = max(w[3] for w in hdr)
    cols = [((w[0] + w[2]) / 2, w[4]) for w in hdr]
    x_lo, x_hi = cols[0][0] - 8, cols[-1][0] + 8

    # 2) 日期列:表格左側的 1~月底
    days = {}
    for w in words:
        m = re.fullmatch(r'[一二三四五六日]?(\d{1,2})', w[4])
        if m and (w[0] + w[2]) / 2 < x_lo and w[1] > code_y:
            d = int(m.group(1))
            if 1 <= d <= 31 and d not in days:
                days[d] = (w[1] + w[3]) / 2
    ndays = calendar.monthrange(Y, M)[1]
    if sorted(days) != list(range(1, ndays + 1)):
        sys.exit(f'日期列不完整:{sorted(days)}')
    first_y = min(days.values())

    # 3) 姓名:代號下方、第一個日期上方的直書中文字
    names = []
    for cx, _ in cols:
        cs = sorted((c for c in chars if abs(c[0] - cx) < 5 and code_y < c[1] < first_y - 4
                     and '一' <= c[2] <= '鿿'), key=lambda c: c[1])
        names.append(''.join(c[2] for c in cs))

    # 4) GSM(代號下方 5 碼)
    gsm = {}
    for w in words:
        if re.fullmatch(r'\S\d{4}', w[4]) and code_y - 2 < w[1] < first_y:
            x = (w[0] + w[2]) / 2
            i = min(range(len(cols)), key=lambda k: abs(cols[k][0] - x))
            if abs(cols[i][0] - x) < 8:
                gsm[names[i]] = w[4]

    # 5) 表格內容:逐字元放進 (日, 醫師)
    cell = {d: {} for d in days}
    for x, y, ch in chars:
        if not (x_lo < x < x_hi) or y < first_y - 6:
            continue
        i = min(range(len(cols)), key=lambda k: abs(cols[k][0] - x))
        d = min(days, key=lambda k: abs(days[k] - y))
        if abs(cols[i][0] - x) > 8 or abs(days[d] - y) > 6:
            continue
        cell[d].setdefault(names[i], []).append((x, ch))
    grid = {d: {n: ''.join(ch for _, ch in sorted(v)) for n, v in g.items()} for d, g in cell.items()}

    oncall, problems = {}, []
    for d in sorted(grid):
        b = [n for n, c in grid[d].items() if 'B' in c]
        a = [n for n, c in grid[d].items() if c.startswith('A')]
        if len(b) > 1 or len(a) > 1:
            problems.append(f'{d}日 有多位 B{b} 或 A{a}')
        oncall[d] = b[0] if b else (a[0] if a else None)
        if not oncall[d]:
            problems.append(f'{d}日 沒有 A 也沒有 B')
    json.dump({'oncallB': oncall, 'grid': grid,
               'codes': {names[i]: c for i, (_, c) in enumerate(cols)}, 'gsm': gsm},
              open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for d in sorted(grid):
        print(f'{d:>2}', '  '.join(f'{n}:{c}' for n, c in grid[d].items()), '→ 值班', oncall[d])
    print('醫師欄:', ' '.join(f'{n}({c})' for n, (_, c) in zip(names, cols)))
    print('問題:', problems or '無')


if __name__ == '__main__':
    main()
