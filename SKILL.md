---
name: adflow-infoflow-video
slug: adflow0
displayName: 带货广告视频自动出片（配音混剪全包）
description: 想投广告不会剪视频？给产品素材，它写文案、配音、混剪、加字幕，几分钟出 3 条能直接投的带货短视频。广告法禁词自动查，全程不用剪辑软件、不用 API key。触发词：信息流素材、电商投放素材、带货短视频、批量出片、裂变视频、广告混剪。不接：药品/保健食品功效、金融回报、烟草、代刷代办这类宣传；素材和 BGM 要你自己有授权，不代找不代下。
display_name: 带货广告视频自动出片（配音混剪全包）
display_name_en: Auto Ad Video Maker
description_zh: 给产品素材，自动写文案、配音、混剪、加字幕，几分钟出 3 条能直接投的带货短视频。
description_en: Turn product clips into ready-to-run ad videos with copy, voiceover and subtitles in minutes.
examples_zh:
- "帮我把这批产品视频剪成带货广告"
- "出 3 条不同文案的投放素材"
- "查一下这条广告有没有违禁词"
examples_en:
- "Cut these clips into shopping ad videos"
- "Make 3 ad variants with different copy"
- "Check my ad script for banned words"
version: 1.4.14
author: "ayan"
---

# AdFlow 信息流广告混剪出片

你（Claude）在这个 skill 里的角色：**策划 + 质检员**。写文案、看图打标签、把关合规是你的活；配音、剪片、渲染全部交给本地引擎脚本跑。**任何一步都不需要调外部大模型 API。**

## 硬性红线（每次开工前自查，违反就停）

1. **素材版权**：动手导入素材前必须问一句「这些视频素材都是你自己拍的，或者拿到了使用授权吗？」用户否认或含糊 → 拒绝用这批素材出片，说明侵权风险。
2. **BGM 版权**：只允许用户自己提供有授权的音乐（放进 `engine/bgm_library/`）。绝不给用户找下载链接、不推荐盗版音乐源。engine 默认不带任何音乐，没音乐也能出片。
3. **广告法**：写文案时执行 [references/compliance.md](references/compliance.md) 的禁用语清单（最/第一/国家级/根治/保证赚钱这类绝对化和功效承诺词全禁）。引擎渲染后还会跑一道本地广告法检查，未过的片要改文案重出。
4. **品类红线**：药品/医疗器械/保健食品功效宣传、金融投资回报、烟草、代刷代办这类活，直接拒绝，不接单。
5. **不碰别人成果**：不下载、不扒别人的视频当素材；「复制爆款」指的是复制结构和节奏，不是搬运画面。

## 工作流程

按顺序走，每一步做完确认没问题再进下一步。用户是纯小白时，把你要做的事用一句话说清楚再动手（例：「我先检查你电脑的环境，大概半分钟」）。

下面写的 `scripts/…`、`references/…` 都在本 skill 的安装目录里（SKILL.md 所在的那一层）。跑命令前先 `cd` 到这个目录；不知道装在哪，就先找到这份 SKILL.md。

### 第 0 步：环境体检（首次必做）

体检：

```bash
python scripts/check_env.py
```

- 全 [OK] → 跳到第 1 步。
- 缺依赖或缺 ffmpeg → **先问用户，同意了才装**：
  1. 把体检结尾打的那两行告诉用户，问一句「现在装吗？」（缺什么、大概多大要多久、装在哪，照着念，不用自己编）
  2. 用户同意 → `python scripts/setup_env.py --all`，装完再跑一次 `python scripts/check_env.py`，全 [OK] 才往下走。中途断了、窗口关了都不怕，重跑同一条命令会接着下
  3. 用户不同意或想自己装 → 不装，停在这一步，告诉用户随时说「装环境」再来；手动装法在 [references/beginner-guide.md](references/beginner-guide.md)
