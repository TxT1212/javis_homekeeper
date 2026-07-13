from __future__ import annotations

import logging
import threading
from typing import Callable

import speech_recognition as sr

from javis.config import Config

logger = logging.getLogger(__name__)


class WakeListener:
    """持续监听麦克风，检测唤醒词。"""

    def __init__(self, config: Config) -> None:
        self.config = config
        self._recognizer = sr.Recognizer()
        self._recognizer.dynamic_energy_threshold = True
        self._stop_event = threading.Event()
        self._wake_phrases = config.normalized_wake_phrases()

    def stop(self) -> None:
        self._stop_event.set()

    def listen_loop(self, on_wake: Callable[[], None]) -> None:
        """阻塞式监听循环，检测到唤醒词后调用 on_wake。"""
        logger.info("开始监听唤醒词: %s", self.config.wake_phrase)

        with sr.Microphone() as source:
            self._recognizer.adjust_for_ambient_noise(source, duration=1)
            logger.info("环境噪声校准完成，等待唤醒...")

            while not self._stop_event.is_set():
                try:
                    audio = self._recognizer.listen(
                        source,
                        timeout=self.config.listen_timeout,
                        phrase_time_limit=self.config.phrase_time_limit,
                    )
                except sr.WaitTimeoutError:
                    continue

                text = self._transcribe(audio)
                if not text:
                    continue

                logger.debug("识别结果: %s", text)
                if self._is_wake_phrase(text):
                    logger.info("检测到唤醒词，触发处理流程")
                    on_wake()

    def _transcribe(self, audio: sr.AudioData) -> str:
        try:
            return self._recognizer.recognize_google(
                audio,
                language=self.config.language,
            )
        except sr.UnknownValueError:
            return ""
        except sr.RequestError as exc:
            logger.warning("语音识别服务不可用: %s", exc)
            return ""

    def _is_wake_phrase(self, text: str) -> bool:
        normalized = Config._normalize(text)
        return any(phrase in normalized for phrase in self._wake_phrases)
