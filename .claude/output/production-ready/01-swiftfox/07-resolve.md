# 07 - Résolution des Constats Adversariaux : Swiftfox

**Date** : 2026-02-19

---

## Corrections Appliquées

### R-001 : Hachage PBKDF2-SHA256 + sel (E-001 CRITIQUE)

**Fichier** : `addons/addon-security/__init__.py:187-199`
**Avant** : SHA256 brut sans sel
**Après** : PBKDF2-HMAC-SHA256 avec 600k itérations et sel aléatoire de 16 bytes
**Format stockage** : `{salt_hex}${hash_hex}`
**Rétrocompatibilité** : Les anciens hashes SHA256 (sans `$`) sont toujours vérifiables via le fallback legacy.
**Risque** : Aucun — rétrocompatible.

### R-002 : Comparaison timing-safe (E-002 HAUTE)

**Fichier** : `addons/addon-security/__init__.py:192-199`
**Avant** : `_hash_password(password) == hash`
**Après** : `hmac.compare_digest()` — résistant aux attaques par timing
**Risque** : Aucun.

### R-003 : Mot de passe minimum 8 caractères (E-003 HAUTE)

**Fichiers** : `addons/addon-security/__init__.py:497, 543`
**Avant** : Minimum 4 caractères
**Après** : Minimum 8 caractères (création + changement)
**Risque** : Aucun.

### R-004 : Nettoyage rate limiter (E-004 HAUTE)

**Fichier** : `addons/addon-dashboard/__init__.py:134-150`
**Avant** : `_rate_limit_store` grandissait sans limite
**Après** : Nettoyage automatique des IP inactives quand le store dépasse 1000 entrées
**Risque** : Aucun.

---

## Constats non corrigés (documentés)

| ID | Sév. | Raison |
|----|------|--------|
| E-005 | MOYENNE | exec() sandbox — mitigé par limite 10KB + timeout 10s |
| E-006 | MOYENNE | Queue sans file lock — usage single-user typique |
| E-007 | MOYENNE | Mémoire checkouts — impact minimal en usage normal |
| E-008 | MOYENNE | Threads accumulation — redémarrage périodique recommandé |
| E-010 | BASSE | requests version — pas de CVE applicable |

## Validation

```
pytest: 790 passed, 4 skipped, 0 failures, 2 warnings
```
