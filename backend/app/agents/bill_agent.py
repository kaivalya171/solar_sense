"""Bill_Agent: reads a bill (PDF or image) and extracts profile fields (Requirements 2.1, 2.5, 2.7, 2.9).

The file is checked by magic bytes and size before any model call, is sent to the model as a
document or image block, and is never written to disk or object storage.
"""

from __future__ import annotations

import warnings
from typing import Literal

from pydantic import BaseModel, Field
from strands import Agent
from strands.models.model import Model

from app.agents.prompts import BILL_AGENT_PROMPT

MAX_BYTES = 5 * 1024 * 1024


class BillRejected(ValueError):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


class BillExtraction(BaseModel):
    """Fields read from an electricity bill. Leave a field null when it cannot be read."""

    discom: Literal["JVVNL", "AVVNL", "UNKNOWN"] | None = Field(
        default=None, description="Distribution company: JVVNL (Jaipur) or AVVNL (Ajmer); UNKNOWN for any other")
    category: Literal["DS", "NDS"] | None = Field(default=None, description="DS for domestic, NDS for non-domestic")
    sanctioned_kw: float | None = Field(default=None, description="Sanctioned or connected load in kW")
    contract_demand_kva: float | None = Field(default=None, description="Contract demand in kVA, null if not shown")
    metering_type: Literal["net", "gross", "net_billing"] | None = Field(
        default=None, description="net for net or bi-directional meters, gross for gross meters, net_billing")
    monthly_units: list[float] | None = Field(
        default=None, description="Billed units for each calendar month in order January..December")
    recorded_max_demand_kva: float | None = Field(default=None, description="Maximum demand recorded, kVA")


def detect_format(data: bytes) -> tuple[Literal["document", "image"], str]:
    if data.startswith(b"%PDF"):
        return "document", "pdf"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image", "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image", "jpeg"
    raise BillRejected(415, "unsupported_type", "Upload a PDF, PNG or JPEG bill.")


def check_upload(data: bytes) -> tuple[Literal["document", "image"], str]:
    if len(data) > MAX_BYTES:
        raise BillRejected(413, "too_large", "The bill file is larger than 5 MB.")
    if not data:
        raise BillRejected(415, "unsupported_type", "The uploaded file is empty.")
    return detect_format(data)


def extract_bill(data: bytes, model: Model) -> BillExtraction:
    kind, fmt = check_upload(data)
    block = ({"document": {"format": fmt, "name": "electricity-bill", "source": {"bytes": data}}}
             if kind == "document" else {"image": {"format": fmt, "source": {"bytes": data}}})
    agent = Agent(model=model, system_prompt=BILL_AGENT_PROMPT, callback_handler=None)
    content = [{"text": "Extract the fields from this electricity bill."}, block]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        result = agent.structured_output(BillExtraction, content)
    if result.discom in (None, "UNKNOWN"):
        raise BillRejected(422, "not_a_supported_bill", "This does not look like a JVVNL or AVVNL bill.")
    if result.monthly_units is not None and len(result.monthly_units) != 12:
        result = result.model_copy(update={"monthly_units": None})
    return result