- **不问就装是违规**：装东西要联网下载、占磁盘、动 Python 环境，是用户电脑上的事，得用户点头。「一边补环境一边往下做」也不行。
- 别的问题（Python 版本太低、配音没配 key、引擎文件不全）→ 按那一条 [X] 行的「怎么修」处理：
  - 苹果 / Linux 电脑：自动装 ffmpeg 只支持 Windows，同样先问用户，同意后照脚本给的命令用系统自带的包管理器装；这两个系统没做过完整适配，后面出问题如实告诉用户
  - 用户电脑连 Python 都没有 → 同样先问用户，同意后打开 [references/beginner-guide.md](references/beginner-guide.md)，照着「装 Python」一节一步步带用户装（装 3.12，勾选 Add to PATH）
- 用户提问看不懂报错 → 截图/复制报错给你，你对照 [references/engine-reference.md](references/engine-reference.md) 的「常见报错」一节解释。

### 第 1 步：配音和背景音乐（首次问一次，之后记住选择）

问用户（就这两句，别展开）：

> 配音用哪种？
> A. 微软免费配音（推荐先用这个：不用注册、不用 key）
> B. MiniMax 配音（要注册拿 key，按字数付费，音色更多）
> C. 火山引擎配音（要注册拿 key，有免费试用额度；用的是旧版控制台，官方说以后会下线）
>
> 要配背景音乐吗？要的话把音乐文件给我；不要就不配乐。

- **问完补一句「还能解锁更多音色」（这是第 1 步唯一多说的一句）**：用户选了 A，补一句「A 够用；想要更多音色，可以接 MiniMax 的官方配音接口，按字数付费很便宜，我带你配，十来分钟」。只说这一次，用户不接就不再说；用户之后主动问「有没有别的音色 / 声音能不能更好听」，回这里带他配（拿不准推荐 B：接口是官方现行的；用户更想要免费额度再选 C）
- 配音选 A（默认）：什么都不用配，config 已设好 `tts.backend: edge`
- 配音选 B/C：**自动带教程，别只甩个链接**。打开 [references/tts-setup.md](references/tts-setup.md)，照开头「给 AI：怎么带用户做」的规矩一步一步来：一次只发一步、等用户说「好了」再发下一步；用户想看图，就用浏览器打开同目录的 `references/tts-setup.html` 让他对照图号。走完跑 `python scripts/check_env.py`，看到「已配置」；之后出的第 1 条片让用户听一下，有声音才算配完
- 配乐：用户给了音乐文件 → 拷进 `engine/bgm_library/`，出片时用 `--bgm` 指定用哪首；用户说不要 → 出片时加 `--no-bgm`（音乐文件夹里留着以前的歌也不会配上）。音乐得是用户自己创作或已获授权的（红线 2），来源说不清就先问清再用。
- 配音问过一次就不用再问；换产品时顺带问一句要不要换音乐。换音色：出片时加 `--voice 音色ID`，音色表在 tts-setup.md 第 7 节

### 第 2 步：导入素材 + 打标签

先过红线 1（版权问话），然后：

```bash
python scripts/import_materials.py --dir "用户的素材文件夹"
```

脚本会把视频拷进 `engine/materials/`、探测信息入库、每条抽 4 张关键帧，清单落在 `engine/data/keyframes/manifest.json`。

然后**你来看图打标签**（这就是别人家要调 Vision API 的活，你直接干）：

1. 读 `engine/data/keyframes/manifest.json`
2. 用 Read 工具逐条看关键帧图片（`data/keyframes/<素材ID>/f1.jpg` ~ `f4.jpg`）
3. 按 [scripts/apply_tags.py](scripts/apply_tags.py) 文件头注释里的 15 个维度写标签（枚举值必须一字不差，free_tags 写 5~10 个中文词描述画面内容）
4. 全部写进 `engine/data/keyframes/tags.json`（JSON 数组，每条带 material_id）

```bash
python scripts/apply_tags.py
```

素材很多时（>30 条）可以分批：先处理一部分，标签质量优先。素材极少（<3 条）时提醒用户多备些素材，画面才够换。

### 第 3 步：写文案（你的主战场）

