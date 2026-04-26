#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Pattern Result<T, E> pour une gestion d'erreurs explicite et fonctionnelle.

Ce module implémente un type Result inspiré de Rust, permettant une gestion
d'erreurs explicite et composable sans exceptions pour le flux normal.

Usage:
    from core.result import Result, Ok, Err
    
    def operation() -> Result[str, CheckoutError]:
        if success:
            return Ok("success value")
        else:
            return Err(CheckoutError("something went wrong"))
    
    result = operation()
    if result.is_ok():
        value = result.unwrap()
    else:
        error = result.unwrap_err()
"""

from typing import TypeVar, Generic, Callable, Optional, Union, cast
from abc import ABC, abstractmethod

# Types génériques pour la valeur et l'erreur
T = TypeVar('T')
E = TypeVar('E')
U = TypeVar('U')
F = TypeVar('F')


class Result(ABC, Generic[T, E]):
    """
    Type abstrait Result<T, E> représentant soit un succès (Ok) soit une erreur (Err).
    
    Cette classe ne doit pas être instanciée directement. Utilisez Ok ou Err.
    """
    
    @abstractmethod
    def is_ok(self) -> bool:
        """Retourne True si le Result est Ok."""
        pass
    
    @abstractmethod
    def is_err(self) -> bool:
        """Retourne True si le Result est Err."""
        pass
    
    @abstractmethod
    def unwrap(self) -> T:
        """
        Extrait la valeur Ok.
        
        Raises:
            ValueError: Si le Result est Err
        """
        pass
    
    @abstractmethod
    def unwrap_err(self) -> E:
        """
        Extrait la valeur Err.
        
        Raises:
            ValueError: Si le Result est Ok
        """
        pass
    
    @abstractmethod
    def unwrap_or(self, default: T) -> T:
        """Retourne la valeur Ok ou default si Err."""
        pass
    
    @abstractmethod
    def unwrap_or_else(self, op: Callable[[E], T]) -> T:
        """Retourne la valeur Ok ou appelle op avec l'erreur si Err."""
        pass
    
    @abstractmethod
    def map(self, op: Callable[[T], U]) -> 'Result[U, E]':
        """
        Applique une fonction à la valeur Ok si présente.
        
        Args:
            op: Fonction de transformation T -> U
            
        Returns:
            Ok(op(value)) si Ok, sinon Err inchangé
        """
        pass
    
    @abstractmethod
    def map_err(self, op: Callable[[E], F]) -> 'Result[T, F]':
        """
        Applique une fonction à l'erreur Err si présente.
        
        Args:
            op: Fonction de transformation E -> F
            
        Returns:
            Err(op(error)) si Err, sinon Ok inchangé
        """
        pass
    
    @abstractmethod
    def and_then(self, op: Callable[[T], 'Result[U, E]']) -> 'Result[U, E]':
        """
        Chaîne une opération qui retourne un Result.
        
        Args:
            op: Fonction T -> Result[U, E]
            
        Returns:
            op(value) si Ok, sinon Err inchangé
        """
        pass
    
    @abstractmethod
    def or_else(self, op: Callable[[E], 'Result[T, F]']) -> 'Result[T, F]':
        """
        Chaîne une opération de récupération d'erreur.
        
        Args:
            op: Fonction E -> Result[T, F]
            
        Returns:
            self si Ok, sinon op(error)
        """
        pass
    
    def expect(self, msg: str) -> T:
        """
        Extrait la valeur Ok ou lève une exception avec le message donné.
        
        Args:
            msg: Message d'erreur si Err
            
        Returns:
            La valeur Ok
            
        Raises:
            ValueError: Si Err, avec le message fourni
        """
        if self.is_ok():
            return self.unwrap()
        else:
            raise ValueError(f"{msg}: {self.unwrap_err()}")
    
    def expect_err(self, msg: str) -> E:
        """
        Extrait la valeur Err ou lève une exception avec le message donné.
        
        Args:
            msg: Message d'erreur si Ok
            
        Returns:
            La valeur Err
            
        Raises:
            ValueError: Si Ok, avec le message fourni
        """
        if self.is_err():
            return self.unwrap_err()
        else:
            raise ValueError(f"{msg}: got Ok({self.unwrap()})")


