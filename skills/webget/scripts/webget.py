#!/usr/bin/env python3
"""webget : lit une page, parcourt un site ou télécharge des documents publics.

  webget URL [-o fichier] [--html]    une page ou un document
  webget URL --parcourir 10           la page et les suivantes du même site
  webget URL --documents dossier      les documents liés à la page
  webget URL --emails                 les adresses de contact affichées, sans rien conserver
  webget URL --alternatives           flux RSS, plan du site, copie archivée

Rythme aléatoire, navigateur cohérent, pages gardées en cache, repos après un refus.
Réglages : config.json du skill, complété par ~/.config/webget/config.json.
Un captcha n'est jamais contourné.
Codes de sortie : 0 réussi, 1 échec, 2 captcha, 3 site au repos ou quota horaire atteint,
4 commande incorrecte.
"""
import argparse
import fcntl
import hashlib
import html
import ipaddress
import json
import os
import random
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from html.parser import HTMLParser
from urllib.parse import quote, unquote, urldefrag, urljoin, urlparse
from urllib.robotparser import RobotFileParser

CACHE = os.path.expanduser('~/.cache/webget')
CONFIGS = [os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'config.json'),
           os.path.expanduser('~/.config/webget/config.json')]
NAVIGATEUR = next((p for p in map(shutil.which, ('chromium', 'chromium-browser', 'google-chrome', 'chrome')) if p), None)
DOCUMENT = re.compile(r'\.(pdf|zip|docx?|xlsx?|pptx?|odt|ods|csv|txt|json|xml|rss|epub|jpe?g|png|webp|mp[34])$', re.I)
CAPTCHA = re.compile(r'captcha-delivery|px-captcha|Prove your humanity|validateCaptcha', re.I)
BLOCAGE = re.compile(r'Just a moment|Verifying\.\.\.|Access Denied|Accès bloqué|Please enable JS|'
                     r'awsWafCookie|challenge-platform/h|Toutes nos excuses|FNAC DARTY - Maintenance', re.I)
CONSENTEMENT = re.compile(r'<title[^>]*>\s*(Before you continue|Avant d.accéder)', re.I)
A_TELECHARGER = re.compile(r'\.(pdf|zip|docx?|xlsx?|pptx?|odt|ods|odp|csv|epub)$', re.I)
PAGE_CONTACT = re.compile(r'contact|mentions|legal|a-propos|apropos|about|qui-sommes|equipe|team|impressum', re.I)
EMAIL = re.compile(r'(?<![\w.+-])[a-z0-9][\w.+-]*@(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,24}(?![\w@-])', re.I)
REFUS = ('http 403', 'http 429', 'http 503', 'bloqué')


