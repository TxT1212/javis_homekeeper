from __future__ import annotations

import json
import logging
import wave
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import speech_recognition as sr

from javis.capture.video_source import FrameCapture, VideoSource
from javis.config import Config

logger = logging.getLogger(__name__)


@dataclass
class CapturePackage:
    """唤醒时刻采集的音视频打包结果。"""

    package_id: str
    package_dir: Path
    wake_phrase: str
    wake_detected_at: datetime
    frame: FrameCapture
    audio_path: Optional[Path]
    transcript: str
    metadata: dict

    @property
    def has_image(self) -> bool:
        return self.frame.image_path is not None

    def to_prompt_context(self) -> str:
        """生成发送给 Cursor Agent 的上下文描述。"""
        if not self.has_image:
            if self.transcript:
                return self.transcript
            return "（未能识别语音内容，请礼貌地请用户再说一遍。）"

        audio_note = (
            f"语音已保存至: {self.audio_path}"
            if self.audio_path
            else "（未录制到语音）"
        )
        return (
            f"用户通过唤醒词「{self.wake_phrase}」激活了助手。\n"
            f"唤醒时间: {self.wake_detected_at.isoformat()}\n"
            f"图像已保存至: {self.frame.image_path}\n"
            f"{audio_note}\n"
            f"用户语音转写: {self.transcript or '（未能识别语音内容）'}\n\n"
            "请根据以上信息回答用户。如果转写为空，请礼貌地请用户再说一遍。"
        )

    def save_manifest(self) -> Path:
        manifest_path = self.package_dir / "manifest.json"
        payload = {
            "package_id": self.package_id,
            "wake_phrase": self.wake_phrase,
            "wake_detected_at": self.wake_detected_at.isoformat(),
            "transcript": self.transcript,
            "frame": {
                "image_path": str(self.frame.image_path) if self.frame.image_path else None,
                "captured_at": self.frame.captured_at.isoformat(),
                "source_name": self.frame.source_name,
                "metadata": self.frame.metadata,
            },
            "audio_path": str(self.audio_path) if self.audio_path else None,
            "metadata": self.metadata,
        }
        manifest_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return manifest_path


class PackageBuilder:
    """在唤醒后将图像与语音打包。"""

    def __init__(self, config: Config, video_source: VideoSource) -> None:
        self.config = config
        self.video_source = video_source
        self._recognizer = sr.Recognizer()

    def build(self, wake_detected_at: Optional[datetime] = None) -> CapturePackage:
        wake_detected_at = wake_detected_at or datetime.now(timezone.utc)
        package_id = wake_detected_at.strftime("%Y%m%d_%H%M%S_%f")
        package_dir = self.config.packages_dir / package_id
        package_dir.mkdir(parents=True, exist_ok=True)

        logger.info("开始打包采集数据 -> %s", package_dir)

        frame = self.video_source.capture_frame(package_dir)
        audio_path, transcript = self._record_command_audio(package_dir)

        package = CapturePackage(
            package_id=package_id,
            package_dir=package_dir,
            wake_phrase=self.config.wake_phrase,
            wake_detected_at=wake_detected_at,
            frame=frame,
            audio_path=audio_path,
            transcript=transcript,
            metadata={"language": self.config.language},
        )
        package.save_manifest()
        logger.info("打包完成，转写: %s", transcript or "(空)")
        return package

    def _record_command_audio(self, package_dir: Path) -> tuple[Optional[Path], str]:
        audio_path = package_dir / "command.wav"
        transcript = ""

        try:
            with sr.Microphone() as source:
                self._recognizer.adjust_for_ambient_noise(source, duration=0.3)
                logger.info("请说出您的指令（录制 %.1f 秒）...", self.config.command_record_seconds)
                audio = self._recognizer.record(
                    source,
                    duration=self.config.command_record_seconds,
                )
        except Exception as exc:
            logger.error("录制指令语音失败: %s", exc)
            return None, ""

        self._save_wav(audio_path, audio)
        transcript = self._transcribe(audio)
        return audio_path, transcript

    def _save_wav(self, path: Path, audio: sr.AudioData) -> None:
        with wave.open(str(path), "wb") as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(audio.sample_width)
            wav_file.setframerate(audio.sample_rate)
            wav_file.writeframes(audio.get_raw_data())

    def _transcribe(self, audio: sr.AudioData) -> str:
        try:
            return self._recognizer.recognize_google(audio, language=self.config.language)
        except sr.UnknownValueError:
            return ""
        except sr.RequestError as exc:
            logger.warning("指令转写失败: %s", exc)
            return ""
