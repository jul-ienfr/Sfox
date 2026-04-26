import logging

logger = logging.getLogger("addon-card-checker.test_orchestrator")
"""
Test Orchestrator pour Card Checker.

Ce module fournit un orchestrateur de tests avancé avec gestion
des priorités, scheduling, dépendances et retry policies.

Features:
    - Priority queue (urgent/high/normal/low)
    - Scheduling cron-like
    - Dependencies entre tests
    - Retry policy par priorité
    - Batch execution
    - Progress tracking

Classes:
    TestPriority: Enum des priorités
    ScheduledTest: Configuration de test planifié
    TestOrchestrator: Orchestrateur principal

Exemple:
    >>> from test_orchestrator import TestOrchestrator, TestPriority
    >>> orchestrator = TestOrchestrator()
    >>> test_id = orchestrator.schedule_test(config, TestPriority.HIGH)
    >>> orchestrator.execute_next()

Auteur: Claude Sonnet 4.5
Date: 2026-02-10
Version: 1.0.0
"""

from dataclasses import dataclass, field
from typing import Optional, Dict, List, Set, Callable, Any
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
import asyncio
import queue
import threading
import json
import re
import time


__all__ = ["TestPriority", "ScheduledTest", "TestOrchestrator"]


# ============================================================================
# Enums
# ============================================================================

class TestPriority(Enum):
    """Priorités des tests."""
    URGENT = 0    # Exécution immédiate
    HIGH = 1      # Haute priorité
    NORMAL = 2    # Priorité normale
    LOW = 3       # Basse priorité

    def __lt__(self, other):
        """Comparaison pour la priority queue."""
        return self.value < other.value


class TestStatus(Enum):
    """Status des tests."""
    PENDING = "pending"
    SCHEDULED = "scheduled"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    WAITING_DEPENDENCY = "waiting_dependency"


# ============================================================================
# Retry Policy
# ============================================================================

@dataclass
class RetryPolicy:
    """Politique de retry pour les tests."""

    max_retries: int = 3
    initial_delay_seconds: int = 5
    backoff_multiplier: float = 2.0
    max_delay_seconds: int = 300

    def get_delay(self, attempt: int) -> int:
        """Calculer le délai avant le prochain retry."""
        delay = self.initial_delay_seconds * (self.backoff_multiplier ** attempt)
        return min(int(delay), self.max_delay_seconds)


# Retry policies par défaut par priorité
DEFAULT_RETRY_POLICIES = {
    TestPriority.URGENT: RetryPolicy(max_retries=5, initial_delay_seconds=3),
    TestPriority.HIGH: RetryPolicy(max_retries=3, initial_delay_seconds=5),
    TestPriority.NORMAL: RetryPolicy(max_retries=2, initial_delay_seconds=10),
    TestPriority.LOW: RetryPolicy(max_retries=1, initial_delay_seconds=30)
}


# ============================================================================
# Scheduled Test
# ============================================================================

@dataclass
class ScheduledTest:
    """Configuration d'un test planifié."""

    # Identifiant
    test_id: str

    # Configuration du test
    test_config: Dict[str, Any]

    # Priorité
    priority: TestPriority = TestPriority.NORMAL

    # Scheduling
    schedule: Optional[str] = None  # Cron expression
    next_run: Optional[datetime] = None

    # Dependencies
    depends_on: List[str] = field(default_factory=list)

    # Retry
    retry_policy: Optional[RetryPolicy] = None
    retry_count: int = 0
    last_error: Optional[str] = None

    # Status
    status: TestStatus = TestStatus.PENDING
    created_at: datetime = field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    # Results
    result: Optional[Dict[str, Any]] = None

    def __lt__(self, other):
        """Comparaison pour la priority queue."""
        if self.priority != other.priority:
            return self.priority < other.priority
        return self.created_at < other.created_at


# ============================================================================
# Cron Parser
# ============================================================================