class Echec(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


class Liens(HTMLParser):
    """Relève les liens d'une page et ses flux RSS ou Atom."""

    def __init__(self, contenu, url):
        super().__init__()
        self.base, self.liens, self.flux, self.mails = url, [], [], []
        self.feed(contenu)

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        href = (d.get('href') or '').strip()
        if not href:
            return
        if tag == 'base':
            self.base = urljoin(self.base, href)
        elif tag == 'a' and href.lower().startswith('mailto:'):
            self.mails.append(unquote(href[7:].split('?')[0]))
        elif tag in ('a', 'link'):
            try:
                u = urldefrag(urljoin(self.base, href))[0]
                valide = urlparse(u).scheme in ('http', 'https') and urlparse(u).hostname
            except ValueError:
                return
            if valide and tag == 'a':
                self.liens.append(u)
            elif valide and re.search('rss|atom', d.get('type') or ''):
                self.flux.append(u)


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


def recuperer(url, hote, r, frais, conserver, log):
    """Renvoie (contenu, type, méthode), ou lève Echec."""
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
        raise Echec(code, f'{hote} : {msg}')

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
            if conserver:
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


def lire(url, a, conserver=True):
    """Récupère une adresse. Un verrou par site : deux webget lancés ensemble passent l'un après l'autre."""
    hote = urlparse(url).hostname
    with open(os.path.join(CACHE, 'sites', hote + '.verrou'), 'w') as v:
        fcntl.flock(v, fcntl.LOCK_EX)
        return recuperer(url, hote, reglages(hote), a.frais, conserver,
                         lambda s: a.v and print(s, file=sys.stderr))


def domaine(url):
    return re.sub(r'^www\.', '', urlparse(url).hostname or '')


def uniques(liste):
    return list(dict.fromkeys(liste))


def prive(url):
    """Vrai si l'adresse mène au réseau local : un lien trouvé sur un site ne doit pas y conduire."""
    try:
        return any(not ipaddress.ip_address(x[4][0].split('%')[0]).is_global
                   for x in socket.getaddrinfo(urlparse(url).hostname, None))
    except (OSError, ValueError):
        return True


def titre(t):
    m = re.search(r'<title[^>]*>([^<]*)', t, re.I)
    return html.unescape(m.group(1)).strip() if m else ''


def une_page(a):
    b, typ, m = lire(a.url, a)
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
        raise Echec(1, f'Document {typ} de {len(b)} octets : relancer avec -o fichier')


def parcourir(a):
    """Lit la page puis celles du même site, dans l'ordre des liens, en respectant robots.txt."""
    robots = RobotFileParser()
    try:
        b, typ, _ = lire(urljoin(a.url, '/robots.txt'), a)
        robots.parse(b.decode('utf8', 'ignore').splitlines() if 'html' not in typ else [])
    except Echec as e:
        if e.code != 1 or 'http 404' not in str(e):
            raise
        robots.parse([])
    file, vus, lues = [a.url], {a.url}, 0
    while file and lues < a.parcourir:
        url = file.pop(0)
        try:
            b, typ, _ = lire(url, a)
        except Echec as e:
            if e.code != 1 or not lues or 'http 404' not in str(e):
                raise
            print(f'{url} : page absente', file=sys.stderr)
            continue
        if 'html' not in typ:
            continue
        lues += 1
        t = b.decode('utf8', 'ignore')
        print(f'\n===== {lues}. {titre(t)}\n{url}\n\n{texte(t)}', flush=True)
        for u in Liens(t, url).liens:
            if (u not in vus and domaine(u) == domaine(a.url) and not DOCUMENT.search(urlparse(u).path)
                    and (not a.filtre or re.search(a.filtre, u)) and robots.can_fetch('*', u)):
                vus.add(u)
                file.append(u)
    print(f'\n{lues} page(s) lue(s), {len(file)} lien(s) non visité(s)', file=sys.stderr)


def documents(a):
    """Télécharge les documents liés à la page, sans doublon ni écrasement."""
    b, _, _ = lire(a.url, a)
    liens = [u for u in uniques(Liens(b.decode('utf8', 'ignore'), a.url).liens)
             if A_TELECHARGER.search(urlparse(u).path) and (not a.filtre or re.search(a.filtre, u))]
    print(f'{len(liens)} document(s) trouvé(s), maximum {a.max}', file=sys.stderr)
    os.makedirs(a.documents, exist_ok=True)
    empreintes = set()
    for x in os.scandir(a.documents):
        if x.is_file():
            with open(x.path, 'rb') as fh:
                empreintes.add(hashlib.sha256(fh.read()).hexdigest())
    for u in liens[:a.max]:
        if domaine(u) != domaine(a.url) and prive(u):
            print(f'{u} : ignoré, adresse du réseau local ou introuvable', file=sys.stderr)
            continue
        try:
            c, typ, _ = lire(u, a, conserver=False)
        except Echec as e:
            print(e, file=sys.stderr)
            if e.code != 1 or not re.search('http 40[04]', str(e)):
                raise
            continue
        h = hashlib.sha256(c).hexdigest()
        if 'html' in typ or h in empreintes:
            print(f"{u} : {'page web au lieu du document' if 'html' in typ else 'déjà présent'}")
            continue
        empreintes.add(h)
        nom = re.sub(r'[^\w.() -]', '_', unquote(os.path.basename(urlparse(u).path))).lstrip('.')[-150:]
        racine, ext = os.path.splitext(nom)
        n, chemin = 1, os.path.join(a.documents, nom)
        while os.path.exists(chemin):
            n += 1
            chemin = os.path.join(a.documents, f'{racine} ({n}){ext}')
        with open(chemin, 'xb') as fh:
            fh.write(c)
        print(f'{chemin} ({len(c)} octets)', flush=True)


def adresses(contenu, url):
    t = texte(contenu)
    t = re.sub(r'\s*[\[({]\s*(?:at|arobase|chez|@)\s*[\])}]\s*', '@', t, flags=re.I)
    t = re.sub(r'\s*[\[({]\s*(?:dot|point|\.)\s*[\])}]\s*', '.', t, flags=re.I)
    trouves = EMAIL.findall(t) + [m for x in Liens(contenu, url).mails for m in EMAIL.findall(x)]
    return uniques(m.lower() for m in trouves if not DOCUMENT.search(m))


def emails(a):
    """Affiche les adresses publiées sur la page et les pages de contact. Rien n'est enregistré."""
    b, _, _ = lire(a.url, a, conserver=False)
    t = b.decode('utf8', 'ignore')
    trouves = {m: a.url for m in adresses(t, a.url)}
    contacts = [u for u in uniques(Liens(t, a.url).liens) if u != a.url and domaine(u) == domaine(a.url)
                and PAGE_CONTACT.search(urlparse(u).path) and not DOCUMENT.search(urlparse(u).path)]
    contacts.sort(key=lambda u: 'contact' not in urlparse(u).path.lower())
    for u in contacts[:3]:
        try:
            c = lire(u, a, conserver=False)[0].decode('utf8', 'ignore')
        except Echec as e:
            print(e, file=sys.stderr)
            if e.code != 1:
                break
            continue
        for m in adresses(c, u):
            trouves.setdefault(m, u)
    for m, u in trouves.items():
        print(f'{m}\t{u}')
    if not trouves:
        raise Echec(1, 'aucune adresse affichée ; le site utilise peut-être un formulaire')


def alternatives(a):
    """Cherche d'autres accès au même contenu : flux, plan du site, copie sur archive.org."""
    trouve = False
    try:
        b, typ, _ = lire(a.url, a)
        for u in uniques(Liens(b.decode('utf8', 'ignore'), a.url).flux):
            trouve = True
            print(f'flux\t{u}')
    except Echec as e:
        print(e, file=sys.stderr)
    try:
        b, typ, _ = lire(urljoin(a.url, '/robots.txt'), a)
        for u in re.findall(r'^\s*sitemap:\s*(\S+)', b.decode('utf8', 'ignore'), re.I | re.M):
            trouve = True
            print(f'plan du site\t{u}')
    except Echec as e:
        print(e, file=sys.stderr)
    try:
        # Dernière copie lisible (code 200) ; l'API « available » peut proposer une copie vide.
        b, _, _ = lire('https://web.archive.org/cdx/search/cdx?limit=-1&filter=statuscode:200&fl=timestamp,original'
                       '&output=json&url=' + quote(a.url, safe=''), a)
        for d, u in json.loads(b)[1:]:
            trouve = True
            print(f'copie du {d[6:8]}/{d[4:6]}/{d[:4]}\thttps://web.archive.org/web/{d}/{u}')
    except (Echec, ValueError) as e:
        print(e, file=sys.stderr)
    if not trouve:
        raise Echec(1, 'aucune alternative trouvée')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('url', nargs='?')
    g = p.add_mutually_exclusive_group()
    g.add_argument('--parcourir', type=int, metavar='N', help='lit N pages du site (30 au plus)')
    g.add_argument('--documents', metavar='dossier', help='télécharge les documents liés à la page')
    g.add_argument('--emails', action='store_true', help='affiche les adresses de contact publiées')
    g.add_argument('--alternatives', action='store_true', help='cherche flux, plan du site, copie archivée')
    g.add_argument('-o', metavar='fichier', help='enregistre le contenu')
    g.add_argument('--html', action='store_true', help='HTML brut au lieu du texte')
    g.add_argument('--oublier', metavar='hote', help="efface l'historique et le repos d'un site")
    p.add_argument('--filtre', metavar='regex', help='ne garde que les liens correspondants')
    p.add_argument('--max', type=int, default=20, help='nombre maximum de documents (20)')
    p.add_argument('--frais', action='store_true', help='ignore le cache')
    p.add_argument('-v', action='store_true', help='affiche les pauses et les essais')
    p.error = lambda m: p.exit(4, f'webget : {m}\n')  # argparse sort en 2, réservé au captcha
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
    if a.parcourir is not None and not 1 <= a.parcourir <= 30:
        p.error('--parcourir accepte de 1 à 30 pages')
    limite = time.time() - 7 * 86400
    for x in os.scandir(os.path.join(CACHE, 'pages')):
        if x.stat().st_mtime < limite:
            os.remove(x.path)
    action = (parcourir if a.parcourir else documents if a.documents else emails if a.emails
              else alternatives if a.alternatives else une_page)
    try:
        action(a)
    except Echec as e:
        print(e, file=sys.stderr)
        sys.exit(e.code)


if __name__ == '__main__':
    main()
