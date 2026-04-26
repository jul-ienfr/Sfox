"""
Data Quality Manager - Central orchestrator for all data quality operations.
"""

from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

from .validator import CardValidator, ValidationResult, ValidationSeverity
from .deduplicator import Deduplicator, DedupeStrategy, DedupeResult
from .data_cleaner import DataCleaner, CleaningResult
from .completeness_checker import CompletenessChecker, CompletenessResult


class IssueSeverity(Enum):
    """Severity levels for data quality issues."""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


@dataclass
class QualityIssue:
    """Represents a data quality issue."""
    category: str  # validation, duplicate, completeness, cleanliness
    severity: IssueSeverity
    message: str
    affected_count: int
    details: Optional[Dict[str, Any]] = None
    recommendation: Optional[str] = None


@dataclass
class QualityStats:
    """Overall quality statistics."""
    total_cards: int
    valid_cards: int
    invalid_cards: int
    duplicate_cards: int
    unique_cards: int
    average_completeness: float
    quality_score: float  # 0-100 overall score
    issues: List[QualityIssue]
    timestamp: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'total_cards': self.total_cards,
            'valid_cards': self.valid_cards,
            'invalid_cards': self.invalid_cards,
            'duplicate_cards': self.duplicate_cards,
            'unique_cards': self.unique_cards,
            'average_completeness': round(self.average_completeness, 1),
            'quality_score': round(self.quality_score, 1),
            'validity_rate': round(self.valid_cards / max(1, self.total_cards) * 100, 1),
            'duplicate_rate': round(self.duplicate_cards / max(1, self.total_cards) * 100, 1),
            'issues_count': len(self.issues),
            'issues_by_severity': {
                'critical': len([i for i in self.issues if i.severity == IssueSeverity.CRITICAL]),
                'high': len([i for i in self.issues if i.severity == IssueSeverity.HIGH]),
                'medium': len([i for i in self.issues if i.severity == IssueSeverity.MEDIUM]),
                'low': len([i for i in self.issues if i.severity == IssueSeverity.LOW]),
            },
            'timestamp': self.timestamp.isoformat(),
        }