class Ok(Result[T, E]):
    """
    Variante Ok du Result, représentant un succès.
    
    Args:
        value: La valeur de succès
    """
    # Support du pattern matching Python 3.10+
    __match_args__ = ("_value",)
    
    def __init__(self, value: T):
        self._value = value
    
    def is_ok(self) -> bool:
        return True
    
    def is_err(self) -> bool:
        return False
    
    def unwrap(self) -> T:
        return self._value
    
    def unwrap_err(self) -> E:
        raise ValueError(f"Called unwrap_err() on Ok value: {self._value}")
    
    def unwrap_or(self, default: T) -> T:
        return self._value
    
    def unwrap_or_else(self, op: Callable[[E], T]) -> T:
        return self._value
    
    def map(self, op: Callable[[T], U]) -> Result[U, E]:
        return Ok(op(self._value))
    
    def map_err(self, op: Callable[[E], F]) -> Result[T, F]:
        # Ok reste Ok, l'erreur n'est pas transformée
        return cast(Result[T, F], self)
    
    def and_then(self, op: Callable[[T], Result[U, E]]) -> Result[U, E]:
        return op(self._value)
    
    def or_else(self, op: Callable[[E], Result[T, F]]) -> Result[T, F]:
        # Ok reste Ok, pas de récupération d'erreur
        return cast(Result[T, F], self)
    
    def __repr__(self) -> str:
        return f"Ok({self._value!r})"
    
    def __eq__(self, other) -> bool:
        if isinstance(other, Ok):
            return self._value == other._value
        return False
    
    def __hash__(self) -> int:
        return hash(('Ok', self._value))


class Err(Result[T, E]):
    """
    Variante Err du Result, représentant une erreur.
    
    Args:
        error: La valeur d'erreur
    """
    # Support du pattern matching Python 3.10+
    __match_args__ = ("_error",)
    
    def __init__(self, error: E):
        self._error = error
    
    def is_ok(self) -> bool:
        return False
    
    def is_err(self) -> bool:
        return True
    
    def unwrap(self) -> T:
        raise ValueError(f"Called unwrap() on Err value: {self._error}")
    
    def unwrap_err(self) -> E:
        return self._error
    
    def unwrap_or(self, default: T) -> T:
        return default
    
    def unwrap_or_else(self, op: Callable[[E], T]) -> T:
        return op(self._error)
    
    def map(self, op: Callable[[T], U]) -> Result[U, E]:
        # Err reste Err, la valeur Ok n'est pas transformée
        return cast(Result[U, E], self)
    
    def map_err(self, op: Callable[[E], F]) -> Result[T, F]:
        return Err(op(self._error))
    
    def and_then(self, op: Callable[[T], Result[U, E]]) -> Result[U, E]:
        # Err reste Err, pas de chaînage
        return cast(Result[U, E], self)
    
    def or_else(self, op: Callable[[E], Result[T, F]]) -> Result[T, F]:
        return op(self._error)
    
    def __repr__(self) -> str:
        return f"Err({self._error!r})"
    
    def __eq__(self, other) -> bool:
        if isinstance(other, Err):
            return self._error == other._error
        return False
    
    def __hash__(self) -> int:
        return hash(('Err', self._error))


# ========== FONCTIONS UTILITAIRES ==========

def wrap_exception(func: Callable[..., T]) -> Callable[..., Result[T, Exception]]:
    """
    Décorateur qui transforme une fonction levant des exceptions en fonction retournant Result.
    
    Args:
        func: Fonction pouvant lever des exceptions
        
    Returns:
        Fonction retournant Result[T, Exception]
        
    Example:
        @wrap_exception
        def divide(a: int, b: int) -> float:
            return a / b
        
        result = divide(10, 2)  # Ok(5.0)
        result = divide(10, 0)  # Err(ZeroDivisionError(...))
    """
    def wrapper(*args, **kwargs) -> Result[T, Exception]:
        try:
            return Ok(func(*args, **kwargs))
        except Exception as e:
            return Err(e)
    return wrapper


def collect_results(results: list[Result[T, E]]) -> Result[list[T], E]:
    """
    Collecte une liste de Results en un seul Result contenant une liste.
    
    Retourne Ok([values]) si tous les Results sont Ok,
    sinon retourne le premier Err rencontré.
    
    Args:
        results: Liste de Results à collecter
        
    Returns:
        Ok(liste de valeurs) ou le premier Err
        
    Example:
        results = [Ok(1), Ok(2), Ok(3)]
        collect_results(results)  # Ok([1, 2, 3])
        
        results = [Ok(1), Err("error"), Ok(3)]
        collect_results(results)  # Err("error")
    """
    values = []
    for result in results:
        if result.is_err():
            return cast(Result[list[T], E], result)
        values.append(result.unwrap())
    return Ok(values)


def partition_results(results: list[Result[T, E]]) -> tuple[list[T], list[E]]:
    """
    Sépare une liste de Results en deux listes: valeurs Ok et erreurs Err.
    
    Args:
        results: Liste de Results à partitionner
        
    Returns:
        Tuple (liste des valeurs Ok, liste des erreurs Err)
        
    Example:
        results = [Ok(1), Err("e1"), Ok(2), Err("e2")]
        oks, errs = partition_results(results)
        # oks = [1, 2], errs = ["e1", "e2"]
    """
    oks: list[T] = []
    errs: list[E] = []
    
    for result in results:
        if result.is_ok():
            oks.append(result.unwrap())
        else:
            errs.append(result.unwrap_err())
    
    return oks, errs


# ========== EXPORTS ==========

__all__ = [
    'Result',
    'Ok',
    'Err',
    'wrap_exception',
    'collect_results',
    'partition_results',
]
