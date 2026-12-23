<div align="center">

# claude-skills

**Des skills pour [Claude Code](https://claude.com/claude-code), simples et testés.**

</div>

---

## webget

<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/webget-logo-sombre.svg">
  <img src="images/webget-logo-clair.svg" alt="webget" width="420">
</picture>

![Version](https://img.shields.io/badge/webget-1.1.0-0e8074)
![Python](https://img.shields.io/badge/python-3.11+-0e8074)
![Système](https://img.shields.io/badge/système-Linux%20%7C%20Windows-0e8074)
[![Tests](https://github.com/Wr1ghtShade/claude-skills/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/Wr1ghtShade/claude-skills/actions/workflows/tests.yml)

</div>

Lire une page web, parcourir un site ou télécharger des documents publics **sans se faire bloquer**.

L'idée n'est pas de forcer une protection, mais de ne pas la déclencher : un visiteur calme et cohérent est rarement contrôlé.

| | |
|---|---|
| 📄 **Lire** | contenu principal en Markdown, PDF compris, même scannés |
| 🧭 **Parcourir** | plusieurs pages d'un site, en respectant `robots.txt` |
| 📥 **Télécharger** | tous les documents d'une page, sans doublon |
| ✉️ **Contacter** | adresses e-mail publiées, sans rien conserver |
| 🔁 **Se replier** | copie d'archive.org si le site refuse, avec sa date |
| 🛡️ **Alerter** | page piégée qui tente de donner des ordres à l'IA |

### Comment ça marche

<p align="center"><img src="images/webget-schema.svg" alt="Adresse, cache, pause aléatoire, lecture, puis texte propre ; en cas de refus : repos du site et copie archivée" width="860"></p>

### Installation

#### Linux (Debian, Raspberry Pi OS)

```bash
git clone https://github.com/Wr1ghtShade/claude-skills.git
mkdir -p ~/.claude/skills
cp -r claude-skills/skills/webget ~/.claude/skills/

# Nécessaires
sudo apt install python3 python3-venv curl chromium

# Facultatifs : texte plus propre, lecture des PDF
python3 -m venv ~/.local/share/webget/venv
~/.local/share/webget/venv/bin/pip install trafilatura
sudo apt install poppler-utils tesseract-ocr tesseract-ocr-fra
```

#### Windows (PowerShell)

Edge et `curl` sont déjà fournis avec Windows 10 et 11.

```powershell
# Nécessaires, puis rouvrir PowerShell
winget install Python.Python.3.12
winget install Git.Git

git clone https://github.com/Wr1ghtShade/claude-skills.git
New-Item -ItemType Directory -Force "$HOME\.claude\skills" | Out-Null
Copy-Item -Recurse -Force claude-skills\skills\webget "$HOME\.claude\skills\"

# Facultatifs : texte plus propre, lecture des PDF
python -m venv "$HOME\.local\share\webget\venv"
& "$HOME\.local\share\webget\venv\Scripts\pip" install trafilatura pypdf
```

Pour essayer :

```powershell
python "$HOME\.claude\skills\webget\scripts\webget.py" https://cyber.gouv.fr/publications -v
```

#### Ensuite

Claude utilise le skill de lui-même. Il suffit de demander, par exemple :

> Récupère le guide Wi-Fi de l'ANSSI en PDF

### Utilisation directe

Sous Windows, écris `python` au lieu de `python3`.

```bash
cd ~/.claude/skills/webget/scripts
python3 webget.py https://exemple.fr                       # texte de la page
python3 webget.py https://exemple.fr --json                # résultat structuré
python3 webget.py https://exemple.fr --parcourir 10        # 10 pages du site
python3 webget.py https://exemple.fr --documents ./pdf     # documents de la page
python3 webget.py https://exemple.fr --emails              # adresses de contact
python3 webget.py https://exemple.fr --alternatives        # autres accès au contenu
```

| Code de sortie | Sens |
|:---:|---|
| 0 | réussi |
| 1 | échec |
| 2 | captcha |
| 3 | site au repos ou quota horaire atteint |
| 4 | commande incorrecte |

### Réglages

Rythme, quota, repos et méthodes se règlent dans `config.json`, avec des exceptions par site. Pour garder tes réglages lors d'une mise à jour, mets-les dans `~/.config/webget/config.json` :

```json
{
  "defaut": {"pause": [8, 25]},
  "sites": {"exemple.fr": {"max_par_heure": 10}}
}
```

Toutes les clés sont décrites dans [SKILL.md](skills/webget/SKILL.md).

### Ce que webget ne fait pas

- Résoudre ou contourner un captcha
- Se faire passer pour un autre visiteur après un refus
- Lire des pages privées avec tes identifiants

### Tests

```bash
cd skills/webget && python3 -m unittest discover -s tests
```

📜 Historique des versions : [CHANGELOG](skills/webget/CHANGELOG.md)
