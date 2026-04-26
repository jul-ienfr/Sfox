# Guide du Pattern Result<T, E>

## Introduction

Le pattern `Result<T, E>` est un type de données qui représente soit un succès (`Ok<T>`) contenant une valeur, soit une erreur (`Err<E>`). Ce pattern, inspiré de Rust, permet une gestion d'erreurs explicite et composable sans exceptions pour le flux normal.

## Avantages

1. **Explicite**: Le type de retour indique clairement qu'une opération peut échouer
2. **Type-safe**: Le compilateur Python vérifie que vous gérez les deux cas
3. **Composable**: Permet de chaîner des opérations avec `map()` et `and_then()`
4. **Pas de try-catch**: Les erreurs font partie du flux normal
5. **Traçabilité**: Plus facile de suivre le flux d'erreurs

## Imports

```python
from core.result import Result, Ok, Err
from core.exceptions import CheckoutError
```

## Utilisation de Base

### Créer un Result

```python
def divide(a: int, b: int) -> Result[float, str]:
    if b == 0:
        return Err("Division par zéro")
    return Ok(a / b)
```

### Vérifier le résultat

```python
result = divide(10, 2)

# Méthode 1: is_ok() / is_err()
if result.is_ok():
    value = result.unwrap()
    print(f"Résultat: {value}")
else:
    error = result.unwrap_err()
    print(f"Erreur: {error}")

# Méthode 2: unwrap_or() avec valeur par défaut
value = result.unwrap_or(0.0)

# Méthode 3: unwrap_or_else() avec fonction
value = result.unwrap_or_else(lambda err: float('inf'))

# Méthode 4: expect() avec message personnalisé
value = result.expect("La division devrait fonctionner")
```

### Pattern Matching (Python 3.10+)

```python
match result:
    case Ok(value):
        print(f"Succès: {value}")
    case Err(error):
        print(f"Erreur: {error}")
```

## Composition avec map() et and_then()

### map() - Transformer une valeur Ok

```python
def parse_int(s: str) -> Result[int, str]:
    try:
        return Ok(int(s))
    except ValueError:
        return Err(f"'{s}' n'est pas un entier valide")

# Transformer le résultat avec map()
result = parse_int("42").map(lambda x: x * 2)
# Ok(84)

result = parse_int("abc").map(lambda x: x * 2)
# Err("'abc' n'est pas un entier valide") - pas de transformation
```

### and_then() - Chaîner des opérations qui retournent Result

```python
def parse_int(s: str) -> Result[int, str]:
    try:
        return Ok(int(s))
    except ValueError:
        return Err(f"'{s}' n'est pas un entier valide")

def divide_by_two(n: int) -> Result[float, str]:
    if n % 2 != 0:
        return Err(f"{n} n'est pas divisible par 2")
    return Ok(n / 2)

# Chaînage avec and_then()
result = (
    parse_int("42")
    .and_then(divide_by_two)
    .map(lambda x: f"Résultat: {x}")
)
# Ok("Résultat: 21.0")

result = (
    parse_int("41")
    .and_then(divide_by_two)
    .map(lambda x: f"Résultat: {x}")
)
# Err("41 n'est pas divisible par 2")
```

## Exemple Checkout

### Fonction avec Result

```python
from core.result import Result, Ok, Err
from core.exceptions import CheckoutError, ConfigurationError

def validate_config(url: str) -> Result[dict, CheckoutError]:
    """Valide et charge la configuration pour une URL."""
    config = load_site_config(url)
    if not config:
        return Err(ConfigurationError(
            f"Pas de configuration pour {url}",
            {"url": url}
        ))
    return Ok(config)

def load_profile_manager(profile_name: str) -> Result[ProfileManager, CheckoutError]:
    """Charge un ProfileManager."""
    try:
        pm = ProfileManager(profile_name)
        return Ok(pm)
    except FileNotFoundError:
        return Err(ConfigurationError(
            f"Profil non trouvé: {profile_name}",
            {"profile_name": profile_name}
        ))
```

### Utilisation avec chaînage

