# AdFlow · 信息流广告混剪出片

[![license](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![python](https://img.shields.io/badge/python-3.10%20~%203.12-3776AB.svg)](#系统要求)
[![platform](https://img.shields.io/badge/platform-Windows-0078D6.svg)](#系统要求)
[![ai](https://img.shields.io/badge/LLM%20API-%E4%B8%8D%E9%9C%80%E8%A6%81-success.svg)](#三大特点)

<p align="center">
  <a href="https://github.com/yysws5566/adflow/raw/main/docs/demo.mp4"><img src="docs/banner.png" alt="AdFlow · 信息流广告混剪出片" width="100%"></a>
</p>

<p align="center">
  <a href="https://github.com/yysws5566/adflow/raw/main/docs/demo.mp4"><b>▶ 点击播放演示视频</b></a>
  <br>
  <sub>功能示意动画（非录屏），带配音</sub>
</p>

> 你说产品和素材，Claude 写文案、看素材打标签、把关合规，本地引擎自动配音、配画面、剪出成片。
> 批量竖屏广告短视频生产线：**全程不依赖任何大模型 API，没有 key 也能跑通。**

```mermaid
flowchart LR
    A[产品信息<br/>+ 视频素材] --> B[Claude<br/>写文案·看图打标签·合规把关]
    B --> C{广告法本地检查<br/>绝对化用语·敏感词}
    C -->|拦截| B
    C -->|通过| D[本地引擎<br/>Edge-TTS 配音·字幕]
    D --> E[ffmpeg 渲染<br/>按文案节奏换画面]
    E --> F[批量成片<br/>同文案多配音×画面组合]
    F --> G[抖音/小红书/快手/视频号/巨量<br/>五种平台风格]
```

## 它能干什么

- 一条产品文案（或让 Claude 现写）→ 批量出多条竖屏广告短视频（同文案不同配音+画面组合，即「裂变素材」）
- 自动配音 + 自动字幕 + 自动按文案节奏换画面
- 内置本地广告法检查（绝对化用语、敏感词拦截），每条成片带合规标记
- 五种平台风格：抖音 / 小红书 / 快手 / 视频号 / 巨量引擎
- 带 PyQt6 桌面界面（`python main.py`），不想敲命令就用图形界面

## 三大特点

1. **不依赖任何大模型 API**：写文案、看图打标签这些「AI 活」由 Claude 本身完成，引擎层是纯本地确定性执行（Edge-TTS 配音 + 标签匹配 + ffmpeg 渲染），没有 API key 也能全流程跑通
2. **配音可选可换**：默认微软 Edge-TTS（免费、无需注册）；想要更多音色，可以接 MiniMax、火山引擎的官方配音接口，配一次 key 即可。有给纯小白的[图文配置教程](references/tts-setup.html)（[文字版](references/tts-setup.md)），用 skill 时 AI 会一步步带着配
3. **纯小白友好**：所有操作都是一句话让 Claude 干，脚本输出全是大白话；从装 Python 开始的手把手引导文档齐备

## 系统要求

- Windows 10/11 64 位（Mac/Linux 理论可跑但未适配）
- Python 3.10 ~ 3.12（没有也没关系，引导文档从零教起）
- 磁盘 2GB、首次配置需联网（装依赖 + 下载 ffmpeg 约 60MB + Edge 配音联网）

## 快速开始

```
你：帮我用 D:\素材 里的视频出一批保温杯的抖音带货视频
Claude：检查环境 → 选配音 → 导素材打标签 → 给你文案确认 → 出片 → 报成片路径
```

命令行走 skill（`SKILL.md`）；图形界面 `python main.py`。完整引擎源码见 [adflow-v0.3.0/](adflow-v0.3.0/)。

## 法律与合规（重要）

- 本项目只用**你自己拍摄或已获授权**的视频素材和音乐，不内置任何第三方版权内容
- 文案层内置《广告法》禁用语本地检查（绝对化用语、功效承诺等），出片自动过检
- 医药功效、金融投资回报、烟草等违法广告品类一律不接
- **投放内容的法律责任由使用者承担**，发布前请自行复核
- 完整免责条款见 [`免责声明.md`](免责声明.md)（现状提供、不担保、不担责）

## 致谢

剪辑引擎 `engine/` 是本项目作者自己写的 AdFlow 引擎（本地剪辑引擎，随本仓库以 MIT 协议开源）。本 skill 在引擎上配了无头出片、素材导入、标签写入这几份脚本和给新手的引导文档，默认配音用免费的 Edge-TTS；带图形界面的完整版源码见 [adflow-v0.3.0/](adflow-v0.3.0/) 目录。
