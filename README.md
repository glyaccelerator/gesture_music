# 手势乐器演奏系统

这是一个数字图像处理课程项目，包含两套演示程序：

- 网页版：界面更完整，适合正式展示。
- 纯 Python 版：不需要网页，直接用 OpenCV 窗口运行，适合作为现场备用方案。

两套程序共用 `gesture_engine.py`，通过电脑摄像头识别双手关键点，再把手势转换为鼓、钢琴、吉他的演奏事件。

## 安装依赖

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

首次运行会自动下载 MediaPipe 手部模型到用户目录下的 `.gesture_instrument_models` 文件夹，避免中文项目路径导致模型加载失败。

## 运行网页版

```powershell
python app.py
```

浏览器打开：

```text
http://127.0.0.1:5000
```

进入页面后点击“启动声音”。浏览器一般要求用户先点击页面，Web Audio 才能播放声音。

## 部署给别人使用

项目根目录包含 Python/OpenCV 后端，不能直接作为 Vercel 的 Python 项目部署，否则会因为依赖过大导致构建失败。分享给别人使用时部署纯前端版本：

- Vercel / Netlify / Cloudflare Pages 的项目根目录选择 `site`。
- Framework Preset 选择 `Other` 或静态站点。
- Build Command 留空。
- Output Directory 留空或保持默认。

部署成功后得到的 HTTPS 地址可以直接发给别人。别人打开网页后会由自己的浏览器请求摄像头权限，识别和声音都在对方电脑本地运行。

## 运行纯 Python 版

```powershell
python standalone_app.py
```

退出方式：

- 双手同时握拳并保持约 2 秒。
- 或按键盘 `q`。

## 手势规则

- 模式切换：张开手掌左右滑动，在鼓、钢琴、吉他之间循环切换；切换后显示“切换中”3 秒，滑动过程中显示左滑/右滑状态。
- 鼓模式：参考示例视频的悬浮鼓块界面，三个鼓块分别是 Snare、Kick、Hi-Hat；手指从鼓块上方向下穿过白色击打线时触发。
- 钢琴模式：左半屏用食指指向七扇区大圆盘选择 Do/Re/Mi/Fa/So/La/Si；右半屏继续识别 1/2/3 手势选择低八度、中央 C 八度、高八度。右手八度判定忽略拇指、小指伸出视为无效。不使用多数投票，左右两侧都有效时立即持续发声，任一侧离开或识别失败就停止；界面只显示圆盘，不显示当前音或识别状态文字。
- 吉他模式：不再识别复杂手型，也不需要扫弦。食指指向左半屏数字区选择 C、D、E、F、G、A、B 或 Stop；食指指向右半屏彩色圆盘选择 Maj、7、Min7、Maj7、add9、dim7。手指停在根音区时持续发声，离开根音区或指向 Stop 即停止。
- 音量控制：网页有音量滑块；两套程序都支持在右上角区域做拇指和食指捏合，并上下移动调节音量。

## 数字图像处理讲解点

1. 视频采集：使用 OpenCV `VideoCapture` 从电脑摄像头实时读取帧。
2. 图像预处理：对摄像头画面做水平镜像、颜色空间转换、尺寸统一。
3. 手部检测：使用 MediaPipe 输出 21 个三维手部关键点。
4. ROI 与区域命中：鼓块、琴键、吉他根音数字区、和弦性质圆盘都被定义为归一化图像区域。
5. 运动分析：用相邻帧手指位置差计算速度，判断“击鼓”“按键”；吉他改用稳定区域选择，降低误识别。
6. 手势状态机：给模式切换、音量调节、退出手势设置保持时间和冷却时间，减少误触。
7. 可视化反馈：在视频帧上绘制骨架、区域、文字状态和触发动画，便于现场说明。

## OpenMV 对照说明

本项目现场演示使用电脑摄像头，不直接接入 OpenMV。答辩时可以这样说明 OpenMV 对应实现：

- OpenMV 可用 `sensor.snapshot()` 获取图像帧。
- 对固定区域设置 ROI，例如鼓块区域、琴键区域或控制区域。
- 对彩色指套、色块或标记点使用 LAB 阈值分割。
- 用 `image.find_blobs()` 寻找颜色块，并根据色块中心点判断区域命中。
- 用相邻帧色块中心点位移计算速度，实现击鼓、滑动切换或扫弦检测。
- 通过串口把识别到的事件发送给电脑，例如 `DRUM:kick`、`MODE:piano`。

## 手机摄像头接入建议

推荐优先使用“手机作为网络摄像头”的方式，不直接重写网页摄像头逻辑：

1. 手机和电脑连接同一个 Wi-Fi。
2. 手机安装 IP Webcam、DroidCam、Iriun Webcam 或同类 App。
3. 如果软件能把手机映射成电脑摄像头，直接把 `vision.py` 里的 `cv2.VideoCapture(0)` 改成对应摄像头编号，例如 `1` 或 `2`。
4. 如果软件提供 HTTP 视频流地址，可以把 `cv2.VideoCapture(0)` 改成类似 `cv2.VideoCapture("http://手机IP:端口/video")`。
5. 竖屏手机画面建议在 `vision.py` 里增加旋转/裁剪选项，把关键交互区域重新按竖屏比例调一版。

最稳的课堂演示路线是 DroidCam/Iriun Webcam，因为它们通常能把手机直接伪装成系统摄像头，Python 端改动最少。

## 项目结构

```text
app.py                 # 网页版 Flask 后端
standalone_app.py      # 纯 Python OpenCV 演示程序
gesture_engine.py      # 共用手势规则和事件生成
vision.py              # 摄像头读取和 MediaPipe 手部检测
templates/index.html   # 网页 UI
static/styles.css      # 网页样式
static/app.js          # 网页音频和交互逻辑
tests/                 # 不依赖摄像头的逻辑测试
```

## 测试

```powershell
pytest
```
