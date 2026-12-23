# Résultats par site

Relevé du 23 décembre 2026, une page par méthode, depuis une connexion en France. Les protections changent souvent : c'est un point de départ, pas une garantie.

| Résultat | Sites |
|---|---|
| Toutes les méthodes passent | LDLC, Boursorama, Le Monde |
| curl avec user agent de Chrome | Fnac, Darty, Cdiscount, Idealo, LinkedIn (page publique d'entreprise), Canon |
| curl sans déguisement | Google Finance (page d'un titre), w3.org |
| Chromium avec user agent ordinaire | Amazon, Booking, Doctolib, PagesJaunes, Stack Overflow, Google Finance |
| Captcha | Leboncoin, SeLoger, Tripadvisor, Reddit |
| Vérification Cloudflare non passée | Légifrance |
| Page de consentement | YouTube |

## Alternatives

- **Légifrance** : données ouvertes de la DILA, https://echanges.dila.gouv.fr/OPENDATA/
- **Stack Overflow** : API publique, https://api.stackexchange.com/
- **Tripadvisor, Booking** : connecteurs MCP, s'ils sont disponibles dans la session.
- **Reddit** : le flux RSS était bloqué lui aussi.
