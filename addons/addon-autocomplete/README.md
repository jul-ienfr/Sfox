# addon-autocomplete

Champs avec autocomplete navigateur (plan robustesse **section 38**).

## Rôle

- **Core** : lors de la génération d’un site_config (`auto_to_site_config`), les champs listés dans `data/platform_templates.json` (clé **autocomplete_fields** du template `generic` ou de la plateforme) reçoivent **autocomplete_aware: true** dans leur config de sélecteur.
- **Moteur** : lors du remplissage, `injection_engine` applique une **attente plus longue après fill** (par défaut 0,6–1,2 s) pour les champs marqués autocomplete_aware, afin de laisser le temps au dropdown d’adresse/ville/email du navigateur de s’afficher et d’être pris en compte.
- **Add-on** : documente la prise en charge et peut étendre la config (typing_behavior, champs supplémentaires).

## Champs concernés (generic)

- `address`, `address_2`, `city`, `zip_code`, `country`, `state`
- `email`, `first_name`, `last_name`, `company`

Les plateformes peuvent surcharger ou compléter cette liste dans `platform_templates.json` (ex. `prestashop.autocomplete_fields`).

## Paramètres optionnels (typing_behavior)

Dans la config site ou engine_defaults, sous `typing_behavior` :

- **wait_after_fill_min_autocomplete** : attente min après fill pour champs autocomplete (défaut 0.6 s).
- **wait_after_fill_max_autocomplete** : attente max (défaut 1.2 s).

## Activation

Ajouter `addon-autocomplete` dans `addons/addons.json` → `addons_enabled`. La logique core (autocomplete_aware + attente) fonctionne sans l’add-on ; l’add-on est optionnel pour documentation et extensions futures.

## Voir aussi

- `docs/guide.md` : section « Champs autocomplete »
- `data/platform_templates.json` : `autocomplete_fields` (generic et plateformes)
- Plan robustesse section 38
