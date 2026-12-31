#!/usr/bin/env python3
"""把「抽出來是亂碼」的班表 PDF 修成可以解析的 PDF(在 repo 根目錄執行)。

用法:
  python tools/schedule/fix_fonts.py <班表.pdf> <輸出.pdf>

原因:值班表、查房表、Cover 表常用沒有 ToUnicode 的 CID 字型(lithue、MicrosoftJhengHei…),
     抽出來是亂碼。這些字型的 CID 每個月都一樣,所以用 font_map.json(字型 → {CID: 字})補上 ToUnicode,
     順便把橫式頁面的旋轉拿掉。輸出的 PDF 只給 p2/p3/p4 程式解析用,不要放進 files/。
印出「還沒對照的 CID」時:看頁面圖認出那個字,加進 font_map.json 再跑一次。
"""
import sys, os, re, json, collections
import fitz

HERE = os.path.dirname(os.path.abspath(__file__))


def tounicode(m):
    items = sorted((int(k), v) for k, v in m.items())
    parts = ['/CIDInit /ProcSet findresource begin 12 dict begin begincmap',
             '/CMapName /Adobe-Identity-UCS def /CMapType 2 def',
             '1 begincodespacerange <0000> <FFFF> endcodespacerange']
    for i in range(0, len(items), 100):
        seg = items[i:i + 100]
        parts.append(f'{len(seg)} beginbfchar')
        parts += [f'<{c:04X}> <{ch.encode("utf-16-be").hex().upper()}>' for c, ch in seg]
        parts.append('endbfchar')
    parts.append('endcmap CMapName currentdict /CMap defineresource pop end end')
    return '\n'.join(parts).encode()


def main():
    src, out = sys.argv[1], sys.argv[2]
    fmap = json.load(open(os.path.join(HERE, 'font_map.json'), encoding='utf-8'))
    doc = fitz.open(src)
    done, fixed, unknown = set(), collections.Counter(), collections.Counter()
    for page in doc:
        for f in page.get_fonts(full=True):
            xref, typ, base = f[0], f[2], re.sub(r'^[A-Z]{6}\+', '', f[3])
            if xref in done or typ != 'Type0' or doc.xref_get_key(xref, 'ToUnicode')[0] != 'null':
                continue
            done.add(xref)
            key = base if base in fmap else re.sub(r'-Identity-H$', '', base)
            if key not in fmap:
                unknown[base] += 1; continue
            new = doc.get_new_xref()
            doc.update_object(new, '<<>>')
            doc.update_stream(new, tounicode(fmap[key]))
            doc.xref_set_key(xref, 'ToUnicode', f'{new} 0 R')
            fixed[key] += 1
        if page.rotation:
            page.remove_rotation()
    doc.save(out)
    print('已補對照的字型:', dict(fixed) or '無')
    if unknown:
        print('font_map.json 沒有的字型:', dict(unknown))
    import pdfplumber
    miss = {}
    for i, p in enumerate(pdfplumber.open(out).pages, 1):
        for c in p.chars:
            m = re.fullmatch(r'\(cid:(\d+)\)', c['text'])
            if m:
                name = re.sub(r'^[A-Z]{6}\+', '', c['fontname'])
                miss.setdefault((i, name), {})[int(m.group(1))] = (round(c['x0']), round(c['top']))
    for (i, name), d in sorted(miss.items()):
        print(f'第{i}頁 {name} 還沒對照的 CID(座標):', d)


if __name__ == '__main__':
    main()
