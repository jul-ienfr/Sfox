# Configurations par site

Ce dossier contient les fichiers de configuration JSON **par domaine** : sélecteurs, phases de checkout, méthodes de paiement, etc. Chaque fichier (ex. `norev.json`) s’applique aux domaines listés dans `domains`.

## Créer ou modifier une config

1. **Site Recorder** : Launcher [4] — enregistrer un parcours sur le site ; une config est générée à partir de la session.
2. **Migration** : Launcher [13] ou `python -B src/auto_to_site_config.py --migrate` pour appliquer les paramètres par défaut aux configs existantes.
3. **Validation** : Launcher [10] ou `python scripts/validate_selectors.py site_configs/<fichier>.json` ; option `--live [URL]` pour tester avec un navigateur. Pour vérifier l’environnement et toutes les configs : `python scripts/cli.py verify-env --site-configs`. Pour linter une config : `python scripts/cli.py lint site_configs/<fichier>.json`. Validation optionnelle via schéma JSON : [docs/schemas/README.md](../docs/schemas/README.md). Voir aussi [docs/guide.md](../docs/guide.md) (section Scripts, « Validation des configs en local »).

## Structure d’une config

Voir [docs/guide.md](../docs/guide.md) : sections **3. Fichier de Site**, **Philosophie de Configuration**, et **Add-on CAPTCHA** si le site utilise un CAPTCHA.

Principaux blocs : `domains`, `settings`, `phases_order`, `checkout_methods`, `shipping_methods`, `payment_methods`, `selectors`, `execution_settings` (dont `challenge_detection.solvers` pour addon-captcha).

## Voir aussi

- [docs/README.md](../docs/README.md) — Index de la documentation (guide, plan_suite)
- [docs/guide.md](../docs/guide.md) — Guide complet (structure JSON, phases, add-ons)
- [src/README.md](../src/README.md) — Modules principaux (auto_to_site_config pour migration/validation)
- [tests/README.md](../tests/README.md) — Lancer les tests (nécessite kofi.json, norev.json pour certains tests)
- [addons/README.md](../addons/README.md) — Add-ons (captcha, dashboard, etc.)
- [data/README.md](../data/README.md) — Fichiers de config des add-ons
