# ROADMAP – Plan site recorder robustesse (Phase 1)

Suivi des 26 étapes de la Phase 1 – Base minimum.

- [x] 1. Renforcer le chargement de phase (wait_for_load_state + éléments présents) dans `injection_engine.py`.
- [x] 2. Enrichir la documentation (`guide.md`) : phases, paiement, modes d'interaction.
- [x] 3. Adapter `auto_to_site_config.py` : section 8 (optimisations Camoufox/Playwright).
- [x] 4. Adapter `auto_to_site_config.py` pour inclure systématiquement les paramètres de phase et de confirmation.
- [x] 5. Étendre `verify_and_retry_phase` (section 2) – règle métier prioritaire.
- [x] 6. Vérifier et documenter le flux de la phase paiement et de la phase finale.
- [x] 7. Mettre à jour docs/optimisations_playwright.md avec les références officielles.
- [x] 8. Améliorer site_recorder.py, recorder_script.py, session_to_auto.py (section 9) – champs Playwright, wait_for_load_state.
- [x] 9. Implémenter section 10 (templates plateformes e-commerce) : détection plateforme, data/platform_templates.json, intégration dans auto_to_site_config.
- [x] 10. Section 19 (site.json fonctionnel) : validation format, génération checkout_methods/payment_methods/shipping_methods, checkboxes, FIELD_MAPPING.
- [x] 11. Section 20 (data/) : charger engine_defaults, countries, identity_defaults, settings dans auto_to_site_config.
- [x] 12. Section 22 (site_configs et profils) : REFERENCE_CONFIGS, speed_profile, compatibilité.
- [x] 13. Section 23 (priorité sélecteurs) : appliquer dans recorder_script, auto_to_site_config, session_to_auto.
- [x] 14. Section 25 (validation post-génération) : fonction validate_site_config dans auto_to_site_config.
- [x] 15. Section 26 (config_version) : ajouter à la sortie, documenter migrations.
- [x] 16. Section 28 (iframes paiement) : documenter stratégie, vérifier injection_engine.
- [x] 17. Section 31 (complétude blocs) : tous blocs obligatoires + conditionnels dans generate_site_config.
- [x] 18. Section 32 (field_transforms, error_handlers, pre_purchase_wait, challenge_detection) : génération selon détection.
- [x] 19. Section 33 (champs avancés sélecteurs) : skip_if_not_found, execute_in_order, wait_for_selector_before.
- [x] 20. Section 34 (optimisation performance) : timeouts adaptés, ordre selector_alt.
- [x] 21. Section 35 (gestion erreurs) : error_detection, doc retry.
- [x] 22. Section 36 (checklist qualité) : validate_site_config avec score, option --strict.
- [x] 23. Section 121 (modes checkout et paiement) : documenter synthèse dans guide.md, cohérence validate_site_config.
- [x] 24. Section 122 (achat à date précise et dès disponibilité) : documenter schedule et pre_purchase_wait dans guide.md.
- [x] 25. Section 123 (architecture add-ons) : API hooks dans le core, répertoire addons/, chargement dynamique, manifest ; documenter dans guide.md.
- [x] 26. Migration optionnelle (base) : mettre à jour les JSON existants pour appliquer les nouveaux paramètres par défaut.

---

## Phase 2 – Add-ons et extensions (optionnel)

D’après le plan, les sections suivantes sont prévues **en add-ons** dans `addons/` (pas dans le core) :

