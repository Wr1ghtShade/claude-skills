# Changelog

Format inspiré de [Keep a Changelog](https://keepachangelog.com/fr/), versions selon [SemVer](https://semver.org/lang/fr/).

## [1.1.0] - 2026-12-24

### Ajouté
- Compatibilité Windows, avec Edge ou Chrome.
- Lecture des PDF sans programme externe grâce à `pypdf` (facultatif, sans les documents scannés).
- Tests lancés à chaque envoi sous Windows et Linux, avec un vrai navigateur.

## [1.0.0] - 2026-12-23

### Ajouté
- Sortie structurée avec `--json` : titre, date, méthode, alertes, raison de l'échec.
- Contenu principal en Markdown, tableaux compris (`trafilatura`, facultatif) ; `--brut` pour tout le texte.
- Lecture directe des PDF, avec reconnaissance de caractères pour les documents scannés.
- Repli automatique sur la dernière copie lisible d'archive.org, signalée avec sa date.
- Alerte quand une page contient une consigne adressée à une IA, visible ou cachée.
- Nettoyage des paramètres de pistage et lecture brute des fichiers GitHub.
- Longueur maximale du texte (`--max-chars`).
- 20 tests automatiques sur un faux site local.

### Modifié
- Arrêt immédiat sur une page 404 ou 410.
- Un seul nouvel essai après une panne du serveur (500, 502, 504).
- Respect du délai demandé par le site (`Retry-After`).

### Corrigé
- Des pages de contrôle répondant « 200 » ne sont plus prises pour un succès.

## [0.3.0] - 2026-12-23

### Ajouté
- `--parcourir` : lecture de plusieurs pages d'un site, en respectant `robots.txt`.
- `--documents` : téléchargement en lot, sans doublon ni écrasement.
- `--emails` : adresses de contact publiées, sans conservation.
- `--alternatives` : flux RSS, plan du site, copie archivée.

## [0.2.0] - 2026-12-23

### Ajouté
- Pauses aléatoires, quota horaire et cache.
- Réglages généraux et par site dans `config.json`.
- Repos progressif après un captcha.

### Modifié
- Le navigateur annonce sa vraie version et son vrai système.

### Retiré
- Liste de résultats par site : l'outil apprend lui-même la méthode qui marche.

## [0.1.0] - 2026-12-23

- Première version : curl puis Chromium, avec mémoire de la méthode efficace par site.
