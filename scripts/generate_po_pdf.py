#!/usr/bin/env python3
"""Generate a minimal, valid fictional Tiruppur textile purchase-order PDF."""

from __future__ import annotations

from pathlib import Path

OUT_PDF = Path(__file__).resolve().parent.parent / "data" / "fixtures" / "tiruppur_po_B17.pdf"

LINES = [
    "FICTIONAL PURCHASE ORDER - DEMO ONLY",
    "Supplier: Kaveri Cotton Mills, Tiruppur, Tamil Nadu",
    "Buyer: MeiSol Demo Retail (Fictional)",
    "Order ID: B17",
    "Item: Combed Cotton T-Shirts (Pack of 10)",
    "Authorized Quantity: 200 pieces",
    "Unit Price: INR 750",
    "Total Amount: INR 1,50,000",
    "Payment Terms: 30 days net",
    "Status: ACTIVE (Demo Fixture - Not a Real Order)",
]


def _escape_pdf_text(s: str) -> str:
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def build_pdf_bytes(lines: list[str]) -> bytes:
    content_parts = ["BT", "/F1 13 Tf", "50 740 Td", "22 TL"]
    for i, line in enumerate(lines):
        if i == 0:
            content_parts.append(f"({_escape_pdf_text(line)}) Tj")
        else:
            content_parts.append(f"T* ({_escape_pdf_text(line)}) Tj")
    content_parts.append("ET")
    stream = "\n".join(content_parts).encode("latin-1")

    objs: list[bytes] = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        f"4 0 obj << /Length {len(stream)} >> stream\n".encode("latin-1") + stream + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]

    out = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = [0]
    for obj in objs:
        offsets.append(len(out))
        out.extend(obj)

    xref_pos = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n".encode("latin-1"))
    out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    out.extend(
        f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1")
    )
    return bytes(out)


def main() -> int:
    OUT_PDF.parent.mkdir(parents=True, exist_ok=True)
    data = build_pdf_bytes(LINES)
    OUT_PDF.write_bytes(data)
    print(f"Wrote {len(data)} bytes -> {OUT_PDF}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
