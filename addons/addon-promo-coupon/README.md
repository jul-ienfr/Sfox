# addon-promo-coupon

Codes promo / coupon (plan robustesse **section 40**).

## Rôle

- **Core** : le moteur d’injection gère le step **apply_promo_code**. Si la phase contient ce step et que le profil a une valeur **identity.promo_code**, il remplit le champ **promo_code_input**, puis clique sur **promo_code_apply_button**. Les sélecteurs utilisent les mêmes règles que les autres steps (selector_mobile / selector_alt_mobile en mode mobile, selector_alt en fallback).
- **Add-on** : documente la convention et peut étendre la config (sélecteurs par site, steps optionnels).

## Convention dans site_config

1. **Phase** : ajouter `"apply_promo_code"` dans les steps de la phase où le code promo est saisi (souvent phase 2 ou 3, avant paiement).

2. **Selectors** : définir deux entrées :
   - **promo_code_input** : sélecteur du champ de saisie (input code promo / coupon / reduction).
   - **promo_code_apply_button** : sélecteur du bouton « Appliquer », « Valider », « Add », etc.

Exemple (extrait de `site_configs/norev.json`) :

```json
"selectors": {
  "promo_code_input": {
    "selector": "input[name='reductions']",
    "interaction": "input"
  },
  "promo_code_apply_button": {
    "selector": "input[name='reductions'] ~ button, button:has-text('Valider')",
    "interaction": "button",
    "wait_after": 0.3
  }
}
```

En mode mobile, vous pouvez ajouter **selector_mobile** et **selector_alt_mobile** sur ces deux selectors.

3. **Profil** : la valeur utilisée est **identity.promo_code** (dans le profil du run). Si elle est vide, le step est ignoré (SKIP).

## Comportement

- Si **promo_code** est vide dans le profil → step **apply_promo_code** ignoré (SKIP).
- Si **promo_code_input** ou **promo_code_apply_button** est absent de la config → le step ne fait rien de plus (pas d’erreur bloquante si le step est optionnel).
- Si le champ ou le bouton est introuvable sur la page → message SKIP ou WARN selon le cas (le checkout peut continuer).

## Activation

Ajouter **addon-promo-coupon** dans `addons/addons.json` → `addons_enabled`. La logique core (apply_promo_code) fonctionne sans l’add-on ; l’add-on est optionnel pour documentation et extensions futures.

## Voir aussi

- `docs/guide.md` : section « Codes promo / coupon »
- `profile_manager` : champ optionnel `promo_code` dans l’identité
- Plan robustesse section 40
