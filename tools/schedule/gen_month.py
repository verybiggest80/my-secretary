#!/usr/bin/env python3
"""把解析結果 + 手動設定寫進 js/schedule-data.js(在 repo 根目錄執行)。

用法:
  python tools/schedule/gen_month.py <YYYY-MM> <工作資料夾>
工作資料夾要有:rounds.json(p3_rounds.py)、oncall.json(p4_oncall.py)、tables.json(p2_tables.py)
手動設定:tools/schedule/months/YYYY-MM.py(會議、病房CR提醒、helpers)
  - 同月份已存在時整段取代,可以重複執行(使用者更新 PDF 後重跑即可)
  - 雲端班表卡片放最前面(頁面圖數量依 files/schedule-YYYY-MM/*.jpg)
  - 通訊錄沿用最近一個月;updated 改成今天
"""
import sys, os, re, json, glob, runpy, datetime, io

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import schedule_lib  # noqa: E402

ym, work = sys.argv[1], sys.argv[2]
Y, M = map(int, ym.split('-'))
schedule_lib.set_month(Y, M)
cfg = runpy.run_path(os.path.join(HERE, 'months', f'{ym}.py'))
R = json.load(open(os.path.join(work, 'rounds.json'), encoding='utf-8'))['rounds']
O = json.load(open(os.path.join(work, 'oncall.json'), encoding='utf-8'))['oncallB']
T = json.load(open(os.path.join(work, 'tables.json'), encoding='utf-8'))
S = lambda s: json.dumps(s, ensure_ascii=False)

# 使用者另外告知、PDF 還沒改的代查異動:(日, 班, 醫師, 有無 F)
for d, sh, doc, on in cfg.get('ROUND_F_FIX', []):
    rows = [r for r in R.get(str(d), []) if r['shift'] == sh and r['doctor'] == doc]
    if not rows: print(f'問題:ROUND_F_FIX 找不到 {d}日 {sh}班 {doc},請對照最新班表')
    for r in rows:
        if on: r['f'] = 1
        else: r.pop('f', None)

# 同一格同一天印了兩位醫師,使用者確認後拿掉多的那位:(日, 班, 醫師, 區域開頭)
for d, sh, doc, reg in cfg.get('ROUND_DROP', []):
    rows = R.get(str(d), [])
    keep = [r for r in rows if not (r['shift'] == sh and r['doctor'] == doc and r['region'].startswith(reg))]
    if len(keep) != len(rows) - 1: print(f'問題:ROUND_DROP {d}日 {sh}班 {doc} 對到 {len(rows) - len(keep)} 筆,請對照最新班表')
    R[str(d)] = keep


# 普通照會住院醫師的休假:休假工作分配 HD/R3 列「某某(PM)的普會」→ {日: [{name, type}]};沒有括號視為 Day
RES_OFF = {}
for d, arr in T['cover'].items():
    for e in arr:
        mm = re.match(r'^(.+?)(?:[((](.+?)[))])?的普會$', e['off'])
        if not mm: continue
        v = {'name': mm.group(1), 'type': mm.group(2) or 'Day'}
        if v not in RES_OFF.setdefault(d, []): RES_OFF[d].append(v)      # 「→Y / Z」兩人分擔時不要重複


def js(v):
    if isinstance(v, str): return S(v)
    if isinstance(v, bool): return 'true' if v else 'false'
    if isinstance(v, (int, float)): return str(v)
    if isinstance(v, list): return '[' + ', '.join(js(x) for x in v) + ']'
    if isinstance(v, dict): return '{ ' + ', '.join(f'{k}: {js(x)}' for k, x in v.items()) + ' }'
    raise TypeError(v)


def daymap(m, ind, per=8):
    items = [f'{int(k)}: {S(v)}' for k, v in sorted(m.items(), key=lambda kv: int(kv[0]))]
    if not items: return '{}'
    lines = [', '.join(items[i:i + per]) for i in range(0, len(items), per)]
    return '{\n' + ',\n'.join(ind + '  ' + l for l in lines) + '\n' + ind + '}'


def listmap(m, ind):
    rows = [f'{ind}  {int(k)}: [' + ', '.join(js(e) for e in v) + ']' for k, v in sorted(m.items(), key=lambda kv: int(kv[0]))]
    if not rows: return '{}'
    return '{\n' + ',\n'.join(rows) + '\n' + ind + '}'


def meetmap(m, ind):
    out = []
    for k in sorted(m):
        v = m[k]
        if len(v) == 1: out.append(f'{ind}  {k}: [{js(v[0])}]')
        else: out.append(f'{ind}  {k}: [\n' + ',\n'.join(f'{ind}    {js(e)}' for e in v) + f'\n{ind}  ]')
    return '{\n' + ',\n'.join(out) + '\n' + ind + '}'


def biglist(v, ind):
    if len(v) <= 1: return js(v)
    return '[\n' + ',\n'.join(f'{ind}  {js(e)}' for e in v) + f'\n{ind}]'


path = 'js/schedule-data.js'
src = io.open(path, encoding='utf-8').read()
keys = re.findall(r'^    "(\d{4}-\d{2})": \{', src, re.M)
prev = [k for k in keys if k != ym]
if not prev: sys.exit('找不到其他月份可以沿用通訊錄')
pa = src.index(f'    "{prev[0]}": {{')
pblk = src[pa:]
dir_block = pblk[pblk.index('      directory: ['):]
dir_block = dir_block[:dir_block.index('\n      ]') + len('\n      ]')]

