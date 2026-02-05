# Code source (src/)

Modules principaux du bot. Les scripts et le Launcher appellent ces modules depuis la racine du projet (ex. `python -B src/auto_to_site_config.py --migrate`).

## Modules principaux

| Module | Rôle |
|--------|------|
| `checkout_runner.py` | Orchestration du checkout : chargement config, lancement navigateur, phases, hooks add-ons (before_run, after_run, on_checkout_success/failure). |
| `injection_engine.py` | Moteur d’injection : remplissage des champs, clics, sélecteurs, vérification des phases, gestion des erreurs (on_step_failure). |
| `site_recorder.py` | Enregistrement d’un parcours (Site Recorder [4]) : capture des actions et génération d’une config site. |
| `addons_loader.py` | Chargement des add-ons (addons/addons.json), enregistrement des hooks, fourniture de get_i18n_message (addon-i18n). |
| `auto_to_site_config.py` | Migration et validation des site_configs : validate_site_config, migrate_site_config_to_defaults ; priorisation sélecteurs, templates. |
| `profile_manager.py` | Gestion des profils (Launcher [1]) : création, édition, liste (identité, carte, fingerprint). |
| `session_to_auto.py` | Convertisseur session → config auto (Launcher [9]) : transformation d’une session enregistrée en config site. |
| `auto_to_playwright.py` | Génération de script Playwright à partir d’une config (Launcher [9]). |
| `config_loader.py` | Chargement des configs (app_config, site_config, settings). |
| `core.py` | Point d’entrée et logique commune (phases, timeouts). |
| `checkout_phases.py` | Définition et ordre des phases de checkout. |
| `hybrid_checkout.py` | Checkout hybride (Launcher [4H]). |
| `fingerprint.py` | Gestion des fingerprints (profils). |
| `migrate_fingerprints.py` | Migration des fingerprints (Launcher [8]). |
| `install_dependencies.py` | Installation / réparation des dépendances (Launcher [6]). |
| `human_typing.py` | Frappe humaine (délais aléatoires). |
| `dropdown_helper.py` | Aide à la sélection dans les listes déroulantes. |
| `recorder_script.py` | Script d’enregistrement (utilisé par site_recorder). |
| `console_window.py` | Fenêtre console (Launcher). |

## Voir aussi

- [docs/README.md](../docs/README.md) — Index de la documentation (guide, plan_suite)
- [docs/guide.md](../docs/guide.md) — Configuration JSON, phases, add-ons, **Validation des configs en local** (verify-env, lint)
- [addons/README.md](../addons/README.md) — Add-ons et hooks
- [scripts/README.md](../scripts/README.md) — Scripts CLI qui appellent les modules src (Launcher, **CLI unifié** : backup, diff, merge, lint, validate, verify-env)
- [site_configs/README.md](../site_configs/README.md) — Configurations par site
- [tests/README.md](../tests/README.md) — Tests unitaires (test_addons, test_migration)
- [README racine](../README.md) — Structure du projet
