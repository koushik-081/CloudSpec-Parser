from fastapi.testclient import TestClient

from cloud_spec_parser.api import app, get_client
from cloud_spec_parser.parser import parse_workload_request
from cloud_spec_parser.schemas import (
    CloudWorkloadSpec,
    ComputeNodeSpec,
    Environment,
    ManagedServiceSpec,
    ManagedServiceType,
    TokenUsage,
    Urgency,
)


class FakeGeminiClient:
    """In-memory mock client so tests run offline without spending API quota."""

    def generate_structured(
        self,
        *,
        prompt: str,
        system_instruction: str,
        response_model: type[CloudWorkloadSpec],
        temperature: float = 0.0,
    ) -> tuple[CloudWorkloadSpec, TokenUsage, float]:
        assert "Extract cloud workload spec" in prompt
        assert temperature == 0.0

        spec = CloudWorkloadSpec(
            workload_name="orders-redis-cluster",
            environment=Environment.STAGING,
            region="mumbai",
            nodes=[
                ComputeNodeSpec(
                    role="app-server",
                    count=2,
                    vcpu=4,
                    ram_gb=16,
                    os_image="Ubuntu 24.04",
                )
            ],
            managed_services=[
                ManagedServiceSpec(
                    service_type=ManagedServiceType.REDIS,
                    name_or_version="Redis 7",
                )
            ],
            monthly_budget_inr=25000,
            compliance_requirements=["ISO-27001"],
            urgency=Urgency.HIGH,
            missing_information=["disk storage_gb not specified"],
        )
        usage = TokenUsage(
            prompt_tokens=120,
            output_tokens=80,
            total_tokens=200,
            estimated_cost_usd=0.000066,
        )
        return spec, usage, 42.5


def test_parse_workload_request_returns_validated_spec() -> None:
    result = parse_workload_request(
        "Need 2 Ubuntu servers in Mumbai with 4 vCPU, 16GB RAM and Redis for staging.",
        client=FakeGeminiClient(),
    )

    assert result.spec.workload_name == "orders-redis-cluster"
    assert result.spec.environment == Environment.STAGING
    assert result.spec.nodes[0].count == 2
    assert result.spec.managed_services[0].service_type == ManagedServiceType.REDIS
    assert result.usage.total_tokens == 200
    assert result.latency_ms == 42.5


def test_api_health_endpoint() -> None:
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_api_parse_endpoint_with_dependency_override() -> None:
    app.dependency_overrides[get_client] = lambda: FakeGeminiClient()
    try:
        client = TestClient(app)
        resp = client.post(
            "/parse",
            json={
                "raw_text": "Need 2 Ubuntu servers in Mumbai with Redis, budget 25k INR."
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["spec"]["workload_name"] == "orders-redis-cluster"
        assert body["spec"]["missing_information"] == ["disk storage_gb not specified"]
        assert body["usage"]["total_tokens"] == 200
    finally:
        app.dependency_overrides.clear()


def test_api_parse_rejects_too_short_input() -> None:
    app.dependency_overrides[get_client] = lambda: FakeGeminiClient()
    try:
        client = TestClient(app)
        resp = client.post("/parse", json={"raw_text": "hi"})
        assert resp.status_code == 422
    finally:
        app.dependency_overrides.clear()
