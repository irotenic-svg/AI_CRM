from __future__ import annotations

import logging
import sqlite3
from typing import Any

from .db import add_chat_message, fetch_chat_history
from .intents import detect_intent_code
from .llm import LLM
from .prompts import PromptTemplates
from .vectorstore import VectorStores

logger = logging.getLogger(__name__)


def _format_context(docs: list[dict[str, Any]]) -> str:
    parts: list[str] = []
    for i, d in enumerate(docs, start=1):
        meta = d.get("metadata") or {}
        title = meta.get("title") or meta.get("source") or d.get("id")
        parts.append(f"[{i}] {title}\n{d.get('text')}")
    return "\n\n".join(parts)


def _rag_answer(
    llm: LLM,
    system_prompt: str,
    query: str,
    docs: list[dict[str, Any]],
) -> str:
    context = _format_context(docs)
    if llm.enabled:
        messages = [
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": f"问题：{query}\n\n资料：\n{context}\n\n请基于资料回答。",
            },
        ]
        return llm.chat(messages)
    if not docs:
        return "我还没有检索到相关资料。你能补充一下你的目标、当前背景以及你最关心的约束条件吗？"
    return f"我先基于现有资料给你一个初步建议：\n\n{context}\n\n如果你告诉我你的具体背景（年限/方向/目标），我可以进一步细化方案。"


def SeaChatInterview(
    conn: sqlite3.Connection,
    vectorstores: VectorStores,
    templates: PromptTemplates,
    llm: LLM,
    phone_number: str,
    query: str,
) -> str:
    try:
        chat_history = fetch_chat_history(conn, phone_number)
        add_chat_message(conn, phone_number, "user", query)

        intent_code = detect_intent_code(llm, query)
        is_new_user = not chat_history

        if intent_code == 1:
            retrieved = vectorstores.query("market", query, k=4)
            docs = [
                {"id": d.id, "text": d.text, "metadata": d.metadata, "distance": d.distance}
                for d in retrieved
            ]
            response = _rag_answer(llm, templates.rag_system, query, docs)
        elif intent_code == 2:
            retrieved = vectorstores.query("course", query, k=4)
            docs = [
                {"id": d.id, "text": d.text, "metadata": d.metadata, "distance": d.distance}
                for d in retrieved
            ]
            response = _rag_answer(llm, templates.rag_system, query, docs)
        else:
            if llm.enabled:
                messages = [
                    {"role": "system", "content": "你是一个中文访谈助手，目标是澄清需求并引导下一步。回答简洁。"},
                    {"role": "user", "content": query},
                ]
                response = llm.chat(messages)
            else:
                response = "我理解了。为了更准确给建议，你能补充：1) 你的目标；2) 当前背景；3) 期望时间范围；4) 你最担心的风险？"

        add_chat_message(conn, phone_number, "assistant", response, metadata={"intent_code": intent_code})
        if is_new_user:
            response = templates.initial_greeting + "\n\n" + response
        return response

    except Exception:
        logger.exception("SeaChatInterview failed for phone=%s", phone_number)
        return "抱歉，处理你的请求时出现了错误，请稍后重试。"
