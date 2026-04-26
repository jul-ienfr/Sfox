"""
Screenshot Manager - Capture and manage screenshots during card tests.
"""

import os
import json
import base64
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, List

logger = logging.getLogger("addon-card-checker.screenshot_manager")


class ScreenshotManager:
    """Manage screenshots for card testing."""
    
    def __init__(self, screenshot_dir: Path):
        self.screenshot_dir = Path(screenshot_dir)
        self.screenshot_dir.mkdir(parents=True, exist_ok=True)
        self._metadata_file = self.screenshot_dir / "metadata.json"
        self._metadata: Dict[str, Any] = self._load_metadata()
    
    def _load_metadata(self) -> Dict[str, Any]:
        """Load screenshot metadata."""
        if self._metadata_file.exists():
            try:
                with open(self._metadata_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Error: {e}", exc_info=True)
        return {"screenshots": {}}
    
    def _save_metadata(self):
        """Save screenshot metadata."""
        try:
            with open(self._metadata_file, 'w', encoding='utf-8') as f:
                json.dump(self._metadata, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save metadata: {e}")
    
    def capture(
        self,
        page,  # Playwright page or similar
        card_id: str,
        test_id: str,
        stage: str = "checkout",  # before, during, after, error
        site_name: str = "",
        extra_info: Optional[Dict[str, Any]] = None
    ) -> Optional[str]:
        """
        Capture a screenshot.
        
        Args:
            page: Browser page object
            card_id: Card ID
            test_id: Test/result ID
            stage: Screenshot stage (before, during, after, error)
            site_name: Site name
            extra_info: Additional metadata
        
        Returns:
            Path to saved screenshot or None
        """
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S_%f")
        filename = f"{card_id}_{test_id}_{stage}_{timestamp}.png"
        filepath = self.screenshot_dir / filename
        
        try:
            # Try different screenshot methods
            if hasattr(page, 'screenshot'):
                # Playwright
                page.screenshot(path=str(filepath), full_page=True)
            elif hasattr(page, 'save_screenshot'):
                # Selenium
                page.save_screenshot(str(filepath))
            elif hasattr(page, 'get_screenshot_as_file'):
                # Selenium alternative
                page.get_screenshot_as_file(str(filepath))
            else:
                logger.warning("No compatible screenshot method found")
                return None
            
            # Store metadata
            meta = {
                "filename": filename,
                "card_id": card_id,
                "test_id": test_id,
                "stage": stage,
                "site_name": site_name,
                "captured_at": datetime.utcnow().isoformat() + "Z",
                "extra": extra_info or {}
            }
            
            self._metadata["screenshots"][filename] = meta
            self._save_metadata()
            
            logger.info(f"Screenshot captured: {filename}")
            return str(filepath)
            
        except Exception as e:
            logger.error(f"Failed to capture screenshot: {e}")
            return None
    
    def capture_base64(
        self,
        page,
        card_id: str,
        test_id: str,
        stage: str = "checkout"
    ) -> Optional[str]:
        """Capture screenshot as base64."""
        try:
            if hasattr(page, 'screenshot'):
                # Playwright
                screenshot_bytes = page.screenshot(full_page=True)
            elif hasattr(page, 'get_screenshot_as_png'):
                # Selenium
                screenshot_bytes = page.get_screenshot_as_png()
            else:
                return None
            
            return base64.b64encode(screenshot_bytes).decode('utf-8')
            
        except Exception as e:
            logger.error(f"Failed to capture base64 screenshot: {e}")
            return None
    
    def get_screenshots(
        self,
        card_id: Optional[str] = None,
        test_id: Optional[str] = None,
        stage: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Get screenshots with optional filters."""
        results = []
        
        for filename, meta in self._metadata.get("screenshots", {}).items():
            if card_id and meta.get("card_id") != card_id:
                continue
            if test_id and meta.get("test_id") != test_id:
                continue
            if stage and meta.get("stage") != stage:
                continue
            
            results.append({
                **meta,
                "path": str(self.screenshot_dir / filename),
                "exists": (self.screenshot_dir / filename).exists()
            })
        
        return sorted(results, key=lambda x: x.get("captured_at", ""), reverse=True)
    
    def get_test_screenshots(self, test_id: str) -> Dict[str, Any]:
        """Get all screenshots for a test, organized by stage."""
        screenshots = self.get_screenshots(test_id=test_id)
        
        by_stage = {
            "before": None,
            "during": [],
            "after": None,
            "error": None
        }
        
        # Constante pour optimisation
        _STAGE_KEYS = {"before", "after", "error"}
        
        for ss in screenshots:
            stage = ss.get("stage", "during")
            if stage in _STAGE_KEYS:
                by_stage[stage] = ss
            else:
                by_stage["during"].append(ss)
        
        return by_stage
    
    def delete_screenshot(self, filename: str) -> bool:
        """Delete a screenshot."""
        filepath = self.screenshot_dir / filename
        
        try:
            if filepath.exists():
                filepath.unlink()
            
            if filename in self._metadata.get("screenshots", {}):
                del self._metadata["screenshots"][filename]
                self._save_metadata()
            
            return True
        except Exception as e:
            logger.error(f"Failed to delete screenshot: {e}")
            return False
    
    def delete_for_test(self, test_id: str) -> int:
        """Delete all screenshots for a test."""
        screenshots = self.get_screenshots(test_id=test_id)
        deleted = 0
        
        for ss in screenshots:
            if self.delete_screenshot(ss.get("filename", "")):
                deleted += 1
        
        return deleted
    
    def delete_for_card(self, card_id: str) -> int:
        """Delete all screenshots for a card."""
        screenshots = self.get_screenshots(card_id=card_id)
        deleted = 0
        
        for ss in screenshots:
            if self.delete_screenshot(ss.get("filename", "")):
                deleted += 1
        
        return deleted
    
    def cleanup_old(self, days: int = 30) -> int:
        """Delete screenshots older than X days."""
        from datetime import timedelta
        
        cutoff = datetime.utcnow() - timedelta(days=days)
        deleted = 0
        
        for filename, meta in list(self._metadata.get("screenshots", {}).items()):
            try:
                captured = datetime.fromisoformat(meta.get("captured_at", "").replace("Z", ""))
                if captured < cutoff:
                    if self.delete_screenshot(filename):
                        deleted += 1
            except (ValueError, TypeError):
                continue
        
        return deleted

    def clear_all(self) -> int:
        """Delete all screenshots and clear metadata."""
        deleted = 0
        # Delete all files in screenshot directory
        for filepath in self.screenshot_dir.iterdir():
            if filepath.name == "metadata.json":
                continue
            try:
                if filepath.is_file():
                    filepath.unlink()
                    deleted += 1
            except Exception as e:
                logger.error(f"Failed to delete {filepath}: {e}")
        # Clear metadata
        self._metadata = {"screenshots": {}}
        self._save_metadata()
        logger.info(f"Cleared all {deleted} screenshots")
        return deleted
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get screenshot statistics."""
        screenshots = self._metadata.get("screenshots", {})
        
        total_size = 0
        for filename in screenshots:
            filepath = self.screenshot_dir / filename
            if filepath.exists():
                total_size += filepath.stat().st_size
        
        by_stage = {}
        for meta in screenshots.values():
            stage = meta.get("stage", "unknown")
            by_stage[stage] = by_stage.get(stage, 0) + 1
        
        return {
            "total": len(screenshots),
            "by_stage": by_stage,
            "total_size_mb": round(total_size / (1024 * 1024), 2),
            "directory": str(self.screenshot_dir)
        }
