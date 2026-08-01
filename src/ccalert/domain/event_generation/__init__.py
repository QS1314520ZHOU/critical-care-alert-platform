"""Event generation domain module.

Provides the RiskFinding → RiskEvent generation pipeline:
- Decisions (Action + Reason enums)
- Severity mapping policy
- Deduplication policy
- Event generation eligibility policy
- RiskEvent factory
"""

from .decisions import EventGenerationAction, EventGenerationReason
from .deduplication_policy import DeduplicationKeys, DeduplicationPolicy
from .event_generation_policy import (
    EligibilityResult,
    EventGenerationPolicy,
    EventGenerationPolicyConfig,
    ReopenEligibility,
)
from .receipt import EventGenerationReceipt
from .risk_event_factory import RiskEventFactory
from .severity_mapping_policy import (
    FakeSeverityMappingPolicy,
    PassThroughSeverityMappingPolicy,
    RulepackMetadataSeverityMappingPolicy,
    SeverityMappingPolicy,
    SeverityMappingResult,
)

__all__ = [
    "EventGenerationAction",
    "EventGenerationReason",
    "DeduplicationKeys",
    "DeduplicationPolicy",
    "EligibilityResult",
    "EventGenerationPolicy",
    "EventGenerationPolicyConfig",
    "EventGenerationReceipt",
    "ReopenEligibility",
    "RiskEventFactory",
    "FakeSeverityMappingPolicy",
    "PassThroughSeverityMappingPolicy",
    "RulepackMetadataSeverityMappingPolicy",
    "SeverityMappingPolicy",
    "SeverityMappingResult",
]
