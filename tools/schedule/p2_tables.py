#!/usr/bin/env python3
"""腎超/會診/健診表 + 休假工作分配(Cover)→ JSON

用法:
  python tools/schedule/p2_tables.py <班表.pdf> <腎超會診頁碼> <休假工作分配頁碼> <年> <月> <輸出.json>

輸出:echoAM、echoPM、health、consult(一般病房)、consultICU(全 ICU)、licu、consultFx、cover
  - 欄位 W1=週一 … W5=週五(健診 W6=週六),會檢查日期星期是否相符
  - 兩位醫師的格子保留「A/B*」;F(總醫師協助)→ consultFx {where: 一般病房|ICU, vs}
  - LICU 有寫期間(例:李隆志(1/01-1/26),周嘉安(1/27~1/31))→ [{from, to, name}],沒寫期間就是一個名字
  - Cover:休假人員與 COVER 依順序一對一;HD/R3 列「X→Y」→ X 的洗腎室 / X 的普會
    另一種版型(11 月、1 月):同一格寫「X(補休)→Y」、一行一人,列名是「休假人員→COVER」「HD/普會」,
    「X→Y / Z」拆成 Y、Z 各一筆
  - 備註不一定和會診表同一頁,會連下一頁一起找
值班/查房/Cover 頁抽出來是亂碼時,先跑 fix_fonts.py,再解析修好的 PDF。
同時印出備註(洗腎室、普通照會、急照會、病房CR、復健大樓),用來手動設定 helpers。
"""
import sys, re, json, datetime, calendar
import pdfplumber