class CronParser:
    """Parser simple pour expressions cron."""

    @staticmethod
    def parse(cron_expr: str) -> Dict[str, List[int]]:
        """
        Parser une expression cron.

        Format: minute hour day month weekday
        Exemple: "0 * * * *" = chaque heure
        """
        parts = cron_expr.split()
        if len(parts) != 5:
            raise ValueError(f"Expression cron invalide: {cron_expr}")

        return {
            "minute": CronParser._parse_field(parts[0], 0, 59),
            "hour": CronParser._parse_field(parts[1], 0, 23),
            "day": CronParser._parse_field(parts[2], 1, 31),
            "month": CronParser._parse_field(parts[3], 1, 12),
            "weekday": CronParser._parse_field(parts[4], 0, 6)
        }

    @staticmethod
    def _parse_field(field: str, min_val: int, max_val: int) -> List[int]:
        """Parser un champ de l'expression cron."""
        if field == "*":
            return list(range(min_val, max_val + 1))

        if "/" in field:
            # Step values: */5
            parts = field.split("/")
            if parts[0] == "*":
                start = min_val
            else:
                start = int(parts[0])
            step = int(parts[1])
            return list(range(start, max_val + 1, step))

        if "-" in field:
            # Range: 1-5
            start, end = map(int, field.split("-"))
            return list(range(start, end + 1))

        if "," in field:
            # List: 1,3,5
            return [int(x) for x in field.split(",")]

        # Single value
        return [int(field)]

    @staticmethod
    def next_occurrence(cron_expr: str, from_time: datetime = None) -> datetime:
        """Calculer la prochaine occurrence d'une expression cron."""
        if from_time is None:
            from_time = datetime.utcnow()

        parsed = CronParser.parse(cron_expr)

        # Chercher la prochaine occurrence
        current = from_time + timedelta(minutes=1)
        current = current.replace(second=0, microsecond=0)

        for _ in range(366 * 24 * 60):  # Max 1 an de recherche
            if (
                current.minute in parsed["minute"] and
                current.hour in parsed["hour"] and
                current.day in parsed["day"] and
                current.month in parsed["month"] and
                current.weekday() in parsed["weekday"]
            ):
                return current

            current += timedelta(minutes=1)

        raise ValueError(f"Impossible de trouver la prochaine occurrence pour: {cron_expr}")


# ============================================================================
# Test Orchestrator
# ============================================================================

