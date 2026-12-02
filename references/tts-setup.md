# 配音配置教程（纯小白版）

这份教程给两个人用：**AI 照着它一步步带用户配**，用户也可以自己照着做。想看带图的版本：用浏览器打开同目录的 `tts-setup.html`（图都是自己画的示意图，不是平台截图）。

平台上的菜单名、价格、免费额度是 **2026 年 12 月照官方文档核对的**（出处见第 8 节）。平台会改版、调价，和这里写的不一样时以平台页面为准。

## 给 AI：怎么带用户做

1. **一次只发一步**，不要把整篇教程甩给用户。每步说三样：做什么（一句话）、点哪里（贴出教程里那一步的方框示意图；用户用浏览器开着 `tts-setup.html`，就让他看对应的图号）、做完长什么样。
2. **等用户说「好了」再发下一步**。
3. **key 让用户自己填**。`.env` 的两行模板和 `config.yaml` 里 `backend` 那一行可以替用户改（改之前说一声，别的行不动）：模板等号右边是占位的提示字，让用户把提示字换成自己的值；不要让用户把 key 发到对话里，用户发了就提醒一句「key 别外传」，也不要把它写进别的文件。
4. 做完**一定跑体检**（第 5 节），看到「已配置」才算 key 配好；之后出的第 1 条片要让用户听一下，有声音才算完（素材导进来之前出不了片）。
5. 用户卡住：先问「现在屏幕上看到什么」，对照第 6 节；解决不了就先改回 A 方案出片，不耽误正事。
6. 对用户只说有依据的话：能说的是「音色更多」；哪个更自然、更像真人，让用户自己出试片听了定。

## 1. 三种配音怎么选

| | A 微软免费配音（默认） | B MiniMax | C 火山引擎 |
|---|---|---|---|
| 要注册拿 key 吗 | 不用 | 要 | 要，还得实名认证 |
| 花钱吗 | 不花 | 按字数计费：官方价格页写 3.5 元 / 万字符（1 个汉字算 2 个字符），一条 30 秒的片配音约 1 毛钱 | 点「试用」领免费额度（官方写 2 万次、半年，以领取页面为准），转正式版后按次数后付费 |
| 内置音色 | 12 个 | 6 个（官方列表里中文普通话有 58 个可选） | 4 个（官方说有 21 款免费音色） |
| 要知道的事 | 不是微软正式对外开放的接口，商用前自己掂量；国内网络偶尔超时 | 接口是官方现行的 | 走的是「旧版控制台」，官方说以后会逐步下线 |

不知道选哪个：先用 A 出片，想要更多音色再换 B。

## 2. 总共就四步（图 1）

```
① 注册账号，拿到 key  →  ② key 写进 engine/.env  →  ③ engine/config.yaml 里 backend 改成对应的名字  →  ④ 跑体检，看到「已配置」
```

②③④ 两种平台做法一样，只有①和要填的内容不同。

## 3. B 方案：MiniMax

### 第 1 步 注册

打开 https://platform.minimax.cn/ ，点注册，按页面提示完成（platform.minimaxi.com 是同一个站的另一个域名）。做完的标志：能登录进去，看到平台首页。

### 第 2 步 拿 API Key 和 Group ID（图 2）

登录后找「账户管理」，里面有两个地方要去：

```
账户管理
├─ 接口密钥 → 「创建新的 API Key」 → 复制 API Key
└─ 账户信息 → 找到 Group ID → 复制
```

两个值都要，少一个出不了片。创建后马上复制保存。做完的标志：记事本里存好了一长串 API Key 和一个 Group ID。

### 第 3 步 充一点钱

按量计费是从账户余额里扣的：「账户管理 → 余额」充值。一条 30 秒的片配音约 1 毛钱，充多少自己定。做完的标志：余额页面能看到充进去的钱。

用的是国际站账号（platform.minimax.io）的话，第 4 步要多加一行 `MINIMAX_API_URL=https://api.minimax.io/v1/t2a_v2`（默认连的是国内站的地址）。

