# ECPO-vm-17: Volltexte aus dem Jing-bao-GT (ecpo-data/jingbao-textGT) je ECPO-Eintrag extrahieren.
#
# Aufruf: python -I gt_extract.py <jingbao-textGT> <out.json>
#
# Regeln (Entscheidungen des Nutzers, 2026-11-20):
#  - Zeilenumbrüche wie im GT: jedes <lb/> = neue Zeile (CRLF wie bei Formulareingaben).
#  - Varianten: Nennt ein Kommentar die gedruckte Variante mit eigenem Code Point
#    („「與」 was written as 「与」“, „yitizi𢘤“), wird die Variante eingesetzt.
#  - Zeichen ohne Code Point (U+E111 bzw. &gaiji;) -> 〓 (U+3013); steht direkt danach ein
#    Kommentar mit Zeichenbeschreibung (IDS, ⿰…), dann 〓[⿰扌甯].
#  - <r> (gedrehte Zeichen): Inhalt bleibt, Markup entfällt.
#  - Alle übrigen Kommentare sind Bearbeitungshinweise und gehören nicht zum Text. Sie werden
#    getrennt ausgegeben: auskommentierter chinesischer Text (Anzeigen 1920/1930, einige Bilder)
#    als "comment_text", englische Bildbeschreibungen als "comment_desc", der Rest als "notes".
import sys, os, re, glob, json, collections

GAIJI = ''
GETA = '〓'
IDC = '⿰-⿿'
CJK = r'[㐀-鿿豈-﫿\U00020000-\U0003ffff]'

def classify(c):
    s = c.strip()
    if re.search(r'start (recto|verso|middle)', s): return 'struct'
    if re.match(r'<div ', s): return 'struct'
    if re.search(r'half space', s, re.I): return 'note'
    if re.search(r'font-dependent', s): return 'note'
    if re.search(r'rotat', s): return 'note'
    if re.search(r'variant|yitizi', s): return 'variant'
    if re.search('[' + IDC + ']', s) and '\n' not in s: return 'note'   # Zeichenbeschreibung (IDS)
    if re.search(CJK, s) and not re.search(r'[A-Za-z]{3,}', s): return 'text'
    if s.startswith('content:'): return 'text'
    if re.match(r"(It is|It's|This is|There is|There are|meilanfang)", s): return 'desc'
    return 'note'

def variant_pairs(c):
    """Liste von (Normalzeichen, Variante); Normalzeichen None = Zeichen direkt vor dem Kommentar."""
    m = re.search(r'yitizi\s*(' + CJK + ')', c)
    if m: return [(None, m.group(1))]
    m = re.search(r'^(.*?)(?:was|is|are|were) written as(.*)$', c, re.S)
    if not m: return []
    a = ''.join(re.findall(r'「([^」]*)」', m.group(1)))
    b = ''.join(re.findall(r'「([^」]*)」', m.group(2)))
    if not a or len(a) != len(b): return []
    return [(x, y) for x, y in zip(a, b) if re.fullmatch(CJK, y) and x != y]

def ids_of(c):
    m = re.search('[' + IDC + r'][^\s,.;:"”)」]*', c)
    return m.group(0) if m else None

def strip_tags(s):
    s = re.sub(r'<lb\s*/>', '\n', s)
    s = re.sub(r'<pb[^>]*/>', '', s)
    s = re.sub(r'<[^>]+>', '', s)
    return s

def clean_lines(s):
    s = s.replace('&gt;', '>').replace('&lt;', '<').replace('&amp;', '&')
    # auskommentierte Texte (v. a. Anzeigen) enthalten <lb/> als Text -> ebenfalls Zeilenumbruch
    s = re.sub(r'<lb\s*/>', '\n', s)
    lines = []
    for ln in s.split('\n'):
        ln = re.sub(r'[ \t\r]+', ' ', ln).strip(' ')
        if ln: lines.append(ln)
    return '\r\n'.join(lines)

