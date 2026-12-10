# DeeStride · 脚踝运动复训系统

DeeStride 把脚踝伤后的训练记录、AI 答疑和教练复核串在一起。学员在一个产品内查看基础营、能力重建营和重返运动营，教练按权限处理准入、训练反馈和阶段报告。

[观看新版 Web 演示（57 秒）](docs/demo/deestride-mvp.mp4) · [体验早期交互原型](https://tiandee0801-stack.github.io/ankle-rehab-demo/)

[![演示画面中的 Qwen 回答和可查出处](docs/demo/preview.jpg)](docs/demo/deestride-mvp.mp4)

我负责三营服务路径、学员与教练的交付流程、AI 与人工复核的分工，以及验收标准。

## 本机运行

需要 macOS 或 Linux、Python 3.12、Node.js 22.12 或更新版本，以及 `curl`。首次运行会安装项目依赖，体验过程无需模型账号或 API 密钥。

```sh
git clone https://github.com/tiandee0801-stack/deestride-mvp.git
cd deestride-mvp
bash scripts/demo.sh
```

脚本启动一个仅本机可访问的 Web 和 API，为本次演示创建独立的 SQLite。终端会打印合成学员和教练的随机登录口令。按 `Ctrl+C` 停止服务并清理本次记录。如端口已占用，可设置 `DEESTRIDE_DEMO_WEB_PORT` 和 `DEESTRIDE_DEMO_API_PORT` 后重试。

1. 打开[三营预览](http://127.0.0.1:3000/camps/preview)。用终端生成的账号登录[学员端](http://127.0.0.1:3000/login)，在「我的训练营」查看基础营已通过、第三营已开通、第二营可按需申请。第三营学员可使用获准的重建营课程。
2. 在「查看课程与训练任务」打开「提踵观察与训练反馈演示」。记录已填 T0–T2，用今天已过的时间提交一条合成 T3。可在「问 AI」输入「走路不疼，重返运动要看哪些能力？」查看回答的可查来源。
3. 用另一个浏览器或隐私窗口进入[教练工作台](http://127.0.0.1:3000/coach/login)。打开已分配学员的「课程与训练」提交复核，随后回学员页面刷新查看报告。可先以教练身份打开训练卡查看证据不全时的阶段通过限制。

问答默认使用本机规则、资料和模板。试着问「我今天可以多加两组吗？」并确认「请教练复核」。教练在「工单管理」中打开工单并回复，学员在「查看复核工单」查收。健康问答用于一般训练教育，需医疗评估的问题会建议线下就医。

## 可选模型与媒体

如果本机已启动兼容 OpenAI 接口的 Qwen 服务，可将其 `/v1/chat/completions` 地址传给启动脚本。`DEESTRIDE_QWEN_MODEL` 在需要时填写本机服务报告的模型名。

```sh
DEESTRIDE_QWEN_URL=http://127.0.0.1:8792/v1/chat/completions bash scripts/demo.sh
```

在「问 AI」输入「做有氧时还能聊天但唱歌有点费劲，这种说话表现一般对应什么强度？」。模型生成并通过引用校验后，可查看 CDC 的来源。也可通过本机 API 复测生成及历史记录。

```sh
backend/.venv/bin/python -m pip install httpx
DEESTRIDE_QWEN_URL=http://127.0.0.1:8792/v1/chat/completions backend/.venv/bin/python scripts/smoke_stage_2_1.py
```

- 私密视频在授权范围内上传和回看，上传校验需 FFprobe。提踵自动观察另需 MMPose 与权重。通过 `ANKLE_FFPROBE`、`ANKLE_FFMPEG`、`DEESTRIDE_POSE_PYTHON` 和 `ANKLE_MMPOSE_ROOT` 配置。视频证据不足时进入人工复核。
- iOS 和 Android 工程用于三营只读预览。原生构建条件见[原生预览说明](frontend/NATIVE.md)。

## 开发与验证

Web 使用 Vue 和 Vite，API 使用 FastAPI、SQLModel 和 SQLite。启动脚本会填入演示课、风险规则和公开证据。向量检索可另配 `DEESTRIDE_EMBEDDING_MODEL`、`DEESTRIDE_RERANK_MODEL` 与本机模型依赖，并运行 `backend.scripts.index_search_vectors` 建索引。

前端可运行 `npm --prefix frontend run build`。后端测试需要 `pytest` 和 `httpx`，媒体回归使用 FFmpeg 和 FFprobe。请在新建的 SQLite 中初始化表和种子后执行 `backend/.venv/bin/python -m pytest -q backend/tests`。演示启动后可访问[健康检查](http://127.0.0.1:3000/api/system/health)。

项目源码使用 [MIT 许可](LICENSE)。原生工程的模板资源适用 [Capacitor MIT 许可](third-party/Capacitor-LICENSE.txt)，Gradle Wrapper 保留其原有许可。提踵后处理沿用 [早期脚踝原型](https://github.com/tiandee0801-stack/ankle-rehab-demo)，姿态推理可选 [MMPose](https://github.com/open-mmlab/mmpose)。外部依赖和模型权重适用各自的许可。
