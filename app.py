from __future__ import annotations

import json
import logging
from typing import Any, Iterable

from flask import Flask, Response, jsonify, render_template, request

from seachat.config import load_settings
from seachat.db import connect, ensure_schema
from seachat.db import fetch_chat_history, list_phone_numbers, delete_chat_history
from seachat.interview import SeaChatInterview
from seachat.llm import LLM
from seachat.prompts import load_prompt_templates
from seachat.sample_data import init_sample_data
from seachat.sql_agent import answer_sql_question
from seachat.vectorstore import VectorStores


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


def _ndjson_stream(text: str, chunk_size: int = 40) -> Iterable[bytes]:
    for i in range(0, len(text), chunk_size):
        payload = {"delta": text[i : i + chunk_size]}
        yield (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
    yield (json.dumps({"done": True}, ensure_ascii=False) + "\n").encode("utf-8")


def _require_json(req: Any) -> dict[str, Any] | None:
    if not req.is_json:
        return None
    data = req.get_json(silent=True)
    return data if isinstance(data, dict) else None


configure_logging()
settings = load_settings()
templates = load_prompt_templates()
llm = LLM(
    api_key=settings.llm_api_key,
    model=settings.llm_model,
    base_url=settings.llm_base_url,
    reasoning_effort=settings.llm_reasoning_effort,
    thinking_enabled=settings.llm_thinking_enabled,
)
conn = connect(settings.db_path)
ensure_schema(conn)
vectorstores = VectorStores(settings.chroma_dir)

app = Flask(__name__)


@app.get("/")
def index() -> Any:
    return render_template("index.html")


@app.get("/chat-page")
def chat_page() -> Any:
    return render_template("chat.html")


@app.get("/chat/phones")
def chat_phones_api() -> Any:
    phones = list_phone_numbers(conn)
    return jsonify({"phones": phones})


@app.get("/health")
def health() -> Any:
    return jsonify({"ok": True})


@app.get("/chat/history")
def chat_history_api() -> Any:
    phone_number = str(request.args.get("phone_number") or "").strip()
    limit_raw = str(request.args.get("limit") or "").strip()
    limit = int(limit_raw) if limit_raw.isdigit() else 50
    limit = max(1, min(limit, 200))
    if not phone_number:
        return jsonify({"error": "phone_number is required"}), 400
    history = fetch_chat_history(conn, phone_number, limit=limit)
    return jsonify(
        {
            "phone_number": phone_number,
            "limit": limit,
            "messages": [{"role": m.role, "content": m.content, "created_at": m.created_at} for m in history],
        }
    )


@app.post("/chat")
def chat_api() -> Response:
    data = _require_json(request)
    if not data:
        return jsonify({"error": "Invalid JSON"}), 400
    phone_number = str(data.get("phone_number") or "").strip()
    query = str(data.get("query") or "").strip()
    if not phone_number or not query:
        return jsonify({"error": "phone_number and query are required"}), 400

    response_text = SeaChatInterview(
        conn=conn,
        vectorstores=vectorstores,
        templates=templates,
        llm=llm,
        phone_number=phone_number,
        query=query,
    )
    return Response(_ndjson_stream(response_text), content_type="application/x-ndjson; charset=utf-8")


@app.delete("/chat/delete/<phone_number>")
def chat_delete_api(phone_number: str) -> Any:
    pn = phone_number.strip()
    if not pn:
        return jsonify({"error": "phone_number is required"}), 400
    deleted = delete_chat_history(conn, pn)
    return jsonify({"deleted": deleted, "phone_number": pn})


@app.post("/vector/upsert")
def vector_upsert_api() -> Any:
    data = _require_json(request)
    if not data:
        return jsonify({"error": "Invalid JSON"}), 400
    collection_name = str(data.get("collection_name") or "").strip()
    documents = data.get("documents")
    if not collection_name or not isinstance(documents, list):
        return jsonify({"error": "collection_name and documents(list) are required"}), 400
    try:
        result = vectorstores.upsert(collection_name, documents)
    except Exception as e:
        return jsonify({"error": str(e)}), 400
    return jsonify(result)


@app.get("/vector/export")
def vector_export_api() -> Any:
    collection_name = str(request.args.get("collection_name") or "").strip()
    limit_raw = str(request.args.get("limit") or "").strip()
    offset_raw = str(request.args.get("offset") or "").strip()
    limit = int(limit_raw) if limit_raw.isdigit() else 200
    offset = int(offset_raw) if offset_raw.isdigit() else 0
    if not collection_name:
        return jsonify({"error": "collection_name is required"}), 400
    try:
        data = vectorstores.export(collection_name=collection_name, limit=limit, offset=offset)
    except Exception as e:
        return jsonify({"error": str(e)}), 400
    return jsonify(data)


@app.post("/admin/init_sample_data")
def init_sample_data_api() -> Any:
    try:
        result = init_sample_data(conn, vectorstores)
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    return jsonify({"ok": True, "result": result})


@app.post("/sql/ask")
def sql_ask_api() -> Any:
    data = _require_json(request)
    if not data:
        return jsonify({"error": "Invalid JSON"}), 400
    question = str(data.get("question") or "").strip()
    if not question:
        return jsonify({"error": "question is required"}), 400
    if not llm.enabled:
        return jsonify({"error": "LLM API key is not set"}), 400
    answer = answer_sql_question(llm=llm, conn=conn, system_prompt=templates.sql_system, question=question)
    return jsonify({"answer": answer})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