def process_item(raw, log):
    """raw = inner XML of one item div (comments still in place)."""
    raw = raw.replace('&gaiji;', GAIJI)
    out = {'comment_text': [], 'comment_desc': [], 'notes': [], 'variants': [], 'gaiji': []}
    # 1. Varianten: an der Stelle des Kommentars das Normalzeichen ersetzen
    def var_sub(m):
        return m.group(0)
    pieces = re.split(r'(<!--.*?-->)', raw, flags=re.S)
    text = ''
    for p in pieces:
        if not p.startswith('<!--'):
            text += p; continue
        c = p[4:-3]; k = classify(c)
        if k == 'variant':
            pairs = variant_pairs(c)
            ids = ids_of(c.replace(' ', ''))
            if not pairs and ids and text.rstrip().endswith(GAIJI):   # Variante ohne Code Point
                j = text.rstrip().rfind(GAIJI)
                text = text[:j] + GETA + '[' + ids + ']' + text[j+1:]
                out['gaiji'].append(ids)
            if not pairs: out['notes'].append('Variante ohne Code Point/unklar: ' + ' '.join(c.split()))
            for x, y in pairs:
                if x is None:          # yitizi: Zeichen direkt vor dem Kommentar
                    m = re.search(r'(' + CJK + r')(\s*(?:<[^>]+>\s*)*)$', text)
                    if m:
                        out['variants'].append((m.group(1), y)); text = text[:m.start(1)] + y + m.group(2)
                    else: out['notes'].append('Variante nicht anwendbar: ' + ' '.join(c.split()))
                else:
                    i = text.rfind(x)
                    if i >= 0:
                        out['variants'].append((x, y)); text = text[:i] + y + text[i+1:]
                    else: out['notes'].append(f'Variante {x}->{y} nicht im Text gefunden: ' + ' '.join(c.split()))
        elif k == 'text': out['comment_text'].append(clean_lines(c.strip()))
        elif k == 'desc': out['comment_desc'].append(' '.join(c.split()))
        elif k == 'note':
            ids = ids_of(c.replace(' ', ''))
            if text.rstrip().endswith(GAIJI) and ids:
                j = text.rstrip().rfind(GAIJI)
                text = text[:j] + GETA + '[' + ids + ']' + text[j+1:]
                out['gaiji'].append(ids)
            # ohne Platzhalter davor beschreibt der Kommentar nur die Glyphe eines vorhandenen Zeichens
            out['notes'].append(' '.join(c.split()))
    n_plain = text.count(GAIJI)
    text = text.replace(GAIJI, GETA)
    out['gaiji'] += [''] * n_plain
    out['text'] = clean_lines(strip_tags(text))
    return out

def items_of(xml):
    """Liefert (type, itemid, inneres XML) für jedes div mit itemid; verschachtelte divs sind
    im GT bei Einträgen nicht vorhanden (geprüft), deshalb genügt die Suche bis zum nächsten </div>
    unter Beachtung der Verschachtelung."""
    for m in re.finditer(r'<div\b([^>]*?)(/?)>', xml):
        a = m.group(1)
        t = re.search(r'type="([^"]+)"', a); i = re.search(r'itemid="(\d+)"', a)
        if not (t and i) or t.group(1) not in ('article', 'advert', 'image'): continue
        if m.group(2) == '/': yield t.group(1), int(i.group(1)), ''; continue
        depth, pos = 1, m.end()
        for n in re.finditer(r'<div\b[^>]*?(/?)>|</div>|<!--.*?-->', xml[pos:], re.S):
            tok = n.group(0)
            if tok.startswith('<!--'): continue
            if tok == '</div>': depth -= 1
            elif not n.group(1): depth += 1
            if depth == 0:
                yield t.group(1), int(i.group(1)), drop_nested_items(xml[pos:pos + n.start()]); break

def drop_nested_items(inner):
    """Verschachtelte Einträge (v. a. Bilder in Artikeln/Anzeigen, mit eigener itemid) gehören
    nicht zum Text des umgebenden Eintrags; sie werden als eigene Einträge ausgegeben."""
    out, pos = '', 0
    for m in re.finditer(r'<div\b[^>]*itemid="\d+"[^>]*?(/?)>', inner):
        if m.start() < pos: continue
        out += inner[pos:m.start()]
        if m.group(1) == '/': pos = m.end(); continue
        depth, p = 1, m.end()
        for n in re.finditer(r'<div\b[^>]*?(/?)>|</div>|<!--.*?-->', inner[p:], re.S):
            tok = n.group(0)
            if tok.startswith('<!--'): continue
            if tok == '</div>': depth -= 1
            elif not n.group(1): depth += 1
            if depth == 0: pos = p + n.end(); break
        else: pos = len(inner)
    return out + inner[pos:]

def main(gtdir, outjson):
    res = {}
    for f in sorted(glob.glob(os.path.join(gtdir, '*', '04', '*.xml'))):
        xml = open(f, encoding='utf-8').read()
        xml = xml[xml.find('<fold'):]
        fold = os.path.basename(f)[:-4]
        for t, i, inner in items_of(xml):
            r = process_item(inner, None)
            key = f'{t}:{i}'
            date = fold.split('_')[2]
            if key in res and res[key]['date'] != date:
                key = f'{t}:{i}@{date}'    # itemid im GT an zwei Tagen vergeben (GT-Fehler); gt_plan wählt per Datum
            if key in res:   # Eintrag über zwei Doppelseiten verteilt
                prev = res[key]
                prev['text'] = (prev['text'] + '\r\n' + r['text']).strip('\r\n')
                for k in ('comment_text', 'comment_desc', 'notes', 'variants', 'gaiji'): prev[k] += r[k]
                prev['folds'].append(fold)
            else:
                r.update(type=t, id=i, folds=[fold], date=fold.split('_')[2]); res[key] = r
    json.dump(res, open(outjson, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    c = collections.Counter()
    for r in res.values():
        c[r['type'] + ' mit Text'] += bool(r['text'])
        c[r['type'] + ' mit auskomm. Text'] += bool(r['comment_text'])
        c['Varianten eingesetzt'] += len(r['variants'])
        c['〓 mit Beschreibung'] += sum(1 for g in r['gaiji'] if g)
        c['〓 ohne Beschreibung'] += sum(1 for g in r['gaiji'] if not g)
        c['Bildbeschreibungen'] += len(r['comment_desc'])
    for k, v in sorted(c.items()): print(f'{k}: {v}')

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main(*sys.argv[1:3])
