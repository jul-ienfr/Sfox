"""
Scheduled Reports - Rapports planifiés
======================================

Gestion des rapports automatiques:
- Planification (quotidien, hebdomadaire, mensuel)
- Exécution des rapports en attente
- Notifications et livraison
"""

import logging
import json
import uuid
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Callable
from pathlib import Path
from dataclasses import dataclass, asdict, field
from enum import Enum

logger = logging.getLogger("addon-card-checker.analytics.scheduled_reports")


class ScheduleFrequency(Enum):
    """Fréquence de planification."""
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    CUSTOM = "custom"


class DeliveryMethod(Enum):
    """Méthode de livraison."""
    FILE = "file"
    EMAIL = "email"
    WEBHOOK = "webhook"
    CALLBACK = "callback"


@dataclass
class ReportSchedule:
    """Configuration d'un rapport planifié."""
    id: str
    name: str
    report_type: str  # "daily", "weekly", "monthly"
    frequency: str  # ScheduleFrequency value
    enabled: bool = True
    
    # Timing
    hour: int = 8  # Heure d'exécution (0-23)
    day_of_week: Optional[int] = None  # 0-6 pour weekly (0=Lundi)
    day_of_month: Optional[int] = None  # 1-31 pour monthly
    
    # Output
    formats: List[str] = field(default_factory=lambda: ["json"])
    delivery_method: str = "file"  # DeliveryMethod value
    delivery_config: Dict[str, Any] = field(default_factory=dict)
    
    # Execution tracking
    last_run: Optional[str] = None
    next_run: Optional[str] = None
    run_count: int = 0
    last_error: Optional[str] = None
    
    # Metadata
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")
    updated_at: str = field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ReportSchedule':
        # Handle default values for missing fields
        defaults = {
            "enabled": True,
            "hour": 8,
            "day_of_week": None,
            "day_of_month": None,
            "formats": ["json"],
            "delivery_method": "file",
            "delivery_config": {},
            "last_run": None,
            "next_run": None,
            "run_count": 0,
            "last_error": None,
            "created_at": datetime.utcnow().isoformat() + "Z",
            "updated_at": datetime.utcnow().isoformat() + "Z"
        }
        
        for key, default in defaults.items():
            if key not in data:
                data[key] = default
        
        return cls(**data)


