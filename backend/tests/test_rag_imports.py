import runpy
import sys
from pathlib import Path

import pytest


def test_package_import() -> None:
    from backend.rag.rag_service import generate_rag_answer

    assert callable(generate_rag_answer)


def test_direct_script_import(monkeypatch: pytest.MonkeyPatch) -> None:
    script = Path(__file__).resolve().parents[1] / "rag" / "rag_service.py"
    monkeypatch.setattr(sys, "path", [str(script.parent), *sys.path[1:]])
    monkeypatch.setattr("backend.rag.retriever.query_by_semantic_search", lambda query: {})
    monkeypatch.setattr("backend.rag.retriever.format_semantic_search", lambda retrieved_doc: [])
    monkeypatch.setattr("backend.llm.client.generate_response", lambda chat_history: "ok")
    runpy.run_path(str(script), run_name="__main__")
    assert sys.path[0] == str(script.parents[2])
