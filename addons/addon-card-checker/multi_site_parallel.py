"""
Multi-Site Parallel Testing Module

This module provides parallel testing capabilities across multiple sites with
load balancing, result aggregation, and various execution strategies.

Features:
    - Parallel testing across multiple sites
    - Load balancing between sites
    - Result aggregation and consolidation
    - Fastest-first, majority, and all-results strategies
    - Global timeout management
    - Partial results on timeout
    - Performance tracking per site
    - Automatic retry on failures
    - Site ranking based on performance

Author: Card Checker Team
Version: 1.0.0
"""

import asyncio
import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
from datetime import datetime, timedelta
import statistics
import json


# Configure logging
logger = logging.getLogger(__name__)


class TestStrategy(Enum):
    """Testing strategy enumeration."""
    ALL = "all"  # Wait for all results
    FASTEST = "fastest"  # Return on first success
    MAJORITY = "majority"  # Wait for majority consensus
    THRESHOLD = "threshold"  # Return when N successes reached
    ADAPTIVE = "adaptive"  # Adapt based on site performance


class SiteStatus(Enum):
    """Site status enumeration."""
    ACTIVE = "active"
    DEGRADED = "degraded"
    FAILING = "failing"
    TIMEOUT = "timeout"
    DISABLED = "disabled"


@dataclass
class MultiSiteConfig:
    """Configuration for multi-site parallel testing.

    Attributes:
        max_concurrent: Maximum number of concurrent site tests
        timeout: Global timeout in seconds
        strategy: Testing strategy to use
        site_timeout: Individual site timeout in seconds
        retry_failed: Whether to retry failed tests
        max_retries: Maximum number of retries per site
        threshold_count: Number of successes needed for THRESHOLD strategy
        enable_load_balancing: Enable intelligent load balancing
        enable_caching: Enable result caching
        cache_ttl: Cache time-to-live in seconds
        track_performance: Track site performance metrics
        auto_disable_failing: Auto-disable consistently failing sites
        failure_threshold: Failures before auto-disable
        health_check_interval: Interval for site health checks
    """
    max_concurrent: int = 5
    timeout: float = 30.0
    strategy: TestStrategy = TestStrategy.ALL
    site_timeout: float = 10.0
    retry_failed: bool = True
    max_retries: int = 2
    threshold_count: int = 3
    enable_load_balancing: bool = True
    enable_caching: bool = True
    cache_ttl: int = 300
    track_performance: bool = True
    auto_disable_failing: bool = True
    failure_threshold: int = 5
    health_check_interval: int = 60


@dataclass
class SiteTestResult:
    """Result of testing on a single site.

    Attributes:
        site: Site identifier
        success: Whether test succeeded
        result: Test result data
        duration_ms: Test duration in milliseconds
        error: Error message if failed
        timestamp: When test was executed
        retry_count: Number of retries attempted
        response_code: HTTP response code if applicable
        metadata: Additional metadata
    """
    site: str
    success: bool
    result: Optional[Dict[str, Any]] = None
    duration_ms: float = 0.0
    error: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)
    retry_count: int = 0
    response_code: Optional[int] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert result to dictionary."""
        return {
            "site": self.site,
            "success": self.success,
            "result": self.result,
            "duration_ms": self.duration_ms,
            "error": self.error,
            "timestamp": self.timestamp.isoformat(),
            "retry_count": self.retry_count,
            "response_code": self.response_code,
            "metadata": self.metadata
        }


@dataclass
class AggregatedResult:
    """Aggregated results from multiple sites.

    Attributes:
        success: Overall success status
        total_tests: Total number of tests run
        successful_tests: Number of successful tests
        failed_tests: Number of failed tests
        results: Individual site results
        fastest_site: Site with fastest response
        slowest_site: Site with slowest response
        avg_duration_ms: Average duration across all tests
        total_duration_ms: Total duration including parallelization
        strategy_used: Strategy used for testing
        partial_results: Whether these are partial results (timeout)
        consensus_result: Consensus result if applicable
        metadata: Additional metadata
    """
    success: bool
    total_tests: int
    successful_tests: int
    failed_tests: int
    results: List[SiteTestResult]
    fastest_site: Optional[str] = None
    slowest_site: Optional[str] = None
    avg_duration_ms: float = 0.0
    total_duration_ms: float = 0.0
    strategy_used: TestStrategy = TestStrategy.ALL
    partial_results: bool = False
    consensus_result: Optional[Dict[str, Any]] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert aggregated result to dictionary."""
        return {
            "success": self.success,
            "total_tests": self.total_tests,
            "successful_tests": self.successful_tests,
            "failed_tests": self.failed_tests,
            "results": [r.to_dict() for r in self.results],
            "fastest_site": self.fastest_site,
            "slowest_site": self.slowest_site,
            "avg_duration_ms": self.avg_duration_ms,
            "total_duration_ms": self.total_duration_ms,
            "strategy_used": self.strategy_used.value,
            "partial_results": self.partial_results,
            "consensus_result": self.consensus_result,
            "metadata": self.metadata
        }