```python
def run_checkout(profile_name: str, urls: List[str]) -> Result[CheckoutSession, CheckoutError]:
    """Exécute un checkout avec gestion d'erreurs explicite."""
    
    # Charger le profil
    pm_result = load_profile_manager(profile_name)
    if pm_result.is_err():
        return Err(pm_result.unwrap_err())
    
    pm = pm_result.unwrap()
    
    # Valider la configuration
    config_result = validate_config(urls[0])
    if config_result.is_err():
        return Err(config_result.unwrap_err())
    
    config = config_result.unwrap()
    
    # Exécuter le checkout
    try:
        success = execute_profile(profile_name, urls)
        session = CheckoutSession(profile_name, urls[0], success)
        return Ok(session)
    except CheckoutError as e:
        return Err(e)

# Utilisation
result = run_checkout("mon_profil", ["https://example.com"])

match result:
    case Ok(session):
        print(f"✓ Checkout réussi: {session.profile_name}")
    case Err(error):
        print(f"✗ Erreur: {error.message}")
        logger.write("ERR", error.to_dict(), "RED")
```

## Fonctions Utilitaires

### wrap_exception()

Décorateur pour transformer une fonction levant des exceptions en fonction retournant Result:

```python
from core.result import wrap_exception

@wrap_exception
def divide(a: int, b: int) -> float:
    return a / b

result = divide(10, 2)  # Ok(5.0)
result = divide(10, 0)  # Err(ZeroDivisionError(...))
```

### collect_results()

Collecte une liste de Results en un seul Result:

```python
from core.result import collect_results

results = [Ok(1), Ok(2), Ok(3)]
collected = collect_results(results)
# Ok([1, 2, 3])

results = [Ok(1), Err("erreur"), Ok(3)]
collected = collect_results(results)
# Err("erreur") - retourne la première erreur
```

### partition_results()

Sépare les succès et les erreurs:

```python
from core.result import partition_results

results = [Ok(1), Err("e1"), Ok(2), Err("e2")]
oks, errs = partition_results(results)
# oks = [1, 2]
# errs = ["e1", "e2"]
```

## Migration Progressif

Le pattern Result peut être introduit progressivement:

1. **Nouvelles fonctions**: Utilisez Result dès le départ
2. **Fonctions existantes**: Créez des wrappers qui retournent Result
3. **Points d'entrée**: Gardez les fonctions publiques en bool pour la compatibilité

```python
# Ancienne fonction
def execute_profile(profile_name: str, urls: List[str]) -> bool:
    # ...
    return True

# Nouvelle wrapper Result
def run_checkout_with_result(profile_name: str, urls: List[str]) -> Result[CheckoutSession, CheckoutError]:
    try:
        success = execute_profile(profile_name, urls)
        if success:
            return Ok(CheckoutSession(profile_name, urls[0]))
        else:
            return Err(CheckoutError("Checkout échoué"))
    except CheckoutError as e:
        return Err(e)
```

## Bonnes Pratiques

1. **Ne pas mélanger exceptions et Result**: Si vous utilisez Result, ne levez pas d'exceptions dans le flux normal
2. **Typage explicite**: Toujours annoter les types `Result[T, E]`
3. **Erreurs structurées**: Utilisez les classes d'erreur du module `core.exceptions`
4. **Documentation**: Documentez les cas Ok et Err dans la docstring
5. **Pas de unwrap() aveugle**: Toujours vérifier avec `is_ok()` avant `unwrap()`

## Anti-Patterns à Éviter

```python
# ❌ Mauvais: unwrap() sans vérification
def bad_example():
    result = risky_operation()
    value = result.unwrap()  # Peut lever une exception!
    return value

# ✓ Bon: vérifier avant d'unwrap
def good_example():
    result = risky_operation()
    if result.is_ok():
        return result.unwrap()
    else:
        logger.error(result.unwrap_err())
        return default_value

# ✓ Encore mieux: propager le Result
def better_example() -> Result[str, Error]:
    return risky_operation()
```

## Références

- [Rust Result<T, E>](https://doc.rust-lang.org/std/result/)
- [Railway Oriented Programming](https://fsharpforfunandprofit.com/rop/)
- Pattern inspiré de: returns, result, option-and-result