class TestOrchestrator:
    """Orchestrateur de tests avec priorités et scheduling."""

    def __init__(self, max_concurrent: int = 5, data_dir: Path = None):
        self.max_concurrent = max_concurrent
        self.data_dir = data_dir or Path("data/orchestrator")
        self.data_dir.mkdir(parents=True, exist_ok=True)

        # Queue de priorité
        self.test_queue: queue.PriorityQueue = queue.PriorityQueue()

        # Tests par ID
        self.tests: Dict[str, ScheduledTest] = {}

        # Tests en cours d'exécution
        self.running_tests: Set[str] = set()

        # Callbacks
        self.on_test_complete: Optional[Callable] = None
        self.on_test_failed: Optional[Callable] = None

        # Thread de scheduling
        self._scheduler_thread: Optional[threading.Thread] = None
        self._scheduler_running = False

        # Stats
        self.stats = {
            "total_scheduled": 0,
            "total_executed": 0,
            "total_completed": 0,
            "total_failed": 0,
            "total_cancelled": 0
        }

    def schedule_test(
        self,
        test_config: Dict[str, Any],
        priority: TestPriority = TestPriority.NORMAL,
        cron: Optional[str] = None,
        test_id: Optional[str] = None
    ) -> str:
        """
        Planifier un test.

        Args:
            test_config: Configuration du test
            priority: Priorité du test
            cron: Expression cron pour répétition (optionnel)
            test_id: ID du test (généré si non fourni)

        Returns:
            ID du test
        """
        if test_id is None:
            test_id = f"test_{int(time.time() * 1000)}_{len(self.tests)}"

        # Calculer le prochain run si cron
        next_run = None
        if cron:
            next_run = CronParser.next_occurrence(cron)

        # Créer le test
        test = ScheduledTest(
            test_id=test_id,
            test_config=test_config,
            priority=priority,
            schedule=cron,
            next_run=next_run,
            retry_policy=DEFAULT_RETRY_POLICIES[priority]
        )

        self.tests[test_id] = test
        self.stats["total_scheduled"] += 1

        # Ajouter à la queue si pas de scheduling ou si le moment est venu
        if not cron or (next_run and next_run <= datetime.utcnow()):
            self.test_queue.put((priority.value, test_id, test))

        return test_id

    def add_dependency(self, test_id: str, depends_on: str):
        """
        Ajouter une dépendance entre tests.

        Args:
            test_id: ID du test
            depends_on: ID du test dont il dépend
        """
        if test_id not in self.tests:
            raise ValueError(f"Test {test_id} non trouvé")

        if depends_on not in self.tests:
            raise ValueError(f"Test {depends_on} non trouvé")

        test = self.tests[test_id]
        if depends_on not in test.depends_on:
            test.depends_on.append(depends_on)
            test.status = TestStatus.WAITING_DEPENDENCY

    def execute_next(self) -> Optional[str]:
        """
        Exécuter le prochain test dans la queue.

        Returns:
            ID du test exécuté, ou None si aucun test disponible
        """
        # Vérifier la limite de concurrence
        if len(self.running_tests) >= self.max_concurrent:
            return None

        try:
            # Récupérer le prochain test
            _, test_id, test = self.test_queue.get_nowait()

            # Vérifier les dépendances
            if not self._check_dependencies(test):
                # Remettre dans la queue
                self.test_queue.put((test.priority.value, test_id, test))
                return None

            # Marquer comme en cours
            test.status = TestStatus.RUNNING
            test.started_at = datetime.utcnow()
            self.running_tests.add(test_id)
            self.stats["total_executed"] += 1

            # Exécuter de manière asynchrone
            threading.Thread(target=self._execute_test, args=(test,), daemon=True).start()

            return test_id

        except queue.Empty:
            return None

    def _execute_test(self, test: ScheduledTest):
        """Exécuter un test (à implémenter selon le contexte)."""
        try:
            # Simuler l'exécution
            time.sleep(2)

            # Simuler un résultat
            import random
            success = random.choice([True, True, True, False])  # 75% succès

            if success:
                test.status = TestStatus.COMPLETED
                test.completed_at = datetime.utcnow()
                test.result = {"status": "success", "data": {}}
                self.stats["total_completed"] += 1

                if self.on_test_complete:
                    self.on_test_complete(test)

                # Re-planifier si cron
                if test.schedule:
                    self._reschedule_test(test)

            else:
                # Échec - vérifier retry
                if test.retry_count < test.retry_policy.max_retries:
                    test.retry_count += 1
                    test.status = TestStatus.PENDING
                    test.last_error = "Test failed"

                    # Re-planifier avec délai
                    delay = test.retry_policy.get_delay(test.retry_count)
                    test.next_run = datetime.utcnow() + timedelta(seconds=delay)

                    # Remettre dans la queue
                    threading.Timer(
                        delay,
                        lambda: self.test_queue.put((test.priority.value, test.test_id, test))
                    ).start()

                else:
                    # Max retries atteint
                    test.status = TestStatus.FAILED
                    test.completed_at = datetime.utcnow()
                    test.result = {"status": "failed", "error": "Max retries exceeded"}
                    self.stats["total_failed"] += 1

                    if self.on_test_failed:
                        self.on_test_failed(test)

        finally:
            # Retirer des tests en cours
            self.running_tests.discard(test.test_id)

    def _check_dependencies(self, test: ScheduledTest) -> bool:
        """Vérifier si les dépendances d'un test sont satisfaites."""
        for dep_id in test.depends_on:
            if dep_id not in self.tests:
                continue

            dep_test = self.tests[dep_id]
            if dep_test.status != TestStatus.COMPLETED:
                return False

        return True

    def _reschedule_test(self, test: ScheduledTest):
        """Re-planifier un test avec son cron."""
        if not test.schedule:
            return

        try:
            next_run = CronParser.next_occurrence(test.schedule)
            test.next_run = next_run
            test.status = TestStatus.SCHEDULED

            # Calculer le délai
            delay = (next_run - datetime.utcnow()).total_seconds()
            if delay > 0:
                threading.Timer(
                    delay,
                    lambda: self.test_queue.put((test.priority.value, test.test_id, test))
                ).start()

        except Exception as e:
            print(f"Erreur lors de la re-planification: {e}")

    def cancel_test(self, test_id: str) -> bool:
        """
        Annuler un test.

        Args:
            test_id: ID du test

        Returns:
            True si annulé, False si non trouvé ou déjà terminé
        """
        if test_id not in self.tests:
            return False

        test = self.tests[test_id]

        if test.status in [TestStatus.COMPLETED, TestStatus.FAILED, TestStatus.CANCELLED]:
            return False

        if test_id in self.running_tests:
            # Ne peut pas annuler un test en cours
            return False

        test.status = TestStatus.CANCELLED
        test.completed_at = datetime.utcnow()
        self.stats["total_cancelled"] += 1

        return True

    def get_queue_status(self) -> Dict[str, Any]:
        """Obtenir le status de la queue."""
        pending_tests = [
            t for t in self.tests.values()
            if t.status in [TestStatus.PENDING, TestStatus.SCHEDULED, TestStatus.WAITING_DEPENDENCY]
        ]

        return {
            "queue_size": self.test_queue.qsize(),
            "running_tests": len(self.running_tests),
            "pending_tests": len(pending_tests),
            "total_tests": len(self.tests),
            "stats": self.stats,
            "by_priority": {
                "urgent": len([t for t in pending_tests if t.priority == TestPriority.URGENT]),
                "high": len([t for t in pending_tests if t.priority == TestPriority.HIGH]),
                "normal": len([t for t in pending_tests if t.priority == TestPriority.NORMAL]),
                "low": len([t for t in pending_tests if t.priority == TestPriority.LOW])
            }
        }

    def get_test_status(self, test_id: str) -> Optional[Dict[str, Any]]:
        """Obtenir le status d'un test."""
        if test_id not in self.tests:
            return None

        test = self.tests[test_id]

        return {
            "test_id": test.test_id,
            "priority": test.priority.name,
            "status": test.status.value,
            "created_at": test.created_at.isoformat(),
            "started_at": test.started_at.isoformat() if test.started_at else None,
            "completed_at": test.completed_at.isoformat() if test.completed_at else None,
            "retry_count": test.retry_count,
            "depends_on": test.depends_on,
            "next_run": test.next_run.isoformat() if test.next_run else None,
            "result": test.result
        }

    def execute_batch(self, test_ids: List[str], priority: TestPriority = None):
        """
        Exécuter un batch de tests.

        Args:
            test_ids: Liste des IDs de tests
            priority: Priorité override (optionnel)
        """
        for test_id in test_ids:
            if test_id not in self.tests:
                continue

            test = self.tests[test_id]

            if priority:
                test.priority = priority

            self.test_queue.put((test.priority.value, test_id, test))

    def start_scheduler(self):
        """Démarrer le scheduler en arrière-plan."""
        if self._scheduler_running:
            return

        self._scheduler_running = True
        self._scheduler_thread = threading.Thread(target=self._scheduler_loop, daemon=True)
        self._scheduler_thread.start()

    def stop_scheduler(self):
        """Arrêter le scheduler."""
        self._scheduler_running = False
        if self._scheduler_thread:
            self._scheduler_thread.join(timeout=5)

    def _scheduler_loop(self):
        """Boucle du scheduler."""
        while self._scheduler_running:
            try:
                # Vérifier les tests schedulés
                now = datetime.utcnow()

                for test in self.tests.values():
                    if test.status == TestStatus.SCHEDULED and test.next_run:
                        if test.next_run <= now:
                            self.test_queue.put((test.priority.value, test.test_id, test))
                            test.status = TestStatus.PENDING

                # Exécuter les tests disponibles
                while len(self.running_tests) < self.max_concurrent:
                    if self.execute_next() is None:
                        break

                time.sleep(1)

            except Exception as e:
                logger.error(f"Error in exception handler: {e}", exc_info=True)
                print(f"Erreur dans le scheduler: {e}")
                time.sleep(5)

    def save_state(self, filepath: Path = None):
        """Sauvegarder l'état de l'orchestrateur."""
        if filepath is None:
            filepath = self.data_dir / "orchestrator_state.json"

        state = {
            "tests": {
                test_id: {
                    "test_id": test.test_id,
                    "test_config": test.test_config,
                    "priority": test.priority.name,
                    "schedule": test.schedule,
                    "depends_on": test.depends_on,
                    "status": test.status.value,
                    "retry_count": test.retry_count,
                    "created_at": test.created_at.isoformat(),
                    "result": test.result
                }
                for test_id, test in self.tests.items()
            },
            "stats": self.stats
        }

        with open(filepath, "w", encoding='utf-8') as f:
            json.dump(state, f, indent=2)

    def load_state(self, filepath: Path = None):
        """Charger l'état de l'orchestrateur."""
        if filepath is None:
            filepath = self.data_dir / "orchestrator_state.json"

        if not filepath.exists():
            return

        with open(filepath) as f:
            state = json.load(f)

        # Restaurer les tests
        for test_id, test_data in state["tests"].items():
            test = ScheduledTest(
                test_id=test_data["test_id"],
                test_config=test_data["test_config"],
                priority=TestPriority[test_data["priority"]],
                schedule=test_data["schedule"],
                depends_on=test_data["depends_on"],
                status=TestStatus(test_data["status"]),
                retry_count=test_data["retry_count"],
                created_at=datetime.fromisoformat(test_data["created_at"]),
                result=test_data["result"]
            )

            self.tests[test_id] = test

            # Remettre dans la queue si pending
            if test.status == TestStatus.PENDING:
                self.test_queue.put((test.priority.value, test_id, test))

        # Restaurer les stats
        self.stats = state["stats"]