@dataclass
class SitePerformanceMetrics:
    """Performance metrics for a site.

    Attributes:
        site: Site identifier
        total_tests: Total tests executed
        successful_tests: Successful tests
        failed_tests: Failed tests
        avg_duration_ms: Average duration
        min_duration_ms: Minimum duration
        max_duration_ms: Maximum duration
        success_rate: Success rate (0-1)
        reliability_score: Reliability score (0-100)
        last_success: Last successful test timestamp
        last_failure: Last failed test timestamp
        consecutive_failures: Number of consecutive failures
        status: Current site status
    """
    site: str
    total_tests: int = 0
    successful_tests: int = 0
    failed_tests: int = 0
    avg_duration_ms: float = 0.0
    min_duration_ms: float = float('inf')
    max_duration_ms: float = 0.0
    success_rate: float = 0.0
    reliability_score: float = 100.0
    last_success: Optional[datetime] = None
    last_failure: Optional[datetime] = None
    consecutive_failures: int = 0
    status: SiteStatus = SiteStatus.ACTIVE

    def update(self, result: SiteTestResult) -> None:
        """Update metrics with new result."""
        self.total_tests += 1

        if result.success:
            self.successful_tests += 1
            self.consecutive_failures = 0
            self.last_success = result.timestamp
        else:
            self.failed_tests += 1
            self.consecutive_failures += 1
            self.last_failure = result.timestamp

        # Update duration metrics
        if result.duration_ms > 0:
            self.min_duration_ms = min(self.min_duration_ms, result.duration_ms)
            self.max_duration_ms = max(self.max_duration_ms, result.duration_ms)

            # Update average duration
            total_duration = self.avg_duration_ms * (self.total_tests - 1)
            self.avg_duration_ms = (total_duration + result.duration_ms) / self.total_tests

        # Calculate success rate
        self.success_rate = self.successful_tests / self.total_tests if self.total_tests > 0 else 0.0

        # Calculate reliability score (weighted: 70% success rate, 30% speed)
        speed_score = 100 - min(100, (self.avg_duration_ms / 10000) * 100)  # Normalize to 10s
        self.reliability_score = (self.success_rate * 70) + (speed_score * 0.3)

        # Update status based on consecutive failures
        if self.consecutive_failures >= 5:
            self.status = SiteStatus.FAILING
        elif self.consecutive_failures >= 3:
            self.status = SiteStatus.DEGRADED
        elif self.success_rate < 0.5 and self.total_tests >= 10:
            self.status = SiteStatus.DEGRADED
        else:
            self.status = SiteStatus.ACTIVE