### 第 4 步 写进 engine/.env（图 4）

用记事本打开（没有就新建）`engine/.env`，把下面两行写进去，把等号右边的提示字换成自己刚才存的两个值：

```
MINIMAX_API_KEY=这里粘贴你的APIKey
MINIMAX_GROUP_ID=这里粘贴你的GroupID
```

### 第 5 步 改 engine/config.yaml（图 5）

找到 `tts:` 下面的 `backend: edge`，改成 `backend: minimax`（别的行不动）。这一行可以让 AI 替你改，也可以自己改。

### 第 6 步 跑体检 → 第 5 节

## 4. C 方案：火山引擎

### 第 1 步 注册并实名认证

打开 https://www.volcengine.com/ 注册，完成实名认证。做完的标志：账号显示已实名。

### 第 2 步 进豆包语音控制台，确认在「旧版」

打开 https://console.volcengine.com/speech/app 。如果看到的是新版控制台（左上角有新旧版切换的下拉框），**切到旧版**——这个工具用的是旧版的接口，新版发的那种 API Key 它不认。

### 第 3 步 创建应用、领试用额度、拿两个值（图 3）

```
旧版控制台
├─ 应用管理 → 「创建应用」：名称随便填，服务勾上「语音合成」→ 确定
├─ 服务列表里找到「语音合成」→ 点「试用」（领免费额度，不点就没有）
└─ API 服务中心 → 选「语音合成」→ 看到 APP ID 和 Access Token → 两个都复制
```

**别点「开通」**：点了就转成正式版，试用额度清零并开始计费。试用额度用完再开也不迟。做完的标志：手上有 APP ID 和 Access Token 两个值。

### 第 4 步 写进 engine/.env（图 4）

用记事本打开（没有就新建）`engine/.env`，把下面两行写进去，把等号右边的提示字换成自己的两个值：

```
VOLCANO_TTS_APP_ID=这里粘贴你的APPID
VOLCANO_TTS_TOKEN=这里粘贴你的AccessToken
```

### 第 5 步 改 engine/config.yaml（图 5）

`tts:` 下面的 `backend: edge` 改成 `backend: volcano`（别的行不动）。这一行可以让 AI 替你改，也可以自己改。

### 第 6 步 跑体检 → 第 5 节

## 5. 体检、试出一条（图 6）

```bash
python scripts/check_env.py
```

| 配音方案 | 要看到这一行 |
|---|---|
| A 微软 | `配音方案: Edge-TTS（微软免费，无需任何 key）` |
| B MiniMax | `配音方案: MiniMax（API key 和 Group ID 都已配置）` |
| C 火山 | `配音方案: 火山引擎（key 已配置）` |

看到之后先往下走（导素材、写文案）——素材库是空的出不了片，声音要等出了片才听得到。素材导进来后想先听听声音、挑挑音色，出 1 条试片（文案随手写一句；不配乐，免得盖住人声）：

```bash
python scripts/make_videos.py --text "这是一条配音试听，听听声音对不对。" --count 1 --no-bgm
```

（这句是固定文案，没有引号和特殊符号，可以直接用 `--text`。）不然就等正式出片，听第 1 条：听得清、没杂音，就算配完。

## 6. 卡住了怎么办

| 看到什么 | 怎么回事 | 怎么办 |
|---|---|---|
| 体检说「.env 里还缺…」 | 行名抄错、没保存，或记事本把文件名存成了 `.env.txt` | 照第 3 / 4 节的模板逐字核对；文件夹打开「显示文件扩展名」看一眼 |
| 出片报「鉴权失败」 | key 抄错、多了空格或引号 | 重新复制粘贴；火山要用「API 服务中心」里的那两个值，MiniMax 要国内站的 key |
| 火山报 `quota exceeded` | 试用额度用完了 | 回控制台把「语音合成」转正式版（按量后付费），或先改回 A |
| 火山报 `access denied` | 这个音色没授权 | 转正式版后，除通用女声、通用男声外的免费音色要在控制台下一个 0 元的单才能用 |
| 火山报 `Init Engine Instance failed` | 应用没勾「语音合成」，或音色 ID 抄错 | 回应用管理编辑应用；音色 ID 照第 7 节的表抄 |
| MiniMax 报余额不足 | 余额不够 | 「账户管理 → 余额」充值，或先改回 A |
| 进的火山控制台找不到这些菜单 | 进的是新版，或平台改版了 | 切到旧版；还不行就截个图发给 AI，或先用 A |
| 想换回免费的 | — | `engine/config.yaml` 里 `tts.backend` 改回 `edge` |

