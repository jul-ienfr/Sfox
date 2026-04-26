"""
Result Tracker - Track and analyze test results.
"""

import json
import logging
import threading
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, List
from collections import defaultdict

try:
    from .constants import is_success
    from .security import _restrict_file_permissions
except ImportError:
    from constants import is_success
    try:
        from security import _restrict_file_permissions
    except ImportError:
        _restrict_file_permissions = None

logger = logging.getLogger("addon-card-checker.result_tracker")


class ResultTracker:
    """Track test results and provide statistics."""
    
    RESULTS_FILE = "card_test_results.json"
    SESSIONS_FILE = "card_test_sessions.json"
    
    def __init__(self, data_dir: Path, socketio=None):
        self.data_dir = Path(data_dir)
        self.results_file = self.data_dir / self.RESULTS_FILE
        self.sessions_file = self.data_dir / self.SESSIONS_FILE
        self.socketio = socketio

        # Thread-safety (P0-CRITIQUE FIX)
        self._lock = threading.RLock()

        self._results: Dict[str, Dict[str, Any]] = {}
        self._sessions: Dict[str, Dict[str, Any]] = {}
        self._load()
    
    def _load(self):
        """Load results and sessions from files."""
        with self._lock:
            # Load results
            if self.results_file.exists():
                try:
                    with open(self.results_file, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        self._results = {r['id']: r for r in data}
                    logger.info(f"Loaded {len(self._results)} results")
                except Exception as e:
                    logger.error(f"Failed to load results: {e}")

            # Load sessions
            if self.sessions_file.exists():
                try:
                    with open(self.sessions_file, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        self._sessions = {s['id']: s for s in data}
                    logger.info(f"Loaded {len(self._sessions)} sessions")
                except Exception as e:
                    logger.error(f"Failed to load sessions: {e}")
    
    def _save_results(self):
        """Save results to file."""
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            with open(self.results_file, 'w', encoding='utf-8') as f:
                json.dump(list(self._results.values()), f, indent=2, ensure_ascii=False)
            if _restrict_file_permissions:
                if not _restrict_file_permissions(self.results_file):
                    logger.warning(f"Could not restrict permissions on {self.results_file}")
            return True
        except Exception as e:
            logger.error(f"Failed to save results: {e}")
            return False

    def _save_sessions(self):
        """Save sessions to file."""
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            with open(self.sessions_file, 'w', encoding='utf-8') as f:
                json.dump(list(self._sessions.values()), f, indent=2, ensure_ascii=False)
            if _restrict_file_permissions:
                if not _restrict_file_permissions(self.sessions_file):
                    logger.warning(f"Could not restrict permissions on {self.sessions_file}")
            return True
        except Exception as e:
            logger.error(f"Failed to save sessions: {e}")
            return False
    
    # ==================== Results CRUD ====================
    
    def add_result(self, result: Dict[str, Any]) -> bool:
        """Add a test result."""
        with self._lock:
            result_id = result.get("id")
            if not result_id:
                return False

            self._results[result_id] = result
            self._save_results()

            # Emit real-time update
            if self.socketio:
                try:
                    self.socketio.emit('card_checker_result', result)
                except Exception as e:
                    logger.error(f"Error: {e}", exc_info=True)
            return True
    
    def get_result(self, result_id: str) -> Optional[Dict[str, Any]]:
        """Get a result by ID."""
        with self._lock:
            return self._results.get(result_id)
    
    def get_results(
        self,
        card_id: Optional[str] = None,
        site_config: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        """Get results with optional filters."""
        with self._lock:
            results = list(self._results.values())

            # Apply filters
            if card_id:
                results = [r for r in results if r.get("card_id") == card_id]
            if site_config:
                results = [r for r in results if r.get("site_config") == site_config]
            if status:
                results = [r for r in results if r.get("status") == status]

            # Sort by date (newest first)
            results.sort(key=lambda x: x.get("tested_at", ""), reverse=True)

            # Pagination
            return results[offset:offset + limit]
    
    def get_results_for_card(self, card_id: str) -> List[Dict[str, Any]]:
        """Get all results for a card."""
        with self._lock:
            return self.get_results(card_id=card_id, limit=1000)
    
    def delete_result(self, result_id: str) -> bool:
        """Delete a result."""
        with self._lock:
            if result_id in self._results:
                del self._results[result_id]
                self._save_results()
                return True
            return False
    
    def delete_results_for_card(self, card_id: str) -> int:
        """Delete all results for a card."""
        with self._lock:
            to_delete = [r_id for r_id, r in self._results.items() if r.get("card_id") == card_id]
            for r_id in to_delete:
                del self._results[r_id]

            if to_delete:
                self._save_results()

            return len(to_delete)
    
    # ==================== Sessions CRUD ====================
    
    def save_session(self, session) -> bool:
        """Save a session."""
        with self._lock:
            session_dict = session.to_dict() if hasattr(session, 'to_dict') else session
            session_id = session_dict.get("id")
            if not session_id:
                return False

            self._sessions[session_id] = session_dict
            self._save_sessions()
            return True
    
    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Get a session by ID."""
        with self._lock:
            return self._sessions.get(session_id)
    
    def get_sessions(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Get recent sessions."""
        with self._lock:
            sessions = list(self._sessions.values())
            sessions.sort(key=lambda x: x.get("started_at", ""), reverse=True)
            return sessions[:limit]
    
    def delete_session(self, session_id: str) -> bool:
        """Delete a session."""
        with self._lock:
            if session_id in self._sessions:
                del self._sessions[session_id]
                self._save_sessions()
                return True
            return False
    
    # ==================== Statistics ====================
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get comprehensive statistics."""
        with self._lock:
            results = list(self._results.values())

            if not results:
                return {
                    "total_tests": 0,
                    "success_rate": 0,
                    "by_status": {},
                    "by_error_code": {},
                    "by_site": {},
                    "avg_duration_ms": 0
                }

            # Basic counts
            total = len(results)
            by_status = defaultdict(int)
            by_error_code = defaultdict(int)
            by_site = defaultdict(lambda: {"total": 0, "success": 0, "failed": 0})
            total_duration = 0

            for r in results:
                status = r.get("status", "unknown")
                by_status[status] += 1

                if r.get("error_code"):
                    by_error_code[r["error_code"]] += 1

                site = r.get("site_name", r.get("site_config", "unknown"))
                by_site[site]["total"] += 1
                if is_success(status):
                    by_site[site]["success"] += 1
                else:
                    by_site[site]["failed"] += 1

                total_duration += r.get("duration_ms", 0)

            success_count = sum(count for status, count in by_status.items() if is_success(status))
            success_rate = (success_count / total) * 100 if total > 0 else 0

            # Calculate site success rates
            for site in by_site.values():
                site["success_rate"] = (site["success"] / max(site["total"], 1)) * 100

            return {
                "total_tests": total,
                "success_count": success_count,
                "failed_count": total - success_count,
                "success_rate": round(success_rate, 2),
                "by_status": dict(by_status),
                "by_error_code": dict(by_error_code),
                "by_site": dict(by_site),
                "avg_duration_ms": int(total_duration / max(total, 1)),
                "total_duration_ms": total_duration
            }
    
    def get_card_site_matrix(self) -> Dict[str, Dict[str, str]]:
        """
        Get a matrix of card results per site.
        Returns: {card_id: {site: status}}
        """
        with self._lock:
            matrix = defaultdict(dict)

            for result in self._results.values():
                card_id = result.get("card_id")
                site = result.get("site_name", result.get("site_config", "unknown"))
                status = result.get("status", "unknown")

                if card_id:
                    # Keep most recent result per card/site
                    matrix[card_id][site] = status

            return dict(matrix)
    
    def get_error_distribution(self) -> Dict[str, Any]:
        """Get error distribution statistics."""
        with self._lock:
            error_counts = defaultdict(int)
            category_counts = defaultdict(int)

            for result in self._results.values():
                if result.get("error_code"):
                    error_counts[result["error_code"]] += 1
                if result.get("error_category"):
                    category_counts[result["error_category"]] += 1

            # Sort by count
            sorted_errors = sorted(error_counts.items(), key=lambda x: x[1], reverse=True)
            sorted_categories = sorted(category_counts.items(), key=lambda x: x[1], reverse=True)

            return {
                "by_code": dict(sorted_errors[:20]),  # Top 20
                "by_category": dict(sorted_categories),
                "total_errors": sum(error_counts.values())
            }
    
    def get_timeline(self, days: int = 7) -> List[Dict[str, Any]]:
        """Get test results timeline for the last X days."""
        with self._lock:
            from datetime import timedelta

            cutoff = datetime.utcnow() - timedelta(days=days)
            daily_stats = defaultdict(lambda: {"total": 0, "success": 0, "failed": 0})

            for result in self._results.values():
                try:
                    tested_at = result.get("tested_at", "")
                    if not tested_at:
                        continue

                    date = datetime.fromisoformat(tested_at.replace("Z", ""))
                    if date < cutoff:
                        continue

                    day_key = date.strftime("%Y-%m-%d")
                    daily_stats[day_key]["total"] += 1

                    if is_success(result.get("status", "")):
                        daily_stats[day_key]["success"] += 1
                    else:
                        daily_stats[day_key]["failed"] += 1

                except (ValueError, TypeError):
                    continue

            # Convert to sorted list
            timeline = []
            for day in sorted(daily_stats.keys()):
                stats = daily_stats[day]
                stats["date"] = day
                stats["success_rate"] = (stats["success"] / max(stats["total"], 1)) * 100
                timeline.append(stats)

            return timeline
    
    def get_best_cards(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get cards with highest success rate."""
        with self._lock:
            card_stats = defaultdict(lambda: {"total": 0, "success": 0})

            for result in self._results.values():
                card_id = result.get("card_id")
                if not card_id:
                    continue

                card_stats[card_id]["total"] += 1
                if is_success(result.get("status", "")):
                    card_stats[card_id]["success"] += 1

            # Calculate success rates
            cards = []
            for card_id, stats in card_stats.items():
                if stats["total"] >= 2:  # Minimum 2 tests
                    cards.append({
                        "card_id": card_id,
                        "total_tests": stats["total"],
                        "success_count": stats["success"],
                        "success_rate": (stats["success"] / stats["total"]) * 100
                    })

            # Sort by success rate
            cards.sort(key=lambda x: (x["success_rate"], x["total_tests"]), reverse=True)

            return cards[:limit]
    
    def get_best_sites(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get sites with highest success rate."""
        with self._lock:
            site_stats = defaultdict(lambda: {"total": 0, "success": 0})

            for result in self._results.values():
                site = result.get("site_name", result.get("site_config"))
                if not site:
                    continue

                site_stats[site]["total"] += 1
                if is_success(result.get("status", "")):
                    site_stats[site]["success"] += 1

            # Calculate success rates
            sites = []
            for site, stats in site_stats.items():
                if stats["total"] >= 2:
                    sites.append({
                        "site": site,
                        "total_tests": stats["total"],
                        "success_count": stats["success"],
                        "success_rate": (stats["success"] / stats["total"]) * 100
                    })

            sites.sort(key=lambda x: (x["success_rate"], x["total_tests"]), reverse=True)

            return sites[:limit]
    
    # ==================== Cleanup ====================
    
    def cleanup_old(self, days: int = 90) -> int:
        """Delete results older than X days."""
        with self._lock:
            from datetime import timedelta

            cutoff = datetime.utcnow() - timedelta(days=days)
            deleted = 0

            to_delete = []
            for result_id, result in self._results.items():
                try:
                    tested_at = result.get("tested_at", "")
                    if not tested_at:
                        continue

                    date = datetime.fromisoformat(tested_at.replace("Z", ""))
                    if date < cutoff:
                        to_delete.append(result_id)

                except (ValueError, TypeError):
                    continue

            for result_id in to_delete:
                del self._results[result_id]
                deleted += 1

            if deleted > 0:
                self._save_results()

            return deleted
    
    def count(self) -> Dict[str, int]:
        """Get counts."""
        with self._lock:
            return {
                "results": len(self._results),
                "sessions": len(self._sessions)
            }
    
    def delete_all_results(self) -> int:
        """Delete all results."""
        with self._lock:
            count = len(self._results)
            self._results.clear()
            self._save_results()
            return count

    def delete_results_by_mode(self, mode: str) -> int:
        """Delete all results for a specific execution mode (simulation/real/preflight/dry_run)."""
        with self._lock:
            to_delete = [
                rid for rid, r in self._results.items()
                if r.get("mode", "simulation") == mode
            ]
            for rid in to_delete:
                del self._results[rid]
            if to_delete:
                self._save_results()
            return len(to_delete)
    
    # ==================== Export ====================
    
    def export_csv(self, include_cards: bool = False) -> str:
        """Export results as CSV string."""
        with self._lock:
            import csv
            from io import StringIO

            output = StringIO()
            fieldnames = [
                "id", "card_id", "site_config", "site_name", "status",
                "error_code", "error_message", "error_category",
                "duration_ms", "tested_at", "retry_count"
            ]

            writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction='ignore')
            writer.writeheader()

            for result in self._results.values():
                writer.writerow(result)

            return output.getvalue()
    
    def export_json(self) -> Dict[str, Any]:
        """Export all data as JSON structure."""
        with self._lock:
            return {
                "exported_at": datetime.utcnow().isoformat() + "Z",
                "statistics": self.get_statistics(),
                "results": list(self._results.values()),
                "sessions": list(self._sessions.values())
            }
    
    def export_matrix_csv(self) -> str:
        """Export card/site matrix as CSV."""
        with self._lock:
            import csv
            from io import StringIO

            matrix = self.get_card_site_matrix()

            if not matrix:
                return "card_id\n"

            # Get all unique sites
            all_sites = set()
            for sites in matrix.values():
                all_sites.update(sites.keys())
            all_sites = sorted(list(all_sites))

            output = StringIO()
            fieldnames = ["card_id"] + all_sites
            writer = csv.DictWriter(output, fieldnames=fieldnames)
            writer.writeheader()

            for card_id, sites in matrix.items():
                row = {"card_id": card_id}
                for site in all_sites:
                    status = sites.get(site, "")
                    row[site] = "✓" if is_success(status) else ("✗" if status else "-")
                writer.writerow(row)

            return output.getvalue()
