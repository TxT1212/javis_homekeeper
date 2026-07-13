# Javis — 贾老板语音助手

基于 Windows 的语音唤醒助手：监听唤醒词「你好，贾老板」，采集当时的图像与语音，调用 Cursor Agent 处理后用语音播报回复。

## 功能

1. **唤醒监听** — 持续监听麦克风，识别「你好，贾老板」后进入指令模式
2. **音视频打包** — 唤醒时采集一帧图像（可选）+ 录制后续语音指令，保存到 `packages/` 目录
3. **Cursor Agent** — 将转写文本与采集上下文发送给 Cursor SDK，获取智能回复
4. **语音播报** — 使用 Windows SAPI（pyttsx3）朗读 Agent 回复

## 环境要求

- **Windows 10/11**（推荐；macOS/Linux 可运行但摄像头/TTS 体验未优化）
- Python 3.10+
- 麦克风（必需）
- 摄像头（可选，`--use-camera` 启用）
- [Cursor API Key](https://cursor.com/dashboard/integrations)

## 安装

```powershell
cd code\javis
python -m venv .venv
.venv\Scripts\activate
pip install -e .
```

> **PyAudio 安装提示（Windows）**：若 `pip install PyAudio` 失败，可尝试：
> ```powershell
> pip install pipwin
> pipwin install pyaudio
> ```

## 配置

设置 Cursor API Key：

```powershell
$env:CURSOR_API_KEY = "cursor_..."
```

可选环境变量：

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `CURSOR_API_KEY` | Cursor API 密钥 | （必填） |
| `JAVIS_PACKAGES_DIR` | 采集包保存目录 | `./packages` |

## 运行

```powershell
# 完整模式（需 CURSOR_API_KEY）
python -m javis

# 启用摄像头采集
python -m javis --use-camera

# 仅测试唤醒（识别后直接播报「我在」）
python -m javis --test-wake

# 仅测试唤醒与采集（不调用 Agent）
python -m javis --skip-agent

# 详细日志
python -m javis -v
```

> 无摄像头时（默认占位模式），Agent 仅接收语音转写内容，不会附带图像上下文。

## 工作流程

```
持续监听 → 识别「你好，贾老板」→ 播报「我在，请说」
    → 录制指令语音 + 采集图像 → 打包到 packages/<id>/
    → 调用 Cursor Agent → 语音播报回复 → 回到监听
```

每次采集会生成：

```
packages/20260713_160000_123456/
├── manifest.json    # 元数据
├── command.wav      # 用户指令录音
└── frame_*.jpg      # 图像（启用摄像头时）
```

## 扩展视频源

实现 `VideoSource` 抽象类即可接入 RTSP、屏幕捕获等：

```python
from javis.capture.video_source import VideoSource, FrameCapture

class MyVideoSource(VideoSource):
    def open(self): ...
    def capture_frame(self, output_dir): ...
    def close(self): ...
```

在 `main.py` 的 `_create_video_source` 中替换即可。

## 项目结构

```
src/javis/
├── main.py              # 入口
├── config.py            # 配置
├── wake_listener.py     # 唤醒词监听
├── capture/
│   ├── video_source.py  # 视频源接口（含 OpenCV / Null 实现）
│   └── package.py       # 音视频打包
├── agent/
│   └── cursor_client.py # Cursor SDK 集成
└── tts/
    └── speaker.py       # 语音播报
```

## 注意事项

- 语音识别默认使用 Google Speech API（需联网）。离线方案可后续接入 Vosk / Azure。
- Cursor Agent 以**本地模式**运行，工作目录默认为当前目录，可通过 `--cursor-cwd` 指定。
- 首次运行会校准环境噪声，请在安静环境下启动。
