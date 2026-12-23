#!/usr/bin/env python3
"""webget URL [-o fichier] [--html] [--frais] [-v] : lit une page ou un document public.

Rythme aléatoire, navigateur cohérent, pages gardées en cache, repos après un refus.
Réglages : config.json du skill, complété par ~/.config/webget/config.json.
Un captcha n'est jamais contourné.
Codes de sortie : 0 réussi, 1 échec, 2 captcha, 3 site au repos ou quota horaire atteint.
"""
import argparse
import fcntl
import hashlib
import html
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlparse

CACHE = os.path.expanduser('~/.cache/webget')
CONFIGS = [os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'config.json'),
           os.path.expanduser('~/.config/webget/config.json')]
NAVIGATEUR = next((p for p in map(shutil.which, ('chromium', 'chromium-browser', 'google-chrome', 'chrome')) if p), None)
DOCUMENT = re.compile(r'\.(pdf|zip|docx?|xlsx?|pptx?|odt|ods|csv|json|xml|rss|epub|jpe?g|png|webp|mp[34])$', re.I)
CAPTCHA = re.compile(r'captcha-delivery|px-captcha|Prove your humanity|validateCaptcha', re.I)
BLOCAGE = re.compile(r'Just a moment|Verifying\.\.\.|Access Denied|Accès bloqué|Please enable JS|'
                     r'awsWafCookie|challenge-platform/h|Toutes nos excuses|FNAC DARTY - Maintenance', re.I)
CONSENTEMENT = re.compile(r'<title[^>]*>\s*(Before you continue|Avant d.accéder)', re.I)
REFUS = ('http 403', 'http 429', 'http 503', 'bloqué')


def lire_json(f, defaut):
    try:
        with open(f) as fh:
            return json.load(fh)
    except FileNotFoundError:
        return defaut


def reglages(hote):
    r = {}
    confs = [lire_json(f, {}) for f in CONFIGS]
    for c in confs:
        r.update(c.get('defaut', {}))
    for c in confs:
        for site, v in c.get('sites', {}).items():
            if hote == site or hote.endswith('.' + site):
                r.update(v)
    return r


def user_agent():
    """User agent ordinaire, avec la vraie version du navigateur installé et le vrai système."""
    v = subprocess.run([NAVIGATEUR, '--version'], capture_output=True, text=True).stdout if NAVIGATEUR else ''
    m = re.search(r'(\d+)\.', v)
    systeme = 'Macintosh; Intel Mac OS X 10_15_7' if sys.platform == 'darwin' else 'X11; Linux x86_64'
    return (f'Mozilla/5.0 ({systeme}) AppleWebKit/537.36 (KHTML, like Gecko) '
            f'Chrome/{m.group(1) if m else 143}.0.0.0 Safari/537.36')


def texte(t):
    t = re.sub(r'<(script|style|noscript|svg)\b.*?</\1>', ' ', t, flags=re.S | re.I)
    t = re.sub(r'</(p|div|li|tr|h\d|section|article)>|<br[^>]*>', '\n', t, flags=re.I)
    t = html.unescape(re.sub(r'<[^>]+>', ' ', t))
    return '\n'.join(l for l in (re.sub(r'\s+', ' ', x).strip() for x in t.split('\n')) if l)


def essai(m, url, dossier, fenetre):
    """Renvoie (contenu, type, état) ; état vaut 'ok' si la page est exploitable."""
    f = os.path.join(dossier, m)
    if m.startswith('curl'):
        c = ['curl', '-sSL', '--compressed', '--proto', '=http,https', '--proto-redir', '=http,https',
             '-m', '60', '-H', 'Accept-Language: fr-FR,fr;q=0.9', '-o', f, '-w', '%{http_code} %{content_type}']
        if m == 'curl_ua':
            c += ['-A', user_agent()]
        r = subprocess.run(c + ['--', url], capture_output=True, text=True)
        code, _, typ = r.stdout.partition(' ')
    else:
        if not NAVIGATEUR:
            return b'', '', 'Chromium absent'
        # Profil conservé : le site retrouve ses cookies d'une visite à l'autre.
        c = [NAVIGATEUR, '--headless=new', '--disable-gpu', '--lang=fr-FR', '--window-size={},{}'.format(*fenetre),
             '--user-data-dir=' + os.path.join(CACHE, 'profil'), '--user-agent=' + user_agent(),
             '--virtual-time-budget=15000', '--dump-dom']
        if os.geteuid() == 0:
            c.append('--no-sandbox')  # Chromium refuse de démarrer en root sans cette option
        with open(f, 'wb') as s, open(os.path.join(CACHE, 'profil.verrou'), 'w') as v:
            fcntl.flock(v, fcntl.LOCK_EX)
            try:
                subprocess.run(c + [url], stdout=s, stderr=subprocess.DEVNULL, timeout=60)
            except subprocess.TimeoutExpired:
                return b'', '', 'délai dépassé'
        code, typ = '200', 'text/html'
    b = open(f, 'rb').read() if os.path.exists(f) else b''
    if not b:
        return b, typ, 'vide' if code.startswith('2') else 'http ' + code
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
    return b, typ, 'ok' if n >= 200 else 'presque vide'


