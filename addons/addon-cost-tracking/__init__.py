#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
addon-cost-tracking - Cost tracking and ROI calculation for Camoufox Optimizer.

Features:
- Track proxy costs per session
- Track captcha solving costs
- Calculate ROI per site/profile
- Budget management with alerts
- Cost reporting and export

Usage:
    from addons.addon_cost_tracking import CostTracker
    
    tracker = CostTracker()
    tracker.record_proxy_cost(session_id, 0.05)
    tracker.record_captcha_cost(session_id, 0.002)
    roi = tracker.calculate_roi(session_id, revenue=100)
"""

import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional, List, Callable
from dataclasses import dataclass, asdict, field
from datetime import datetime, date
from collections import defaultdict

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_config, save_config, setup_logger
from addons.common.flask_utils import HAS_FLASK, Blueprint, request, jsonify

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
BASE_DIR = _paths["base_dir"]
DATA_DIR = _paths["data_dir"]
logger = setup_logger("addon-cost-tracking")

# Paths
CONFIG_PATH = DATA_DIR / "addon_cost_tracking_config.json"
COSTS_PATH = DATA_DIR / "cost_records.json"

# Default configuration
DEFAULT_CONFIG = {
    "enabled": True,
    "currency": "EUR",
    "track_proxy_costs": True,
    "track_captcha_costs": True,
    "budget_alerts": True,
    "daily_budget": 50.0,
    "monthly_budget": 500.0,
    "alert_threshold_percent": 80,
    "cost_rates": {
        "proxy_per_gb": 2.0,
        "proxy_per_request": 0.001,
        "captcha_recaptcha_v2": 0.002,
        "captcha_recaptcha_v3": 0.002,
        "captcha_hcaptcha": 0.002,
        "captcha_funcaptcha": 0.003
    }
}


@dataclass
class CostRecord:
    """Individual cost record."""
    id: str
    session_id: str
    timestamp: str
    cost_type: str  # proxy, captcha, other
    amount: float
    currency: str
    description: str = ""
    site: str = ""
    profile: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SessionCosts:
    """Costs for a single session."""
    session_id: str
    site: str
    profile: str
    started_at: str
    ended_at: Optional[str] = None
    proxy_cost: float = 0.0
    captcha_cost: float = 0.0
    other_cost: float = 0.0
    total_cost: float = 0.0
    revenue: float = 0.0
    roi: float = 0.0
    success: bool = False


class CostTracker:
    """
    Track and analyze costs across checkout sessions.
    """
    
    def __init__(self, config_path: Path = None):
        """Initialize cost tracker."""
        self.config_path = config_path or CONFIG_PATH
        self.costs_path = COSTS_PATH
        self.config = self._load_config()
        self.records: List[CostRecord] = []
        self.sessions: Dict[str, SessionCosts] = {}
        self._load_records()
    
    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from file."""
        if self.config_path.exists():
            try:
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                return {**DEFAULT_CONFIG, **config}
            except Exception as e:
                logger.warning(f"Could not load config: {e}")
        return DEFAULT_CONFIG.copy()
    
    def _save_config(self):
        """Save configuration to file."""
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=2)
        except Exception as e:
            logger.error(f"Could not save config: {e}")
    
    def _load_records(self):
        """Load cost records from file."""
        if self.costs_path.exists():
            try:
                with open(self.costs_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                for record_data in data.get("records", []):
                    self.records.append(CostRecord(**record_data))
                for session_id, session_data in data.get("sessions", {}).items():
                    self.sessions[session_id] = SessionCosts(**session_data)
            except Exception as e:
                logger.warning(f"Could not load records: {e}")
    
    def _save_records(self):
        """Save cost records to file."""
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            data = {
                "records": [asdict(r) for r in self.records[-10000:]],  # Keep last 10k
                "sessions": {k: asdict(v) for k, v in list(self.sessions.items())[-1000:]}
            }
            with open(self.costs_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            logger.error(f"Could not save records: {e}")
    
    def start_session(
        self,
        session_id: str,
        site: str = "",
        profile: str = ""
    ) -> SessionCosts:
        """Start tracking costs for a session."""
        session = SessionCosts(
            session_id=session_id,
            site=site,
            profile=profile,
            started_at=datetime.now().isoformat()
        )
        self.sessions[session_id] = session
        return session
    
    def end_session(
        self,
        session_id: str,
        success: bool = False,
        revenue: float = 0.0
    ) -> Optional[SessionCosts]:
        """End a session and calculate final costs."""
        if session_id not in self.sessions:
            return None
        
        session = self.sessions[session_id]
        session.ended_at = datetime.now().isoformat()
        session.success = success
        session.revenue = revenue
        session.total_cost = session.proxy_cost + session.captcha_cost + session.other_cost
        
        if session.total_cost > 0:
            session.roi = ((session.revenue - session.total_cost) / session.total_cost) * 100
        elif session.revenue > 0:
            session.roi = 100.0
        
        self._save_records()
        return session
    
    def record_cost(
        self,
        session_id: str,
        cost_type: str,
        amount: float,
        description: str = "",
        metadata: Dict[str, Any] = None
    ):
        """Record a cost for a session."""
        record = CostRecord(
            id=f"cost_{int(datetime.now().timestamp() * 1000)}",
            session_id=session_id,
            timestamp=datetime.now().isoformat(),
            cost_type=cost_type,
            amount=amount,
            currency=self.config.get("currency", "EUR"),
            description=description,
            site=self.sessions.get(session_id, SessionCosts("", "", "", "")).site,
            profile=self.sessions.get(session_id, SessionCosts("", "", "", "")).profile,
            metadata=metadata or {}
        )
        self.records.append(record)
        
        # Update session totals
        if session_id in self.sessions:
            session = self.sessions[session_id]
            if cost_type == "proxy":
                session.proxy_cost += amount
            elif cost_type == "captcha":
                session.captcha_cost += amount
            else:
                session.other_cost += amount
        
        # Check budget alerts
        self._check_budget_alerts()
    
    def record_proxy_cost(self, session_id: str, amount: float, description: str = ""):
        """Record a proxy cost."""
        self.record_cost(session_id, "proxy", amount, description)
    
    def record_captcha_cost(
        self,
        session_id: str,
        captcha_type: str = "recaptcha_v2",
        count: int = 1
    ):
        """Record a captcha solving cost."""
        rate_key = f"captcha_{captcha_type}"
        rate = self.config.get("cost_rates", {}).get(rate_key, 0.002)
        amount = rate * count
        self.record_cost(session_id, "captcha", amount, f"{count}x {captcha_type}")
    
    def calculate_roi(
        self,
        session_id: str = None,
        site: str = None,
        profile: str = None,
        period_days: int = None
    ) -> Dict[str, Any]:
        """
        Calculate ROI for sessions.
        
        Args:
            session_id: Specific session
            site: Filter by site
            profile: Filter by profile
            period_days: Only include sessions from last N days
        """
        sessions = list(self.sessions.values())
        
        # Filter sessions
        if session_id:
            sessions = [s for s in sessions if s.session_id == session_id]
        if site:
            sessions = [s for s in sessions if s.site == site]
        if profile:
            sessions = [s for s in sessions if s.profile == profile]
        if period_days:
            cutoff = datetime.now().timestamp() - (period_days * 86400)
            sessions = [
                s for s in sessions 
                if datetime.fromisoformat(s.started_at).timestamp() > cutoff
            ]
        
        if not sessions:
            return {"error": "No sessions found"}
        
        total_cost = sum(s.total_cost for s in sessions)
        total_revenue = sum(s.revenue for s in sessions)
        successful = sum(1 for s in sessions if s.success)
        
        return {
            "sessions": len(sessions),
            "successful": successful,
            "success_rate": (successful / len(sessions)) * 100 if sessions else 0,
            "total_cost": round(total_cost, 2),
            "total_revenue": round(total_revenue, 2),
            "profit": round(total_revenue - total_cost, 2),
            "roi": round(((total_revenue - total_cost) / total_cost) * 100, 2) if total_cost > 0 else 0,
            "avg_cost_per_session": round(total_cost / len(sessions), 4) if sessions else 0,
            "cost_per_success": round(total_cost / successful, 2) if successful > 0 else 0,
            "currency": self.config.get("currency", "EUR")
        }
    
    def get_daily_costs(self, days: int = 30) -> List[Dict[str, Any]]:
        """Get costs aggregated by day."""
        daily = defaultdict(lambda: {"proxy": 0.0, "captcha": 0.0, "other": 0.0, "total": 0.0})
        
        cutoff = datetime.now().timestamp() - (days * 86400)
        
        for record in self.records:
            record_time = datetime.fromisoformat(record.timestamp).timestamp()
            if record_time < cutoff:
                continue
            
            day = record.timestamp[:10]
            daily[day][record.cost_type] += record.amount
            daily[day]["total"] += record.amount
        
        return [
            {"date": day, **costs}
            for day, costs in sorted(daily.items())
        ]
    
    def get_costs_by_site(self) -> Dict[str, Dict[str, float]]:
        """Get costs aggregated by site."""
        by_site = defaultdict(lambda: {"proxy": 0.0, "captcha": 0.0, "other": 0.0, "total": 0.0, "sessions": 0})
        
        for record in self.records:
            site = record.site or "unknown"
            by_site[site][record.cost_type] += record.amount
            by_site[site]["total"] += record.amount
        
        for session in self.sessions.values():
            site = session.site or "unknown"
            by_site[site]["sessions"] += 1
        
        return dict(by_site)
    
    def _check_budget_alerts(self):
        """Check if budget thresholds are exceeded."""
        if not self.config.get("budget_alerts"):
            return
        
        threshold = self.config.get("alert_threshold_percent", 80) / 100
        
        # Check daily budget
        today = date.today().isoformat()
        daily_costs = sum(
            r.amount for r in self.records 
            if r.timestamp.startswith(today)
        )
        daily_budget = self.config.get("daily_budget", 50.0)
        
        if daily_costs >= daily_budget * threshold:
            logger.warning(f"Daily budget alert: {daily_costs:.2f}/{daily_budget:.2f}")
        
        # Check monthly budget
        month = date.today().isoformat()[:7]
        monthly_costs = sum(
            r.amount for r in self.records 
            if r.timestamp.startswith(month)
        )
        monthly_budget = self.config.get("monthly_budget", 500.0)
        
        if monthly_costs >= monthly_budget * threshold:
            logger.warning(f"Monthly budget alert: {monthly_costs:.2f}/{monthly_budget:.2f}")
    
    def get_budget_status(self) -> Dict[str, Any]:
        """Get current budget status."""
        today = date.today().isoformat()
        month = date.today().isoformat()[:7]
        
        daily_costs = sum(r.amount for r in self.records if r.timestamp.startswith(today))
        monthly_costs = sum(r.amount for r in self.records if r.timestamp.startswith(month))
        
        daily_budget = self.config.get("daily_budget", 50.0)
        monthly_budget = self.config.get("monthly_budget", 500.0)
        
        return {
            "daily": {
                "spent": round(daily_costs, 2),
                "budget": daily_budget,
                "remaining": round(daily_budget - daily_costs, 2),
                "percent_used": round((daily_costs / daily_budget) * 100, 1) if daily_budget > 0 else 0
            },
            "monthly": {
                "spent": round(monthly_costs, 2),
                "budget": monthly_budget,
                "remaining": round(monthly_budget - monthly_costs, 2),
                "percent_used": round((monthly_costs / monthly_budget) * 100, 1) if monthly_budget > 0 else 0
            },
            "currency": self.config.get("currency", "EUR")
        }
    
    def set_budget(self, daily: float = None, monthly: float = None):
        """Set budget limits."""
        if daily is not None:
            self.config["daily_budget"] = daily
        if monthly is not None:
            self.config["monthly_budget"] = monthly
        self._save_config()
    
    def export_report(self, period_days: int = 30) -> Dict[str, Any]:
        """Export a cost report."""
        return {
            "period_days": period_days,
            "generated_at": datetime.now().isoformat(),
            "roi": self.calculate_roi(period_days=period_days),
            "daily_costs": self.get_daily_costs(period_days),
            "by_site": self.get_costs_by_site(),
            "budget_status": self.get_budget_status()
        }
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cost tracking statistics."""
        return {
            "total_records": len(self.records),
            "total_sessions": len(self.sessions),
            "budget_status": self.get_budget_status()
        }


# Global instance
_tracker: Optional[CostTracker] = None

def get_tracker() -> CostTracker:
    """Get or create CostTracker instance."""
    global _tracker
    if _tracker is None:
        _tracker = CostTracker()
    return _tracker


# Hook functions for addon system
def _on_before_run(profile_name: str, urls: List[str], config: Dict, **kwargs):
    """Hook: Start tracking costs for a session."""
    session_id = f"{profile_name}_{int(datetime.now().timestamp())}"
    site = config.get("domains", ["unknown"])[0] if config else "unknown"
    get_tracker().start_session(session_id, site=site, profile=profile_name)
    # Store session_id in config for later reference
    config["_cost_session_id"] = session_id

def _on_checkout_success(profile_name: str, urls: List[str], **kwargs):
    """Hook: End session as successful."""
    # Would need session_id passed through
    pass

def _on_checkout_failure(profile_name: str, urls: List[str], **kwargs):
    """Hook: End session as failed."""
    pass


# Flask API routes
if HAS_FLASK:
    bp = Blueprint('costs', __name__, url_prefix='/api/costs')
    
    @bp.route('/sessions', methods=['GET'])
    def list_sessions():
        sessions = list(get_tracker().sessions.values())
        return jsonify([asdict(s) for s in sessions[-100:]])
    
    @bp.route('/sessions/<session_id>', methods=['GET'])
    def get_session(session_id):
        session = get_tracker().sessions.get(session_id)
        if session:
            return jsonify(asdict(session))
        return jsonify({"error": "Session not found"}), 404
    
    @bp.route('/record', methods=['POST'])
    def record_cost():
        data = request.get_json()
        get_tracker().record_cost(
            session_id=data['session_id'],
            cost_type=data.get('cost_type', 'other'),
            amount=data['amount'],
            description=data.get('description', '')
        )
        return jsonify({"success": True})
    
    @bp.route('/roi', methods=['GET'])
    def calculate_roi():
        site = request.args.get('site')
        profile = request.args.get('profile')
        days = request.args.get('days', 30, type=int)
        return jsonify(get_tracker().calculate_roi(site=site, profile=profile, period_days=days))
    
    @bp.route('/daily', methods=['GET'])
    def get_daily():
        days = request.args.get('days', 30, type=int)
        return jsonify(get_tracker().get_daily_costs(days))
    
    @bp.route('/by-site', methods=['GET'])
    def get_by_site():
        return jsonify(get_tracker().get_costs_by_site())
    
    @bp.route('/budget', methods=['GET'])
    def get_budget():
        return jsonify(get_tracker().get_budget_status())
    
    @bp.route('/budget', methods=['POST'])
    def set_budget():
        data = request.get_json()
        get_tracker().set_budget(
            daily=data.get('daily'),
            monthly=data.get('monthly')
        )
        return jsonify({"success": True})
    
    @bp.route('/report', methods=['GET'])
    def export_report():
        days = request.args.get('days', 30, type=int)
        return jsonify(get_tracker().export_report(days))
    
    @bp.route('/stats', methods=['GET'])
    def get_stats():
        return jsonify(get_tracker().get_stats())


def register(register_hook: Callable) -> None:
    """Enregistre les hooks de l'add-on."""
    logger.info("addon-cost-tracking registered")
    if callable(register_hook):
        register_hook("before_run", _on_before_run)
        register_hook("on_checkout_success", _on_checkout_success)
        register_hook("on_checkout_failure", _on_checkout_failure)
