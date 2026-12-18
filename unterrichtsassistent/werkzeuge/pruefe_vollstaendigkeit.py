#!/usr/bin/env python3
"""pruefe_vollstaendigkeit.py – Kommt jedes Wort des docx-Originals im exportierten PDF vor?

Aufruf (nach tools/export.sh):

    python3 tools/pruefe_vollstaendigkeit.py ORIGINAL.docx export/<Name>.pdf \
        [--loesung ORIGINAL_Loesung.docx export/<Name>_Loesung.pdf]

Prüfungen:
1. Jedes Wort des docx (Fließtext, Tabellen, Kopf; ohne Randfeld-Textfelder) steht im
   PDF, in derselben Reihenfolge (Fundstellen, die nur außerhalb der Reihenfolge
   vorkommen, werden als „Reihenfolge“ gemeldet).
2. Mit --loesung zusätzlich: Absätze (ab 20 Zeichen), die nur in der Lösungsfassung
   stehen, dürfen nicht im Schüler-PDF vorkommen (Leck-Prüfung).
Formeln: pdftotext zieht tiefgestellte Ziffern nach einer Klammer in eigene Zeilen.
Wird ein Wort nur ohne Ziffern gefunden, meldet das Skript „FORMEL (Indizes prüfen)“;
diese Stellen sind im Bild zu prüfen, sie gelten nicht als fehlend.

Normalisierung (erlaubte Änderungen): Leerraum, alle Binde-/Gedankenstriche und
Minuszeichen, Trennungen am Zeilenende, unsichtbare Zeichen entfallen; ω gilt als w;
Satzzeichen am Wortrand werden ignoriert. Ausgabe: fehlende Wörter; Rückgabewert 1,
wenn etwas fehlt. Deterministisch, ohne KI. Benötigt python-docx und pdftotext.
"""
import argparse
import difflib
import re
import subprocess
import sys
import unicodedata

import docx
from docx.oxml.ns import qn

DASHES = '-‐‑‒–—−­'


def norm(s):
    s = s.replace('ω', 'w').replace('′', "'").replace('·', '').replace('⋅', '')
    s = ''.join(c for c in s if not c.isspace() and c not in DASHES
                and unicodedata.category(c) not in ('Cf', 'Mn'))
    return s


def docx_words(path):
    d = docx.Document(path)
    # Runs eines Absatzes zusammenfügen, dann in Wörter teilen
    out = []
    tbls = d.element.body.findall(qn('w:tbl'))
    kopf = tbls[0] if tbls else None  # Kopftabelle: Reihenfolge im PDF anders (Raster)
    for p in d.element.body.iter(qn('w:p')):
        anc = list(p.iterancestors())
        if any(a.tag == qn('w:txbxContent') for a in anc):
            continue
        im_kopf = kopf is not None and kopf in anc
        txt = ''.join((t.text or '') if t.tag == qn('w:t') else ' '
                      for t in p.iter(qn('w:t'), qn('w:tab'))
                      if not any(a.tag == qn('w:txbxContent') for a in t.iterancestors()))
        for w in txt.split():
            w = w.strip('.,;:!?()„“"\'')
            n = norm(w)
            if n:
                out.append((w, n, im_kopf))
    return out


def pdf_text(path):
    return subprocess.run(['pdftotext', path, '-'], capture_output=True,
                          text=True, check=True).stdout


def check(docx_path, pdf_path):
    words = docx_words(docx_path)
    pdf = norm(pdf_text(pdf_path))
    pdf_ohne_ziffern = re.sub(r'\d', '', pdf)
    missing, order, formel = [], [], []
    body = [(w, n) for w, n, im_kopf in words if not im_kopf]
    for w, n, im_kopf in words:   # Kopf: nur vorhanden? (Raster liest anders)
        if im_kopf and n not in pdf:
            missing.append(w)
    # Reihenfolge: Zeichenfolge des docx gegen die des PDF ausrichten (difflib).
    doc, spans = '', []
    for w, n in body:
        spans.append((len(doc), len(doc) + len(n)))
        doc += n
    sm = difflib.SequenceMatcher(None, doc, pdf, autojunk=False)
    ok = bytearray(len(doc))
    for i, _, size in sm.get_matching_blocks():
        ok[i:i + size] = b'\x01' * size
    for (w, n), (i, j) in zip(body, spans):
        if all(ok[i:j]):
            continue
        if n in pdf:
            order.append(w)
        elif re.search(r'\d', n) and re.sub(r'\d', '', n) in pdf_ohne_ziffern:
            # Formel: pdftotext zieht tiefgestellte Ziffern nach Klammern in eigene Zeilen
            formel.append(w)
        else:
            missing.append(w)
    print('%s → %s: %d Wörter, %d fehlen, %d außer Reihenfolge, %d Formeln nur ohne Indizes'
          % (docx_path, pdf_path, len(words), len(missing), len(order), len(formel)))
    for w in missing:
        print('  FEHLT: %s' % w)
    for w in order[:10]:
        print('  REIHENFOLGE: %s' % w)
    for w in formel:
        print('  FORMEL (Indizes prüfen): %s' % w)
    return words, missing


def docx_paras(path):
    d = docx.Document(path)
    out = []
    tbls = d.element.body.findall(qn('w:tbl'))
    kopf = tbls[0] if tbls else None  # Kopftabelle: Reihenfolge im PDF anders (Raster)
    for p in d.element.body.iter(qn('w:p')):
        anc = list(p.iterancestors())
        if any(a.tag == qn('w:txbxContent') for a in anc):
            continue
        im_kopf = kopf is not None and kopf in anc
        t = norm(''.join(x.text or '' for x in p.iter(qn('w:t'))))
        if len(t) >= 20:
            out.append(t)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('docx')
    ap.add_argument('pdf')
    ap.add_argument('--loesung', nargs=2, metavar=('DOCX', 'PDF'))
    a = ap.parse_args()
    sw, miss = check(a.docx, a.pdf)
    bad = bool(miss)
    if a.loesung:
        lw, lmiss = check(*a.loesung)
        bad = bad or bool(lmiss)
        spar = set(docx_paras(a.docx))
        spdf = norm(pdf_text(a.pdf))
        leaks = [t for t in docx_paras(a.loesung[0]) if t not in spar and t in spdf]
        print('Leck-Prüfung (Absätze nur in der Lösung, aber im Schüler-PDF): %d' % len(leaks))
        for t in leaks:
            print('  IM SCHÜLER-PDF: %s' % t[:80])
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
