#!/usr/bin/env python3
"""班表 PDF → 雲端班表用的頁面圖(長邊 1521px JPEG)並複製 PDF。

用法:
  python tools/schedule/render_pages.py <班表.pdf> <YYYY-MM>
產生 files/schedule-YYYY-MM.pdf 與 files/schedule-YYYY-MM/p1.jpg …(在 repo 根目錄執行)
"""
import sys, io, os, shutil
import fitz
from PIL import Image

src, ym = sys.argv[1], sys.argv[2]
os.makedirs(f'files/schedule-{ym}', exist_ok=True)
shutil.copyfile(src, f'files/schedule-{ym}.pdf')
doc = fitz.open(src)
for i, p in enumerate(doc):
    z = 1521 / max(p.rect.width, p.rect.height)
    pix = p.get_pixmap(matrix=fitz.Matrix(z, z), alpha=False)
    im = Image.open(io.BytesIO(pix.tobytes('png'))).convert('RGB')
    out = f'files/schedule-{ym}/p{i + 1}.jpg'
    im.save(out, 'JPEG', quality=82, optimize=True)
    print(out, im.size, os.path.getsize(out) // 1024, 'KB')
print('共', doc.page_count, '頁')
