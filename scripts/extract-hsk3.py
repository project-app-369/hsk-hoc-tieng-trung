"""Trích nội dung slide HSK 3.0 thành JSON nháp: python scripts/extract-hsk3.py <file.pptx> <out.json>
Chỉ đọc văn bản trong slide (không đọc ảnh)."""
import zipfile, re, sys, json, html
CJK = re.compile(r'[\u4e00-\u9fff]')
def slides(z):
    ns = sorted([n for n in z.namelist() if re.match(r'ppt/slides/slide\d+\.xml$', n)], key=lambda n: int(re.findall(r'\d+', n)[0]))
    for n in ns:
        x = z.read(n).decode('utf8')
        items = []
        for sp in re.findall(r'<p:sp>.*?</p:sp>|<p:sp .*?</p:sp>', x, flags=re.S):
            m = re.search(r'<a:off x="(-?\d+)" y="(-?\d+)"', sp)
            ox, oy = (int(m.group(1)) // 10000, int(m.group(2)) // 10000) if m else (0, 0)
            paras = []
            for pp in re.findall(r'<a:p>.*?</a:p>|<a:p .*?</a:p>', sp, flags=re.S):
                t = html.unescape(''.join(re.findall(r'<a:t>([^<]*)</a:t>', pp)))
                t = re.sub(r'\s+', ' ', t).strip()
                if t: paras.append(t)
            if paras: items.append({'y': oy, 'x': ox, 't': paras})
        rels = ''
        try: rels = z.read(n.replace('slides/', 'slides/_rels/') + '.rels').decode()
        except KeyError: pass
        imgs = [r for r in re.findall(r'Target="\.\./media/([^"]+)"', rels) if r.startswith('image')]
        yield int(re.findall(r'\d+', n)[0]), items, imgs
def flat(items): return ' | '.join(' / '.join(i['t']) for i in items)
def main():
    z = zipfile.ZipFile(sys.argv[1]); out = []
    for n, items, imgs in slides(z):
        out.append({'n': n, 'items': items, 'imgs': imgs})
    json.dump(out, open(sys.argv[2], 'w', encoding='utf8'), ensure_ascii=False)
main()
