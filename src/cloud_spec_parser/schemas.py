from enum import Enum

from pydantic import BaseModel, Field


class Environment(str, Enum):
        DEV = "dev"
        STAGING = "staging"
        PROD = "prod"
        UNKNOWN = "unknown"


class Urgency(str, Enum):
        LOW = "low"
        MEDIUM = "medium"
        HIGH = "high"
        CRITICAL = "critical"


class ManagedServiceType(str, Enum):
        REDIS = "redis"
        POSTGRES = "postgres"
        VECTOR_DB = "vector_db"
        OBJECT_STORAGE = "object_storage"
        LOAD_BALANCER = "load_balancer"
        KUBERNETES = "kubernetes"
        OTHER = "other"


class ComputeNodeSpec(BaseModel):
        """Represents a group of compute servers/VMs requested."""

        role: str = Field(description="Purpose of this node group, e.g., app-server, worker.")
        count: int = Field(ge=1, description="Number of servers/instances requested.")
        vcpu: int | None = Field(default=None, ge=1, le=256, description="vCPUs per node if stated.")
        ram_gb: int | None = Field(default=None, ge=1, le=2048, description="RAM in GB per node if stated.")
        storage_gb: int | None = Field(default=None, ge=10, description="Disk storage in GB if stated.")
        os_image: str | None = Field(default=None, description="OS or base image if mentioned, e.g., Ubuntu 24.04.")


class ManagedServiceSpec(BaseModel):
        """Represents managed cloud services (DBs, caches, queues, etc.)."""

        service_type: ManagedServiceType
        name_or_version: str | None = Field(default=None, description="Exact software/version if mentioned.")
        notes: str | None = Field(default=None, description="Extra sizing or configuration notes.")


class CloudWorkloadSpec(BaseModel):
        """Structured cloud deployment specification extracted from messy text."""

        workload_name: str = Field(description="Short kebab-case or readable name for the workload.")
        environment: Environment = Field(default=Environment.UNKNOWN)
        region: str | None = Field(default=None, description="Cloud region or city if mentioned.")
        nodes: list[ComputeNodeSpec] = Field(default_factory=list)
        managed_services: list[ManagedServiceSpec] = Field(default_factory=list)
        monthly_budget_inr: int | None = Field(default=None, ge=0, description="Monthly budget in INR if stated.")
        compliance_requirements: list[str] = Field(
            default_factory=list,
            description="Compliance tags like ISO-27001, SOC2, GDPR, RBI, HIPAA.",
        )
        urgency: Urgency = Field(default=Urgency.MEDIUM)
        missing_information: list[str] = Field(
            default_factory=list,
            description="Important details missing from the user's request (do NOT invent values).",
        )


class TokenUsage(BaseModel):
        """Tracks exact AI token usage and approximate cost per request."""

        prompt_tokens: int = 0
        output_tokens: int = 0
        total_tokens: int = 0
        estimated_cost_usd: float = 0.0


class ParseRequest(BaseModel):
        """API request body."""

        raw_text: str = Field(min_length=10, max_length=10000, description="Messy cloud request text.")


class ParseResponse(BaseModel):
        """Full response returned by both CLI and FastAPI endpoint."""

        spec: CloudWorkloadSpec
        usage: TokenUsage
        model: str
        latency_ms: float 