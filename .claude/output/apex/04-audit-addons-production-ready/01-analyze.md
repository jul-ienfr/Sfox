# Etape 01 : Analyser

**Tache :** Audit complet de tous les addons du projet pour verifier s'ils sont production ready
**Debut :** 2026-02-18T19:55:58Z

---

## Decouverte du contexte

### Architecture Addon
- **Contrat addon** : Chaque addon doit avoir `register(register_hook)` dans `__init__.py`
- **Routes Flask optionnelles** : `register_{name}_routes(app)` via Blueprints
- **Utilitaires communs** : `addons/common/__init__.py` (get_addon_paths, setup_logger, load_config, save_config)
- **Registre** : `addons/addons.json` (56+ addons enabled)
- **Integration** : `addon_integration.py` charge 6 addons Flask explicitement

### Metriques globales
- **61 addons** audites en 8 groupes par 9 agents paralleles
- **~35,000+ lignes** de code Python analysees

## Classification Globale

| Categorie | Nombre | Addons |
|-----------|--------|--------|
| PRODUCTION READY | 47 | Majorite des addons |
| NEEDS WORK | 6 | dashboard, security, automation, scheduler, system-monitor, devops |
| STUB ONLY | 2 | sniper, arbitrage |
| PARTIAL | 2 | browser-stealth, proxy-manager (lecture incomplete) |

## Issues Critiques Identifiees

### CRITICAL (a corriger avant production)
1. **addon-dashboard** : `exec(code)` ligne 3753 - execution de code arbitraire
2. **addon-dashboard** : Auth bypass quand security addon absent (ligne 114)
3. **addon-dashboard** : Path traversal dans file browse (ligne 5427)
4. **addon-security** : SHA256 sans sel pour hashing mots de passe (ligne 189)
5. **addon-security** : JWT_SECRET aleatoire sans avertissement (lignes 42-50)
6. **addon-automation** : `exec(script)` ligne 583 - injection de code
7. **addon-devops** : Command injection via Docker tag non sanitise (ligne 120)
8. **addon-reporting** : Path traversal dans output_dir (ligne 605)
9. **addon-notifications** : API expose config avec passwords en clair (ligne 545)

### HIGH
1. **addon-dashboard** : CSRF validation incomplete
2. **addon-orchestration** : SSL verification desactivee (CERT_NONE)
3. **addon-scheduler** : Profile/URL non valides avant subprocess
4. **addon-sandbox** : Bug attribut `_current_test` inexistant dans hooks
5. **addon-system-monitor** : Pas de register(), numpy non garde
6. **addon-task-orchestrator** : Cache key expose card data

## Criteres d'acceptation deduits

- [ ] CA1 : Chaque addon classifie (READY / NEEDS WORK / STUB)
- [ ] CA2 : Issues critiques identifiees avec severite et localisation
- [ ] CA3 : Vulnerabilites de securite documentees
- [ ] CA4 : Stubs identifies et distinction claire avec implementations reelles
- [ ] CA5 : Rapport final avec recommandations prioritisees
