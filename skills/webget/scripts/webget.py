#!/usr/bin/env python3
"""webget URL [-o fichier] [--html] [-v] : récupère une page ou un document public.

Essaie 4 méthodes, de la plus légère à la plus lourde, et retient par site celle qui marche.
Un captcha n'est jamais contourné : arrêt immédiat, code de sortie 2.
"""
import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlparse

MEM = os.path.expanduser('~/.cache/webget.json')
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36')
METHODES = ['curl_ua', 'curl', 'chrome_ua', 'chrome']
NAVIGATEUR = next((p for p in map(shutil.which, ('chromium', 'chromium-browser', 'google-chrome', 'chrome')) if p), None)
DELAI = 3  # secondes minimum entre deux requêtes vers un même site
CAPTCHA = re.compile(r'captcha-delivery|px-captcha|Prove your humanity|validateCaptcha', re.I)
BLOCAGE = re.compile(r'Just a moment|Verifying\.\.\.|Access Denied|Accès bloqué|Please enable JS|'
                     r'awsWafCookie|challenge-platform/h|Toutes nos excuses|FNAC DARTY - Maintenance', re.I)


CONSENTEMENT = re.compile(r'<title[^>]*>\s*(Before you continue|Avant d.accéder)', re.I)


def texte(t):
    t = re.sub(r'<(script|style|noscript|svg)\b.*?</\1>', ' ', t, flags=re.S | re.I)
    t = re.sub(r'</(p|div|li|tr|h\d|section|article)>|<br[^>]*>', '\n', t, flags=re.I)
    t = html.unescape(re.sub(r'<[^>]+>', ' ', t))
    return '\n'.join(l for l in (re.sub(r'\s+', ' ', x).strip() for x in t.split('\n')) if l)


def essai(m, url, dossier):
    """Renvoie (contenu, type, état) ; état vaut 'ok' si la page est exploitable."""
    f = os.path.join(dossier, m)
    if m.startswith('curl'):
        c = ['curl', '-sSL', '--compressed', '--proto', '=http,https', '--proto-redir', '=http,https',
             '-m', '60', '-H', 'Accept-Language: fr-FR,fr;q=0.9', '-o', f, '-w', '%{http_code} %{content_type}']
        if m == 'curl_ua':
            c += ['-A', UA]
        r = subprocess.run(c + ['--', url], capture_output=True, text=True)
        code, _, typ = r.stdout.partition(' ')
    else:
        if not NAVIGATEUR:
            return b'', '', 'Chromium absent'
        c = [NAVIGATEUR, '--headless=new', '--disable-gpu', '--lang=fr-FR',
             '--window-size=1366,900', '--user-data-dir=' + f + '_p', '--virtual-time-budget=15000', '--dump-dom']
        if os.geteuid() == 0:
            c.append('--no-sandbox')  # Chromium refuse de démarrer en root sans cette option
        if m == 'chrome_ua':
            c.append('--user-agent=' + UA)
        with open(f, 'wb') as s:
            try:
                subprocess.run(c + [url], stdout=s, stderr=subprocess.DEVNULL, timeout=60)
            except subprocess.TimeoutExpired:
                return b'', '', 'délai dépassé'
        code, typ = '200', 'text/html'
    b = open(f, 'rb').read() if os.path.exists(f) else b''
    if not b:
        return b, typ, 'vide'
    if 'html' not in typ:
        return b, typ, 'ok' if code.startswith('2') else 'http ' + code
    t = b.decode('utf8', 'ignore')
    n = len(texte(t))
    if n < 1500 and CAPTCHA.search(t):
        return b, typ, 'captcha'
    if not code.startswith('2'):
        return b, typ, 'http ' + code
    if CONSENTEMENT.search(t):
        return b, typ, 'page de consentement'
    if n < 1500 and BLOCAGE.search(t):
        return b, typ, 'bloqué'
    return b, typ, 'ok' if n >= 400 else 'presque vide'


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('url')
    p.add_argument('-o', metavar='fichier')
    p.add_argument('--html', action='store_true', help='HTML brut au lieu du texte')
    p.add_argument('-v', action='store_true', help='affiche chaque essai')
    a = p.parse_args()
    q = urlparse(a.url)
    if q.scheme not in ('http', 'https') or not q.hostname:
        sys.exit('URL http(s) attendue')
    try:
        with open(MEM) as fh:
            mem = json.load(fh)
    except (OSError, ValueError):
        mem = {}
    site = mem.get(q.hostname, {})
    ordre = sorted(METHODES, key=lambda m: m != site.get('methode'))
    etats, dernier = [], site.get('t', 0)
    dossier = tempfile.mkdtemp(prefix='webget')
    try:
        for m in ordre:
            time.sleep(max(0, min(DELAI, DELAI - (time.time() - dernier))))
            b, typ, etat = essai(m, a.url, dossier)
            dernier = time.time()
            etats.append(f'{m}: {etat}')
            if a.v:
                print(etats[-1], file=sys.stderr)
            if etat == 'ok':
                site['methode'] = m
            if etat in ('ok', 'captcha'):
                break
        site['t'] = dernier
        mem[q.hostname] = site
        os.makedirs(os.path.dirname(MEM), exist_ok=True)
        with open(MEM, 'w') as fh:
            json.dump(mem, fh, indent=1)
        if etat != 'ok':
            print('ÉCHEC — ' + ' ; '.join(etats), file=sys.stderr)
            sys.exit(2 if etat == 'captcha' else 1)
        if a.o:
            with open(a.o, 'wb') as fh:
                fh.write(b)
            print(f'{a.o} ({len(b)} octets, {typ}, {m})')
        elif 'html' in typ:
            t = b.decode('utf8', 'ignore')
            print(t if a.html else texte(t))
        elif re.search('text|json|xml', typ):
            print(b.decode('utf8', 'ignore'))
        else:
            sys.exit(f'Document {typ} de {len(b)} octets : relancer avec -o fichier')
    finally:
        shutil.rmtree(dossier, ignore_errors=True)


if __name__ == '__main__':
    main()
