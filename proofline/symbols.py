"""Locate reviewer-declared code symbols in the original finding text."""

from __future__ import annotations

from dataclasses import dataclass
from dataclasses import field as data_field
from typing import Literal

from ._generated.models.customer_finding import CustomerFinding

_FindingField = Literal["claim", "impact", "remediation"]


@dataclass(frozen=True)
class SymbolSpan:
    """A half-open Python string slice in one field of a finding."""

    field: _FindingField
    start: int
    end: int
    symbol: str = data_field(repr=False)


def _identifier_char(char: str) -> bool:
    # Test continuation, including digits and combining marks, without normalizing the text.
    return char == "$" or ("_" + char).isidentifier()


def finding_symbol_spans(finding: CustomerFinding) -> tuple[SymbolSpan, ...]:
    """Locate literal, case-sensitive occurrences in claim, impact and remediation.

    At each position take the longest boundary-valid declaration, then resume at
    its end. Identifier characters on both sides of an edge block that match.
    Offsets index the original field, not encoded bytes or rendered markup.
    """
    by_initial: dict[str, list[str]] = {}
    symbols = {s for s in finding.symbols if isinstance(s, str) and s.strip()}
    for symbol in sorted(symbols, key=len, reverse=True):
        by_initial.setdefault(symbol[0], []).append(symbol)
    if not by_initial:
        return ()

    spans: list[SymbolSpan] = []
    fields: tuple[tuple[_FindingField, object], ...] = (
        ("claim", finding.claim),
        ("impact", finding.impact),
        ("remediation", finding.remediation),
    )
    for name, text in fields:
        if not isinstance(text, str):
            continue
        start = 0
        while start < len(text):
            initial = text[start]
            if start and _identifier_char(initial) and _identifier_char(text[start - 1]):
                start += 1
                continue
            for symbol in by_initial.get(initial, []):
                if not text.startswith(symbol, start):
                    continue
                end = start + len(symbol)
                if end < len(text) and _identifier_char(symbol[-1]) and _identifier_char(text[end]):
                    continue
                spans.append(SymbolSpan(name, start, end, symbol))
                start = end
                break
            else:
                start += 1
    return tuple(spans)