用户给了爆款参考（视频或文案）→ 先按 [references/hit-teardown-template.md](references/hit-teardown-template.md) 拆出可复用因子再仿写（只学结构节奏，画面原声一律不搬）。

按产品信息 + 目标平台写口播文案，方法论照 [references/copywriting-playbook.md](references/copywriting-playbook.md)（六型选型、钩子十法、节奏、情绪曲线都在里面）。硬规则：

- 8~12 句、全文 120~150 字，撑 22~30 秒（引擎按句切镜头，一句一个镜头）
- 口播短句一句 ≤15 字为目标，一句说清一件事；意思必须完整，绝不为了凑短把话拦腰截断
- 第一句是钩子，最后一句是行动号召；按平台调风格：`douyin` 抖音（口语、强钩子、节奏快）/ `xiaohongshu` 小红书（种草、闺蜜感）/ `kuaishou` 快手（接地气、直爽）/ `shipinhao` 视频号（细腻、讲故事）/ `ocean_engine` 通用信息流。用户没说投哪个平台就问一句；用户说都行，按抖音写、按抖音出
- 写完跑 playbook 第五节的爆款潜质自检清单，命中不到 3 条先重写，不达标不给用户看
- 再自查红线 3（广告法禁语 + 替换原则 + 价格带规格），然后给用户确认：「文案如下，改哪句直接说，没问题我就开始出片」

用户自带文案时跳过创作，只做合规自查和断句检查（超长句提醒拆短，拆句同样保证每句意思完整）。

### 第 4 步：出片

用户确认文案后存成文件再跑（文案放引号里容易踩转义坑）：

```bash
python scripts/make_videos.py --text-file 文案.txt --product-name 产品名 --count 3 --platform douyin
```

- `--count` 默认 3：同一文案出多条，配音和画面组合不同（裂变）
- 配乐按第 1 步用户说的来：要配乐加 `--bgm 音乐文件`，不配乐加 `--no-bgm`；两个都不加就会自动轮换 `engine/bgm_library/` 里的音乐
- **断点续跑**：重跑同一条命令，上次已出且体检过的成片直接沿用（STATUS=SKIP），只补缺的条目（含上次没过体检的）；`--count` 加大也只补增量。全部重出加 `--force`
- 跑的时长几分钟，期间把进度念给用户听（配音→匹配素材→渲染）
- 跑完自动做成片体检（时长/画面/声音），结尾打 `VERIFY_PASS=n/m`
- 退出码：0 全过 / 1 出片失败（`FAILED_STAGE=` 指明挂在哪一步；报错对照 engine-reference.md，常见网络问题，Edge 配音要联网）/ 2 出片了但有成片没过体检 / 3 成片都过了体检、但有成片没过广告法检查 / 130 手动停

### 第 5 步：交付

- **硬门禁：`VERIFY_PASS=n/m` 不是 m/m 就不能说完成。** 没过的按 FAIL_REASONS 定位：黑帧 → 素材有问题，换素材重出；无声 → 配音丢了，重跑；时长不足 → 文案太短，回第 3 步；方向不对 → 检查 `--aspect` 参数。体检也可以单独重跑：`python scripts/verify_output.py --dir engine/output`
- 报成片绝对路径（`engine/output/` 下）+ 每条的合规检查结果（看成片清单 `===VIDEOS_START===` 块里的 FILE / STATUS / COMPLIANCE：STATUS=OK 本次新出、SKIP 续跑沿用）
- 合规未过的条目（退出码 3，输出里有 `[合规] 违规: [类别] 词` 行）：把触发的词指给用户，换成合规说法后重出。同一句文案重跑结果不会变
- 提醒一句：「发布前自己再过一遍画面和文案，投放内容的法律责任在使用者」
- 用户要继续出片 → 回第 3 步；换产品 → 第 2 步补素材

## 边界