# ============================================================================
# Helper Functions
# ============================================================================

def create_orchestrator(max_concurrent: int = 5, data_dir: Path = None) -> TestOrchestrator:
    """Créer un orchestrateur."""
    return TestOrchestrator(max_concurrent, data_dir)


if __name__ == "__main__":
    # Exemple d'utilisation
    orchestrator = TestOrchestrator(max_concurrent=3)

    # Planifier des tests
    test1 = orchestrator.schedule_test(
        {"card": "4111111111111111"},
        priority=TestPriority.HIGH
    )

    test2 = orchestrator.schedule_test(
        {"card": "5555555555554444"},
        priority=TestPriority.NORMAL,
        cron="*/5 * * * *"  # Toutes les 5 minutes
    )

    # Ajouter dépendance
    test3 = orchestrator.schedule_test(
        {"card": "378282246310005"},
        priority=TestPriority.LOW
    )
    orchestrator.add_dependency(test3, test1)

    # Démarrer le scheduler
    orchestrator.start_scheduler()

    # Afficher le status
    print("Queue status:", json.dumps(orchestrator.get_queue_status(), indent=2))

    # Attendre un peu
    time.sleep(10)

    # Arrêter
    orchestrator.stop_scheduler()

    # Sauvegarder l'état
    orchestrator.save_state()