class ScheduledReportManager:
    """Gestionnaire de rapports planifiés."""
    
    SCHEDULES_FILE = "scheduled_reports.json"
    
    def __init__(
        self, 
        data_dir: Path, 
        report_generator=None,
        on_report_generated: Optional[Callable] = None
    ):
        """
        Initialize scheduled report manager.
        
        Args:
            data_dir: Répertoire des données
            report_generator: Instance de ReportGenerator
            on_report_generated: Callback après génération
        """
        self.data_dir = Path(data_dir)
        self.schedules_file = self.data_dir / self.SCHEDULES_FILE
        self.report_generator = report_generator
        self.on_report_generated = on_report_generated
        
        self._schedules: Dict[str, ReportSchedule] = {}
        self._delivery_handlers: Dict[str, Callable] = {}
        
        self._load()
        self._register_default_handlers()
    
    def _load(self):
        """Charge les planifications depuis le fichier."""
        if self.schedules_file.exists():
            try:
                with open(self.schedules_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for item in data:
                        schedule = ReportSchedule.from_dict(item)
                        self._schedules[schedule.id] = schedule
                logger.info(f"Loaded {len(self._schedules)} scheduled reports")
            except Exception as e:
                logger.error(f"Failed to load schedules: {e}")
    
    def _save(self):
        """Sauvegarde les planifications."""
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            with open(self.schedules_file, 'w', encoding='utf-8') as f:
                json.dump(
                    [s.to_dict() for s in self._schedules.values()],
                    f, indent=2, ensure_ascii=False
                )
            return True
        except Exception as e:
            logger.error(f"Failed to save schedules: {e}")
            return False
    
    def _register_default_handlers(self):
        """Enregistre les handlers de livraison par défaut."""
        self._delivery_handlers["file"] = self._deliver_file
        self._delivery_handlers["callback"] = self._deliver_callback
    
    # ==================== Schedule Management ====================
    
    def add_schedule(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Ajoute une nouvelle planification.
        
        Args:
            config: Configuration du rapport planifié
                - name: Nom du rapport
                - report_type: "daily", "weekly", "monthly"
                - frequency: "daily", "weekly", "monthly"
                - hour: Heure d'exécution (0-23)
                - day_of_week: Jour pour weekly (0-6)
                - day_of_month: Jour pour monthly (1-31)
                - formats: ["json", "csv", "pdf"]
                - delivery_method: "file", "email", "webhook"
                - delivery_config: Configuration spécifique
                
        Returns:
            Planification créée
        """
        # Générer un ID unique
        schedule_id = str(uuid.uuid4())[:8]
        
        # Valider les paramètres requis
        required = ["name", "report_type"]
        for field in required:
            if field not in config:
                return {"error": f"Missing required field: {field}"}
        
        # Valider le type de rapport
        valid_types = ["daily", "weekly", "monthly"]
        if config["report_type"] not in valid_types:
            return {"error": f"Invalid report_type. Must be one of: {valid_types}"}
        
        # Créer la planification
        schedule = ReportSchedule(
            id=schedule_id,
            name=config["name"],
            report_type=config["report_type"],
            frequency=config.get("frequency", config["report_type"]),
            enabled=config.get("enabled", True),
            hour=config.get("hour", 8),
            day_of_week=config.get("day_of_week"),
            day_of_month=config.get("day_of_month"),
            formats=config.get("formats", ["json"]),
            delivery_method=config.get("delivery_method", "file"),
            delivery_config=config.get("delivery_config", {})
        )
        
        # Calculer la prochaine exécution
        schedule.next_run = self._calculate_next_run(schedule)
        
        # Sauvegarder
        self._schedules[schedule_id] = schedule
        self._save()
        
        logger.info(f"Added schedule: {schedule.name} ({schedule_id})")
        
        return {
            "success": True,
            "schedule": schedule.to_dict()
        }
    
    def remove_schedule(self, schedule_id: str) -> Dict[str, Any]:
        """
        Supprime une planification.
        
        Args:
            schedule_id: ID de la planification
            
        Returns:
            Résultat de la suppression
        """
        if schedule_id not in self._schedules:
            return {"error": f"Schedule not found: {schedule_id}"}
        
        schedule = self._schedules.pop(schedule_id)
        self._save()
        
        logger.info(f"Removed schedule: {schedule.name} ({schedule_id})")
        
        return {
            "success": True,
            "removed": schedule.to_dict()
        }
    
    def update_schedule(self, schedule_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
        """
        Met à jour une planification.
        
        Args:
            schedule_id: ID de la planification
            updates: Champs à mettre à jour
            
        Returns:
            Planification mise à jour
        """
        if schedule_id not in self._schedules:
            return {"error": f"Schedule not found: {schedule_id}"}
        
        schedule = self._schedules[schedule_id]
        
        # Mettre à jour les champs modifiables
        updatable = [
            "name", "enabled", "hour", "day_of_week", "day_of_month",
            "formats", "delivery_method", "delivery_config"
        ]
        
        for field in updatable:
            if field in updates:
                setattr(schedule, field, updates[field])
        
        schedule.updated_at = datetime.utcnow().isoformat() + "Z"
        schedule.next_run = self._calculate_next_run(schedule)
        
        self._save()
        
        return {
            "success": True,
            "schedule": schedule.to_dict()
        }
    
    def get_schedule(self, schedule_id: str) -> Optional[Dict[str, Any]]:
        """Récupère une planification par ID."""
        schedule = self._schedules.get(schedule_id)
        return schedule.to_dict() if schedule else None
    
    def list_schedules(self, enabled_only: bool = False) -> List[Dict[str, Any]]:
        """
        Liste toutes les planifications.
        
        Args:
            enabled_only: Ne retourner que les planifications actives
            
        Returns:
            Liste des planifications
        """
        schedules = list(self._schedules.values())
        
        if enabled_only:
            schedules = [s for s in schedules if s.enabled]
        
        return [s.to_dict() for s in sorted(schedules, key=lambda x: x.name)]
    
    def enable_schedule(self, schedule_id: str) -> Dict[str, Any]:
        """Active une planification."""
        return self.update_schedule(schedule_id, {"enabled": True})
    
    def disable_schedule(self, schedule_id: str) -> Dict[str, Any]:
        """Désactive une planification."""
        return self.update_schedule(schedule_id, {"enabled": False})
    
    # ==================== Execution ====================
    
    def run_pending(self) -> Dict[str, Any]:
        """
        Exécute tous les rapports en attente.
        
        Returns:
            Résultat de l'exécution
        """
        now = datetime.utcnow()
        results = {
            "executed": [],
            "skipped": [],
            "errors": [],
            "checked_at": now.isoformat() + "Z"
        }
        
        for schedule_id, schedule in self._schedules.items():
            if not schedule.enabled:
                results["skipped"].append({
                    "id": schedule_id,
                    "name": schedule.name,
                    "reason": "disabled"
                })
                continue
            
            if not schedule.next_run:
                schedule.next_run = self._calculate_next_run(schedule)
                self._save()
            
            # Vérifier si c'est l'heure
            try:
                next_run = datetime.fromisoformat(schedule.next_run.replace("Z", "+00:00")).replace(tzinfo=None)
                
                if now >= next_run:
                    result = self._execute_schedule(schedule)
                    
                    if result.get("success"):
                        results["executed"].append({
                            "id": schedule_id,
                            "name": schedule.name,
                            "report_type": schedule.report_type,
                            "files": result.get("files", [])
                        })
                    else:
                        results["errors"].append({
                            "id": schedule_id,
                            "name": schedule.name,
                            "error": result.get("error")
                        })
                else:
                    results["skipped"].append({
                        "id": schedule_id,
                        "name": schedule.name,
                        "reason": "not_due",
                        "next_run": schedule.next_run
                    })
                    
            except Exception as e:
                results["errors"].append({
                    "id": schedule_id,
                    "name": schedule.name,
                    "error": str(e)
                })
        
        return results
    
    def run_schedule(self, schedule_id: str) -> Dict[str, Any]:
        """
        Exécute immédiatement une planification spécifique.
        
        Args:
            schedule_id: ID de la planification
            
        Returns:
            Résultat de l'exécution
        """
        if schedule_id not in self._schedules:
            return {"error": f"Schedule not found: {schedule_id}"}
        
        return self._execute_schedule(self._schedules[schedule_id], force=True)
    
    def _execute_schedule(self, schedule: ReportSchedule, force: bool = False) -> Dict[str, Any]:
        """Exécute une planification."""
        logger.info(f"Executing schedule: {schedule.name}")
        
        try:
            if not self.report_generator:
                return {"error": "No report generator configured"}
            
            # Générer le rapport
            result = self.report_generator.generate_and_save(
                report_type=schedule.report_type,
                date=datetime.utcnow(),
                formats=schedule.formats
            )
            
            if "error" in result:
                schedule.last_error = result["error"]
                self._save()
                return result
            
            # Livrer le rapport
            delivery_result = self._deliver(schedule, result)
            
            # Mettre à jour les stats
            schedule.last_run = datetime.utcnow().isoformat() + "Z"
            schedule.next_run = self._calculate_next_run(schedule)
            schedule.run_count += 1
            schedule.last_error = None
            self._save()
            
            # Callback
            if self.on_report_generated:
                try:
                    self.on_report_generated(schedule.to_dict(), result)
                except Exception as e:
                    logger.error(f"Callback error: {e}")
            
            return {
                "success": True,
                "schedule_id": schedule.id,
                "report_type": schedule.report_type,
                "files": result.get("files", {}),
                "delivery": delivery_result
            }
            
        except Exception as e:
            logger.error(f"Schedule execution error: {e}")
            schedule.last_error = str(e)
            self._save()
            return {"error": str(e)}
    
    def _calculate_next_run(self, schedule: ReportSchedule) -> str:
        """Calcule la prochaine date d'exécution."""
        now = datetime.utcnow()
        
        if schedule.frequency == "daily":
            # Prochaine occurrence de l'heure spécifiée
            next_run = now.replace(hour=schedule.hour, minute=0, second=0, microsecond=0)
            if next_run <= now:
                next_run += timedelta(days=1)
                
        elif schedule.frequency == "weekly":
            # Prochain jour de la semaine à l'heure spécifiée
            target_dow = schedule.day_of_week or 0  # Défaut: Lundi
            days_ahead = target_dow - now.weekday()
            if days_ahead < 0:
                days_ahead += 7
            
            next_run = now.replace(hour=schedule.hour, minute=0, second=0, microsecond=0)
            next_run += timedelta(days=days_ahead)
            
            if next_run <= now:
                next_run += timedelta(weeks=1)
                
        elif schedule.frequency == "monthly":
            # Prochain jour du mois à l'heure spécifiée
            target_day = schedule.day_of_month or 1
            
            next_run = now.replace(day=min(target_day, 28), hour=schedule.hour, minute=0, second=0, microsecond=0)
            
            if next_run <= now:
                # Mois suivant
                if now.month == 12:
                    next_run = next_run.replace(year=now.year + 1, month=1)
                else:
                    next_run = next_run.replace(month=now.month + 1)
        else:
            # Custom - par défaut demain
            next_run = now + timedelta(days=1)
            next_run = next_run.replace(hour=schedule.hour, minute=0, second=0, microsecond=0)
        
        return next_run.isoformat() + "Z"
    
    # ==================== Delivery ====================
    
    def _deliver(self, schedule: ReportSchedule, result: Dict[str, Any]) -> Dict[str, Any]:
        """Livre le rapport selon la méthode configurée."""
        method = schedule.delivery_method
        
        if method not in self._delivery_handlers:
            return {"error": f"Unknown delivery method: {method}"}
        
        handler = self._delivery_handlers[method]
        return handler(schedule, result)
    
    def _deliver_file(self, schedule: ReportSchedule, result: Dict[str, Any]) -> Dict[str, Any]:
        """Livraison par fichier (déjà fait par generate_and_save)."""
        return {
            "method": "file",
            "files": result.get("files", {})
        }
    
    def _deliver_callback(self, schedule: ReportSchedule, result: Dict[str, Any]) -> Dict[str, Any]:
        """Livraison par callback."""
        callback = schedule.delivery_config.get("callback")
        if callback and callable(callback):
            try:
                callback(result)
                return {"method": "callback", "success": True}
            except Exception as e:
                return {"method": "callback", "error": str(e)}
        return {"method": "callback", "error": "No callback configured"}
    
    def register_delivery_handler(self, method: str, handler: Callable):
        """
        Enregistre un handler de livraison personnalisé.
        
        Args:
            method: Nom de la méthode
            handler: Fonction(schedule, result) -> Dict
        """
        self._delivery_handlers[method] = handler
        logger.info(f"Registered delivery handler: {method}")
    
    # ==================== Quick Setup ====================
    
    def setup_daily_report(self, name: str = "Daily Report", hour: int = 8) -> Dict[str, Any]:
        """Configure rapidement un rapport quotidien."""
        return self.add_schedule({
            "name": name,
            "report_type": "daily",
            "frequency": "daily",
            "hour": hour,
            "formats": ["json", "csv"]
        })
    
    def setup_weekly_report(
        self, 
        name: str = "Weekly Report", 
        day_of_week: int = 0, 
        hour: int = 9
    ) -> Dict[str, Any]:
        """Configure rapidement un rapport hebdomadaire."""
        return self.add_schedule({
            "name": name,
            "report_type": "weekly",
            "frequency": "weekly",
            "hour": hour,
            "day_of_week": day_of_week,
            "formats": ["json", "csv", "pdf"]
        })
    
    def setup_monthly_report(
        self, 
        name: str = "Monthly Report", 
        day_of_month: int = 1, 
        hour: int = 10
    ) -> Dict[str, Any]:
        """Configure rapidement un rapport mensuel."""
        return self.add_schedule({
            "name": name,
            "report_type": "monthly",
            "frequency": "monthly",
            "hour": hour,
            "day_of_month": day_of_month,
            "formats": ["json", "csv", "pdf"]
        })
    
    # ==================== Stats ====================
    
    def get_stats(self) -> Dict[str, Any]:
        """Retourne les statistiques des planifications."""
        schedules = list(self._schedules.values())
        
        enabled = sum(1 for s in schedules if s.enabled)
        total_runs = sum(s.run_count for s in schedules)
        
        # Prochaines exécutions
        upcoming = []
        for s in schedules:
            if s.enabled and s.next_run:
                upcoming.append({
                    "id": s.id,
                    "name": s.name,
                    "next_run": s.next_run
                })
        
        upcoming.sort(key=lambda x: x["next_run"])
        
        # Dernières exécutions
        recent = []
        for s in schedules:
            if s.last_run:
                recent.append({
                    "id": s.id,
                    "name": s.name,
                    "last_run": s.last_run,
                    "had_error": s.last_error is not None
                })
        
        recent.sort(key=lambda x: x["last_run"], reverse=True)
        
        return {
            "total_schedules": len(schedules),
            "enabled_schedules": enabled,
            "disabled_schedules": len(schedules) - enabled,
            "total_runs": total_runs,
            "upcoming": upcoming[:5],
            "recent_runs": recent[:5],
            "by_type": {
                "daily": sum(1 for s in schedules if s.report_type == "daily"),
                "weekly": sum(1 for s in schedules if s.report_type == "weekly"),
                "monthly": sum(1 for s in schedules if s.report_type == "monthly")
            }
        }


# Export
__all__ = ['ScheduledReportManager', 'ReportSchedule', 'ScheduleFrequency', 'DeliveryMethod']
