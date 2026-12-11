"""Text aus einem PDF lesen – läuft als eigener Prozess mit Zeit- und Speichergrenze (siehe doc_pdf_extract in app.py).

Liest das PDF von stdin und schreibt JSON nach stdout: {"title": str, "pages": [str, …], "total": int}.
Führt nichts aus, was im PDF steht (pypdf liest nur Text), schreibt keine Dateien.
"""
import io
import json
import sys

MAX_PAGES = 300


def main():
    from pypdf import PdfReader
    data = sys.stdin.buffer.read()
    reader = PdfReader(io.BytesIO(data), strict=False)
    if reader.is_encrypted:
        try:
            reader.decrypt("")                  # nur PDFs ohne Passwort (z. B. mit Rechte-Sperre)
        except Exception:
            raise SystemExit(3)
    title = ""
    try:
        title = (reader.metadata.title or "") if reader.metadata else ""
    except Exception:
        pass
    pages = []
    for page in reader.pages[:MAX_PAGES]:
        try:
            pages.append(page.extract_text() or "")
        except Exception:
            pages.append("")
    json.dump({"title": str(title)[:200], "pages": pages, "total": len(reader.pages)}, sys.stdout, ensure_ascii=False)


if __name__ == "__main__":
    main()
