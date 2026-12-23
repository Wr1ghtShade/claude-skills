# Résultats par site

Relevé du 23 décembre 2026, depuis une connexion en France, avec très peu de requêtes par site. Les protections changent souvent : c'est un point de départ, pas une garantie.

| Résultat | Sites |
|---|---|
| Toutes les méthodes passent | LDLC, Boursorama, Le Monde |
| `chrome` | Google Finance, Amazon, Cdiscount, Booking, PagesJaunes, Canon, Doctolib, Stack Overflow, LinkedIn (page publique d'entreprise) |
| `curl_ua` seulement | Fnac, Darty, Idealo |
| Captcha dès la première page | Leboncoin, SeLoger, Tripadvisor, Reddit |
| Vérification Cloudflare non passée | Légifrance |
| Page de consentement | YouTube |

Un navigateur qui se présente sous un faux système n'a pas mieux réussi qu'un navigateur cohérent.

## Alternatives

- **Légifrance** : données ouvertes de la DILA, https://echanges.dila.gouv.fr/OPENDATA/
- **Stack Overflow** : API publique, https://api.stackexchange.com/
- **Tripadvisor, Booking** : connecteurs MCP, s'ils sont disponibles dans la session.
- **Reddit** : le flux RSS était bloqué lui aussi.
