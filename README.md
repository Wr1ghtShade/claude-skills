<div align="center">

# 🧰 claude-skills

**Des skills pour [Claude Code](https://claude.com/claude-code), simples et testés.**

![Version](https://img.shields.io/badge/webget-1.0.0-1D9E75)
![Python](https://img.shields.io/badge/python-3.11+-378ADD)
![Système](https://img.shields.io/badge/système-Linux-EF9F27)
![Tests](https://img.shields.io/badge/tests-20-1D9E75)

</div>

---

## 🌐 webget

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

```mermaid
flowchart TD
    A[Adresse demandée] --> B{Déjà en cache ?}
    B -- oui --> Z[Texte propre + alertes]
    B -- non --> C{Site au repos ?}
    C -- non --> D[Pause aléatoire]
    D --> E[Navigateur, puis requête simple]
    E -- lu --> Z
    E -- captcha ou refus --> F[Repos du site]
    C -- oui --> G[Copie archive.org datée]
    F --> G
    G --> Z
```

### Installation

```bash
git clone https://github.com/Wr1ghtShade/claude-skills.git
mkdir -p ~/.claude/skills
cp -r claude-skills/skills/webget ~/.claude/skills/

# Nécessaires (Debian, Raspberry Pi OS)
sudo apt install python3 python3-venv curl chromium

# Facultatifs : texte plus propre, lecture des PDF
python3 -m venv ~/.local/share/webget/venv
~/.local/share/webget/venv/bin/pip install trafilatura
sudo apt install poppler-utils tesseract-ocr tesseract-ocr-fra
```

Claude utilise ensuite le skill de lui-même. Il suffit de demander, par exemple :

> Récupère le guide Wi-Fi de l'ANSSI en PDF

### Utilisation directe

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