def main():
    pdf_path, tp, cp, Y, M, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), sys.argv[6]
    pdf = pdfplumber.open(pdf_path)
    wd = lambda d: datetime.date(Y, M, d).weekday()
    COLW = {f'W{i + 1}': i for i in range(6)}
    issues = []

    def parse_cell(cell, col, label):
        res = []
        for line in (cell or '').split('\n'):
            line = line.strip()
            if not line:
                continue
            m = re.fullmatch(r'(.+?)\s*\(([^)]*)\)', line)
            if not m:
                issues.append(f'{label} {col} 看不懂「{line}」'); continue
            names, days = m.group(1), m.group(2)
            cell_f = 'F' in names
            names = re.sub(r'\s*F\s*', '', names).replace(' ', '')
            for tok in [t.strip() for t in days.split(',') if t.strip()]:
                mm = re.fullmatch(r'(F?)(\d{1,2})', tok)
                if not mm:
                    issues.append(f'{label} {col} 看不懂日期「{tok}」'); continue
                d = int(mm.group(2))
                if col in COLW and wd(d) != COLW[col]:
                    issues.append(f'{label} {col} {names}({d}) 星期不符')
                res.append((names, d, bool(mm.group(1)) or cell_f))
        return res

    tables = pdf.pages[tp - 1].extract_tables()
    echo, consult, icu, fx, health, licu = {'AM': {}, 'PM': {}}, {}, {}, {}, {}, None
    for t in tables:
        first = [(r[0] or '').replace('\n', '') for r in t]
        hdr = [(c or '').strip() for c in t[0]]
        if any(re.search(r'[AＡ][MＭ]', f) for f in first):                      # 腎超
            for row in t[1:]:
                key = 'AM' if re.search(r'[AＡ]', row[0] or '') else 'PM'
                for ci, c in enumerate(row[1:], 1):
                    for n, d, f in parse_cell(c, hdr[ci], '腎超' + key):
                        if d in echo[key]: issues.append(f'腎超{key} {d}日重複')
                        echo[key][d] = n
        elif any('一般病房' in f for f in first):                                # 會診
            for row in t[1:]:
                lab = (row[0] or '').replace('\n', '')
                if lab.startswith('LICU'):
                    licu = next((c.strip() for c in row[1:] if c and c.strip()), None)
                    per = re.findall(r'([一-鿿]{2,4})\s*[((]\s*\d{1,2}/(\d{1,2})\s*[-~～]\s*\d{1,2}/(\d{1,2})\s*[))]', licu or '')
                    if per:
                        licu = [{'from': int(a), 'to': int(b), 'name': n} for n, a, b in per]
                        got = sorted(d for e in licu for d in range(e['from'], e['to'] + 1))
                        if got != list(range(1, calendar.monthrange(Y, M)[1] + 1)):
                            issues.append(f'LICU 期間沒有剛好涵蓋整個月:{licu}')
                    continue
                where = '一般病房' if '一般' in lab else 'ICU'
                tgt = consult if where == '一般病房' else icu
                for ci, c in enumerate(row[1:], 1):
                    for n, d, f in parse_cell(c, hdr[ci], where):
                        if d in tgt: issues.append(f'{where} {d}日重複')
                        tgt[d] = n
                        if f: fx.setdefault(d, []).append({'where': where, 'vs': n})
        elif hdr and hdr[0] == 'W1' and len(t) == 2:                             # 健診
            for ci, c in enumerate(t[1]):
                for n, d, f in parse_cell(c, hdr[ci], '健診'):
                    if d in health: issues.append(f'健診 {d}日重複')
                    health[d] = n

    # 備註:找出洗腎室與普會的住院醫師(HD/R3 列用)
    text = '\n'.join(p.extract_text() or '' for p in pdf.pages[tp - 1:tp + 1])
    notes = [l.strip() for l in text.splitlines() if re.search(r'洗腎室|普通照會|急照會|病房\s*CR|復健大樓|切片|Order renew|休假：', l)]
    duty_of = {}
    for l in notes:
        for key, duty in (('洗腎室', '洗腎室'), ('普通照會', '普會')):
            if re.search(key + r'\s*[：:]', l):
                for nm in re.findall(r'R\d\s*([一-鿿]{2,3})', l):
                    duty_of[nm] = duty

    cover = {}
    for tb in pdf.pages[cp - 1].extract_tables():
        dates, blk = None, {}

        def flush():
            if not dates:
                return
            off, by, hd = blk.get('休假人員'), blk.get('COVER'), blk.get('HD/R3')
            for i, d in enumerate(dates):
                if not d:
                    continue
                pairs = []
                if off and '→' in (off[i] or ''):                                # 同一格「X(補休)→Y」,一行一人
                    for seg in [x.strip() for x in off[i].split('\n') if x.strip()]:
                        m = re.fullmatch(r'([^→]+)→([^→]+)', seg)
                        if not m:
                            issues.append(f'Cover {d}日 看不懂「{seg}」'); continue
                        pairs.append({'off': m.group(1).strip(), 'by': m.group(2).strip()})
                    off_i, by_i = '', ''
                else:
                    off_i, by_i = (off[i] if off else ''), (by[i] if by else '')
                o = [x for x in (off_i or '').replace('\n', '').split('、') if x]
                c = [x for x in (by_i or '').replace('\n', '').split('、') if x]
                if len(o) != len(c):
                    issues.append(f'Cover {d}日 休假{len(o)}人、COVER{len(c)}人,數量不同:{o} / {c}')
                pairs += [{'off': a, 'by': b} for a, b in zip(o, c)]
                for seg in [s for s in ((hd[i] or '').replace('\n', '').split('、') if hd else []) if s]:
                    m = re.fullmatch(r'(.+?)→(.+)', seg)
                    if not m:
                        issues.append(f'HD/R3 {d}日 看不懂「{seg}」'); continue
                    nm = re.sub(r'\(.*?\)', '', m.group(1))
                    duty = duty_of.get(nm)
                    if not duty:
                        issues.append(f'HD/R3 {d}日 {nm} 不在洗腎室/普通照會備註裡,暫寫「的HD/R3」'); duty = 'HD/R3'
                    for y in [v.strip() for v in m.group(2).split('/') if v.strip()]:
                        pairs.append({'off': m.group(1).strip() + '的' + duty, 'by': y})
                if pairs:
                    cover[d] = pairs

        for r in tb:
            cells = [(c or '').replace('\n', '') for c in r]
            if any(re.match(r'\d{1,2}月\d{1,2}日', c) for c in cells):
                flush(); blk = {}
                dates = [int(re.match(r'\d{1,2}月(\d{1,2})日', c).group(1)) if re.match(r'\d{1,2}月\d{1,2}日', c) else None for c in cells]
                continue
            lab = cells[0].strip()
            lab = {'HD/普會': 'HD/R3'}.get(lab, '休假人員' if lab.startswith('休假人員') else lab)
            if lab in ('休假人員', 'COVER', 'HD/R3', 'Procedure'):
                blk[lab] = r
        flush()

    res = dict(echoAM=echo['AM'], echoPM=echo['PM'], health=health, consult=consult, consultICU=icu,
               licu=licu, consultFx=fx, cover=cover)
    json.dump(res, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for k in ['echoAM', 'echoPM', 'health', 'consult', 'consultICU']:
        v = res[k]; print(f'{k}({len(v)}):', ' '.join(f'{d}:{v[d]}' for d in sorted(v)))
    print('licu:', licu)
    print('consultFx:', json.dumps({d: fx[d] for d in sorted(fx)}, ensure_ascii=False))
    for d in sorted(cover):
        print(f'cover {d:>2}:', ' ; '.join(f"{p['off']}→{p['by']}" for p in cover[d]))
    print('\n備註(設定 consultHelper / roundHelper / wardCR 用):')
    for l in notes:
        print('  ', l)
    wk = [d for d in echo['AM'] | echo['PM'] | consult | icu]
    print('\n問題:', issues or '無')


if __name__ == '__main__':
    main()
