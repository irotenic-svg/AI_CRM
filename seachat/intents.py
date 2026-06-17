from __future__ import annotations

import re
from typing import Any

from .llm import LLM, ToolSpec


def _regex_intent(query: str) -> int:
    q = query.strip().lower()
    if not q:
        return 0
    if re.search(r"(职业|转行|简历|面试|求职|offer|薪资|涨薪)", q):
        return 1
    if re.search(r"(课程|报名|学费|价格|课表|学习路径|训练营|班)", q):
        return 2
    return 0


def build_intent_tools() -> list[ToolSpec]:
    return [
        ToolSpec(
            name="set_intent_market",
            description="用户想咨询 AI 职业相关问题（转行、简历、面试、求职、薪资、职业方向等）",
            parameters={"type": "object", "properties": {}, "required": []},
            handler=lambda _: {"intent": "market", "code": 1},
        ),
        ToolSpec(
            name="set_intent_course",
            description="用户想咨询课程相关问题（报名、学费、课表、学习路径、训练营等）",
            parameters={"type": "object", "properties": {}, "required": []},
            handler=lambda _: {"intent": "course", "code": 2},
        ),
        ToolSpec(
            name="set_intent_general",
            description="用户的输入属于普通闲聊、问候、或其他不相关的主题",
            parameters={"type": "object", "properties": {}, "required": []},
            handler=lambda _: {"intent": "general", "code": 0},
        ),
    ]


def detect_intent_code(llm: LLM, query: str) -> int:
    if not llm.enabled:
        return _regex_intent(query)

    tools = build_intent_tools()
    messages = [
        {
            "role": "system",
            "content": (
                "你是一个意图分类助手。请根据用户输入调用最合适的 tool 来确定意图类别，只做分类不要回答。"
                "\n分类规则："
                "\n- AI职业咨询：转行、简历、面试、求职、offer、薪资、职业规划"
                "\n- 课程咨询：课程、报名、学费、课表、学习路径、训练营"
                "\n- 一般咨询：闲聊、问候、或与上述均不相关"
            ),
        },
        {"role": "user", "content": query},
    ]
    try:
        result_text = llm.chat_with_tools(messages=messages, tools=tools, max_tool_rounds=1)
        if isinstance(result_text, str) and result_text:
            import json as _json
            parsed = _json.loads(result_text)
            code = int(parsed.get("code", 0)) if isinstance(parsed, dict) else 0
            return code if code in (0, 1, 2) else 0
    except Exception:
        pass
    return _regex_intent(query)
