from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import StreamingResponse

from cloud_spec_parser.llm_client import (
    LLMCallError,
    MissingAPIKeyError,
    NativeGeminiClient,
)
from cloud_spec_parser.parser import (
    StructuredLLMClient,
    parse_workload_request,
    stream_architecture_brief,
)
from cloud_spec_parser.schemas import ParseRequest, ParseResponse

app = FastAPI(
    title="CloudSpecParser API",
    version="0.1.0",
    description="Layer 1: Structured cloud spec extractor using native google-genai SDK.",
)


def get_client() -> StructuredLLMClient:
    """FastAPI dependency that provides a configured Gemini client."""
    try:
        return NativeGeminiClient()
    except MissingAPIKeyError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/health")
def health() -> dict[str, str]:
    """Liveness probe for load balancers and containers."""
    return {"status": "ok", "service": "cloud-spec-parser"}


@app.post("/parse", response_model=ParseResponse)
def parse_endpoint(
    payload: ParseRequest,
    client: Annotated[StructuredLLMClient, Depends(get_client)],
) -> ParseResponse:
    """Extract a validated CloudWorkloadSpec JSON object from messy text."""
    try:
        return parse_workload_request(payload.raw_text, client=client)
    except LLMCallError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/parse/stream")
def parse_stream_endpoint(
    payload: ParseRequest,
    client: Annotated[NativeGeminiClient, Depends(get_client)],
) -> StreamingResponse:
    """Extract the spec and stream a human-readable architecture readiness brief."""
    try:
        result = parse_workload_request(payload.raw_text, client=client)
    except LLMCallError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return StreamingResponse(
        stream_architecture_brief(result.spec, client=client),
        media_type="text/plain",
    )
