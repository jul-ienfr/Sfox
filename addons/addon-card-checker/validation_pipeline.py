"""
Validation Pipeline - Chainable validation steps for card import.
Provides a flexible pipeline architecture for processing card data.
"""

import logging
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass, field
from abc import ABC, abstractmethod
from enum import Enum

logger = logging.getLogger("addon-card-checker.validation_pipeline")


class StepStatus(Enum):
    """Status of a pipeline step."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class StepResult:
    """Result of a single pipeline step."""
    step_name: str
    status: StepStatus
    data: Optional[Dict[str, Any]] = None
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    duration_ms: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'step_name': self.step_name,
            'status': self.status.value,
            'errors': self.errors,
            'warnings': self.warnings,
            'metadata': self.metadata,
            'duration_ms': self.duration_ms
        }


@dataclass
class PipelineResult:
    """Result of running a validation pipeline."""
    success: bool
    final_data: Optional[Dict[str, Any]] = None
    steps: List[StepResult] = field(default_factory=list)
    total_duration_ms: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'success': self.success,
            'final_data': self.final_data,
            'steps': [s.to_dict() for s in self.steps],
            'total_duration_ms': self.total_duration_ms,
            'steps_completed': sum(1 for s in self.steps if s.status == StepStatus.COMPLETED),
            'steps_failed': sum(1 for s in self.steps if s.status == StepStatus.FAILED)
        }


class PipelineStep(ABC):
    """Abstract base class for pipeline steps."""
    
    def __init__(self, name: str, continue_on_error: bool = False):
        """
        Initialize pipeline step.
        
        Args:
            name: Step name
            continue_on_error: Continue to next step even if this step fails
        """
        self.name = name
        self.continue_on_error = continue_on_error
        self._enabled = True

    @abstractmethod
    def execute(self, data: Dict[str, Any]) -> StepResult:
        """
        Execute the pipeline step.
        
        Args:
            data: Input data for the step
            
        Returns:
            StepResult with execution status and output data
        """
        pass

    def enable(self) -> None:
        """Enable this step."""
        self._enabled = True

    def disable(self) -> None:
        """Disable this step."""
        self._enabled = False

    def is_enabled(self) -> bool:
        """Check if step is enabled."""
        return self._enabled


class CleaningStep(PipelineStep):
    """Step that cleans and preprocesses card data."""
    
    def __init__(self, normalizer=None):
        super().__init__("cleaning", continue_on_error=False)
        self.normalizer = normalizer

    def execute(self, data: Dict[str, Any]) -> StepResult:
        """Execute cleaning step."""
        import time
        start = time.time()
        result = StepResult(
            step_name=self.name,
            status=StepStatus.COMPLETED,
            data=data.copy()
        )
        
        try:
            if self.normalizer:
                norm_result = self.normalizer.normalize_card(data)
                result.data = norm_result.data
                result.warnings = norm_result.warnings
            else:
                # Basic cleaning
                result.data = self._basic_clean(data)
            
            result.duration_ms = int((time.time() - start) * 1000)
            
        except Exception as e:
            logger.error(f"Error in exception handler: {e}", exc_info=True)
            result.status = StepStatus.FAILED
            result.errors.append(str(e))
            result.duration_ms = int((time.time() - start) * 1000)
        
        return result

    def _basic_clean(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Basic data cleaning."""
        cleaned = {}
        
        for key, value in data.items():
            if isinstance(value, str):
                # Strip whitespace
                value = value.strip()
                # Remove extra spaces
                value = ' '.join(value.split())
            cleaned[key] = value
        
        return cleaned


