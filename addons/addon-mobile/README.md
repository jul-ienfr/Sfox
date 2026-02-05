# addon-mobile

Mode mobile et sélecteurs alternatifs (plan robustesse **section 39**).

## Rôle

- **Core** : lorsque le run utilise un **profil mobile** (`device_type: "mobile"` dans l’identité du profil), le moteur d’injection utilise pour chaque step les propriétés **selector_mobile** et **selector_alt_mobile** si elles sont définies dans la config du sélecteur. Sinon il utilise `selector` et `selector_alt` comme en desktop.
- **Add-on** : documente la convention et peut étendre la config (ex. overrides mobile par site).

## Convention dans site_config

Dans `selectors` (ou `checkboxes`), pour une étape donnée vous pouvez ajouter :

- **selector_mobile** : sélecteur CSS utilisé uniquement en mode mobile (viewport / DOM souvent différent).
- **selector_alt_mobile** : liste de sélecteurs de repli en mobile (équivalent de `selector_alt` pour le mobile).

Exemple dans un `site_configs/monsite.json` :

```json
"selectors": {
  "accept_cookies": {
    "selector": "button.cookie-accept",
    "selector_alt": [".gdpr-accept", "[data-testid='accept-cookies']"],
    "selector_mobile": "[data-mobile-cookie-btn]",
    "selector_alt_mobile": [".mobile-cookie-banner button"]
  }
}
```

Si le profil exécuté est **mobile**, le moteur utilisera `selector_mobile` puis `selector_alt_mobile`. Si le profil est desktop, il utilisera `selector` et `selector_alt`.

## Détermination du mode mobile

Le mode mobile est activé lorsque :

- `identity.device_type == "mobile"` dans le profil, ou
- le fingerprint indique un appareil tactile / Android (`maxTouchPoints > 0` ou `userAgent` contient "Android").

Voir `profile_manager` et `identity_defaults` pour la création de profils desktop/mobile.

## Activation

Ajouter `addon-mobile` dans `addons/addons.json` → `addons_enabled`. La logique core (selector_mobile / selector_alt_mobile) fonctionne sans l’add-on ; l’add-on est optionnel pour documentation et extensions futures.

## Voir aussi

- `docs/guide.md` : section « Mode mobile (sélecteurs alternatifs) »
- Plan robustesse section 39
