#!/usr/bin/env python3
"""GB eBook Reader - convert a DRM-free EPUB to a clean .txt for pack.py.
usage: epub2txt.py book.epub [-o book.txt]

Also saves the cover image as book.cover.jpg/.png (picked up by pack.py).

Reads chapters in spine order, skips cover/title/licence/ad pages, keeps
chapter headings, one blank line between paragraphs, strips invisible chars.
"""
import argparse, os, posixpath, re, sys, zipfile
from html.parser import HTMLParser
import xml.etree.ElementTree as ET

SKIP_TYPES = ('cover', 'titlepage', 'halftitlepage', 'colophon', 'imprint', 'copyright-page',
              'toc', 'loi', 'endnotes', 'backmatter')
SKIP_NAMES = re.compile(r'cover|title|donate|public-domain|acknowledg|colophon|imprint|copyright|'
                        r'uncopyright|toc|nav|about|license|licence', re.I)
BLOCK = {'p', 'div', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'li', 'blockquote', 'tr', 'section',
         'header', 'hgroup', 'pre', 'dt', 'dd', 'figcaption', 'table', 'article', 'aside'}
INVISIBLE = dict.fromkeys(map(ord, '⁠​‌‍﻿­'), None)
ROMAN = re.compile(r'^[IVXLCDM]+\.?$|^\d+\.?$')

class Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.cur, self.head, self.skip, self.types = [], [], 0, 0, []
    def flush(self):
        t = re.sub(r'[ \t\r\n]+', ' ', ''.join(self.cur)).strip()
        self.cur = []
        if t: self.out.append(('h' if self.head else 'p', t))
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        et = (a.get('epub:type') or '') + ' ' + (a.get('role') or '')
        if tag in ('script', 'style', 'title') or 'noteref' in et or 'pagebreak' in et:
            self.skip += 1; self.types.append(tag); return
        if tag == 'br': self.cur.append('\n'); return
        if tag in BLOCK: self.flush()
        if re.match(r'h[1-6]$', tag): self.head += 1
    def handle_endtag(self, tag):
        if self.skip and self.types and self.types[-1] == tag:
            self.types.pop(); self.skip -= 1; return
        if tag in BLOCK: self.flush()
        if re.match(r'h[1-6]$', tag) and self.head:
            self.head -= 1
    def handle_data(self, d):
        if not self.skip: self.cur.append(d)

def convert(path, cover_base=None):
    z = zipfile.ZipFile(path)
    if 'META-INF/encryption.xml' in z.namelist():
        names = ET.fromstring(z.read('META-INF/encryption.xml'))
        if any('font' not in (e.get('URI') or '') for e in names.iter() if e.tag.endswith('CipherReference')):
            sys.exit('This EPUB is DRM-protected and cannot be converted.')
    root = ET.fromstring(z.read('META-INF/container.xml'))
    opf = next(e.get('full-path') for e in root.iter() if e.tag.endswith('rootfile'))
    base = posixpath.dirname(opf)
    pkg = ET.fromstring(z.read(opf))
    meta = {e.tag.split('}')[1]: (e.text or '').strip() for e in pkg.iter()
            if e.tag.startswith('{http://purl.org/dc/elements/1.1/}')}
    items = {e.get('id'): e for e in pkg.iter() if e.tag.endswith('}item')}
    spine = [items[e.get('idref')] for e in pkg.iter() if e.tag.endswith('}itemref')
             and e.get('linear', 'yes') != 'no' and e.get('idref') in items]

    if cover_base:
        cid = next((e.get('content') for e in pkg.iter() if e.tag.endswith('}meta')
                    and e.get('name') == 'cover'), None)
        cov = next((e for e in items.values() if 'cover-image' in (e.get('properties') or '')),
                   items.get(cid))
        if cov is not None and re.search(r'\.(jpe?g|png|gif)$', cov.get('href'), re.I):
            ext = os.path.splitext(cov.get('href'))[1].lower().replace('jpeg', 'jpg')
            href = posixpath.normpath(posixpath.join(base, cov.get('href')))
            open(cover_base + '.cover' + ext, 'wb').write(z.read(href))
            print('cover -> ' + cover_base + '.cover' + ext)

    lines = []
    if meta.get('title'): lines += [meta['title']]
    if meta.get('creator'): lines += ['', 'by ' + meta['creator']]
    if lines: lines += ['']
    for it in spine:
        href = posixpath.normpath(posixpath.join(base, it.get('href')))
        if 'nav' in (it.get('properties') or '') or SKIP_NAMES.search(posixpath.basename(href)):
            continue
        html = z.read(href).decode('utf-8', 'replace')
        m = re.search(r'<body[^>]*epub:type="([^"]*)"', html)
        if m and any(t in m.group(1).split() for t in SKIP_TYPES):
            continue
        p = Text(); p.feed(html); p.flush()
        prev_head = False
        for kind, t in p.out:
            t = t.translate(INVISIBLE)
            for part in t.split('\n'):           # <br> inside a paragraph
                part = part.strip()
                if not part: continue
                if kind == 'h':
                    if ROMAN.match(part): part = 'Chapter ' + part.rstrip('.')
                    if not prev_head: lines += ['', '']
                    lines += [part, '']
                    prev_head = True
                else:
                    lines += [part, '']
                    prev_head = False
    text = '\n'.join(lines)
    return re.sub(r'\n{4,}', '\n\n\n', text).strip() + '\n'

if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('epub')
    ap.add_argument('-o', '--out')
    a = ap.parse_args()
    out = a.out or os.path.splitext(a.epub)[0] + '.txt'
    text = convert(a.epub, os.path.splitext(out)[0])
    open(out, 'w', encoding='utf-8', newline='\n').write(text)
    print(f'{len(text.split())} words -> {out}')
