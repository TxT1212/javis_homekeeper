from __future__ import annotations

import logging

from cursor_sdk import Agent, AgentOptions, CursorAgentError, LocalAgentOptions

from javis.capture.package import CapturePackage
from javis.config import Config

logger = logging.getLogger(__name__)


class CursorAgentClient:
    """通过 Cursor SDK 将打包信息发送给 Agent 并获取回复。"""

    def __init__(self, config: Config) -> None:
        self.config = config
        if not config.cursor_api_key:
            raise ValueError(
                "未设置 CURSOR_API_KEY 环境变量。请在 Cursor Dashboard -> Integrations 创建 API Key。"
            )

    def ask(self, package: CapturePackage, user_message: str | None = None) -> str:
        prompt = self._build_prompt(package, user_message)
        logger.info("正在调用 Cursor Agent...")

        try:
            result = Agent.prompt(
                prompt,
                AgentOptions(
                    api_key=self.config.cursor_api_key,
                    model=self.config.cursor_model,
                    local=LocalAgentOptions(cwd=str(self.config.cursor_cwd)),
                ),
            )
        except CursorAgentError as exc:
            logger.error("Agent 启动失败: %s (retryable=%s)", exc.message, exc.is_retryable)
            raise

        if result.status == "error":
            logger.error("Agent 运行失败: run_id=%s", result.id)
            raise RuntimeError(f"Cursor Agent 运行失败: {result.id}")

        response_text = (result.result or "").strip()
        if not response_text:
            response_text = "抱歉，我暂时无法回答您的问题。"

        logger.info("Agent 回复长度: %d 字符", len(response_text))
        return response_text

    @staticmethod
    def _build_prompt(package: CapturePackage, user_message: str | None) -> str:
        context = package.to_prompt_context()
        extra = f"\n\n补充说明: {user_message}" if user_message else ""

        if package.has_image:
            return (
                "你是贾老板的语音助手 Javis。用户通过语音唤醒了你。\n"
                "请用简洁、自然的中文口语化风格回答，适合语音播报（避免 Markdown 和过长列表）。\n\n"
                f"{context}{extra}"
            )

        return (
            "你是贾老板的语音助手 Javis。\n"
            "请用简洁、自然的中文口语化风格回答，适合语音播报（避免 Markdown 和过长列表）。\n\n"
            f"用户说：{context}{extra}"
        )
