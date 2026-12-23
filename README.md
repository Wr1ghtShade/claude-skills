# claude-skills

Skills pour Claude Code.

| Skill | Rôle |
|---|---|
| [webget](skills/webget/SKILL.md) | Lire des pages ou des documents publics sans se faire bloquer : rythme aléatoire, navigateur cohérent, repos après un refus. Parcours de site, téléchargement en lot, adresses de contact, sources alternatives. Ne contourne pas les captchas. |

## Installation

```bash
git clone https://github.com/Wr1ghtShade/claude-skills.git
mkdir -p ~/.claude/skills
cp -r claude-skills/skills/webget ~/.claude/skills/
```

Prérequis de webget : Python 3, curl et Chromium (`sudo apt install chromium` sur Debian).
