import json
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any, AsyncIterator, Awaitable, Callable

import httpx

from .config import get_settings


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    handler: Callable[[dict[str, Any]], Awaitable[str]]


class Agent:
    def __init__(
        self,
        *,
        model: str | None = None,
        base_url: str | None = None,
        api_key: str | None = None,
        timeout_seconds: float = 60.0,
        max_steps: int = 6,
    ) -> None:
        settings = get_settings()
        resolved_model = model if model is not None else (settings.llm_model or None)
        resolved_base_url = base_url if base_url is not None else (settings.llm_base_url or None)
        resolved_api_key = api_key if api_key is not None else (settings.llm_api_key or None)

        self.model = resolved_model
        self.base_url = (resolved_base_url or "").rstrip("/")
        self.api_key = resolved_api_key
        self.timeout_seconds = timeout_seconds
        self.max_steps = max_steps

    def _llm_enabled(self) -> bool:
        return bool(self.base_url and self.model)

    def _chat_completions_url(self) -> str:
        base = (self.base_url or "").rstrip("/")
        if base.endswith("/v1"):
            return f"{base}/chat/completions"
        return f"{base}/v1/chat/completions"

    async def _chat(self, messages: list[dict[str, str]]) -> str:
        if not self._llm_enabled():
            raise RuntimeError("LLM not configured")

        url = self._chat_completions_url()
        headers: dict[str, str] = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.2,
        }

        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()

        try:
            return data["choices"][0]["message"]["content"]
        except Exception as e:
            raise RuntimeError(f"Invalid LLM response shape: {e}")

    async def chat_stream(self, messages: list[dict[str, str]]) -> AsyncIterator[str]:
        if not self._llm_enabled():
            raise RuntimeError("LLM not configured")

        url = self._chat_completions_url()
        headers: dict[str, str] = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.2,
            "stream": True,
        }

        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            async with client.stream("POST", url, headers=headers, json=payload) as resp:
                resp.raise_for_status()
                async for line in resp.aiter_lines():
                    raw = (line or "").strip()
                    if not raw:
                        continue
                    if raw.startswith("data:"):
                        raw = raw[len("data:") :].strip()
                    if raw == "[DONE]":
                        break
                    try:
                        data = json.loads(raw)
                    except Exception:
                        continue

                    try:
                        delta = data["choices"][0].get("delta") or {}
                        content = delta.get("content")
                    except Exception:
                        content = None

                    if isinstance(content, str) and content:
                        yield content

    @staticmethod
    def _render_tools(tools: list[Tool]) -> str:
        lines = []
        for t in tools:
            lines.append(f"- {t.name}: {t.description}")
        return "\n".join(lines)

    @staticmethod
    def _extract_action(text: str) -> tuple[str, dict[str, Any]] | None:
        m_action = re.search(r"(?im)^Action\s*:\s*(.+?)\s*$", text)
        if not m_action:
            return None
        tool_name = m_action.group(1).strip()

        # Action Input is often multi-line (e.g. markdown). The old regex only matched a single-line
        # JSON blob and frequently failed, resulting in args={}. Instead:
        # - capture the whole Action Input block
        # - strip ```json fences if any
        # - try json.loads
        # - fallback to raw string under {"value": ...}

        m_input = re.search(r"(?im)^Action Input\s*:\s*(.*)$", text)
        if not m_input:
            return tool_name, {}

        rest = text[m_input.end() :]
        first_line = (m_input.group(1) or "").rstrip()
        block = (first_line + "\n" + rest).strip("\n")

        # Cut at the next ReAct section header if present.
        m_cut = re.search(r"(?im)^\s*(Observation|Thought|Action|Final)\s*:\s*", block)
        if m_cut:
            block = block[: m_cut.start()].strip()

        if not block:
            return tool_name, {}

        # Strip fenced code block
        b = block.strip()
        if b.startswith("```"):
            lines = b.splitlines()
            # remove first fence line
            lines = lines[1:]
            # remove last fence line if any
            if lines and lines[-1].strip().startswith("```"):
                lines = lines[:-1]
            b = "\n".join(lines).strip()

        # Try JSON
        try:
            parsed = json.loads(b)
            if isinstance(parsed, dict):
                return tool_name, parsed
            return tool_name, {"value": parsed}
        except Exception:
            # Fallback: pass raw text to tool
            return tool_name, {"value": b}

    @staticmethod
    def _extract_final(text: str) -> str | None:
        m = re.search(r"(?is)^.*?^Final\s*:\s*(.*)$", text)
        if not m:
            return None
        return m.group(1).strip()

    async def run_react(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        tools: list[Tool],
    ) -> str:
        if not self._llm_enabled():
            raise RuntimeError("LLM not configured")

        tool_desc = self._render_tools(tools)
        system = (
            system_prompt
            + "\n\n"
            + "You are a single-agent system using a single ReAct loop."
            + "\n"
            + "Use the following format strictly:\n"
            + "Thought: ...\n"
            + "Action: <tool name>\n"
            + "Action Input: <json object>\n"
            + "Observation: <filled by system>\n"
            + "... (repeat) ...\n"
            + "Final: <final report markdown>\n\n"
            + "Available tools:\n"
            + tool_desc
        )

        messages: list[dict[str, str]] = [
            {"role": "system", "content": system},
            {"role": "user", "content": user_prompt},
        ]

        for _ in range(self.max_steps):
            assistant = await self._chat(messages)
            final = self._extract_final(assistant)
            if final:
                return final

            action = self._extract_action(assistant)
            if not action:
                messages.append({"role": "assistant", "content": assistant})
                messages.append(
                    {
                        "role": "user",
                        "content": "Observation: No valid Action/Final found. Provide Final report now.",
                    }
                )
                continue

            tool_name, tool_args = action
            tool = next((t for t in tools if t.name == tool_name), None)
            if tool is None:
                messages.append({"role": "assistant", "content": assistant})
                messages.append(
                    {
                        "role": "user",
                        "content": f"Observation: Unknown tool '{tool_name}'. Provide Final report now.",
                    }
                )
                continue

            observation = await tool.handler(tool_args)
            messages.append({"role": "assistant", "content": assistant})
            messages.append({"role": "user", "content": f"Observation: {observation}"})

        raise RuntimeError("Agent reached max steps without Final")

    @staticmethod
    def fallback_report(*, task: dict[str, Any], detections: list[dict[str, Any]]) -> str:
        from collections import Counter

        counts = Counter([d.get("category") for d in detections])
        lines = []
        lines.append(f"# 遥感巡检报告（自动生成）")
        lines.append("")
        lines.append(f"- 任务ID：{task.get('id')}")
        lines.append(f"- 任务类型：{task.get('kind')}")
        lines.append(f"- 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append("")
        lines.append("## 一、巡检摘要")
        lines.append("")
        lines.append(f"本次巡检共发现疑似违规点位 {len(detections)} 处。")
        if counts:
            lines.append("违规类型统计：")
            for k, v in counts.most_common():
                lines.append(f"- {k}: {v}")
        lines.append("")
        lines.append("## 二、点位明细（Top 10）")
        lines.append("")
        for d in detections[:10]:
            lines.append(
                f"- {d.get('category')} | lon={d.get('lon')} lat={d.get('lat')} | conf={d.get('confidence')}"
            )
        lines.append("")
        lines.append("## 三、整改建议（模板）")
        lines.append("")
        lines.append("1. 建议对上述点位开展现场核查，确认是否存在‘四乱’行为。")
        lines.append("2. 若属实，建议依法依规下达整改通知书，限期整改，并留存影像与现场取证材料。")
        lines.append("3. 对高频点位建议纳入重点监管清单，增加巡检频次。")
        lines.append("")
        lines.append("## 四、责任人匹配说明")
        lines.append("")
        lines.append("系统按行政区划进行派单与分级管理。")
        return "\n".join(lines)
