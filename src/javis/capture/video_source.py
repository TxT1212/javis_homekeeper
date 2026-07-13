from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


@dataclass
class FrameCapture:
    """单帧图像采集结果。"""

    image_path: Optional[Path]
    captured_at: datetime
    source_name: str
    metadata: dict


class VideoSource(ABC):
    """视频源抽象接口，后续可替换为 RTSP / 摄像头 / 屏幕捕获等实现。"""

    @abstractmethod
    def open(self) -> None:
        """打开视频源。"""

    @abstractmethod
    def capture_frame(self, output_dir: Path) -> FrameCapture:
        """采集当前帧并保存到 output_dir。"""

    @abstractmethod
    def close(self) -> None:
        """释放视频源资源。"""

    def __enter__(self) -> "VideoSource":
        self.open()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()


class OpenCVVideoSource(VideoSource):
    """基于 OpenCV 的默认视频源（通常为系统默认摄像头）。"""

    def __init__(self, device_index: int = 0) -> None:
        self.device_index = device_index
        self._capture = None

    def open(self) -> None:
        import cv2

        self._capture = cv2.VideoCapture(self.device_index, cv2.CAP_DSHOW)
        if not self._capture.isOpened():
            raise RuntimeError(f"无法打开摄像头 device_index={self.device_index}")

    def capture_frame(self, output_dir: Path) -> FrameCapture:
        import cv2

        if self._capture is None:
            raise RuntimeError("视频源未打开")

        output_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now(timezone.utc)
        image_path = output_dir / f"frame_{timestamp.strftime('%Y%m%d_%H%M%S_%f')}.jpg"

        ok, frame = self._capture.read()
        if not ok or frame is None:
            logger.warning("摄像头读帧失败，返回空图像")
            return FrameCapture(
                image_path=None,
                captured_at=timestamp,
                source_name=f"opencv:{self.device_index}",
                metadata={"error": "frame_read_failed"},
            )

        cv2.imwrite(str(image_path), frame)
        return FrameCapture(
            image_path=image_path,
            captured_at=timestamp,
            source_name=f"opencv:{self.device_index}",
            metadata={"width": frame.shape[1], "height": frame.shape[0]},
        )

    def close(self) -> None:
        if self._capture is not None:
            self._capture.release()
            self._capture = None


class NullVideoSource(VideoSource):
    """占位视频源：不采集图像，仅保留接口。"""

    def open(self) -> None:
        logger.info("使用 NullVideoSource（视频接口占位）")

    def capture_frame(self, output_dir: Path) -> FrameCapture:
        return FrameCapture(
            image_path=None,
            captured_at=datetime.now(timezone.utc),
            source_name="null",
            metadata={"placeholder": True},
        )

    def close(self) -> None:
        return
