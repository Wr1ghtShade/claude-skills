# claude-skills

Skills pour Claude Code.

| Skill | Rôle |
|---|---|
| [webget](skills/webget/SKILL.md) | Lire une page ou télécharger un document public quand une requête simple est refusée. Ne contourne pas les captchas. |

## Installation

```bash
git clone https://github.com/Wr1ghtShade/claude-skills.git
mkdir -p ~/.claude/skills
cp -r claude-skills/skills/webget ~/.claude/skills/
```

Prérequis de webget : Python 3, curl et Chromium (`sudo apt install chromium` sur Debian).
