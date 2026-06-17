from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Callable, Iterable

from openai import OpenAI


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    parameters: dict[str, Any]
    handler: Callable[[dict[str, Any]], Any]


class LLM:
    def __init__(
        self,
        api_key: str | None,
        model: str,
        base_url: str | None = None,
        reasoning_effort: str | None = None,
        thinking_enabled: bool = False,
    ) -> None:
        self.model = model
        self._reasoning_effort = reasoning_effort
        self._thinking_enabled = thinking_enabled
        self._client = OpenAI(api_key=api_key, base_url=base_url) if api_key else None

    @property
    def enabled(self) -> bool:
        return self._client is not None

    def chat(self, messages: list[dict[str, Any]]) -> str:
        if not self._client:
            raise RuntimeError("LLM API key is not set")
        kwargs: dict[str, Any] = {}
        if self._reasoning_effort:
            kwargs["reasoning_effort"] = self._reasoning_effort
        if self._thinking_enabled:
            kwargs["extra_body"] = {"thinking": {"type": "enabled"}}
        resp = self._client.chat.completions.create(model=self.model, messages=messages, stream=False, **kwargs)
        return resp.choices[0].message.content or ""

    def chat_with_tools(
        self,
        messages: list[dict[str, Any]],
        tools: list[ToolSpec],
        max_tool_rounds: int = 3,
    ) -> str:
        if not self._client:
            raise RuntimeError("LLM API key is not set")
        tool_payload = [
            {
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": t.description,
                    "parameters": t.parameters,
                },
            }
            for t in tools
        ]
        tool_map = {t.name: t.handler for t in tools}
        cur_messages = list(messages)

        for _ in range(max_tool_rounds):
            kwargs: dict[str, Any] = {}
            if self._reasoning_effort:
                kwargs["reasoning_effort"] = self._reasoning_effort
            if self._thinking_enabled:
                kwargs["extra_body"] = {"thinking": {"type": "enabled"}}
            resp = self._client.chat.completions.create(
                model=self.model,
                messages=cur_messages,
                tools=tool_payload,
                tool_choice="auto",
                stream=False,
                **kwargs,
            )
            msg = resp.choices[0].message
            if not msg.tool_calls:
                return msg.content or ""
            cur_messages.append(
                {
                    "role": "assistant",
                    "content": msg.content,
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": tc.type,
                            "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                        }
                        for tc in msg.tool_calls
                    ],
                }
            )
            for tc in msg.tool_calls:
                name = tc.function.name
                raw_args = tc.function.arguments or "{}"
                args = json.loads(raw_args)
                handler = tool_map.get(name)
                if not handler:
                    result = {"error": f"Unknown tool: {name}"}
                else:
                    try:
                        result = handler(args)
                    except Exception as e:
                        result = {"error": str(e)}
                cur_messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": json.dumps(result, ensure_ascii=False),
                    }
                )
        return "抱歉，我在处理工具调用时超出了轮次限制。"

    def stream_chat(self, messages: list[dict[str, Any]]) -> Iterable[str]:
        if not self._client:
            raise RuntimeError("LLM API key is not set")
        kwargs: dict[str, Any] = {}
        if self._reasoning_effort:
            kwargs["reasoning_effort"] = self._reasoning_effort
        if self._thinking_enabled:
            kwargs["extra_body"] = {"thinking": {"type": "enabled"}}
        stream = self._client.chat.completions.create(model=self.model, messages=messages, stream=True, **kwargs)
        for event in stream:
            if not event.choices:
                continue
            delta = event.choices[0].delta
            if delta and delta.content:
                yield delta.content
