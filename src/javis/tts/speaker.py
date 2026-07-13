from __future__ import annotations

import logging
import re

logger = logging.getLogger(__name__)


class Speaker:
    """文字转语音播报（Windows 优先使用 SAPI）。"""

    def __init__(self, rate: int = 180, volume: float = 1.0) -> None:
        self.rate = rate
        self.volume = volume
        self._engine = None

    def _ensure_engine(self):
        if self._engine is None:
            import pyttsx3

            self._engine = pyttsx3.init()
            self._engine.setProperty("rate", self.rate)
            self._engine.setProperty("volume", self.volume)
            self._select_chinese_voice()
        return self._engine

    def _select_chinese_voice(self) -> None:
        engine = self._engine
        if engine is None:
            return

        voices = engine.getProperty("voices")
        preferred = ("huihui", "kangkang", "yaoyao", "chinese", "zh-cn", "zh_cn")
        for voice in voices:
            voice_id = (voice.id or "").lower()
            voice_name = (voice.name or "").lower()
            if any(key in voice_id or key in voice_name for key in preferred):
                engine.setProperty("voice", voice.id)
                logger.info("选用语音: %s", voice.name)
                return

        if voices:
            engine.setProperty("voice", voices[0].id)
            logger.info("选用默认语音: %s", voices[0].name)

    def speak(self, text: str) -> None:
        clean_text = self._clean_for_speech(text)
        if not clean_text:
            return

        logger.info("开始语音播报...")
        engine = self._ensure_engine()
        engine.say(clean_text)
        engine.runAndWait()
        logger.info("播报完成")

    @staticmethod
    def _clean_for_speech(text: str) -> str:
        text = re.sub(r"```[\s\S]*?```", "", text)
        text = re.sub(r"`([^`]+)`", r"\1", text)
        text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
        text = re.sub(r"^#+\s*", "", text, flags=re.MULTILINE)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()
