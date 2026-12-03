from collections.abc import Iterator
from typing import Protocol

from cloud_spec_parser.config import get_settings
from cloud_spec_parser.llm_client import NativeGeminiClient
from cloud_spec_parser.schemas import (
    CloudWorkloadSpec,
    ParseResponse,
    TokenUsage,
)


class StructuredLLMClient(Protocol):
    """Interface satisfied by both NativeGeminiClient and test mocks."""

    def generate_structured(
        self,
        *,
        prompt: str,
        system_instruction: str,
        response_model: type[CloudWorkloadSpec],
        temperature: float = 0.0,
    ) -> tuple[CloudWorkloadSpec, TokenUsage, float]: ...


SYSTEM_INSTRUCTION = """
You are a senior Cloud Infrastructure Architect extracting specs.
Convert the user's messy request into the CloudWorkloadSpec JSON schema.

Rules:
1. Extract ONLY facts stated or strongly implied in the request.
2. NEVER invent vCPU, RAM, disk, region, or budget—leave them null.
3. Put missing details (region, RAM, vCPU, OS, budget) in `missing_information`.
4. Use a short kebab-case name for `workload_name`.
""".strip()


def parse_workload_request(
    raw_text: str,
    client: StructuredLLMClient | None = None,
) -> ParseResponse:
    """Parse messy cloud text into a validated CloudWorkloadSpec."""
    settings = get_settings()
    active_client = client or NativeGeminiClient(settings)

    spec, usage, latency_ms = active_client.generate_structured(
        prompt=f"Extract cloud workload spec from:\n\n{raw_text}",
        system_instruction=SYSTEM_INSTRUCTION,
        response_model=CloudWorkloadSpec,
        temperature=0.0,
    )

    return ParseResponse(
        spec=spec,
        usage=usage,
        model=settings.gemini_model,
        latency_ms=latency_ms,
    )


def stream_architecture_brief(
    spec: CloudWorkloadSpec,
    client: NativeGeminiClient | None = None,
) -> Iterator[str]:
    """Stream a short readiness brief for the parsed workload spec."""
    active_client = client or NativeGeminiClient(get_settings())
    prompt = (
        "Write a concise 4-bullet cloud readiness brief for this spec. "
        "Highlight items in missing_information.\n\n"
        f"{spec.model_dump_json(indent=2)}"
    )
    return active_client.stream_text(
        prompt=prompt,
        system_instruction="You are a concise cloud backend engineer.",
    )