def recuperer(url, hote, r, frais, log):
    """Renvoie (contenu, type, méthode), ou quitte avec un message."""
    cle = os.path.join(CACHE, 'pages', hashlib.sha256(url.encode()).hexdigest())
    if not frais and os.path.exists(cle) and time.time() - os.path.getmtime(cle) < r['cache_min'] * 60:
        with open(cle, 'rb') as fh:
            typ = fh.readline().decode().strip()
            return fh.read(), typ, 'cache'
    fetat = os.path.join(CACHE, 'sites', hote + '.json')
    e = lire_json(fetat, {})

    def enregistrer():
        with open(fetat, 'w') as fh:
            json.dump(e, fh, indent=1)

    def stop(code, msg):
        enregistrer()
        print(f'{hote} : {msg}', file=sys.stderr)
        sys.exit(code)

    reste = e.get('repos', 0) - time.time()
    if reste > 0:
        stop(3, f"au repos après un refus, encore {reste / 60:.0f} min (--oublier {hote} pour lever)")
    methodes = sorted(r['methodes'], key=lambda m: m != e.get('methode'))
    if DOCUMENT.search(urlparse(url).path):
        methodes = [m for m in methodes if m != 'chrome'] or ['curl']
    etats = []
    for m in methodes:
        visites = [t for t in e.get('visites', []) if time.time() - t < 3600]
        if len(visites) >= r['max_par_heure']:
            stop(3, f"{len(visites)} visites en une heure, maximum atteint ; "
                    f"réessayer dans {(visites[0] + 3600 - time.time()) / 60:.0f} min")
        if visites:
            longue = random.random() < r['chance_pause_longue']
            attente = visites[-1] + random.uniform(*r['pause_longue' if longue else 'pause']) - time.time()
            if attente > 0:
                log(f'pause de {attente:.1f} s')
                time.sleep(attente)
        dossier = tempfile.mkdtemp(prefix='webget')
        try:
            b, typ, etat = essai(m, url, dossier, r['fenetre'])
        finally:
            shutil.rmtree(dossier, ignore_errors=True)
        e['visites'] = visites + [time.time()]
        etats.append(f'{m}: {etat}')
        log(etats[-1])
        if etat == 'ok':
            e['methode'] = m
            e['captchas'] = 0
            enregistrer()
            with open(cle, 'wb') as fh:
                fh.write(typ.replace('\n', ' ').encode() + b'\n' + b)
            return b, typ, m
        if etat == 'captcha':
            # Repos de plus en plus long tant que le site continue de demander un captcha.
            paliers = r['repos_captcha_min']
            minutes = paliers[min(e.get('captchas', 0), len(paliers) - 1)]
            e['captchas'] = e.get('captchas', 0) + 1
            e['repos'] = time.time() + minutes * 60
            stop(2, f'captcha, site mis au repos {minutes} min')
        if etat == 'http 429':
            break  # le site demande explicitement de ralentir
    if any(x.endswith(REFUS) for x in etats):
        e['repos'] = time.time() + r['repos_refus_h'] * 3600
    stop(1, 'échec — ' + ' ; '.join(etats))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('url', nargs='?')
    p.add_argument('-o', metavar='fichier', help='enregistre le contenu')
    p.add_argument('--html', action='store_true', help='HTML brut au lieu du texte')
    p.add_argument('--frais', action='store_true', help='ignore le cache')
    p.add_argument('--oublier', metavar='hote', help="efface l'historique et le repos d'un site")
    p.add_argument('-v', action='store_true', help='affiche les pauses et les essais')
    a = p.parse_args()
    os.umask(0o077)
    for d in ('pages', 'sites', 'profil'):
        os.makedirs(os.path.join(CACHE, d), exist_ok=True)
    if a.oublier:
        f = os.path.join(CACHE, 'sites', os.path.basename(a.oublier) + '.json')
        if os.path.exists(f):
            os.remove(f)
        return
    q = urlparse(a.url or '')
    if q.scheme not in ('http', 'https') or not q.hostname:
        p.error('URL http(s) attendue')
    limite = time.time() - 7 * 86400
    for x in os.scandir(os.path.join(CACHE, 'pages')):
        if x.stat().st_mtime < limite:
            os.remove(x.path)
    # Un verrou par site : deux webget lancés ensemble passent l'un après l'autre.
    with open(os.path.join(CACHE, 'sites', q.hostname + '.verrou'), 'w') as v:
        fcntl.flock(v, fcntl.LOCK_EX)
        b, typ, m = recuperer(a.url, q.hostname, reglages(q.hostname), a.frais,
                              lambda s: a.v and print(s, file=sys.stderr))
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


if __name__ == '__main__':
    main()
