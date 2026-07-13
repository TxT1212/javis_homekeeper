from __future__ import annotations

import argparse
import logging
from datetime import datetime, timezone
from pathlib import Path

from javis.agent.cursor_client import CursorAgentClient
from javis.capture.package import PackageBuilder
from javis.capture.video_source import NullVideoSource, OpenCVVideoSource, VideoSource
from javis.config import Config
from javis.tts.speaker import Speaker
from javis.wake_listener import WakeListener

logger = logging.getLogger(__name__)


def _setup_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


def _create_video_source(use_camera: bool, camera_index: int) -> VideoSource:
    if use_camera:
        return OpenCVVideoSource(device_index=camera_index)
    return NullVideoSource()


def _handle_wake(
    *,
    config: Config,
    video_source: VideoSource,
    agent_client: CursorAgentClient | None,
    speaker: Speaker,
    skip_agent: bool,
) -> None:
    builder = PackageBuilder(config, video_source)
    package = builder.build(wake_detected_at=datetime.now(timezone.utc))

    if skip_agent or agent_client is None:
        speaker.speak("我已收到您的指令，但当前未配置 Cursor API，无法处理请求。")
        return

    try:
        response = agent_client.ask(package)
    except Exception as exc:
        logger.exception("调用 Cursor Agent 失败")
        speaker.speak(f"抱歉，处理请求时出错了：{exc}")
        return

    speaker.speak(response)


def _run_wake_test(config: Config, speaker: Speaker) -> int:
    """仅测试唤醒：识别到唤醒词后直接播报「我在」。"""
    listener = WakeListener(config)

    def on_wake() -> None:
        logger.info("唤醒测试成功")
        speaker.speak("我在")

    speaker.speak("唤醒测试模式已启动，请说唤醒词。")
    try:
        listener.listen_loop(on_wake)
    except KeyboardInterrupt:
        logger.info("收到退出信号")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Javis - 语音唤醒助手（Windows）")
    parser.add_argument("--wake-phrase", default="你好，贾老板", help="唤醒词")
    parser.add_argument("--use-camera", action="store_true", help="启用摄像头采集（默认仅占位）")
    parser.add_argument("--camera-index", type=int, default=0, help="摄像头设备索引")
    parser.add_argument("--packages-dir", type=Path, default=None, help="采集包保存目录")
    parser.add_argument("--cursor-cwd", type=Path, default=None, help="Cursor Agent 工作目录")
    parser.add_argument("--skip-agent", action="store_true", help="跳过 Cursor Agent（仅测试唤醒与采集）")
    parser.add_argument(
        "--test-wake",
        action="store_true",
        help="唤醒测试模式：识别到唤醒词后直接播报「我在」，不采集、不调用 Agent",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="详细日志")
    args = parser.parse_args(argv)

    _setup_logging(args.verbose)

    config = Config(
        wake_phrase=args.wake_phrase,
        packages_dir=args.packages_dir or Config().packages_dir,
        cursor_cwd=args.cursor_cwd or Path.cwd(),
    )

    speaker = Speaker(rate=config.tts_rate, volume=config.tts_volume)

    if args.test_wake:
        return _run_wake_test(config, speaker)

    agent_client: CursorAgentClient | None = None

    if not args.skip_agent:
        try:
            agent_client = CursorAgentClient(config)
        except ValueError as exc:
            logger.warning("%s", exc)
            logger.warning("将以 --skip-agent 模式运行")

    video_source = _create_video_source(args.use_camera, args.camera_index)

    try:
        video_source.open()
        listener = WakeListener(config)

        def on_wake() -> None:
            speaker.speak("我在，请说。")
            _handle_wake(
                config=config,
                video_source=video_source,
                agent_client=agent_client,
                speaker=speaker,
                skip_agent=args.skip_agent or agent_client is None,
            )

        speaker.speak("贾维斯已启动，等待唤醒。")
        listener.listen_loop(on_wake)
    except KeyboardInterrupt:
        logger.info("收到退出信号")
    finally:
        video_source.close()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
