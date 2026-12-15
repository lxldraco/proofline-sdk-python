"""Symbol locations through the public SDK and both HTTP clients."""

import pytest

from proofline import (
    AsyncProoflineClient,
    CustomerFinding,
    ProoflineClient,
    SymbolSpan,
    finding_symbol_spans,
)

from .fixtures import FINDING, ORG, TOKEN, finding
from .http_server import Reply, Server


@pytest.mark.parametrize("mode", ["sync", "async"])
async def test_locate_symbols_in_fetched_finding(mode: str) -> None:
    payload = {
        **finding(),
        "claim": "🤖 grader.check calls check twice.",
        "impact": "The tokenizer drops token.",
        "remediation": "Keep token in grader.check.",
        "symbols": ["check", "token", "grader", "grader.check", "check"],
    }
    with Server(lambda request, index: Reply(body=payload)) as server:
        if mode == "sync":
            with ProoflineClient(TOKEN, base_url=server.url) as client:
                item = client.get_finding(ORG, FINDING)
        else:
            async with AsyncProoflineClient(TOKEN, base_url=server.url) as async_client:
                item = await async_client.get_finding(ORG, FINDING)
    assert [r.path for r in server.requests] == [f"/api/v1/organizations/{ORG}/findings/{FINDING}"]
    spans = finding_symbol_spans(item)
    assert spans == (
        SymbolSpan("claim", 2, 14, "grader.check"),
        SymbolSpan("claim", 21, 26, "check"),
        SymbolSpan("impact", 20, 25, "token"),
        SymbolSpan("remediation", 5, 10, "token"),
        SymbolSpan("remediation", 14, 26, "grader.check"),
    )
    for span in spans:
        assert getattr(item, span.field)[span.start : span.end] == span.symbol
    assert item.to_dict() == payload


@pytest.mark.parametrize(
    ("text", "symbols", "expected"),
    [
        ("tokenizer token token_id Token token2 $token", ["token"], ["token"]),
        ("Größe, größe, Größe2", ["Größe"], ["Größe"]),
        ("cafe\u0301 café cafe", ["cafe"], ["cafe"]),
        ("cafe\u0301 café", ["cafe\u0301"], ["cafe\u0301"]),
        ("a.b axb [x] f() C++", ["a.b", "[x]", "C++", "f()"], ["a.b", "[x]", "f()", "C++"]),
        ("a.b.c", ["b.c", "a.b", "a"], ["a.b"]),
        ("a.bc", ["a.b", "a"], ["a"]),
        ("id/id", ["", " ", "id", "id"], ["id", "id"]),
        ("undeclared", [], []),
        ("", ["name"], []),
    ],
)
def test_literal_boundaries(text: str, symbols: list[str], expected: list[str]) -> None:
    item = CustomerFinding.from_dict({**finding(), "claim": text, "impact": "", "symbols": symbols})
    spans = finding_symbol_spans(item)
    assert [s.symbol for s in spans] == expected
    assert [text[s.start : s.end] for s in spans] == expected
    assert all(a.end <= b.start for a, b in zip(spans, spans[1:]))


def test_null_remediation_and_no_logging_of_code_in_repr() -> None:
    item = CustomerFinding.from_dict(
        {**finding(), "claim": "private_name", "symbols": ["private_name"], "remediation": None}
    )
    spans = finding_symbol_spans(item)
    assert spans == (SymbolSpan("claim", 0, 12, "private_name"),)
    assert "private_name" not in repr(spans)
