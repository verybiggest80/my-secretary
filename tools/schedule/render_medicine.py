#!/usr/bin/env python3
"""大內科班表 xlsx → 雲端班表用的頁面圖(每個可見工作表一張,寬 2150px)並複製 xlsx。

用法(repo 根目錄,需要 LibreOffice):
  python tools/schedule/render_medicine.py <大內科班表.xlsx> <YYYY-MM>
產生 files/medicine-YYYY-MM.xlsx 與 files/medicine-YYYY-MM/p1.jpg …
"""
import sys, io, os, glob, shutil, subprocess, tempfile
import fitz, openpyxl
from PIL import Image, ImageChops

W = 2150
src, ym = sys.argv[1], sys.argv[2]
tmp = tempfile.mkdtemp()
wb = openpyxl.load_workbook(src)
names = [ws.title for ws in wb if ws.sheet_state == 'visible']
for ws in list(wb):
    if ws.sheet_state != 'visible':
        wb.remove(ws); continue
    ws.sheet_properties.pageSetUpPr = openpyxl.worksheet.properties.PageSetupProperties(fitToPage=True)
    ws.page_setup.fitToWidth = ws.page_setup.fitToHeight = 1
    ws.page_setup.scale = None
    ws.row_breaks.brk = []; ws.col_breaks.brk = []
    ws.oddHeader.center.text = ws.oddFooter.center.text = None
wb.save(f'{tmp}/m.xlsx')
subprocess.run(['soffice', '--headless', '--convert-to', 'pdf', '--outdir', tmp, f'{tmp}/m.xlsx'], check=True, capture_output=True)
doc = fitz.open(f'{tmp}/m.pdf')
if doc.page_count != len(names):
    sys.exit(f'轉出 {doc.page_count} 頁,但有 {len(names)} 個可見工作表,請檢查')
out = f'files/medicine-{ym}'
os.makedirs(out, exist_ok=True)
for f in glob.glob(f'{out}/p*.jpg'):
    os.remove(f)
shutil.copyfile(src, f'{out}.xlsx')


def shot(p, z, clip=None):
    return Image.open(io.BytesIO(p.get_pixmap(matrix=fitz.Matrix(z, z), clip=clip, alpha=False).tobytes('png'))).convert('RGB')


for i, p in enumerate(doc):
    a = shot(p, 1)                                     # 先找有內容的範圍,再放大到固定寬度
    box = ImageChops.difference(a, Image.new('RGB', a.size, 'white')).getbbox()
    clip = fitz.Rect(box[0] - 6, box[1] - 6, box[2] + 6, box[3] + 6) & p.rect
    im = shot(p, W / clip.width, clip)
    fn = f'{out}/p{i + 1}.jpg'
    im.save(fn, 'JPEG', quality=82, optimize=True)
    print(fn, names[i], im.size, os.path.getsize(fn) // 1024, 'KB')