I = '      '
licu = T.get('licu') or ''
blk = f'''    "{ym}": {{   /* {M}月({cfg.get('NOTE', '')}) */
      /* 晨會及科務活動(排除 CR teaching、教學住診/門診/病歷迴診) */
      meetings: {meetmap(cfg['MEETINGS'], I)},
      /* 腎超/健診與復大查房;查房 f: 1 = 日期前有 F(總醫師代查),* 標記不使用 */
      vsDuty: {{
        echoAM: {daymap(T['echoAM'], I + '  ')},
        echoPM: {daymap(T['echoPM'], I + '  ')},
        health: {daymap(T['health'], I + '  ')},
        rounds: {listmap(R, I + '  ')}
      }},
      /* 會診:一般病房 / 全ICU / LICU;沒有排的日子(假日)由值班醫師負責 */
      consult: {daymap(T['consult'], I)},
      consultICU: {daymap(T['consultICU'], I)},
      licu: {js(licu)},
      /* 值班:B 班;沒有 B 班的日子顯示 A 班(A、A/A1、A/A2、A/S 都算 A 班) */
      oncallB: {daymap(O, I)},
      icuMed:  {js(cfg.get('ICU_MED', []))},
      icuSurg: {js(cfg.get('ICU_SURG', []))},
      /* 會診欄位日期前有 F → 總醫師協助 */
      consultFx: {listmap(T['consultFx'], I)},
      consultHelper: {biglist(cfg.get('CONSULT_HELPER', []), I)},
      /* 切片 Renal Biopsy 二線:要幫忙會診的總醫師(復健大樓交換日由交換的人負責) */
      biopsy2: {biglist(cfg.get('BIOPSY2', []), I)},
      /* 普通照會住院醫師;她休假(取自休假工作分配 HD/R3 列「某某的普會」)時切片二線 Cover 會診:PM off 4 張,其他 7 張 */
      consultResident: {biglist(cfg.get('CONSULT_RESIDENT', []), I)},
      consultResidentOff: {listmap(RES_OFF, I)},
      /* 復健大樓(查房 F → 代查):特定日期的人寫在前面 */
      roundHelper: {biglist(cfg.get('ROUND_HELPER', []), I)},
      /* 病房CR/PD/Portable Renal Echo */
      wardCR: {biglist(cfg.get('WARD_CR', []), I)},
      crNotices: {listmap(cfg['NOTICES'], I)},
      /* 休假工作分配:休假與 COVER 依序一對一;HD/R3 列 → 某某的洗腎室 / 某某的普會 */
      cover: {listmap(T['cover'], I)},
{dir_block}
    }},
'''

start_key = f'    "{ym}": {{'
if start_key in src:
    a = src.index(start_key)
    nxt = [src.index(f'    "{k}": {{') for k in keys if src.index(f'    "{k}": {{') > a]
    if not nxt: sys.exit('要取代的月份是最後一個月份,請手動處理')
    src = src[:a] + blk + src[min(nxt):]
else:
    anchor = '  months: {\n'
    if src.count(anchor) != 1: sys.exit('找不到 months: {')
    src = src.replace(anchor, anchor + blk, 1)


def card(kind, title, label, ext):
    """雲端班表卡片;頁面圖數量依 files/<kind>-YYYY-MM/p*.jpg,沒有圖就回傳 None"""
    pages = sorted(glob.glob(f'files/{kind}-{ym}/p*.jpg'), key=lambda p: int(re.search(r'p(\d+)\.jpg$', p).group(1)))
    if not pages: return None, 0
    return ('    {\n      title: "' + title + '",\n'
            f'      label: "{M}月{label}",\n      month: "{ym}",\n'
            f'      file: "files/{kind}-{ym}.{ext}",\n      pages: [\n'
            + ',\n'.join(f'        "{p}"' for p in pages) + '\n      ]\n    },\n'), len(pages)


entry, npage = card('schedule', '腎臟科班表', '腎臟科6合1班表', 'pdf')
if not entry: sys.exit(f'找不到 files/schedule-{ym}/p*.jpg,請先跑 render_pages.py')
med, nmed = card('medicine', '大內科班表', '大內科班表', 'xlsx')          # 有跑 render_medicine.py 才有
# 同月份的舊卡片先拿掉,再把新卡片放最前面(腎臟科在前、大內科在後)
for kind in ('schedule', 'medicine') if med else ('schedule',):
    src = re.sub(r'    \{\n      title: "[^"]*",\n      label: "[^"]*",\n      month: "' + ym + r'",\n      file: "files/' + kind
                 + r'-[^"]*",\n      pages: \[[^\]]*\]\n    \},?\n', '', src)
if src.count('  cloud: [\n') != 1: sys.exit('找不到 cloud: [')
src = src.replace('  cloud: [\n', '  cloud: [\n' + entry + (med or ''), 1)
src = re.sub(r'updated: "\d{4}-\d{2}-\d{2}"', f'updated: "{datetime.date.today().isoformat()}"', src, count=1)
io.open(path, 'w', encoding='utf-8', newline='\n').write(src)
print(f'已寫入 {ym}:會議 {len(cfg["MEETINGS"])} 天、提醒 {len(cfg["NOTICES"])} 天、查房 {len(R)} 天、值班 {len(O)} 天、cover {len(T["cover"])} 天、雲端頁面 腎臟科 {npage} 張、大內科 {nmed} 張')
