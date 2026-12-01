# AdFlow

信息流广告 AI Agent 自动剪辑系统 — 素材管理 · Agent 决策 · 投放闭环 · 自动优化

## 快速开始

skill 的出片流程走上一层目录的 `scripts/`（环境体检、导入素材、出片），用法见根目录 `SKILL.md`。
本目录的 `main.py` 是可选的图形界面（要装 PyQt6），不装也不影响出片：

```bash
python main.py
```

## 目录

```
adflow/         # 核心包
  models.py     # 数据模型
  config_loader.py
  db/           # 数据库层
  agents/       # Agent Pipeline（Phase 2）
  engine/       # 剪辑引擎（Phase 1）
  api/          # 投放平台对接（Phase 3）
  gui/          # PyQt6 面板
main.py         # 入口
config.yaml     # 全局配置
requirements.txt
```

## 版本

v0.2.0 — 剪辑引擎 + Agent 流水线 + 可选图形界面（这是引擎自己的版本号，和 main.py 标题栏一致；skill 包的版本见根目录 SKILL.md）