某一句没配出来时脚本会自动重试 3 次；还不行这一条片报错停下，**不会拿静音顶上**。确实要「缺几句也先出片」：出片前设环境变量 `ADFLOW_TTS_ALLOW_SILENT=1`。

## 7. 换音色（解锁更多音色）

出片时加 `--voice 音色ID` 就用那一个音色；不加就按下表男女声轮换。

| 方案 | 内置音色（ID = 官方名称） |
|---|---|
| A 微软 | zh-CN-XiaoxiaoNeural 晓晓、zh-CN-XiaoyiNeural 晓伊、zh-CN-YunjianNeural 云健、zh-CN-YunxiNeural 云希、zh-CN-YunyangNeural 云扬（另有晓涵、晓墨、晓睿、晓萱、云野、云皓、云枫） |
| B MiniMax | female-chengshu 成熟女性音色、female-yujie 御姐音色、female-tianmei 甜美女性音色、male-qn-qingse 青涩青年音色、male-qn-jingying 精英青年音色、male-qn-badao 霸道青年音色 |
| C 火山 | BV001_streaming 通用女声、BV002_streaming 通用男声、BV700_streaming 灿灿、BV701_streaming 擎苍 |

想要更多：

- **MiniMax**：官方系统音色列表里中文普通话有 58 个，看名称挑一个，把 ID 原样抄给 `--voice`（ID 里带空格和括号的要加英文双引号）。
- **火山**：官方免费音色里适合带货口播的还有 BV005_streaming 活泼女声、BV007_streaming 亲切女声、BV056_streaming 阳光男声、BV102_streaming 儒雅青年；用之前先在控制台试听。转正式版后，这些要在控制台下一个 0 元的单。

示例：

```bash
python scripts/make_videos.py --text-file 文案.txt --voice female-yujie --count 1
```

音色表里带 `_bigtts` 后缀的火山大模型音色，要先开通「语音合成大模型」并把 `engine/config.yaml` 里 `tts.volcano.use_bigtts` 改成 `true`，这条路没有实测过，新手别碰。

## 8. 安全和出处

- `engine/.env` 里是钥匙，别发给别人、别传到网上（正常的 skill 包里没有这个文件）。
- 这些都是各平台官方开放的接口：用自己的账号、自己付费、遵守各平台的服务协议就是正常使用。不要克隆别人的声音；AI 配音发布时按平台要求做标识。
- 出处（2026-12-02 核对）：
  - MiniMax：接口 https://platform.minimaxi.com/docs/api-reference/speech-t2a-http ｜拿 key 和 Group ID https://platform.minimaxi.com/docs/guides/quickstart-preparation 、https://platform.minimaxi.com/docs/faq/about-account ｜价格 https://platform.minimaxi.com/docs/guides/pricing-paygo ｜音色 https://platform.minimaxi.com/docs/faq/system-voice-id
  - 火山：旧版控制台快速入门 https://docs.volcengine.com/docs/6561/163043 ｜控制台指引 https://docs.volcengine.com/docs/doubao-voice/console-guidance ｜计费 https://docs.volcengine.com/docs/doubao-voice/billing-overview ｜音色 https://www.volcengine.com/docs/6561/97465 ｜接口参数 https://docs.volcengine.com/docs/doubao-voice/para-meter-basic-description ｜旧版将下线的说明 https://docs.volcengine.com/docs/doubao-voice/old-version-console-authentication-reference-example
