# Étape 05 : Examiner

**Tâche :** Audit complet de production: site recorder, hybrid checkout et IA assistant
**Début :** 2026-02-18T18:11:33Z

---

## Constats de la revue adversariale (3 agents parallèles)

| ID | Sévérité | Catégorie | Emplacement | Problème | Validité |
|----|----------|-----------|-------------|----------|----------|
| E1 | BLOQUANT | Sécurité | `__init__.py:5829-5858,15528-15565` | 8 routes AI/ML sans `_check_auth()` | Réel |
| E2 | CRITIQUE | Logique | `__init__.py:5834,5844,5851,5858` | GET AI: erreurs retournent HTTP 200 au lieu de 500 | Réel |
| E3 | CRITIQUE | Sécurité | `__init__.py:15541` | `/api/ai/predict/batch` sans limite de taille | Réel |
| E4 | CRITIQUE | Logique | `__init__.py:15549` | `/api/ai/model/train` sans garde de concurrence | Réel |
| E5 | CRITIQUE | Qualité | `site_recorder.py:770,962,1048,1925` | `except Exception: pass` sans logging (incohérent avec recording_engine) | Réel |
| E6 | CRITIQUE | Qualité | `__init__.py:5712-5741` | Ancien pattern `sys.path.insert` pour ai-ml (vs `_load_addon_module`) | Réel |
| E7 | HAUTE | Logique | `__init__.py:15531` | `/api/ai/predict` sans validation profile/url | Réel |
| E8 | HAUTE | Logique | `site_recorder.py:986,1010,1048` | `except Exception` couvre mutation `self.last_url` - navigation events perdus | Réel |
| E9 | HAUTE | Sécurité | `__init__.py:5834,5843,5850,5857` | `str(e)` expose des infos système dans les réponses d'erreur | Réel |
| E10 | MOYENNE | Logique | `site_recorder.py:1044` | Variable exception stale `e` dans inner retry | Réel |
| E11 | MOYENNE | Qualité | `recording_engine.py:250,259` | Timeout 5000ms hardcodé en double | Réel |
| E12 | BASSE | Qualité | `site_recorder.py:1384` | try/except inutile sur assignation dict | Réel |

**Résumé :** 12 constats (1 bloquant, 5 critiques, 3 hauts, 2 moyens, 1 bas) — tous Réels

---

## Étape terminée
**Statut :** ✓ Terminé
**Constats :** 12
**Critiques/Bloquants :** 6
**Suivant :** step-06-resolve.md (correction des constats)