- 引擎源码在 `engine/`（本项目作者自有的 AdFlow 引擎，本地剪辑引擎）。Claude 不改引擎代码；唯一例外是用户选了付费配音时，可以替他把 `engine/config.yaml` 里 `tts.backend` 这一行改成对应的名字（改之前说一声，别的行不动）。调不动的问题看 engine-reference.md，再不行如实告诉用户卡在哪。
- 图形界面（`engine/main.py`）是可选的：用户想点点鼠标管素材也可以开，但 skill 流程全部走脚本，不依赖界面。
- 数字人、CLIP 智能混剪这类重型功能默认关闭，用户主动问再讲（要另装环境）。

### 已知限制

- 合规检查是本地词表比对（广告法禁用语清单），不是法律意见；词表没拦住的表述，发布前仍要自己把关
- 只在 Windows 上完整测过；苹果 / Linux 能跑，但没做完整适配
- 出片速度看电脑：一条 22~30 秒的成片实测 2 分多钟（含配音和渲染），条数多、素材多时更久
- 付费配音的 key 只存在本机的 `engine/.env`，不随包分发；这个文件别发给别人
- 火山、MiniMax 的真实接口没有账号实测过，只验到「拼接、停顿、请求格式」这一层；火山走的是官方说会逐步下线的旧版控制台，哪天不能用了就换 MiniMax 或微软免费配音

## 常见问题

- **用户自己存的 txt 报「文案文件不是 UTF-8 也不是 GBK」**：用记事本打开，另存为时编码选 UTF-8（带 BOM 的和 GBK 的都能直接读）
- **退出码 3，有成片没过广告法检查**：看输出里的 `[合规]` 行是哪个词触的，换词后重出；不要把没过的片当成功交付
- **Edge 免费配音超时、报网络错**：脚本会自动重试 3 次；还不行这一条片报错停下，不会拿静音顶上。换网络后重跑同一条命令，已出的成片会沿用；经常不稳就换火山 / MiniMax（见第 1 步）
- **MiniMax 体检一直说缺 Group ID**：MiniMax 要同时配 `MINIMAX_API_KEY` 和 `MINIMAX_GROUP_ID` 两行，都在 `engine/.env` 里
- **MiniMax 报鉴权失败**：确认 key 是在国内站 platform.minimaxi.com 注册的；国际站账号要在 `engine/.env` 里加一行 `MINIMAX_API_URL`，写法见 [references/tts-setup.md](references/tts-setup.md)
- **ffmpeg 装到一半断了**：重跑 `python scripts/setup_env.py --all`，会接着下
- **用户嫌句和句之间太快或太慢**：改 `engine/config.yaml` 里 `segment_tts.pause_normal`（毫秒），四种配音都按它来。句间实际安静多久 ≈ 这个数 + 55 毫秒；默认 245，也就是 0.3 秒。改完要加 `--force` 重出，不然沿用旧成片
- **用户说「最后一句没声音」或「最后几句没声音」**：1.4.10～1.4.12 有这个毛病（拼接配音时的淡出把结尾拉没了，文案越长切得越多，16 句能切掉最后两句）；更早的版本也会切掉最后一句的末尾一点。从 1.4.14 起，升级后用同一条命令重跑会自动重出、配音也会重新生成，旧成片不覆盖。要是出片时打出「断点续跑：…直接沿用」而用户说没修好，说明跑的还是 1.4.14 之前的代码，先确认版本
- **付费配音报错**：报错最后一行写了下一步怎么办；对照不上就看 [references/tts-setup.md](references/tts-setup.md) 第 6 节

## 更新记录

从旧版升级先看 [CHANGELOG.md](CHANGELOG.md) 的「不兼容变更」。

## 免责声明

- 你导入的素材、字体、音乐、配音的版权由你自负，商用前确认授权；成片发布前过一遍目标平台的审核规则。

## 免责与许可

本 skill 按「现状」提供（MIT 许可）；作者不对使用效果作任何担保，亦不承担因使用或无法使用造成的任何损失与责任，禁止用于违法违规用途。完整免责声明与 MIT 许可证全文见 [免责声明.md](免责声明.md)。
