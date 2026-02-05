# addon-cookie-consent

Bannières cookies / consentement GDPR (plan robustesse **section 37**).

## Rôle

- **Core** : lors de la génération d’un site_config à partir d’un enregistrement (`auto_to_site_config`), un clic sur une bannière cookies est **détecté** (sélecteurs ou textes courants) et généré comme **step `accept_cookies`** en **phase 1**, avec **skip_if_not_found: true**.
- **Add-on** : documente la prise en charge et peut être étendu (ex. liste de sélecteurs supplémentaires par site, cache par domaine).

## Sélecteurs courants

- `#accept-cookies`, `button[aria-label*='Accept']`, `.gdpr-accept`, `.cookie-consent button`
- `[data-testid*='cookie']`, `a:has-text('Accepter')`
- Textes : « Accepter », « Accept », « Allow all », « Tout accepter », « OK », « Consent »

Les patterns de détection sont dans `data/platform_templates.json` (clé **cookie_consent_selectors** du template `generic`).

## Activation

Ajouter `addon-cookie-consent` dans `addons/addons.json` → `addons_enabled`. La génération du step `accept_cookies` par le core ne dépend pas de l’add-on ; l’add-on est optionnel pour documentation et extensions futures.

## Voir aussi

- `docs/guide.md` : section « Bannières cookies / consentement GDPR »
- Plan robustesse section 37 (détection, placement phase 1, skip_if_not_found)
