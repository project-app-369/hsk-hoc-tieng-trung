"""Dựng js/data-hsk3a.js, data-hsk3b.js, data-hsk3c.js (HSK 3.0, bài 1–17) từ scripts/hsk3-content.txt.

Nguồn nội dung: scripts/hsk3-content.txt (từ vựng, ngữ pháp, câu đọc do người biên soạn viết lại từ slide giáo trình)
và scripts/hsk3-listening.json (câu hỏi nghe hiểu trích từ slide). Pinyin của câu được sinh bằng cùng bộ chuyển đổi với
scripts/build-dialogues.py; cách đọc (pron) và câu hỏi từ vựng được sinh tự động từ danh sách từ mới.
Chạy: python scripts/build-hsk3.py   (cần: pip install pypinyin; node)  rồi  python scripts/build-dialogues.py
"""
import json, os, re, sys, io, random, hashlib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# --- dùng lại bộ chuyển pinyin của build-dialogues.py (phần đầu file, trước khi đọc nguồn) ---
_src = open(os.path.join(ROOT, 'scripts', 'build-dialogues.py'), encoding='utf-8').read()
_head = _src[:_src.index('# ---------- đọc nguồn ----------')]
_g = {'__file__': os.path.join(ROOT, 'scripts', 'build-dialogues.py'), '__name__': 'bd'}
exec(compile(_head, 'build-dialogues-head', 'exec'), _g)
convert, WORDS = _g['convert'], _g['WORDS']

TONE = set('āáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜ')
def strip_tone(s):
    t = dict(zip('āáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜ', 'aaaaeeeeiiiioooouuuuüüüü'))
    return ''.join(t.get(c, c) for c in s)
def tone_of(syl):
    for c in syl:
        if c in TONE: return 'āēīōūǖ'.find(c) >= 0 and 1 or ('áéíóúǘ'.find(c) >= 0 and 2 or ('ǎěǐǒǔǚ'.find(c) >= 0 and 3 or 4))
    return 5
SYL = re.compile(r"[^aeiouüāáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜ]*[aeiouüāáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜ]+(?:ng|n|r)?(?![aeiouüāáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜ])", re.I)

# ---------- đọc nội dung ----------
def parse(path):
    lessons, cur, sec, g = [], None, None, None
    for ln in open(path, encoding='utf-8'):
        ln = ln.rstrip('\n')
        if not ln.strip() or ln.startswith('//'): continue
        if ln.startswith('@'):
            h = ln[1:].split('|')
            cur = {'id': h[0].strip(), 'zh': h[1].strip(), 'vi': h[2].strip(), 'vocab': [], 'grammar': [], 'read': []}
            lessons.append(cur); sec = None; continue
        if ln.startswith('%'): sec = ln[1:].strip(); continue
        if sec == 'vocab':
            p = [x.strip() for x in ln.split('|')]
            assert len(p) == 4, ln
            cur['vocab'].append(p)
        elif sec == 'grammar':
            if ln.startswith('## '):
                p = [x.strip() for x in ln[3:].split('|')]
                assert len(p) == 3, ln
                g = {'t': p[0], 'f': p[1], 'e': p[2], 'ex': []}; cur['grammar'].append(g)
            else:
                p = [x.strip() for x in ln.split('|')]
                assert len(p) == 2, ln
                g['ex'].append(p)
        elif sec == 'read':
            p = [x.strip() for x in ln.split('|')]
            assert len(p) in (2, 3), ln
            cur['read'].append(p)
    return lessons

def py_sentence(zh): return convert(zh)

def make_pron(vocab):
    notes, used = [], set()
    def add(k, s):
        if k not in used: used.add(k); notes.append(s)
    for zh, py, pos, vi in vocab:
        sy = SYL.findall(py)
        if len(sy) < 2 or len(sy) != len(re.findall(r'[\u4e00-\u9fff]', zh)): continue
        ts = [tone_of(s) for s in sy]
        if ('t3' not in used) and any(ts[i] == 3 and ts[i + 1] == 3 for i in range(len(ts) - 1)):
            i = [i for i in range(len(ts) - 1) if ts[i] == 3 and ts[i + 1] == 3][0]
            add('t3', f'{zh} {py}: hai thanh 3 đứng liền nhau ({sy[i]} + {sy[i+1]}), âm tiết đầu của cặp đọc thành thanh 2 khi nói nhanh.')
        elif ('neu' not in used) and ts[-1] == 5 and len(sy) == 2:
            add('neu', f'{zh} {py}: âm tiết cuối {sy[-1]} đọc thanh nhẹ, ngắn và nhẹ, không có dấu thanh.')
        elif ('bu' not in used) and re.search(r'不[\u4e00-\u9fff]', zh) and zh.index('不') + 1 < len(zh):
            add('bu', f'{zh} {py}: 不 đứng trước âm tiết thanh 4 thì đọc thành bú.')
        elif ('yi' not in used) and re.search(r'一[\u4e00-\u9fff]', zh):
            add('yi', f'{zh} {py}: 一 đổi thanh theo âm tiết sau (trước thanh 4 đọc yí, trước thanh 1, 2, 3 đọc yì).')
        elif ('t4' not in used) and ts.count(4) == len(ts) and len(ts) >= 2:
            add('t4', f'{zh} {py}: hai thanh 4 liền nhau, âm tiết đầu rơi mạnh xuống nhưng không rơi hết, âm tiết sau rơi dứt khoát.')
        elif ('zcs' not in used) and re.search(r'^(zh|ch|sh)', strip_tone(py)) and len(sy) >= 2:
            add('zcs', f'{zh} {py}: âm đầu {re.match(r"(zh|ch|sh)", strip_tone(py)).group(1)} là âm cong lưỡi, đầu lưỡi cuốn lên, khác với z, c, s.')
        elif ('jqx' not in used) and re.search(r'^(j|q|x)[iü]', strip_tone(py)) and len(sy) >= 2:
            add('jqx', f'{zh} {py}: j, q, x chỉ ghép với vần i hoặc ü; u sau chúng thực chất là ü.')
        if len(notes) >= 4: break
    if not notes:
        notes.append('Đọc to từng từ mới, chú ý giữ đúng thanh điệu của từng âm tiết, rồi đọc cả từ liền mạch.')
    return notes