class NormalizationStep(PipelineStep):
    """Step that normalizes card data format."""
    
    def __init__(self, normalizer=None):
        super().__init__("normalization", continue_on_error=False)
        self.normalizer = normalizer

    def execute(self, data: Dict[str, Any]) -> StepResult:
        """Execute normalization step."""
        import time
        start = time.time()
        result = StepResult(
            step_name=self.name,
            status=StepStatus.COMPLETED,
            data=data.copy()
        )
        
        try:
            if self.normalizer:
                norm_result = self.normalizer.normalize_card(data)
                result.data = norm_result.data
                result.warnings = norm_result.warnings
            else:
                result.data = self._basic_normalize(data)
            
            result.duration_ms = int((time.time() - start) * 1000)
            
        except Exception as e:
            logger.error(f"Error in exception handler: {e}", exc_info=True)
            result.status = StepStatus.FAILED
            result.errors.append(str(e))
            result.duration_ms = int((time.time() - start) * 1000)
        
        return result

    def _basic_normalize(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Basic normalization."""
        normalized = data.copy()
        
        # Normalize card number
        if 'number' in normalized:
            number = str(normalized['number'])
            normalized['number'] = number.replace(' ', '').replace('-', '')
        
        # Normalize expiry
        if 'expiry' in normalized and not ('expiry_month' in normalized and 'expiry_year' in normalized):
            expiry = str(normalized['expiry'])
            parts = expiry.replace('\\', '/').split('/')
            if len(parts) >= 2:
                normalized['expiry_month'] = parts[0].zfill(2)
                normalized['expiry_year'] = parts[-1][-2:]
        
        return normalized


class LuhnValidationStep(PipelineStep):
    """Step that validates card numbers using Luhn algorithm."""
    
    def __init__(self, require_valid: bool = True):
        super().__init__("luhn_validation", continue_on_error=False)
        self.require_valid = require_valid

    def execute(self, data: Dict[str, Any]) -> StepResult:
        """Execute Luhn validation step."""
        import time
        start = time.time()
        result = StepResult(
            step_name=self.name,
            status=StepStatus.COMPLETED,
            data=data.copy()
        )
        
        try:
            number = data.get('number', '')
            if not number:
                result.status = StepStatus.FAILED
                result.errors.append("Missing card number")
            else:
                is_valid = self._validate_luhn(str(number))
                if not is_valid:
                    if self.require_valid:
                        result.status = StepStatus.FAILED
                        result.errors.append("Card number failed Luhn validation")
                    else:
                        result.warnings.append("Card number failed Luhn validation")
                else:
                    result.metadata['luhn_valid'] = True
            
            result.duration_ms = int((time.time() - start) * 1000)
            
        except Exception as e:
            logger.error(f"Error in exception handler: {e}", exc_info=True)
            result.status = StepStatus.FAILED
            result.errors.append(str(e))
            result.duration_ms = int((time.time() - start) * 1000)
        
        return result

    def _validate_luhn(self, card_number: str) -> bool:
        """Validate card number using Luhn algorithm."""
        num = card_number.replace(' ', '').replace('-', '')
        
        if not num.isdigit() or len(num) < 13:
            return False
        
        total = 0
        reverse_digits = num[::-1]
        
        for i, digit in enumerate(reverse_digits):
            n = int(digit)
            if i % 2 == 1:
                n *= 2
                if n > 9:
                    n -= 9
            total += n
        
        return total % 10 == 0


class DeduplicationStep(PipelineStep):
    """Step that checks for duplicate cards."""
    
    def __init__(self, existing_cards: List[Dict[str, Any]] = None, deduplicator=None):
        super().__init__("deduplication", continue_on_error=True)
        self.existing_cards = existing_cards or []
        self.deduplicator = deduplicator

    def execute(self, data: Dict[str, Any]) -> StepResult:
        """Execute deduplication step."""
        import time
        start = time.time()
        result = StepResult(
            step_name=self.name,
            status=StepStatus.COMPLETED,
            data=data.copy()
        )
        
        try:
            if self.deduplicator:
                dedup_result = self.deduplicator.find_duplicates(data, self.existing_cards)
                result.metadata['is_duplicate'] = dedup_result.is_duplicate
                result.metadata['duplicate_matches'] = len(dedup_result.matches)
                
                if dedup_result.is_duplicate:
                    result.warnings.append(f"Duplicate card detected: {dedup_result.best_match.card_id}")
            else:
                # Basic duplicate check
                for existing in self.existing_cards:
                    if existing.get('number') == data.get('number'):
                        result.metadata['is_duplicate'] = True
                        result.warnings.append(f"Duplicate card: {existing.get('id', 'unknown')}")
                        break
                else:
                    result.metadata['is_duplicate'] = False
            
            result.duration_ms = int((time.time() - start) * 1000)
            
        except Exception as e:
            logger.error(f"Error in exception handler: {e}", exc_info=True)
            result.status = StepStatus.FAILED
            result.errors.append(str(e))
            result.duration_ms = int((time.time() - start) * 1000)
        
        return result


class QualityScoringStep(PipelineStep):
    """Step that scores card data quality."""
    
    def __init__(self, scorer=None):
        super().__init__("quality_scoring", continue_on_error=True)
        self.scorer = scorer

    def execute(self, data: Dict[str, Any]) -> StepResult:
        """Execute quality scoring step."""
        import time
        start = time.time()
        result = StepResult(
            step_name=self.name,
            status=StepStatus.COMPLETED,
            data=data.copy()
        )
        
        try:
            if self.scorer:
                score = self.scorer.score_card(data)
                result.metadata['quality_score'] = score.overall
                result.metadata['quality_breakdown'] = {
                    'number': score.number_score,
                    'expiry': score.expiry_score,
                    'cvv': score.cvv_score,
                    'name': score.name_score,
                    'metadata': score.metadata_score
                }
                
                if score.warnings:
                    result.warnings.extend(score.warnings)
            else:
                # Basic quality check
                quality = 0.0
                if data.get('number'):
                    quality += 0.3
                if data.get('expiry_month') and data.get('expiry_year'):
                    quality += 0.3
                if data.get('cvv'):
                    quality += 0.2
                if data.get('cardholder_name'):
                    quality += 0.2
                
                result.metadata['quality_score'] = quality
            
            result.duration_ms = int((time.time() - start) * 1000)
            
        except Exception as e:
            logger.error(f"Error in exception handler: {e}", exc_info=True)
            result.status = StepStatus.FAILED
            result.errors.append(str(e))
            result.duration_ms = int((time.time() - start) * 1000)
        
        return result


class CustomStep(PipelineStep):
    """Custom pipeline step with user-defined function."""
    
    def __init__(
        self,
        name: str,
        func: Callable[[Dict[str, Any]], StepResult],
        continue_on_error: bool = True
    ):
        super().__init__(name, continue_on_error)
        self.func = func

    def execute(self, data: Dict[str, Any]) -> StepResult:
        """Execute custom step."""
        return self.func(data)


class ValidationPipeline:
    """
    Chainable validation pipeline for card import.
    
    Features:
    - Add/remove steps dynamically
    - Enable/disable individual steps
    - Continue on error option
    - Detailed result reporting
    - Step execution tracking
    """

    def __init__(self, name: str = "card_import_pipeline"):
        """
        Initialize ValidationPipeline.
        
        Args:
            name: Pipeline name
        """
        self.name = name
        self.steps: List[PipelineStep] = []

    def add_step(self, step: PipelineStep) -> 'ValidationPipeline':
        """Add a step to the pipeline."""
        self.steps.append(step)
        return self

    def remove_step(self, step_name: str) -> bool:
        """Remove a step by name."""
        initial_count = len(self.steps)
        self.steps = [s for s in self.steps if s.name != step_name]
        return len(self.steps) < initial_count

    def get_step(self, step_name: str) -> Optional[PipelineStep]:
        """Get a step by name."""
        for step in self.steps:
            if step.name == step_name:
                return step
        return None

    def enable_step(self, step_name: str) -> bool:
        """Enable a step by name."""
        step = self.get_step(step_name)
        if step:
            step.enable()
            return True
        return False

    def disable_step(self, step_name: str) -> bool:
        """Disable a step by name."""
        step = self.get_step(step_name)
        if step:
            step.disable()
            return True
        return False

    def execute(self, data: Dict[str, Any]) -> PipelineResult:
        """
        Execute the complete pipeline.
        
        Args:
            data: Input data for the pipeline
            
        Returns:
            PipelineResult with all step results
        """
        import time
        start_time = time.time()
        
        result = PipelineResult(success=True, final_data=data.copy())
        
        for step in self.steps:
            if not step.is_enabled():
                continue
            
            # Use data from previous step
            current_data = result.final_data if result.final_data else data
            
            step_result = step.execute(current_data)
            result.steps.append(step_result)
            
            # Update final data
            if step_result.data:
                result.final_data = step_result.data
            
            # Handle failure
            if step_result.status == StepStatus.FAILED:
                if not step.continue_on_error:
                    result.success = False
                    break
                else:
                    logger.warning(f"Step {step.name} failed but continuing")
            
            # Check if step returned error
            if step_result.errors and not step.continue_on_error:
                result.success = False
                break
        
        result.total_duration_ms = int((time.time() - start_time) * 1000)
        
        return result

    def execute_batch(
        self,
        cards: List[Dict[str, Any]]
    ) -> List[PipelineResult]:
        """
        Execute pipeline on multiple cards.
        
        Args:
            cards: List of card dictionaries
            
        Returns:
            List of PipelineResult objects
        """
        return [self.execute(card) for card in cards]


# Convenience functions
def create_default_pipeline(
    normalizer=None,
    scorer=None,
    deduplicator=None
) -> ValidationPipeline:
    """
    Create a default import pipeline with common steps.
    
    Args:
        normalizer: DataNormalizer instance
        scorer: CardQualityScorer instance
        deduplicator: SmartDeduplicator instance
        
    Returns:
        Configured ValidationPipeline
    """
    pipeline = ValidationPipeline("default_import")
    pipeline.add_step(CleaningStep(normalizer))
    pipeline.add_step(NormalizationStep(normalizer))
    pipeline.add_step(LuhnValidationStep())
    pipeline.add_step(DeduplicationStep(deduplicator=deduplicator))
    pipeline.add_step(QualityScoringStep(scorer))
    return pipeline


def run_pipeline(
    data: Dict[str, Any],
    pipeline: Optional[ValidationPipeline] = None
) -> PipelineResult:
    """
    Convenience function to run a pipeline.
    
    Args:
        data: Card data to process
        pipeline: Pipeline to run (creates default if None)
        
    Returns:
        PipelineResult
    """
    if pipeline is None:
        pipeline = create_default_pipeline()
    return pipeline.execute(data)
