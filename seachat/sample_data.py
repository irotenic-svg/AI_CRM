from __future__ import annotations

import sqlite3
from typing import Any

from .db import ensure_schema
from .vectorstore import VectorStores


def init_sample_data(conn: sqlite3.Connection, vectorstores: VectorStores) -> dict[str, Any]:
    ensure_schema(conn)
    r1 = vectorstores.upsert(
        "market",
        [
            {
                "id": "market-001",
                "text": "AI 岗位一般分为算法/工程/产品/数据。转行优先明确目标岗位，并用 2-3 个可展示项目证明能力。",
                "metadata": {"title": "AI 职业方向概览"},
            },
            {
                "id": "market-002",
                "text": "面试准备建议：梳理项目 STAR 叙述、准备可量化指标、建立问题清单（简历深挖/算法基础/系统设计/业务理解）。",
                "metadata": {"title": "面试准备清单"},
            },
        ],
    )
    r2 = vectorstores.upsert(
        "course",
        [
            {
                "id": "course-001",
                "text": "课程咨询要点：先确认目标（求职/转行/提升/兴趣），再确认基础（数学/编程/英语），最后确认时间预算与节奏。",
                "metadata": {"title": "课程咨询框架"},
            },
            {
                "id": "course-002",
                "text": "学习路径示例：Python 基础 → 数据分析 → 机器学习 → 深度学习/LLM 应用 → 作品集与面试。",
                "metadata": {"title": "学习路径示例"},
            },
        ],
    )
    return {"market": r1, "course": r2}

