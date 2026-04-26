"""
BIN Intelligence Database Module

This module provides comprehensive BIN (Bank Identification Number) intelligence
with metadata lookup, success rate tracking, automatic enrichment, and database
management capabilities.

Features:
    - BIN metadata lookup (bank, country, type, brand)
    - Success rate tracking per BIN
    - Automatic card data enrichment
    - Multiple data sources (local JSON, external APIs)
    - Database import/export
    - User-contributed data
    - Historical performance tracking
    - BIN pattern analysis

Author: Card Checker Team
Version: 1.0.0
"""

import logging
import json
import os
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Set, Tuple
from collections import defaultdict
import statistics
import re


# Configure logging
logger = logging.getLogger(__name__)


@dataclass
class BINMetadata:
    """Metadata for a BIN (Bank Identification Number).

    Attributes:
        bin: BIN number (first 6-8 digits)
        bank: Bank name
        country: ISO country code
        country_name: Full country name
        type: Card type (debit, credit, prepaid)
        brand: Card brand (visa, mastercard, amex, etc.)
        category: Card category (classic, gold, platinum, etc.)
        success_rate: Success rate (0-1)
        total_tests: Total tests performed
        successful_tests: Number of successful tests
        last_updated: Last update timestamp
        metadata: Additional metadata
        is_virtual: Whether this is a virtual card BIN
        is_commercial: Whether this is a commercial/business card
    """
    bin: str
    bank: str = "Unknown"
    country: str = "XX"
    country_name: str = "Unknown"
    type: str = "unknown"
    brand: str = "unknown"
    category: str = "classic"
    success_rate: float = 0.0
    total_tests: int = 0
    successful_tests: int = 0
    last_updated: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)
    is_virtual: bool = False
    is_commercial: bool = False

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "bin": self.bin,
            "bank": self.bank,
            "country": self.country,
            "country_name": self.country_name,
            "type": self.type,
            "brand": self.brand,
            "category": self.category,
            "success_rate": round(self.success_rate, 3),
            "total_tests": self.total_tests,
            "successful_tests": self.successful_tests,
            "last_updated": self.last_updated.isoformat(),
            "metadata": self.metadata,
            "is_virtual": self.is_virtual,
            "is_commercial": self.is_commercial
        }

    @staticmethod
    def from_dict(data: Dict[str, Any]) -> 'BINMetadata':
        """Create from dictionary."""
        last_updated = data.get('last_updated')
        if isinstance(last_updated, str):
            last_updated = datetime.fromisoformat(last_updated)
        elif last_updated is None:
            last_updated = datetime.now()

        return BINMetadata(
            bin=data['bin'],
            bank=data.get('bank', 'Unknown'),
            country=data.get('country', 'XX'),
            country_name=data.get('country_name', 'Unknown'),
            type=data.get('type', 'unknown'),
            brand=data.get('brand', 'unknown'),
            category=data.get('category', 'classic'),
            success_rate=data.get('success_rate', 0.0),
            total_tests=data.get('total_tests', 0),
            successful_tests=data.get('successful_tests', 0),
            last_updated=last_updated,
            metadata=data.get('metadata', {}),
            is_virtual=data.get('is_virtual', False),
            is_commercial=data.get('is_commercial', False)
        )


@dataclass
class BINAnalytics:
    """Analytics data for a BIN.

    Attributes:
        bin: BIN number
        avg_response_time: Average response time in ms
        avg_decline_rate: Average decline rate
        most_common_decline_reason: Most common decline reason
        peak_success_hours: Hours with highest success rate
        recommended_for_testing: Whether recommended for testing
        risk_score: Risk score (0-100, higher is riskier)
        last_successful_test: Last successful test timestamp
        consecutive_failures: Number of consecutive failures
    """
    bin: str
    avg_response_time: float = 0.0
    avg_decline_rate: float = 0.0
    most_common_decline_reason: Optional[str] = None
    peak_success_hours: List[int] = field(default_factory=list)
    recommended_for_testing: bool = True
    risk_score: float = 0.0
    last_successful_test: Optional[datetime] = None
    consecutive_failures: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "bin": self.bin,
            "avg_response_time": round(self.avg_response_time, 2),
            "avg_decline_rate": round(self.avg_decline_rate, 3),
            "most_common_decline_reason": self.most_common_decline_reason,
            "peak_success_hours": self.peak_success_hours,
            "recommended_for_testing": self.recommended_for_testing,
            "risk_score": round(self.risk_score, 2),
            "last_successful_test": self.last_successful_test.isoformat() if self.last_successful_test else None,
            "consecutive_failures": self.consecutive_failures
        }


