import json
from pathlib import Path

import pytest

from app.agents.bill_agent import BillRejected, check_upload, extract_bill
from app.agents.scripted import ScriptedModel
from app.config import get_settings

BILLS = get_settings().data_dir / "bills"
EXPECTED = json.loads((BILLS / "expected.json").read_text())
PDF = (BILLS / "avvnl_non_domestic.pdf").read_bytes()


def test_rejects_wrong_type_size_and_empty():
    with pytest.raises(BillRejected) as e:
        check_upload(b"GIF89a....")
    assert e.value.status == 415
    with pytest.raises(BillRejected) as e:
        check_upload(b"%PDF" + b"0" * (5 * 1024 * 1024))
    assert e.value.status == 413
    with pytest.raises(BillRejected):
        check_upload(b"")
    assert check_upload(b"\x89PNG\r\n\x1a\nxxxx") == ("image", "png")
    assert check_upload(b"\xff\xd8\xff\xe0xx") == ("image", "jpeg")


def test_unknown_discom_is_rejected():
    model = ScriptedModel([], structured=[{"discom": "UNKNOWN"}])
    with pytest.raises(BillRejected) as e:
        extract_bill(PDF, model)
    assert e.value.status == 422


def test_extraction_passes_document_and_keeps_unread_fields_empty():
    model = ScriptedModel([], structured=[{"discom": "AVVNL", "category": "NDS", "sanctioned_kw": 50,
                                           "monthly_units": [1.0] * 5}])
    out = extract_bill(PDF, model)
    assert out.discom == "AVVNL" and out.contract_demand_kva is None
    assert out.monthly_units is None  # not 12 values: left empty for the user


@pytest.fixture
def scripted_app(app):
    app.state.llm_available = lambda: True
    expected = EXPECTED["avvnl_non_domestic.pdf"]
    app.state.model_factory = lambda purpose: ScriptedModel([], structured=[expected])
    return app


def test_endpoint_extracts_without_writing_files(scripted_app, monkeypatch, tmp_path):
    from fastapi.testclient import TestClient

    writes = []
    monkeypatch.setattr(Path, "write_bytes", lambda self, data: writes.append(self))
    import boto3

    monkeypatch.setattr(boto3, "client", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no AWS calls")))
    client = TestClient(scripted_app)
    resp = client.post("/bill/extract", files={"file": ("bill.pdf", PDF, "application/pdf")})
    assert resp.status_code == 200 and resp.json() == EXPECTED["avvnl_non_domestic.pdf"]
    assert writes == []


def test_endpoint_errors(scripted_app):
    from fastapi.testclient import TestClient

    client = TestClient(scripted_app)
    assert client.post("/bill/extract", files={"file": ("x.gif", b"GIF89a", "image/gif")}).status_code == 415
    scripted_app.state.llm_available = lambda: False
    resp = client.post("/bill/extract", files={"file": ("bill.pdf", PDF, "application/pdf")})
    assert resp.status_code == 503 and resp.json()["error"]["code"] == "llm_unavailable"


@pytest.mark.integration
@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_bedrock_extracts_every_field(name):
    from app.agents.model import bedrock_model

    out = extract_bill((BILLS / name).read_bytes(), bedrock_model("bill", temperature=0.0))
    assert out.model_dump() == EXPECTED[name]
