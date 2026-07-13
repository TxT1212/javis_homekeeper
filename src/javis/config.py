from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _default_packages_dir() -> Path:
    return Path(os.environ.get("JAVIS_PACKAGES_DIR", Path.cwd() / "packages"))


@dataclass
class Config:
    """应用配置。"""

    wake_phrase: str = "你好，贾老板"
    wake_aliases: tuple[str, ...] = ("你好贾老板", "你好 贾老板")
    listen_timeout: float = 5.0
    phrase_time_limit: float = 8.0
    command_record_seconds: float = 6.0
    language: str = "zh-CN"
    packages_dir: Path = field(default_factory=_default_packages_dir)
    cursor_api_key: str = field(default_factory=lambda: os.environ.get("CURSOR_API_KEY", ""))
    cursor_model: str = "composer-2.5"
    cursor_cwd: Path = field(default_factory=Path.cwd)
    tts_rate: int = 180
    tts_volume: float = 1.0

    def normalized_wake_phrases(self) -> tuple[str, ...]:
        phrases = {self._normalize(self.wake_phrase)}
        phrases.update(self._normalize(alias) for alias in self.wake_aliases)
        return tuple(phrases)

    @staticmethod
    def _normalize(text: str) -> str:
        return (
            text.replace("，", "")
            .replace(",", "")
            .replace(" ", "")
            .replace("。", "")
            .strip()
            .lower()
        )