- **[x] Section 27** : Export / rapport diagnostic (`--report` après génération) — implémenté dans `auto_to_site_config.py` (rapport JSON + Markdown dans `site_configs/`).
- **[x] Section 29** : Script santé — `scripts/verify_environment.py` (data/, site_configs, profiles/, dépendances) ; option `--site-configs` pour valider chaque config. Launcher [17].
- **[x] Section 37** : Bannières cookies / consentement GDPR — détection dans auto_to_site_config (step accept_cookies en phase 1, skip_if_not_found), patterns dans platform_templates.json, addon-cookie-consent, doc guide.md.
- **[x] Section 38** : Champs autocomplete — `autocomplete_fields` dans platform_templates.json, `autocomplete_aware` en génération, attente après fill dans injection_engine, addon-autocomplete, doc guide.md.
- **[x] Section 39** : Mode mobile (sélecteurs alternatifs) — selector_mobile / selector_alt_mobile dans injection_engine (_effective_selectors), addon-mobile, doc guide.md.
- **[x] Section 40** : Codes promo / coupon — apply_promo_code avec _effective_selectors et merged_config, addon-promo-coupon, doc guide.md.
- **[x] Section 41 (backup)** : Script `scripts/backup_configs.py` — sauvegarde site_configs/ (et optionnellement data/, profiles/) vers backups/YYYY-MM-DD_HH-MM-SS/ ; doc scripts/README.md.
- **[x] Section 42 (schéma JSON)** : Schéma `docs/schemas/site_config.schema.json` (draft 2020-12) pour la structure des site_configs ; doc `docs/schemas/README.md` et référence dans docs/README.md.
- **[x] Section 43 (CLI unifié)** : `scripts/cli.py` — sous-commandes backup, diff, merge, lint, validate, verify-env ; doc scripts/README.md.
- **[x] Section 44 (CI config)** : workflow `.github/workflows/config-check.yml` — exécute `python scripts/cli.py verify-env --site-configs` sur push/PR (main, master).
- **[x] Section 45 (troubleshooting)** : section Dépannage de `docs/guide.md` étendue (backup, diff/merge via CLI, schéma JSON).
- **[x] addon-diff + CLI** : addon-diff README mentionne le CLI unifié (`cli.py diff` / `merge`).
- **[x] Section 46 (lint en CI)** : workflow config-check.yml exécute en plus le lint de chaque `site_configs/*.json` ; CONTRIBUTING et plan_suite mis à jour.
- **[x] Section 47 (PR + schéma)** : PULL_REQUEST_TEMPLATE — case « vérification config » si modification data/site_configs ; docs/schemas/README — validation en CLI (check-jsonschema).
- **[x] Section 48 (guide validation)** : guide.md — tableau Scripts (ligne cli.py), sous-section « Validation des configs en local » (verify-env, lint, CI, lien CONTRIBUTING et schémas).
- **[x] Section 49 (référence croisée)** : site_configs/README — validation (verify-env, lint, schéma, lien guide) ; plan_suite — évolution « PR / Validation config » (template PR, schemas, guide, site_configs/README).
- **[x] Section 50 (dépannage + scripts CI)** : guide.md — Dépannage étendu (timeout checkout, élément introuvable / phase bloquée) ; scripts/README — paragraphe CI (config-check, verify-env, lint).
- **[x] Section 51 (plan_suite + iframe)** : plan_suite — évolution « Dépannage / Scripts CI (section 50) » ; guide.md — entrée Dépannage « Champs de paiement dans une iframe non trouvés » (config iframe, Site Recorder).
- **[x] Section 52 (README + tests)** : README racine — section Tests et Structure (mention config-check, lien config-check.yml) ; Scripts utiles (ligne CLI unifié) ; tests/README — CI (mention workflow config-check, lien scripts/README).
- **[x] Section 53 (plan_suite + addons CLI)** : plan_suite — évolution « README / tests (section 52) » ; addons/README — section Scripts CLI (ligne CLI unifié, renvoi cli.py dans chaque point diff/merge/lint/validate).
- **[x] Section 54 (data + profiles README)** : data/README — paragraphe « Vérification » (verify-env après modification data/site_configs/profiles, lien CONTRIBUTING et scripts/README) ; profiles/README — ligne « Vérification » (verify-env pour profils, lien scripts/README et guide).
- **[x] Section 55 (plan_suite + docs index)** : plan_suite — évolution « data / profiles (section 54) » ; docs/README — ligne guide.md (Validation des configs en local, dépannage timeouts/iframe/phase), entrée « Validation des configs » (guide, scripts, CONTRIBUTING, site_configs, data, profiles), schemas (check-jsonschema).
- **[x] Section 56 (src/README + récap)** : src/README — Voir aussi (guide : Validation des configs en local ; scripts : CLI unifié backup/diff/merge/lint/validate/verify-env) ; ROADMAP — récapitulatif Phase 2 ci-dessous.
- **[x] Section 57 (plan_suite 55–56)** : plan_suite — évolution « docs index / src / ROADMAP (sections 55–56) » (docs/README Validation des configs, src/README Voir aussi, ROADMAP récap Phase 2).
- **[x] Section 58 (liens ROADMAP)** : README racine — Voir aussi (lien ROADMAP plan robustesse, récap CLI/CI/doc) ; CONTRIBUTING — Documentation (lien Plan et livrables ROADMAP) ; docs/README — Voir aussi (lien ROADMAP Phase 1 et 2).
- **[x] Section 59 (plan_suite + guide + récap)** : plan_suite — évolution « Liens ROADMAP (section 58) » ; guide.md — Voir aussi (lien ROADMAP) ; ROADMAP récap — titre « sections 44–58 », liste « Où trouver la doc » (+ ce fichier).
- **[x] Section 60 (plan_suite 59 + Structure README)** : plan_suite — évolution « plan_suite 59 + guide + récap (section 59) » ; README racine — Structure du projet (ligne ROADMAPplansiterecorder robustesse.md).
- **[x] Section 61 (plan_suite 60 + récap)** : plan_suite — évolution « plan_suite 60 + Structure README (section 60) » ; récap Phase 2 — titre « sections 44–60 », note « Phase 2 livrée jusqu’à la section 60 ».
- **[x] Section 62 (clôture Phase 2)** : plan_suite — évolution « plan_suite 61 + récap Phase 2 (section 61) ». Aucun livrable supplémentaire ; suivi Phase 2 clos jusqu’à la section 61.
- **[x] Section 63 (suivi changelog)** : plan_suite — évolution « Clôture Phase 2 (section 62) ». Changelog Phase 2 à jour jusqu’à la section 62.
- **[x] Section 64 (plan_suite 63)** : plan_suite — évolution « Suivi changelog (section 63) ». Changelog à jour jusqu’à la section 63.
- **[x] Section 65 (idées 65–120)** : ROADMAP — paragraphe « Idées pour les sections 65–120 » (exemples de thèmes optionnels) ci-dessous.
- **[x] Section 66 (badge config-check)** : README racine — badge « Config check » (workflow config-check.yml) à côté du badge Tests (CI avancée, idées 65–120).
- **[x] Section 67 (FAQ dépannage)** : guide.md — sous-section « FAQ (dépannage) » (où lancer verify-env, checkout bloqué sur un champ, où trouver la doc scripts/CLI) ; thème documentation (idées 65–120).
- **[x] Section 68 (wrapper backup + verify)** : script `scripts/backup_and_verify.py` (backup puis verify-env --site-configs ; options --data, --profiles, --out) ; doc scripts/README ; thème scripts (idées 65–120).
- **[x] Section 69 (récap 66–68)** : ROADMAP — ligne « Thèmes optionnels livrés (66–68) » (badge, FAQ, backup_and_verify).
- **[x] Section 70 (plan_suite 69)** : plan_suite — évolution « Récap 66–68 (section 69) ». Changelog à jour jusqu'à la section 69.
- **[x] Section 71 (glossaire)** : guide.md — section « Glossaire » (site_config, selector, phase, verify-env, lint, CLI unifié, config-check, speed_profile) ; Sommaire mis à jour ; thème documentation (idées 65–120).
- **[x] Section 72 (plan_suite 71)** : plan_suite — évolution « plan_suite 71 (section 72) ». Changelog à jour jusqu'à la section 71.
- **[x] Section 73 (plan_suite 72)** : plan_suite — évolution « plan_suite 72 (section 73) ». Changelog à jour jusqu'à la section 72.
- **[x] Section 74 (plan_suite 73)** : plan_suite — évolution « plan_suite 73 (section 74) ». Changelog à jour jusqu'à la section 73.
- **[x] Section 75 (plan_suite 74)** : plan_suite — évolution « plan_suite 74 (section 75) ». Changelog à jour jusqu'à la section 74.
- **[x] Section 76 (plan_suite 75)** : plan_suite — évolution « plan_suite 75 (section 76) ». Changelog à jour jusqu'à la section 75.
- **[x] Section 77 (plan_suite 76)** : plan_suite — évolution « plan_suite 76 (section 77) ». Changelog à jour jusqu'à la section 76.
- **[x] Section 78 (plan_suite 77)** : plan_suite — évolution « plan_suite 77 (section 78) ». Changelog à jour jusqu'à la section 77.
- **[x] Section 79 (plan_suite 78)** : plan_suite — évolution « plan_suite 78 (section 79) ». Changelog à jour jusqu'à la section 78.
- **[x] Section 80 (plan_suite 79)** : plan_suite — évolution « plan_suite 79 (section 80) ». Changelog à jour jusqu'à la section 79.
- **[x] Section 81 (pas de suivi)** : Aucun livrable ; entrée plan_suite pour traçabilité ; changelog à jour jusqu'à la section 80. Sections 82–120 à traiter selon besoins.
- **[x] Section 82 (pas de suivi)** : Aucun livrable ; entrée plan_suite pour traçabilité ; changelog à jour jusqu'à la section 81. Sections 83–120 à traiter selon besoins.
- **[x] Section 83 (pas de suivi)** : Aucun livrable ; entrée plan_suite pour traçabilité ; changelog à jour jusqu'à la section 82. Sections 84–120 à traiter selon besoins.
- **[x] Section 84 (pas de suivi)** : Aucun livrable ; entrée plan_suite pour traçabilité ; changelog à jour jusqu'à la section 83. Sections 85–120 à traiter selon besoins.
- **[x] Section 85 (pas de suivi)** : Aucun livrable ; entrée plan_suite pour traçabilité ; changelog à jour jusqu'à la section 84. Sections 86–120 à traiter selon besoins.
- **[x] Section 86 (pas de suivi)** : Aucun livrable ; entrée plan_suite pour traçabilité ; changelog à jour jusqu'à la section 85. Sections 87–120 à traiter selon besoins.
- **[x] Section 87 (pas de suivi)** : Aucun livrable ; entrée plan_suite pour traçabilité ; changelog à jour jusqu'à la section 86. Sections 88–120 à traiter selon besoins.
- **[x] Section 88 (pas de suivi)** : Aucun livrable ; entrée plan_suite pour traçabilité ; changelog à jour jusqu'à la section 87. Sections 89–120 à traiter selon besoins.
- **[x] Section 89 (pas de suivi)** : Aucun livrable ; entrée plan_suite pour traçabilité ; changelog à jour jusqu'à la section 88. Sections 90–120 à traiter selon besoins.
- **[x] Section 90 (pas de suivi)** : Aucun livrable ; entrée plan_suite pour traçabilité ; changelog à jour jusqu'à la section 89. Sections 91–120 à traiter selon besoins.
- **[x] Section 91 (pas de suivi)** : Aucun livrable ; entrée plan_suite pour traçabilité ; changelog à jour jusqu'à la section 90. Sections 92–120 à traiter selon besoins.
- **[x] Section 92 (pas de suivi)** : Aucun livrable ; entrée plan_suite pour traçabilité ; changelog à jour jusqu'à la section 91. Sections 93–120 à traiter selon besoins.
- **[x] Section 93 (pas de suivi)** : Aucun livrable ; entrée plan_suite pour traçabilité ; changelog à jour jusqu'à la section 92. Sections 94–120 à traiter selon besoins.
- **[x] Section 94 (pas de suivi)** : Aucun livrable ; entrée plan_suite pour traçabilité ; changelog à jour jusqu'à la section 93. Sections 95–120 à traiter selon besoins.
- **Sections 95–120** : À traiter selon besoins ; pas de suivi plan_suite systématique sauf si un thème est traité.