class DataQualityManager:
    """
    Central manager for data quality operations.
    
    Orchestrates validation, deduplication, cleaning, and completeness checking.
    """
    
    def __init__(
        self,
        data: Optional[List[Dict[str, Any]]] = None,
        strict_validation: bool = False,
    ):
        """
        Initialize the data quality manager.
        
        Args:
            data: Initial dataset of card records
            strict_validation: If True, treat warnings as errors
        """
        self.data = data or []
        self.strict_validation = strict_validation
        
        # Initialize sub-components
        self.validator = CardValidator(strict_mode=strict_validation)
        self.deduplicator = Deduplicator(self.data)
        self.cleaner = DataCleaner(self.validator)
        self.completeness_checker = CompletenessChecker()
        
        # Cache for results
        self._validation_results: List[ValidationResult] = []
        self._dedupe_result: Optional[DedupeResult] = None
        self._cleaning_results: List[CleaningResult] = []
        self._completeness_results: List[CompletenessResult] = []
        self._last_stats: Optional[QualityStats] = None
        self._issues: List[QualityIssue] = []
    
    def set_data(self, data: List[Dict[str, Any]]) -> None:
        """
        Set or update the dataset.
        
        Args:
            data: List of card records
        """
        self.data = data
        self.deduplicator.set_data(data)
        self._clear_cache()
    
    def run_checks(
        self,
        validate: bool = True,
        deduplicate: bool = True,
        check_completeness: bool = True,
        clean: bool = False,
    ) -> QualityStats:
        """
        Run all or selected quality checks.
        
        Args:
            validate: Run validation checks
            deduplicate: Run deduplication analysis
            check_completeness: Run completeness checks
            clean: Run data cleaning
            
        Returns:
            QualityStats with overall results
        """
        self._clear_cache()
        self._issues = []
        
        total_cards = len(self.data)
        valid_count = 0
        duplicate_count = 0
        completeness_sum = 0.0
        
        # Validation
        if validate and self.data:
            self._validation_results = []
            for card in self.data:
                result = self.validator.validate_card(card)
                self._validation_results.append(result)
                if result.is_valid:
                    valid_count += 1
            
            # Generate validation issues
            self._analyze_validation_issues()
        
        # Deduplication analysis
        if deduplicate and self.data:
            self._dedupe_result = self.deduplicator.deduplicate(
                strategy=DedupeStrategy.KEEP_BEST
            )
            duplicate_count = self._dedupe_result.duplicates_removed
            
            # Generate deduplication issues
            self._analyze_duplicate_issues()
        
        # Completeness checking
        if check_completeness and self.data:
            self._completeness_results = []
            for card in self.data:
                result = self.completeness_checker.check_completeness(card)
                self._completeness_results.append(result)
                completeness_sum += result.score
            
            # Generate completeness issues
            self._analyze_completeness_issues()
        
        # Cleaning (optional, modifies data)
        if clean and self.data:
            self._cleaning_results = self.cleaner.batch_clean(
                self.data,
                normalize=True,
                fix_errors=True,
            )
            # Update data with cleaned versions
            self.data = [r.cleaned for r in self._cleaning_results]
            self.deduplicator.set_data(self.data)
        
        # Calculate overall quality score
        quality_score = self._calculate_quality_score(
            total_cards=total_cards,
            valid_count=valid_count,
            duplicate_count=duplicate_count,
            avg_completeness=completeness_sum / max(1, total_cards),
        )
        
        # Build stats
        unique_cards = total_cards - duplicate_count
        self._last_stats = QualityStats(
            total_cards=total_cards,
            valid_cards=valid_count,
            invalid_cards=total_cards - valid_count if validate else 0,
            duplicate_cards=duplicate_count,
            unique_cards=unique_cards,
            average_completeness=completeness_sum / max(1, total_cards),
            quality_score=quality_score,
            issues=self._issues,
        )
        
        return self._last_stats
    
    def get_stats(self) -> QualityStats:
        """
        Get quality statistics.
        
        Returns cached stats or runs checks if not available.
        """
        if self._last_stats is None:
            return self.run_checks()
        return self._last_stats
    
    def get_issues(
        self,
        min_severity: Optional[IssueSeverity] = None,
        category: Optional[str] = None,
    ) -> List[QualityIssue]:
        """
        Get detected quality issues.
        
        Args:
            min_severity: Minimum severity level to include
            category: Filter by category (validation, duplicate, completeness)
            
        Returns:
            List of QualityIssue objects
        """
        if not self._issues:
            self.run_checks()
        
        issues = self._issues
        
        # Filter by severity
        if min_severity:
            severity_order = [
                IssueSeverity.CRITICAL,
                IssueSeverity.HIGH,
                IssueSeverity.MEDIUM,
                IssueSeverity.LOW,
                IssueSeverity.INFO,
            ]
            min_index = severity_order.index(min_severity)
            issues = [
                i for i in issues
                if severity_order.index(i.severity) <= min_index
            ]
        
        # Filter by category
        if category:
            issues = [i for i in issues if i.category == category]
        
        # Sort by severity
        severity_priority = {
            IssueSeverity.CRITICAL: 0,
            IssueSeverity.HIGH: 1,
            IssueSeverity.MEDIUM: 2,
            IssueSeverity.LOW: 3,
            IssueSeverity.INFO: 4,
        }
        issues.sort(key=lambda i: severity_priority[i.severity])
        
        return issues
    
    def get_validation_results(self) -> List[ValidationResult]:
        """Get detailed validation results."""
        if not self._validation_results:
            for card in self.data:
                result = self.validator.validate_card(card)
                self._validation_results.append(result)
        return self._validation_results
    
    def get_dedupe_result(self) -> Optional[DedupeResult]:
        """Get deduplication results."""
        if not self._dedupe_result and self.data:
            self._dedupe_result = self.deduplicator.deduplicate()
        return self._dedupe_result
    
    def get_completeness_results(self) -> List[CompletenessResult]:
        """Get completeness checking results."""
        if not self._completeness_results:
            for card in self.data:
                result = self.completeness_checker.check_completeness(card)
                self._completeness_results.append(result)
        return self._completeness_results
    
    def clean_data(
        self,
        remove_invalid: bool = True,
        remove_duplicates: bool = True,
        strategy: DedupeStrategy = DedupeStrategy.KEEP_BEST,
    ) -> Dict[str, Any]:
        """
        Clean the dataset (modifies data in place).
        
        Args:
            remove_invalid: Remove cards that fail validation
            remove_duplicates: Remove duplicate cards
            strategy: Strategy for handling duplicates
            
        Returns:
            Summary of changes made
        """
        original_count = len(self.data)
        removed_invalid = 0
        removed_duplicates = 0
        
        # Clean each card
        cleaned_data = []
        for card in self.data:
            result = self.cleaner.clean_card(card)
            if result.is_valid or not remove_invalid:
                cleaned_data.append(result.cleaned)
            else:
                removed_invalid += 1
        
        # Deduplicate if requested
        if remove_duplicates and cleaned_data:
            self.deduplicator.set_data(cleaned_data)
            dedupe_result = self.deduplicator.deduplicate(strategy=strategy)
            removed_duplicates = dedupe_result.duplicates_removed
            cleaned_data = dedupe_result.deduplicated_data
        
        # Update data
        self.data = cleaned_data
        self.deduplicator.set_data(self.data)
        self._clear_cache()
        
        return {
            'original_count': original_count,
            'final_count': len(self.data),
            'removed_invalid': removed_invalid,
            'removed_duplicates': removed_duplicates,
            'total_removed': original_count - len(self.data),
        }
    
    def get_summary_report(self) -> str:
        """
        Generate a human-readable quality report.
        
        Returns:
            Formatted report string
        """
        stats = self.get_stats()
        
        lines = [
            "=" * 50,
            "DATA QUALITY REPORT",
            "=" * 50,
            f"Generated: {stats.timestamp.strftime('%Y-%m-%d %H:%M:%S')}",
            "",
            "OVERVIEW",
            "-" * 30,
            f"Total Cards: {stats.total_cards}",
            f"Quality Score: {stats.quality_score:.1f}/100",
            "",
            "VALIDATION",
            "-" * 30,
            f"Valid: {stats.valid_cards} ({stats.valid_cards/max(1,stats.total_cards)*100:.1f}%)",
            f"Invalid: {stats.invalid_cards} ({stats.invalid_cards/max(1,stats.total_cards)*100:.1f}%)",
            "",
            "DUPLICATES",
            "-" * 30,
            f"Unique: {stats.unique_cards}",
            f"Duplicates: {stats.duplicate_cards} ({stats.duplicate_cards/max(1,stats.total_cards)*100:.1f}%)",
            "",
            "COMPLETENESS",
            "-" * 30,
            f"Average Score: {stats.average_completeness:.1f}%",
            "",
        ]
        
        # Issues summary
        if stats.issues:
            lines.extend([
                "ISSUES DETECTED",
                "-" * 30,
            ])
            
            for issue in stats.issues[:10]:  # Top 10 issues
                severity_icon = {
                    IssueSeverity.CRITICAL: "🔴",
                    IssueSeverity.HIGH: "🟠",
                    IssueSeverity.MEDIUM: "🟡",
                    IssueSeverity.LOW: "🔵",
                    IssueSeverity.INFO: "⚪",
                }.get(issue.severity, "")
                
                lines.append(f"{severity_icon} [{issue.category}] {issue.message}")
                if issue.recommendation:
                    lines.append(f"   → {issue.recommendation}")
        else:
            lines.append("No significant issues detected! ✅")
        
        lines.append("")
        lines.append("=" * 50)
        
        return "\n".join(lines)
    
    def export_issues(self) -> List[Dict[str, Any]]:
        """Export issues as JSON-serializable list."""
        return [
            {
                'category': issue.category,
                'severity': issue.severity.value,
                'message': issue.message,
                'affected_count': issue.affected_count,
                'recommendation': issue.recommendation,
                'details': issue.details,
            }
            for issue in self.get_issues()
        ]
    
    # Private helper methods
    
    def _clear_cache(self) -> None:
        """Clear cached results."""
        self._validation_results = []
        self._dedupe_result = None
        self._cleaning_results = []
        self._completeness_results = []
        self._last_stats = None
    
    def _calculate_quality_score(
        self,
        total_cards: int,
        valid_count: int,
        duplicate_count: int,
        avg_completeness: float,
    ) -> float:
        """
        Calculate overall quality score (0-100).
        
        Weights:
        - Validity: 40%
        - Uniqueness (no duplicates): 30%
        - Completeness: 30%
        """
        if total_cards == 0:
            return 0.0
        
        validity_score = (valid_count / total_cards) * 100
        uniqueness_score = ((total_cards - duplicate_count) / total_cards) * 100
        completeness_score = avg_completeness
        
        weighted_score = (
            validity_score * 0.40 +
            uniqueness_score * 0.30 +
            completeness_score * 0.30
        )
        
        return min(100, max(0, weighted_score))
    
    def _analyze_validation_issues(self) -> None:
        """Analyze validation results and generate issues."""
        if not self._validation_results:
            return
        
        # Count error types
        error_counts: Dict[str, int] = {}
        for result in self._validation_results:
            for issue in result.errors:
                error_counts[issue.code] = error_counts.get(issue.code, 0) + 1
        
        # Generate issues for significant problems
        total = len(self._validation_results)
        invalid = len([r for r in self._validation_results if not r.is_valid])
        
        if invalid > 0:
            rate = (invalid / total) * 100
            severity = IssueSeverity.CRITICAL if rate > 50 else IssueSeverity.HIGH if rate > 20 else IssueSeverity.MEDIUM
            
            self._issues.append(QualityIssue(
                category='validation',
                severity=severity,
                message=f'{invalid} cards ({rate:.1f}%) failed validation',
                affected_count=invalid,
                recommendation='Review and fix invalid card data',
                details={'error_breakdown': error_counts},
            ))
        
        # Specific validation issues
        luhn_failures = error_counts.get('LUHN_FAILED', 0)
        if luhn_failures > 0:
            self._issues.append(QualityIssue(
                category='validation',
                severity=IssueSeverity.HIGH,
                message=f'{luhn_failures} cards have invalid card numbers (Luhn check failed)',
                affected_count=luhn_failures,
                recommendation='These card numbers are mathematically invalid',
            ))
        
        expired = error_counts.get('EXPIRED', 0)
        if expired > 0:
            self._issues.append(QualityIssue(
                category='validation',
                severity=IssueSeverity.MEDIUM,
                message=f'{expired} cards are expired',
                affected_count=expired,
                recommendation='Remove expired cards or update expiry dates',
            ))
    
    def _analyze_duplicate_issues(self) -> None:
        """Analyze deduplication results and generate issues."""
        if not self._dedupe_result:
            return
        
        dup_count = self._dedupe_result.duplicates_removed
        if dup_count > 0:
            rate = self._dedupe_result.duplicate_rate
            severity = IssueSeverity.HIGH if rate > 30 else IssueSeverity.MEDIUM if rate > 10 else IssueSeverity.LOW
            
            self._issues.append(QualityIssue(
                category='duplicate',
                severity=severity,
                message=f'{dup_count} duplicate cards found ({rate:.1f}%)',
                affected_count=dup_count,
                recommendation='Use deduplicate() to remove duplicates',
                details={
                    'groups': len(self._dedupe_result.duplicate_groups),
                    'largest_group': max((g.count for g in self._dedupe_result.duplicate_groups), default=0),
                },
            ))
    
    def _analyze_completeness_issues(self) -> None:
        """Analyze completeness results and generate issues."""
        if not self._completeness_results:
            return
        
        # Average completeness
        avg_score = sum(r.score for r in self._completeness_results) / len(self._completeness_results)
        
        if avg_score < 60:
            severity = IssueSeverity.HIGH if avg_score < 40 else IssueSeverity.MEDIUM
            self._issues.append(QualityIssue(
                category='completeness',
                severity=severity,
                message=f'Low average completeness: {avg_score:.1f}%',
                affected_count=len(self._completeness_results),
                recommendation='Add missing fields to improve data quality',
            ))
        
        # Check for commonly missing critical fields
        missing_counts: Dict[str, int] = {}
        for result in self._completeness_results:
            for field_info in result.missing_fields:
                missing_counts[field_info.name] = missing_counts.get(field_info.name, 0) + 1
        
        total = len(self._completeness_results)
        critical_fields = ['number', 'exp_month', 'exp_year', 'cvv']
        
        for field in critical_fields:
            count = missing_counts.get(field, 0)
            if count > 0:
                rate = (count / total) * 100
                self._issues.append(QualityIssue(
                    category='completeness',
                    severity=IssueSeverity.CRITICAL if rate > 50 else IssueSeverity.HIGH,
                    message=f'{count} cards ({rate:.1f}%) missing critical field: {field}',
                    affected_count=count,
                    recommendation=f'Add {field} to all card records',
                ))