class MultiSiteParallel:
    """Multi-site parallel testing manager.

    This class orchestrates parallel testing across multiple sites with
    load balancing, result aggregation, and various execution strategies.
    """

    def __init__(self, config: Optional[MultiSiteConfig] = None):
        """Initialize multi-site parallel tester.

        Args:
            config: Configuration for multi-site testing
        """
        self.config = config or MultiSiteConfig()
        self.site_metrics: Dict[str, SitePerformanceMetrics] = {}
        self.result_cache: Dict[str, Tuple[AggregatedResult, datetime]] = {}
        self.disabled_sites: Set[str] = set()
        self.executor = ThreadPoolExecutor(max_workers=self.config.max_concurrent)

        logger.info(f"Initialized MultiSiteParallel with strategy: {self.config.strategy.value}")

    def test_card_on_sites(
        self,
        card: Dict[str, Any],
        sites: List[str],
        test_function: Callable[[Dict[str, Any], str], Dict[str, Any]]
    ) -> AggregatedResult:
        """Test card on multiple sites in parallel.

        Args:
            card: Card data to test
            sites: List of site identifiers
            test_function: Function to execute test on a site
                          Signature: (card, site) -> result_dict

        Returns:
            AggregatedResult: Aggregated results from all sites
        """
        start_time = time.time()

        # Check cache if enabled
        if self.config.enable_caching:
            cache_key = self._get_cache_key(card, sites)
            cached = self._get_cached_result(cache_key)
            if cached:
                logger.info("Returning cached result")
                return cached

        # Filter disabled sites
        active_sites = [s for s in sites if s not in self.disabled_sites]
        if not active_sites:
            logger.warning("All sites are disabled")
            return self._create_empty_result()

        # Apply load balancing if enabled
        if self.config.enable_load_balancing:
            active_sites = self._apply_load_balancing(active_sites)

        logger.info(f"Testing card on {len(active_sites)} sites with strategy: {self.config.strategy.value}")

        # Execute tests based on strategy
        if self.config.strategy == TestStrategy.FASTEST:
            aggregated = self._fastest_first(card, active_sites, test_function)
        elif self.config.strategy == TestStrategy.MAJORITY:
            aggregated = self._majority_strategy(card, active_sites, test_function)
        elif self.config.strategy == TestStrategy.THRESHOLD:
            aggregated = self._threshold_strategy(card, active_sites, test_function)
        elif self.config.strategy == TestStrategy.ADAPTIVE:
            aggregated = self._adaptive_strategy(card, active_sites, test_function)
        else:  # ALL
            aggregated = self._all_strategy(card, active_sites, test_function)

        # Calculate total duration
        aggregated.total_duration_ms = (time.time() - start_time) * 1000

        # Update site metrics
        if self.config.track_performance:
            self._update_metrics(aggregated.results)

        # Check for auto-disable
        if self.config.auto_disable_failing:
            self._check_auto_disable()

        # Cache result if enabled
        if self.config.enable_caching:
            self._cache_result(cache_key, aggregated)

        logger.info(f"Completed multi-site test: {aggregated.successful_tests}/{aggregated.total_tests} successful")

        return aggregated

    def _fastest_first(
        self,
        card: Dict[str, Any],
        sites: List[str],
        test_function: Callable
    ) -> AggregatedResult:
        """Return as soon as first successful result is obtained.

        Args:
            card: Card data
            sites: List of sites
            test_function: Test function

        Returns:
            AggregatedResult: Aggregated results
        """
        results: List[SiteTestResult] = []
        futures = {}

        # Submit all tests
        for site in sites:
            future = self.executor.submit(self._execute_site_test, card, site, test_function)
            futures[future] = site

        try:
            # Wait for first success or all failures
            for future in as_completed(futures, timeout=self.config.timeout):
                result = future.result()
                results.append(result)

                if result.success:
                    logger.info(f"First success from site: {result.site}")
                    # Cancel remaining futures
                    for f in futures:
                        if not f.done():
                            f.cancel()
                    break
        except TimeoutError:
            logger.warning("Global timeout reached in fastest-first strategy")
            # Cancel remaining futures
            for future in futures:
                if not future.done():
                    future.cancel()

        return self._aggregate_results(results, TestStrategy.FASTEST, len(results) < len(sites))

    def _majority_strategy(
        self,
        card: Dict[str, Any],
        sites: List[str],
        test_function: Callable
    ) -> AggregatedResult:
        """Wait for majority consensus before returning.

        Args:
            card: Card data
            sites: List of sites
            test_function: Test function

        Returns:
            AggregatedResult: Aggregated results
        """
        results: List[SiteTestResult] = []
        futures = {}
        majority_needed = (len(sites) // 2) + 1

        # Submit all tests
        for site in sites:
            future = self.executor.submit(self._execute_site_test, card, site, test_function)
            futures[future] = site

        try:
            # Wait for majority
            for future in as_completed(futures, timeout=self.config.timeout):
                result = future.result()
                results.append(result)

                # Check if we have majority
                successful = sum(1 for r in results if r.success)
                failed = sum(1 for r in results if not r.success)

                if successful >= majority_needed or failed >= majority_needed:
                    logger.info(f"Majority reached: {successful} successes, {failed} failures")
                    # Cancel remaining futures
                    for f in futures:
                        if not f.done():
                            f.cancel()
                    break
        except TimeoutError:
            logger.warning("Global timeout reached in majority strategy")
            for future in futures:
                if not future.done():
                    future.cancel()

        return self._aggregate_results(results, TestStrategy.MAJORITY, len(results) < len(sites))

    def _threshold_strategy(
        self,
        card: Dict[str, Any],
        sites: List[str],
        test_function: Callable
    ) -> AggregatedResult:
        """Return when threshold number of successes is reached.

        Args:
            card: Card data
            sites: List of sites
            test_function: Test function

        Returns:
            AggregatedResult: Aggregated results
        """
        results: List[SiteTestResult] = []
        futures = {}

        # Submit all tests
        for site in sites:
            future = self.executor.submit(self._execute_site_test, card, site, test_function)
            futures[future] = site

        try:
            # Wait for threshold
            for future in as_completed(futures, timeout=self.config.timeout):
                result = future.result()
                results.append(result)

                # Check if threshold reached
                successful = sum(1 for r in results if r.success)
                if successful >= self.config.threshold_count:
                    logger.info(f"Threshold reached: {successful} successes")
                    # Cancel remaining futures
                    for f in futures:
                        if not f.done():
                            f.cancel()
                    break
        except TimeoutError:
            logger.warning("Global timeout reached in threshold strategy")
            for future in futures:
                if not future.done():
                    future.cancel()

        return self._aggregate_results(results, TestStrategy.THRESHOLD, len(results) < len(sites))

    def _adaptive_strategy(
        self,
        card: Dict[str, Any],
        sites: List[str],
        test_function: Callable
    ) -> AggregatedResult:
        """Adaptive strategy based on site performance history.

        Args:
            card: Card data
            sites: List of sites
            test_function: Test function

        Returns:
            AggregatedResult: Aggregated results
        """
        # Start with fastest sites first
        sorted_sites = self._sort_sites_by_performance(sites)

        # Test top performers first
        initial_batch = sorted_sites[:min(3, len(sorted_sites))]
        remaining = sorted_sites[3:]

        results: List[SiteTestResult] = []

        # Execute initial batch
        initial_results = self._execute_parallel_batch(card, initial_batch, test_function)
        results.extend(initial_results)

        # Check if we have enough successful results
        successful = sum(1 for r in results if r.success)
        if successful >= 2:  # 2 successes from top performers is good
            logger.info("Adaptive strategy: Got 2 successes from top performers")
            return self._aggregate_results(results, TestStrategy.ADAPTIVE, False)

        # Execute remaining sites if needed
        if remaining:
            remaining_results = self._execute_parallel_batch(card, remaining, test_function)
            results.extend(remaining_results)

        return self._aggregate_results(results, TestStrategy.ADAPTIVE, False)

    def _all_strategy(
        self,
        card: Dict[str, Any],
        sites: List[str],
        test_function: Callable
    ) -> AggregatedResult:
        """Wait for all sites to complete.

        Args:
            card: Card data
            sites: List of sites
            test_function: Test function

        Returns:
            AggregatedResult: Aggregated results
        """
        results = self._execute_parallel_batch(card, sites, test_function)
        return self._aggregate_results(results, TestStrategy.ALL, False)

    def _execute_parallel_batch(
        self,
        card: Dict[str, Any],
        sites: List[str],
        test_function: Callable
    ) -> List[SiteTestResult]:
        """Execute tests on a batch of sites in parallel.

        Args:
            card: Card data
            sites: List of sites
            test_function: Test function

        Returns:
            List of SiteTestResult
        """
        results: List[SiteTestResult] = []
        futures = {}

        # Submit all tests
        for site in sites:
            future = self.executor.submit(self._execute_site_test, card, site, test_function)
            futures[future] = site

        try:
            # Wait for all to complete
            for future in as_completed(futures, timeout=self.config.timeout):
                try:
                    result = future.result()
                    results.append(result)
                except Exception as e:
                    site = futures[future]
                    logger.error(f"Error executing test on site {site}: {e}")
                    results.append(SiteTestResult(
                        site=site,
                        success=False,
                        error=str(e)
                    ))
        except TimeoutError:
            logger.warning("Global timeout reached")
            # Get partial results
            for future, site in futures.items():
                if not future.done():
                    future.cancel()
                    results.append(SiteTestResult(
                        site=site,
                        success=False,
                        error="Timeout"
                    ))

        return results

    def _execute_site_test(
        self,
        card: Dict[str, Any],
        site: str,
        test_function: Callable
    ) -> SiteTestResult:
        """Execute test on a single site with retry logic.

        Args:
            card: Card data
            site: Site identifier
            test_function: Test function

        Returns:
            SiteTestResult
        """
        retry_count = 0
        last_error = None

        while retry_count <= self.config.max_retries:
            start_time = time.time()

            try:
                # Execute test with site timeout
                result = test_function(card, site)
                duration_ms = (time.time() - start_time) * 1000

                return SiteTestResult(
                    site=site,
                    success=True,
                    result=result,
                    duration_ms=duration_ms,
                    retry_count=retry_count
                )

            except Exception as e:
                duration_ms = (time.time() - start_time) * 1000
                last_error = str(e)
                logger.warning(f"Site {site} test failed (attempt {retry_count + 1}): {e}")

                if not self.config.retry_failed or retry_count >= self.config.max_retries:
                    break

                retry_count += 1
                time.sleep(0.5 * retry_count)  # Exponential backoff

        return SiteTestResult(
            site=site,
            success=False,
            error=last_error or "Unknown error",
            retry_count=retry_count
        )

    def _aggregate_results(
        self,
        results: List[SiteTestResult],
        strategy: TestStrategy,
        partial: bool
    ) -> AggregatedResult:
        """Aggregate results from multiple sites.

        Args:
            results: List of site test results
            strategy: Strategy used
            partial: Whether results are partial

        Returns:
            AggregatedResult
        """
        if not results:
            return self._create_empty_result()

        successful = [r for r in results if r.success]
        failed = [r for r in results if not r.success]

        # Calculate durations
        durations = [r.duration_ms for r in results if r.duration_ms > 0]
        avg_duration = statistics.mean(durations) if durations else 0.0

        # Find fastest and slowest
        fastest_site = min(successful, key=lambda x: x.duration_ms).site if successful else None
        slowest_site = max(results, key=lambda x: x.duration_ms).site if results else None

        # Determine consensus result
        consensus = self._calculate_consensus(successful) if successful else None

        return AggregatedResult(
            success=len(successful) > 0,
            total_tests=len(results),
            successful_tests=len(successful),
            failed_tests=len(failed),
            results=results,
            fastest_site=fastest_site,
            slowest_site=slowest_site,
            avg_duration_ms=avg_duration,
            strategy_used=strategy,
            partial_results=partial,
            consensus_result=consensus
        )

    def _calculate_consensus(self, successful_results: List[SiteTestResult]) -> Optional[Dict[str, Any]]:
        """Calculate consensus result from successful tests.

        Args:
            successful_results: List of successful results

        Returns:
            Consensus result dictionary or None
        """
        if not successful_results:
            return None

        # Simple consensus: return most common result
        # In practice, this would be more sophisticated
        return successful_results[0].result

    def _apply_load_balancing(self, sites: List[str]) -> List[str]:
        """Apply load balancing to site selection.

        Args:
            sites: List of sites

        Returns:
            Reordered list of sites
        """
        # Sort by reliability score
        return self._sort_sites_by_performance(sites)

    def _sort_sites_by_performance(self, sites: List[str]) -> List[str]:
        """Sort sites by performance metrics.

        Args:
            sites: List of sites

        Returns:
            Sorted list of sites
        """
        def get_score(site: str) -> float:
            metrics = self.site_metrics.get(site)
            if not metrics or metrics.status == SiteStatus.DISABLED:
                return 0.0
            return metrics.reliability_score

        return sorted(sites, key=get_score, reverse=True)

    def _update_metrics(self, results: List[SiteTestResult]) -> None:
        """Update site performance metrics.

        Args:
            results: List of site test results
        """
        for result in results:
            if result.site not in self.site_metrics:
                self.site_metrics[result.site] = SitePerformanceMetrics(site=result.site)

            self.site_metrics[result.site].update(result)

    def _check_auto_disable(self) -> None:
        """Check and auto-disable failing sites."""
        for site, metrics in self.site_metrics.items():
            if metrics.consecutive_failures >= self.config.failure_threshold:
                if site not in self.disabled_sites:
                    logger.warning(f"Auto-disabling site {site} due to {metrics.consecutive_failures} consecutive failures")
                    self.disabled_sites.add(site)
                    metrics.status = SiteStatus.DISABLED

    def _get_cache_key(self, card: Dict[str, Any], sites: List[str]) -> str:
        """Generate cache key for card and sites.

        Args:
            card: Card data
            sites: List of sites

        Returns:
            Cache key string
        """
        card_key = f"{card.get('number', '')}:{card.get('cvv', '')}"
        sites_key = ":".join(sorted(sites))
        return f"{card_key}:{sites_key}"

    def _get_cached_result(self, key: str) -> Optional[AggregatedResult]:
        """Get cached result if valid.

        Args:
            key: Cache key

        Returns:
            Cached AggregatedResult or None
        """
        if key in self.result_cache:
            result, timestamp = self.result_cache[key]
            if datetime.now() - timestamp < timedelta(seconds=self.config.cache_ttl):
                return result
            else:
                del self.result_cache[key]
        return None

    def _cache_result(self, key: str, result: AggregatedResult) -> None:
        """Cache result.

        Args:
            key: Cache key
            result: Result to cache
        """
        self.result_cache[key] = (result, datetime.now())

    def _create_empty_result(self) -> AggregatedResult:
        """Create empty result for error cases.

        Returns:
            Empty AggregatedResult
        """
        return AggregatedResult(
            success=False,
            total_tests=0,
            successful_tests=0,
            failed_tests=0,
            results=[]
        )

    def get_site_metrics(self, site: Optional[str] = None) -> Dict[str, Any]:
        """Get performance metrics for site(s).

        Args:
            site: Specific site or None for all sites

        Returns:
            Dictionary of metrics
        """
        if site:
            metrics = self.site_metrics.get(site)
            if not metrics:
                return {}
            return {
                "site": metrics.site,
                "total_tests": metrics.total_tests,
                "success_rate": metrics.success_rate,
                "avg_duration_ms": metrics.avg_duration_ms,
                "reliability_score": metrics.reliability_score,
                "status": metrics.status.value
            }
        else:
            return {
                site: self.get_site_metrics(site)
                for site in self.site_metrics.keys()
            }

    def reset_site_metrics(self, site: Optional[str] = None) -> None:
        """Reset performance metrics.

        Args:
            site: Specific site or None for all sites
        """
        if site:
            if site in self.site_metrics:
                self.site_metrics[site] = SitePerformanceMetrics(site=site)
                logger.info(f"Reset metrics for site: {site}")
        else:
            self.site_metrics.clear()
            logger.info("Reset all site metrics")

    def enable_site(self, site: str) -> None:
        """Enable a disabled site.

        Args:
            site: Site identifier
        """
        if site in self.disabled_sites:
            self.disabled_sites.remove(site)
            if site in self.site_metrics:
                self.site_metrics[site].status = SiteStatus.ACTIVE
                self.site_metrics[site].consecutive_failures = 0
            logger.info(f"Enabled site: {site}")

    def disable_site(self, site: str) -> None:
        """Manually disable a site.

        Args:
            site: Site identifier
        """
        if site not in self.disabled_sites:
            self.disabled_sites.add(site)
            if site in self.site_metrics:
                self.site_metrics[site].status = SiteStatus.DISABLED
            logger.info(f"Disabled site: {site}")

    def export_metrics(self, filepath: str) -> None:
        """Export metrics to JSON file.

        Args:
            filepath: Path to export file
        """
        metrics_data = {
            "sites": {},
            "disabled_sites": list(self.disabled_sites),
            "timestamp": datetime.now().isoformat()
        }

        for site, metrics in self.site_metrics.items():
            metrics_data["sites"][site] = {
                "total_tests": metrics.total_tests,
                "successful_tests": metrics.successful_tests,
                "failed_tests": metrics.failed_tests,
                "success_rate": metrics.success_rate,
                "avg_duration_ms": metrics.avg_duration_ms,
                "reliability_score": metrics.reliability_score,
                "status": metrics.status.value,
                "consecutive_failures": metrics.consecutive_failures
            }

        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(metrics_data, f, indent=2)

        logger.info(f"Exported metrics to: {filepath}")

    def shutdown(self) -> None:
        """Shutdown the executor and cleanup resources."""
        logger.info("Shutting down MultiSiteParallel")
        self.executor.shutdown(wait=True)
        self.result_cache.clear()