def make_quiz(lid, vocab, listening):
    rnd = random.Random(int(hashlib.md5(lid.encode()).hexdigest()[:8], 16))
    quiz = []
    for q in listening:
        quiz.append(q)
    pool = [v for v in vocab if v[3]]
    pick = rnd.sample(pool, min(4, len(pool))) if pool else []
    for k, v in enumerate(pick):
        zh, py, pos, vi = v
        others = [w for w in pool if w is not v]
        if k % 2 == 0:
            ds = rnd.sample(others, min(3, len(others)))
            opts = [vi] + [d[3] for d in ds]
            order = list(range(len(opts))); rnd.shuffle(order)
            quiz.append({'q': f'“{zh}” ({py}) có nghĩa là:', 'o': [opts[i] for i in order], 'a': order.index(0), 'exp': f'{zh} {py} = {vi}.'})
        else:
            same = [w for w in others if len(w[0]) == len(zh)] or others
            ds = rnd.sample(same, min(3, len(same)))
            opts = [zh] + [d[0] for d in ds]
            order = list(range(len(opts))); rnd.shuffle(order)
            quiz.append({'q': f'“{vi}” trong tiếng Trung là:', 'o': [opts[i] for i in order], 'a': order.index(0), 'exp': f'{zh} {py} = {vi}.'})
    return quiz

def main():
    lessons = parse(os.path.join(ROOT, 'scripts', 'hsk3-content.txt'))
    listening = json.load(open(os.path.join(ROOT, 'scripts', 'hsk3-listening.json'), encoding='utf-8'))
    for l in lessons:
        for v in l['vocab']:
            if re.fullmatch(r'[\u4e00-\u9fff]{2,}', v[0]) and ' ' not in v[1]: WORDS[v[0]] = v[1]
    out = {'a': [], 'b': [], 'c': []}
    for l in lessons:
        n = int(l['id'].split('-')[1])
        obj = {'id': l['id'], 'level': 'HSK3', 'n': n, 'zh': l['zh'], 'vi': l['vi'], 'src': f'HSK3 3.0 BÀI {n}.pptx',
               'pron': make_pron(l['vocab']), 'writing': [], 'vocab': l['vocab']}
        obj['grammar'] = [{'t': g['t'], 'f': g['f'], 'e': g['e'], 'ex': [[e[0], py_sentence(e[0]), e[1]] for e in g['ex']]} for g in l['grammar']]
        obj['read'] = [{'zh': r[0], 'py': py_sentence(r[0]), 'vi': r[1], 'note': r[2] if len(r) > 2 else ''} for r in l['read']]
        obj['quiz'] = make_quiz(l['id'], l['vocab'], listening.get(l['id'], []))
        out['a' if n <= 6 else 'b' if n <= 12 else 'c'].append(obj)
    heads = {'a': 'bài 1–6', 'b': 'bài 7–12', 'c': 'bài 13–17'}
    for k, ls in out.items():
        body = ',\n'.join('  ' + json.dumps(o, ensure_ascii=False, indent=2).replace('\n', '\n  ') for o in ls)
        with open(os.path.join(ROOT, 'js', f'data-hsk3{k}.js'), 'w', encoding='utf-8') as f:
            f.write(f'/* Dữ liệu: HSK 3.0, {heads[k]}. Sinh bởi scripts/build-hsk3.py từ scripts/hsk3-content.txt. */\n')
            f.write('window.LESSONS = (window.LESSONS || []).concat([\n' + body + '\n]);\n')
        print('js/data-hsk3%s.js: %d bài' % (k, len(ls)))
main()