**Idées pour les sections 65–120** (exemples non exhaustifs) : CI avancée (matrix multi-OS, workflow nightly, badge config-check) ; add-ons (export rapport PDF, nouvel add-on métier) ; documentation (FAQ dépannage, glossaire) ; scripts (wrapper one-shot pour backup + verify-env). Choisir un thème et l’ajouter comme nouvelle section avec livrable + entrée plan_suite si pertinent.

**Thèmes optionnels livrés (66–68, 71)** : 66 badge config-check (README) ; 67 FAQ dépannage (guide.md) ; 68 script backup_and_verify.py (backup puis verify-env) ; 71 glossaire (guide.md).

Pour avancer : créer ou étendre un add-on dans `addons/` ou un script pour une de ces sections, avec documentation dans `addons/README.md`, `scripts/README.md` ou `docs/guide.md`.

---

## Récapitulatif Phase 2 (sections 44–60)

Phase 2 est livrée jusqu’à la section 60 (CI config, troubleshooting, validation, CLI, doc croisée, ROADMAP). Les sections 62–120 restent optionnelles.

**CLI et validation** : `python scripts/cli.py backup|diff|merge|lint|validate|verify-env` (voir [scripts/README.md](scripts/README.md)). Vérification environnement et site_configs : `verify-env --site-configs` ; lint : `lint site_configs/<fichier>.json`.

**CI** : workflow [.github/workflows/config-check.yml](.github/workflows/config-check.yml) (verify-env + lint des site_configs sur push/PR). Tests : [.github/workflows/tests.yml](.github/workflows/tests.yml).

**Où trouver la doc** : [docs/guide.md](docs/guide.md) (Scripts, Validation des configs en local, Dépannage), [docs/README.md](docs/README.md) (entrée Validation des configs), [CONTRIBUTING.md](CONTRIBUTING.md), [site_configs/README.md](site_configs/README.md), [data/README.md](data/README.md), [profiles/README.md](profiles/README.md), [addons/README.md](addons/README.md) (Scripts CLI), [src/README.md](src/README.md), ce fichier (récap ci-dessus).
