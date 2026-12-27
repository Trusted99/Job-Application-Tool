from career_intelligence.modules.job_discovery.service import (
    CanonicalJobService,
    JobCollectionRunService,
    JobSourceService,
)
from career_intelligence.modules.job_discovery.capabilities import CapabilityCheck, ProviderCapabilityService
from career_intelligence.modules.job_discovery.connectors import ConnectorRegistry, InvalidCredentialsError
from career_intelligence.modules.job_discovery.credentials import CredentialService
from career_intelligence.modules.job_discovery.discovery import DiscoveryOutcome, DiscoveryService, JobDiscoveryService
from career_intelligence.modules.job_discovery.adzuna import (
    AdzunaCredentialStatus,
    check_adzuna_credentials,
    register_adzuna,
)
from career_intelligence.modules.job_discovery.persistence import (
    JobNormalizationService,
    JobImportResult,
    JobImportService,
    JobPersistenceService,
    sanitize_provider_payload,
)
from career_intelligence.modules.job_discovery.duplicates import (
    CONFIRMED_DUPLICATE,
    NOT_DUPLICATE,
    PENDING,
    DuplicateCandidate,
    DuplicateDetectionService,
    DuplicateMatchingConfig,
    DuplicateReviewService,
)
from career_intelligence.modules.job_discovery.matching import (
    EXCLUDED,
    POSSIBLE_MATCH,
    STRONG_MATCH,
    WEAK_MATCH,
    JobRoleMatchingService,
    RoleMatchEvaluation,
    RoleMatchingConfig,
)
from career_intelligence.modules.job_discovery.orchestration import (
    DiscoveryExecutionReport,
    DiscoveryOrchestrationService,
    DiscoveryRequest,
)
from career_intelligence.modules.job_discovery.reporting import DiscoveryReportService
from career_intelligence.modules.job_discovery.employers import (
    EmployerResolutionResult,
    EmployerResolutionService,
    normalize_domain,
    normalize_employer_name,
)
from career_intelligence.modules.job_discovery.market_intelligence import (
    DemandPeriod, JobAttributeService, JobDemandService, MarketIntelligenceReportService,
)
from career_intelligence.modules.job_discovery.employer_hiring import EmployerHiringService
from career_intelligence.modules.job_discovery.problem_intelligence import (
    ProblemDemandService, ProblemReportService, ProblemService, normalize_problem_title,
)

__all__ = [
    "JobSourceService", "CanonicalJobService", "JobCollectionRunService",
    "CredentialService", "ProviderCapabilityService", "CapabilityCheck",
    "ConnectorRegistry", "InvalidCredentialsError", "JobDiscoveryService",
    "DiscoveryService", "DiscoveryOutcome",
    "register_adzuna", "check_adzuna_credentials", "AdzunaCredentialStatus",
    "JobImportService", "JobImportResult", "sanitize_provider_payload",
    "JobNormalizationService", "JobPersistenceService",
    "DuplicateCandidate", "DuplicateDetectionService", "DuplicateMatchingConfig",
    "DuplicateReviewService", "PENDING", "CONFIRMED_DUPLICATE", "NOT_DUPLICATE",
    "JobRoleMatchingService", "RoleMatchingConfig", "RoleMatchEvaluation",
    "STRONG_MATCH", "POSSIBLE_MATCH", "WEAK_MATCH", "EXCLUDED",
    "DiscoveryOrchestrationService", "DiscoveryExecutionReport", "DiscoveryRequest",
    "DiscoveryReportService",
    "EmployerResolutionService", "EmployerResolutionResult", "normalize_domain", "normalize_employer_name",
    "JobAttributeService", "JobDemandService", "MarketIntelligenceReportService", "DemandPeriod",
    "EmployerHiringService",
    "ProblemService", "ProblemDemandService", "ProblemReportService", "normalize_problem_title",
]