class BINIntelligence:
    """BIN Intelligence database manager.

    This class manages BIN metadata, tracks success rates, enriches card data,
    and provides intelligent recommendations based on BIN performance.
    """

    def __init__(self, database_path: Optional[str] = None):
        """Initialize BIN Intelligence.

        Args:
            database_path: Path to local BIN database JSON file
        """
        self.database_path = database_path or "bins.json"
        self.bins: Dict[str, BINMetadata] = {}
        self.analytics: Dict[str, BINAnalytics] = {}
        self.test_history: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        self.user_contributions: Dict[str, BINMetadata] = {}

        # Load database if it exists
        if os.path.exists(self.database_path):
            self.load_database()
        else:
            logger.warning(f"BIN database not found at {self.database_path}, starting with empty database")
            self._initialize_default_bins()

        logger.info(f"Initialized BINIntelligence with {len(self.bins)} BINs")

    def _initialize_default_bins(self) -> None:
        """Initialize database with common test BINs."""
        default_bins = {
            "411111": {
                "bank": "Visa Test Bank",
                "country": "US",
                "country_name": "United States",
                "type": "debit",
                "brand": "visa",
                "category": "classic"
            },
            "424242": {
                "bank": "Stripe Test Bank",
                "country": "US",
                "country_name": "United States",
                "type": "credit",
                "brand": "visa",
                "category": "classic"
            },
            "540000": {
                "bank": "MasterCard Test Bank",
                "country": "US",
                "country_name": "United States",
                "type": "credit",
                "brand": "mastercard",
                "category": "classic"
            },
            "378282": {
                "bank": "American Express Test",
                "country": "US",
                "country_name": "United States",
                "type": "credit",
                "brand": "amex",
                "category": "gold"
            },
            "371449": {
                "bank": "American Express Test",
                "country": "US",
                "country_name": "United States",
                "type": "credit",
                "brand": "amex",
                "category": "platinum"
            },
            "601100": {
                "bank": "Discover Test Bank",
                "country": "US",
                "country_name": "United States",
                "type": "credit",
                "brand": "discover",
                "category": "classic"
            }
        }

        for bin_number, metadata in default_bins.items():
            self.bins[bin_number] = BINMetadata(bin=bin_number, **metadata)

        logger.info(f"Initialized {len(default_bins)} default test BINs")

    def lookup_bin(self, bin_number: str) -> Optional[BINMetadata]:
        """Lookup BIN metadata.

        Args:
            bin_number: BIN number (first 6-8 digits of card)

        Returns:
            BINMetadata or None if not found
        """
        # Normalize BIN (take first 6-8 digits)
        bin_key = self._normalize_bin(bin_number)

        if bin_key in self.bins:
            return self.bins[bin_key]

        # Try external API lookup if not in local database
        external_metadata = self._lookup_external_api(bin_key)
        if external_metadata:
            self.bins[bin_key] = external_metadata
            self.save_database()
            return external_metadata

        logger.debug(f"BIN {bin_key} not found in database")
        return None

    def get_success_rate(self, bin_number: str) -> float:
        """Get success rate for a BIN.

        Args:
            bin_number: BIN number

        Returns:
            Success rate (0-1)
        """
        bin_key = self._normalize_bin(bin_number)
        metadata = self.bins.get(bin_key)

        if metadata and metadata.total_tests > 0:
            return metadata.success_rate

        return 0.0

    def enrich_card_data(self, card: Dict[str, Any]) -> Dict[str, Any]:
        """Enrich card data with BIN metadata.

        Args:
            card: Card data dictionary

        Returns:
            Enriched card data
        """
        card_number = card.get('number', '')
        if not card_number:
            return card

        bin_number = card_number[:8] if len(card_number) >= 8 else card_number[:6]
        metadata = self.lookup_bin(bin_number)

        if metadata:
            enriched = card.copy()
            enriched['bin_info'] = {
                'bin': metadata.bin,
                'bank': metadata.bank,
                'country': metadata.country,
                'country_name': metadata.country_name,
                'type': metadata.type,
                'brand': metadata.brand,
                'category': metadata.category,
                'success_rate': metadata.success_rate,
                'is_virtual': metadata.is_virtual,
                'is_commercial': metadata.is_commercial
            }

            logger.debug(f"Enriched card with BIN metadata: {metadata.bank} ({metadata.country})")
            return enriched

        return card

    def update_success_rate(
        self,
        bin_number: str,
        success: bool,
        response_time_ms: Optional[float] = None,
        decline_reason: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Update BIN success rate with new test result.

        Args:
            bin_number: BIN number
            success: Whether test was successful
            response_time_ms: Response time in milliseconds
            decline_reason: Decline reason if failed
            metadata: Additional test metadata
        """
        bin_key = self._normalize_bin(bin_number)

        # Get or create BIN metadata
        if bin_key not in self.bins:
            self.bins[bin_key] = BINMetadata(bin=bin_key)

        bin_metadata = self.bins[bin_key]

        # Update test counts
        bin_metadata.total_tests += 1
        if success:
            bin_metadata.successful_tests += 1

        # Recalculate success rate
        bin_metadata.success_rate = bin_metadata.successful_tests / bin_metadata.total_tests
        bin_metadata.last_updated = datetime.now()

        # Record test history
        test_record = {
            'timestamp': datetime.now().isoformat(),
            'success': success,
            'response_time_ms': response_time_ms,
            'decline_reason': decline_reason,
            'metadata': metadata or {}
        }
        self.test_history[bin_key].append(test_record)

        # Update analytics
        self._update_analytics(bin_key, test_record)

        logger.debug(f"Updated BIN {bin_key}: {bin_metadata.successful_tests}/{bin_metadata.total_tests} success rate={bin_metadata.success_rate:.3f}")

    def _update_analytics(self, bin_number: str, test_record: Dict[str, Any]) -> None:
        """Update analytics for a BIN.

        Args:
            bin_number: BIN number
            test_record: Test record data
        """
        if bin_number not in self.analytics:
            self.analytics[bin_number] = BINAnalytics(bin=bin_number)

        analytics = self.analytics[bin_number]

        # Update consecutive failures
        if test_record['success']:
            analytics.consecutive_failures = 0
            analytics.last_successful_test = datetime.now()
        else:
            analytics.consecutive_failures += 1

        # Update response time
        if test_record.get('response_time_ms'):
            history = self.test_history[bin_number]
            response_times = [r['response_time_ms'] for r in history if r.get('response_time_ms')]
            if response_times:
                analytics.avg_response_time = statistics.mean(response_times)

        # Update decline tracking
        if not test_record['success'] and test_record.get('decline_reason'):
            # Track decline reasons
            decline_reasons = [r['decline_reason'] for r in self.test_history[bin_number]
                             if not r['success'] and r.get('decline_reason')]
            if decline_reasons:
                # Find most common
                from collections import Counter
                analytics.most_common_decline_reason = Counter(decline_reasons).most_common(1)[0][0]

        # Calculate risk score
        analytics.risk_score = self._calculate_risk_score(bin_number)

        # Update recommendation
        analytics.recommended_for_testing = (
            analytics.risk_score < 50 and
            analytics.consecutive_failures < 5
        )

    def _calculate_risk_score(self, bin_number: str) -> float:
        """Calculate risk score for a BIN.

        Args:
            bin_number: BIN number

        Returns:
            Risk score (0-100)
        """
        metadata = self.bins.get(bin_number)
        analytics = self.analytics.get(bin_number)

        if not metadata:
            return 50.0  # Unknown = medium risk

        risk = 0.0

        # Success rate factor (40% weight)
        if metadata.total_tests >= 10:
            risk += (1 - metadata.success_rate) * 40

        # Consecutive failures factor (30% weight)
        if analytics:
            if analytics.consecutive_failures > 0:
                risk += min(30, analytics.consecutive_failures * 6)

        # Response time factor (20% weight)
        if analytics and analytics.avg_response_time > 0:
            # Slow response = higher risk
            if analytics.avg_response_time > 5000:  # > 5 seconds
                risk += 20
            elif analytics.avg_response_time > 3000:  # > 3 seconds
                risk += 10

        # Recency factor (10% weight)
        if metadata.total_tests > 0:
            days_since_update = (datetime.now() - metadata.last_updated).days
            if days_since_update > 30:
                risk += 10
            elif days_since_update > 7:
                risk += 5

        return min(100, risk)

    def import_bin_database(
        self,
        filepath: str,
        merge: bool = True,
        source: str = "import"
    ) -> int:
        """Import BIN database from external file.

        Args:
            filepath: Path to JSON file
            merge: Whether to merge with existing data
            source: Source identifier for tracking

        Returns:
            Number of BINs imported
        """
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)

            imported_count = 0

            # Handle different JSON formats
            if isinstance(data, dict):
                for bin_number, bin_data in data.items():
                    if isinstance(bin_data, dict):
                        # Ensure bin number is in data
                        if 'bin' not in bin_data:
                            bin_data['bin'] = bin_number

                        # Check if we should import (merge mode)
                        if not merge or bin_number not in self.bins:
                            self.bins[bin_number] = BINMetadata.from_dict(bin_data)
                            imported_count += 1
                        else:
                            # Merge mode: update only if newer
                            existing = self.bins[bin_number]
                            new_metadata = BINMetadata.from_dict(bin_data)
                            if new_metadata.last_updated > existing.last_updated:
                                self.bins[bin_number] = new_metadata
                                imported_count += 1

            elif isinstance(data, list):
                for bin_data in data:
                    if isinstance(bin_data, dict) and 'bin' in bin_data:
                        bin_number = bin_data['bin']
                        if not merge or bin_number not in self.bins:
                            self.bins[bin_number] = BINMetadata.from_dict(bin_data)
                            imported_count += 1

            # Save updated database
            if imported_count > 0:
                self.save_database()

            logger.info(f"Imported {imported_count} BINs from {filepath}")
            return imported_count

        except Exception as e:
            logger.error(f"Error importing BIN database from {filepath}: {e}")
            return 0

    def export_bin_database(self, filepath: str, include_analytics: bool = True) -> None:
        """Export BIN database to file.

        Args:
            filepath: Path to export file
            include_analytics: Include analytics data
        """
        export_data = {
            "version": "1.0",
            "exported_at": datetime.now().isoformat(),
            "total_bins": len(self.bins),
            "bins": {}
        }

        for bin_number, metadata in self.bins.items():
            bin_data = metadata.to_dict()

            if include_analytics and bin_number in self.analytics:
                bin_data['analytics'] = self.analytics[bin_number].to_dict()

            export_data["bins"][bin_number] = bin_data

        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(export_data, f, indent=2)

        logger.info(f"Exported {len(self.bins)} BINs to {filepath}")

    def load_database(self) -> None:
        """Load BIN database from file."""
        try:
            with open(self.database_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            # Handle different formats
            if 'bins' in data:
                bins_data = data['bins']
            else:
                bins_data = data

            for bin_number, bin_data in bins_data.items():
                if isinstance(bin_data, dict):
                    if 'bin' not in bin_data:
                        bin_data['bin'] = bin_number
                    self.bins[bin_number] = BINMetadata.from_dict(bin_data)

            logger.info(f"Loaded {len(self.bins)} BINs from {self.database_path}")

        except Exception as e:
            logger.error(f"Error loading BIN database: {e}")

    def save_database(self) -> None:
        """Save BIN database to file."""
        try:
            export_data = {
                "version": "1.0",
                "last_updated": datetime.now().isoformat(),
                "total_bins": len(self.bins),
                "bins": {}
            }

            for bin_number, metadata in self.bins.items():
                export_data["bins"][bin_number] = metadata.to_dict()

            with open(self.database_path, 'w', encoding='utf-8') as f:
                json.dump(export_data, f, indent=2)

            logger.debug(f"Saved {len(self.bins)} BINs to {self.database_path}")

        except Exception as e:
            logger.error(f"Error saving BIN database: {e}")

    def _lookup_external_api(self, bin_number: str) -> Optional[BINMetadata]:
        """Lookup BIN from external API.

        Args:
            bin_number: BIN number

        Returns:
            BINMetadata or None
        """
        # This is a placeholder for external API integration
        # In production, this would call binlist.net or similar service
        logger.debug(f"External API lookup for BIN {bin_number} (not implemented)")
        return None

    def _normalize_bin(self, bin_number: str) -> str:
        """Normalize BIN number.

        Args:
            bin_number: BIN number (can be full card number)

        Returns:
            Normalized BIN (6-8 digits)
        """
        # Remove non-digits
        digits = re.sub(r'\D', '', str(bin_number))

        # Take first 6-8 digits
        if len(digits) >= 8:
            return digits[:8]
        elif len(digits) >= 6:
            return digits[:6]
        else:
            return digits

    def get_top_performing_bins(
        self,
        limit: int = 10,
        min_tests: int = 10
    ) -> List[BINMetadata]:
        """Get top performing BINs by success rate.

        Args:
            limit: Maximum number of results
            min_tests: Minimum tests required

        Returns:
            List of top BINMetadata
        """
        # Filter BINs with sufficient test data
        qualified_bins = [
            metadata for metadata in self.bins.values()
            if metadata.total_tests >= min_tests
        ]

        # Sort by success rate
        qualified_bins.sort(key=lambda x: x.success_rate, reverse=True)

        return qualified_bins[:limit]

    def get_bins_by_country(self, country_code: str) -> List[BINMetadata]:
        """Get BINs for a specific country.

        Args:
            country_code: ISO country code

        Returns:
            List of BINMetadata
        """
        return [
            metadata for metadata in self.bins.values()
            if metadata.country.upper() == country_code.upper()
        ]

    def get_bins_by_brand(self, brand: str) -> List[BINMetadata]:
        """Get BINs for a specific card brand.

        Args:
            brand: Card brand (visa, mastercard, amex, etc.)

        Returns:
            List of BINMetadata
        """
        return [
            metadata for metadata in self.bins.values()
            if metadata.brand.lower() == brand.lower()
        ]

    def get_bins_by_type(self, card_type: str) -> List[BINMetadata]:
        """Get BINs for a specific card type.

        Args:
            card_type: Card type (debit, credit, prepaid)

        Returns:
            List of BINMetadata
        """
        return [
            metadata for metadata in self.bins.values()
            if metadata.type.lower() == card_type.lower()
        ]

    def get_recommended_bins(
        self,
        country: Optional[str] = None,
        brand: Optional[str] = None,
        card_type: Optional[str] = None,
        limit: int = 10
    ) -> List[BINMetadata]:
        """Get recommended BINs based on criteria.

        Args:
            country: Country filter
            brand: Brand filter
            card_type: Type filter
            limit: Maximum results

        Returns:
            List of recommended BINMetadata
        """
        candidates = list(self.bins.values())

        # Apply filters
        if country:
            candidates = [b for b in candidates if b.country.upper() == country.upper()]

        if brand:
            candidates = [b for b in candidates if b.brand.lower() == brand.lower()]

        if card_type:
            candidates = [b for b in candidates if b.type.lower() == card_type.lower()]

        # Filter by recommendation status
        recommended = []
        for bin_metadata in candidates:
            analytics = self.analytics.get(bin_metadata.bin)
            if analytics and analytics.recommended_for_testing:
                recommended.append(bin_metadata)
            elif not analytics and bin_metadata.total_tests == 0:
                # Include untested BINs
                recommended.append(bin_metadata)

        # Sort by success rate and risk score
        def sort_key(metadata: BINMetadata) -> Tuple[float, float]:
            analytics = self.analytics.get(metadata.bin)
            risk = analytics.risk_score if analytics else 50.0
            return (metadata.success_rate, -risk)

        recommended.sort(key=sort_key, reverse=True)

        return recommended[:limit]

    def get_statistics(self) -> Dict[str, Any]:
        """Get database statistics.

        Returns:
            Statistics dictionary
        """
        if not self.bins:
            return {
                "total_bins": 0,
                "total_tests": 0,
                "avg_success_rate": 0.0
            }

        total_bins = len(self.bins)
        total_tests = sum(b.total_tests for b in self.bins.values())
        tested_bins = [b for b in self.bins.values() if b.total_tests > 0]

        avg_success_rate = (
            statistics.mean([b.success_rate for b in tested_bins])
            if tested_bins else 0.0
        )

        # Count by attributes
        by_country = defaultdict(int)
        by_brand = defaultdict(int)
        by_type = defaultdict(int)

        for metadata in self.bins.values():
            by_country[metadata.country] += 1
            by_brand[metadata.brand] += 1
            by_type[metadata.type] += 1

        return {
            "total_bins": total_bins,
            "tested_bins": len(tested_bins),
            "untested_bins": total_bins - len(tested_bins),
            "total_tests": total_tests,
            "avg_success_rate": round(avg_success_rate, 3),
            "top_countries": dict(sorted(by_country.items(), key=lambda x: x[1], reverse=True)[:10]),
            "brands": dict(by_brand),
            "types": dict(by_type),
            "recommended_bins": len([
                b for b in self.bins.values()
                if self.analytics.get(b.bin) and self.analytics[b.bin].recommended_for_testing
            ])
        }

    def contribute_bin(
        self,
        bin_number: str,
        metadata: Dict[str, Any],
        contributor: str = "user"
    ) -> bool:
        """Add user-contributed BIN data.

        Args:
            bin_number: BIN number
            metadata: BIN metadata
            contributor: Contributor identifier

        Returns:
            True if successful
        """
        bin_key = self._normalize_bin(bin_number)

        try:
            metadata['bin'] = bin_key
            metadata['metadata'] = metadata.get('metadata', {})
            metadata['metadata']['contributor'] = contributor
            metadata['metadata']['contributed_at'] = datetime.now().isoformat()

            new_metadata = BINMetadata.from_dict(metadata)

            # Add to user contributions
            self.user_contributions[bin_key] = new_metadata

            # Add to main database if not exists or has better data
            if bin_key not in self.bins:
                self.bins[bin_key] = new_metadata
                self.save_database()
                logger.info(f"Added user-contributed BIN: {bin_key}")
                return True

            return False

        except Exception as e:
            logger.error(f"Error adding user contribution for BIN {bin_key}: {e}")
            return False

    def search_bins(
        self,
        query: str,
        search_fields: Optional[List[str]] = None
    ) -> List[BINMetadata]:
        """Search BINs by query.

        Args:
            query: Search query
            search_fields: Fields to search (default: bank, country_name)

        Returns:
            List of matching BINMetadata
        """
        if search_fields is None:
            search_fields = ['bank', 'country_name', 'brand']

        query_lower = query.lower()
        results = []

        for metadata in self.bins.values():
            for field in search_fields:
                value = getattr(metadata, field, '')
                if isinstance(value, str) and query_lower in value.lower():
                    results.append(metadata)
                    break

        return results

    def cleanup_old_data(self, days: int = 90) -> int:
        """Clean up old test history data.

        Args:
            days: Days of data to keep

        Returns:
            Number of records cleaned
        """
        cutoff_date = datetime.now() - timedelta(days=days)
        cleaned_count = 0

        for bin_number, history in list(self.test_history.items()):
            original_count = len(history)

            # Keep only recent records
            self.test_history[bin_number] = [
                record for record in history
                if datetime.fromisoformat(record['timestamp']) > cutoff_date
            ]

            cleaned_count += original_count - len(self.test_history[bin_number])

        logger.info(f"Cleaned {cleaned_count} old test history records (kept last {days} days)")
        return cleaned_count

    def get_bin_analytics(self, bin_number: str) -> Optional[BINAnalytics]:
        """Get analytics for a specific BIN.

        Args:
            bin_number: BIN number

        Returns:
            BINAnalytics or None
        """
        bin_key = self._normalize_bin(bin_number)
        return self.analytics.get(bin_key)

    def get_test_history(
        self,
        bin_number: str,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Get test history for a BIN.

        Args:
            bin_number: BIN number
            limit: Maximum records to return

        Returns:
            List of test records
        """
        bin_key = self._normalize_bin(bin_number)
        history = self.test_history.get(bin_key, [])

        # Return most recent records
        return history[-limit:] if len(history) > limit else history
