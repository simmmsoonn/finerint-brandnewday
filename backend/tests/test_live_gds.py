"""The live end-to-end check: a real server on port 8000, real models and real SEC EDGAR filings for GDS Holdings, 2025, lender goal.

Run with: pytest tests/test_live_gds.py -m live -s
"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

BACKEND = Path(__file__).resolve().parent.parent
URL = "http://localhost:8000"
CUT_OFF = "2026-04-30"  # The day after the 2025 annual report, so the case is about 2025 and nothing later may be used


@pytest.fixture
def server(tmp_path):
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", 8000)) == 0:
            pytest.fail("Port 8000 is already in use. Stop the other server first")
    folder = Path(os.environ.get("LIVE_DATA_DIR") or tmp_path / "var")
    log = (folder.parent / "server.log").open("w", encoding="utf-8")
    process = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", "8000"], cwd=BACKEND, env={**os.environ, "DATA_DIR": str(folder), "PYTHONUNBUFFERED": "1"}, stdout=log, stderr=subprocess.STDOUT)
    try:
        for _ in range(100):
            try:
                if httpx.get(f"{URL}/api/health", timeout=1).status_code == 200:
                    break
            except httpx.HTTPError:
                assert process.poll() is None, "the server stopped while starting"
                time.sleep(0.3)
        yield folder
    finally:
        process.terminate()
        process.wait(timeout=20)
        log.close()


@pytest.mark.live
def test_gds_2025_lender_from_intake_to_export(server):
    client = httpx.Client(base_url=URL, timeout=60)
    assert client.get("/openapi.json").json()["openapi"].startswith("3.")
    assert client.post("/api/auth/register", json={"username": f"live{int(time.time())}", "password": "correct horse battery"}).status_code == 201
    case = client.post("/api/cases", json={"goal": "lender", "company_name": "GDS Holdings Limited", "stock_code": "9698.HK", "borrower_type": "large", "as_of_date": CUT_OFF, "intake": {"sector": "Data centres with long-term contracts"}}).json()
    base, seen, started = f"/api/cases/{case['id']}", 0, time.monotonic()

    def follow(*stages: str, minutes: int) -> dict:
        nonlocal seen
        end = time.monotonic() + minutes * 60
        while time.monotonic() < end:
            with client.stream("GET", f"{base}/progress", headers={"Last-Event-ID": str(seen)} if seen else {}, timeout=httpx.Timeout(60, read=120)) as reply:
                for line in reply.iter_lines():
                    if line.startswith("id: "):
                        seen = int(line[4:])
                    elif line.startswith("data: "):
                        event = json.loads(line[6:])
                        print(f"{time.monotonic() - started:6.0f}s {event['stage']:16s} {event['agent']:16s} {event['message'][:150]}", flush=True)
            now = client.get(base).json()
            if now["stage"] in stages:
                return now
            assert now["stage"] not in ("failed", "stopped", "out_of_scope"), now["stage_reason"]
            time.sleep(1)
        raise AssertionError(f"still {now['stage']} after {minutes} minutes")

    assert client.post(f"{base}/runs").status_code == 202
    follow("awaiting_approval", minutes=5)
    plan = client.get(f"{base}/plan").json()
    assert plan["company"]["listed_on_hkex"] and plan["company"]["cik"] == "1526125", plan["company"]
    client.put(f"{base}/plan", json={"company": plan["company"]}).raise_for_status()
    client.post(f"{base}/plan/approve").raise_for_status()
    now = follow("awaiting_review", "needs_person", minutes=40)
    if now["stage"] == "needs_person":
        print("needs a person:", now["stage_reason"], flush=True)
        best = client.get(f"{base}/report").json()["decisions"][0]["best_verdict_allowed"]
        client.post(f"{base}/decide", json={"verdict": best, "reason": "Live test: the best verdict the rules allow"}).raise_for_status()
        now = follow("awaiting_review", minutes=20)
    data = client.get(f"{base}/report").json()
    for kind in ("pdf", "docx"):
        file = client.get(f"{base}/export", params={"format": kind})
        file.raise_for_status()
        (server.parent / f"gds.{kind}").write_bytes(file.content)
    (server.parent / "report.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")

    # The real filings were read, not only XBRL figures: adjusted EBITDA is never in XBRL. It stands in the annual report and in the
    # results announcement, so either one will do.
    filings = {source["id"] for source in data["sources"] if source["kind"] == "filing" and "sec.gov" in (source["url"] or "") and source["document_type"] in ("annual_report", "results_announcement") and source["page_count"] > 5}
    assert filings and any(fact["item"] == "adjusted_ebitda" and fact["document_id"] in filings for fact in data["facts"])
    ratios = {ratio["code"]: ratio for ratio in data["ratios"] if ratio["case_name"] == "base" and ratio["variant"] == "main"}
    print({code: ratios[code]["display"] for code in ratios if code.startswith("L")}, [(finding["severity"], finding["code"], finding["family"]) for finding in data["findings"]], data["verdict"], sep="\n", flush=True)
    assert data["verdict"]["verdict"] in ("lend_with_conditions", "no_lend_for_now")
    assert abs(float(ratios["L4"]["value"]) - 8.80) < 0.1 and abs(float(ratios["L3"]["value"]) - 6.15) < 0.1  # Only a test tolerance, not a calculation
    assert 0 < float(ratios["L16"]["value"]) < 1 <= float(ratios["L17"]["value"])  # A13.7: only one of the two core tests fails
    assert ratios["L18"]["level"] == "healthy"  # GDS had positive operating cash flow in both years
    assert all((source["published_on"] or "") <= CUT_OFF for source in data["sources"])  # Nothing published later was used
    sentences = [sentence for section in data["report"]["sections"] for sentence in section["sentences"] if sentence["kind"] == "fact"]
    supported = sum(sentence["citation_result"] == "supported" for sentence in sentences)
    print(f"{supported} of {len(sentences)} factual sentences supported, {len(data['facts'])} facts, {time.monotonic() - started:.0f}s", flush=True)
    assert len(data["report"]["sections"]) == 8 and supported / len(sentences) > 0.8
