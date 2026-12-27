from career_intelligence.domain.models.candidate import Candidate
from career_intelligence.domain.models.career_track import CareerTrack
from career_intelligence.domain.models.job_role import JobRole
from career_intelligence.domain.models.search_profile import (
    RoleSearchProfile,
    RoleSearchTerm,
)
from career_intelligence.domain.models.job_discovery import (
    Credential,
    CanonicalJob,
    JobCollectionRun,
    JobSource,
    JobProviderCredential,
    ProviderCredential,
    SourceListing,
    DuplicateReview,
)
from career_intelligence.domain.models.job_matching import JobRoleMatch
from career_intelligence.domain.models.employer import Employer, EmployerIdentityReview, EmployerObservation
from career_intelligence.domain.models.market_intelligence import (
    CanonicalJobSkill, CanonicalJobTechnology, JobAttributeEvidence, Skill, Technology,
)
from career_intelligence.domain.models.problem_intelligence import Problem, ProblemEvidence
from career_intelligence.domain.models.project_recommendation import ProjectRecommendation, ProjectRecommendationEvidence
from career_intelligence.domain.models.learning_path import LearningPath, LearningObjective, LearningObjectiveDependency
from career_intelligence.domain.models.project_prioritization import ProjectEvaluation, ProjectSelection
from career_intelligence.domain.models.project_execution import (
    ProjectExecutionPlan, ProjectExecutionPhase, ProjectExecutionTask,
    ProjectTaskDependency, ProjectTestActivity, ProjectPortfolioEvidence,
)
from career_intelligence.domain.models.portfolio_artifact import PortfolioArtifact

__all__ = [
    "Candidate",
    "CareerTrack",
    "JobRole",
    "RoleSearchProfile",
    "RoleSearchTerm",
    "JobSource",
    "SourceListing",
    "CanonicalJob",
    "JobCollectionRun",
    "ProviderCredential",
    "Credential",
    "JobProviderCredential",
    "DuplicateReview",
    "JobRoleMatch",
    "Employer",
    "EmployerObservation",
    "EmployerIdentityReview",
    "Skill", "Technology", "CanonicalJobSkill", "CanonicalJobTechnology", "JobAttributeEvidence",
    "Problem", "ProblemEvidence",
    "ProjectRecommendation", "ProjectRecommendationEvidence",
    "LearningPath", "LearningObjective", "LearningObjectiveDependency",
    "ProjectEvaluation", "ProjectSelection",
    "ProjectExecutionPlan", "ProjectExecutionPhase", "ProjectExecutionTask", "ProjectTaskDependency",
    "ProjectTestActivity", "ProjectPortfolioEvidence",
    "PortfolioArtifact",
]
