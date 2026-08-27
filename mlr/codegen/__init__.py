"""Public code-generation API and protocol constants."""

from mlr.codegen.artifacts import generate_artifacts
from mlr.codegen.protocol import (
    BRIDGE_LATENCY_LEN,
    ERROR_MSG_TYPE,
    EVENT_MSG_TYPE,
    FRAME_LEN,
    REQUEST_MSG_TYPE,
    RESPONSE_MSG_TYPE,
    SERIALIZED_TURNAROUND_LEN,
    TURNAROUND_BYTE,
    TURNAROUND_LEN,
)
from mlr.project import ComponentSpec, ProjectSpec, sanitize_identifier

__all__ = [
    "BRIDGE_LATENCY_LEN",
    "ComponentSpec",
    "ERROR_MSG_TYPE",
    "EVENT_MSG_TYPE",
    "FRAME_LEN",
    "ProjectSpec",
    "REQUEST_MSG_TYPE",
    "RESPONSE_MSG_TYPE",
    "SERIALIZED_TURNAROUND_LEN",
    "TURNAROUND_BYTE",
    "TURNAROUND_LEN",
    "generate_artifacts",
    "sanitize_identifier",
]
