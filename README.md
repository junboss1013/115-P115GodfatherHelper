# 115网盘教父转存和strm助手（MoviePilot V3 插件）

单插件深度合并版：以 **115网盘STRM助手 v3.1.0**（DDSRem/P115StrmHelper）为底座，合入 **教父资源转存 v3.5.8** 的搜索与转存能力。一个插件、一个设置页、一套 115 Cookie，即可同时使用 STRM 一条龙与教父站资源转存。

> ⚠️ 教父部分**只保留转存能力**：不再自动分类、不再自动创建 `影视库/电影|电视剧/片名 (年份)/Season XX` 目录、不做任何自动重命名。所有转存统一落到设置的「转存目标目录 CID」（留空即 115 根目录）。

---

## 一、功能

### 1. 115 网盘 STRM 助手（继承自 P115StrmHelper v3.1.0）

保留原插件全部能力：115 登录/Cookie 管理、STRM 生成与同步、整理与重命名规则、302 代理、FUSE 挂载、Emby 刷新、观影记录/签到等（详见插件内各设置分区与上游文档）。原有配置项、数据库、API 路径均已平滑迁移到新插件 ID `P115GodfatherHelper`。

### 2. 教父资源转存（精简合并版）

在聊天中通过三级交互完成「搜索 → 选片 → 取资源 → 转存 115」：

1. 发送 `片名?` → 模糊搜索教父站，展示影视列表（电影、各季分开编号）；
2. 回复 `选N?`（如 `选2?`）→ 精确获取该影视的资源列表，按画质 + 做种数加权排序，分页展示（每页 8 条）；
3. 回复 `取N?`（如 `取7?`）→ 将该资源转存到 115：磁力走 115 离线下载，115 分享链接走转存；支持 `取1,3,5?` 多选与 `取1-5?` 区间，支持中文数字（`选二?`、`取十二?`）。

辅助指令：`上一页?` / `下一页?` 翻页，`返回?` 回到影视列表重新选择，`片名?` 重新搜索。

> 所有指令**必须带问号**（`?` 或 `？`）：MoviePilot 智能机器人（AI）模式只把带问号的消息派发给插件，否则会被 AI 抢答。

其他特性：

- 复用主插件「基础设置」中的 **115 Cookie** 及 115 客户端能力，无需重复填写；
- 教父站支持账号密码自动登录（含 PoW 人机验证，使用内置 Playwright 浏览器）或手动 Cookie；
- 教父模块初始化失败（例如缺少浏览器依赖）不影响 STRM 助手其他功能。

**已按要求移除**：原教父插件的自动分类、自动创建分类目录（`影视库/电影/电视剧/片名 (年份)/Season XX`）、自动重命名、自动识别媒体类型、订阅联动等能力。

---

## 二、安装到 MoviePilot V3

### 方式 A：作为插件源安装（推荐）

1. MoviePilot Web → **设定 → 插件 → 插件市场设置（齿轮）**；
2. 在「插件仓库地址」中加入本仓库：
   ```
   https://github.com/junboss1013/115-P115GodfatherHelper
   ```
   （多个地址用英文逗号分隔）
3. 点击**同步插件源** → 在插件市场搜索「115网盘教父转存和strm助手」→ 安装 → 启用；
4. 进入插件设置：在「教父转存」分区完成配置，保存后即可在聊天中发送 `片名?` 使用。

> 系统要求：MoviePilot V3 `>=3.2.12`。依赖 `beautifulsoup4`、`playwright` 已声明在 `plugins.v3/p115godfatherhelper/pyproject.toml`，由插件依赖安装流程处理。
>
> 若教父站搜索提示浏览器/Playwright 相关错误，请在 MoviePilot 容器内执行：
> `python -m playwright install chromium`（或确保容器内存在可用的 Chromium / chrome-headless-shell）。仅用 Cookie 且关闭「浏览器验证」时不需要浏览器。

### 方式 B：手动复制安装

将 `plugins.v3/p115godfatherhelper` 整个目录（含已构建的 `dist/`）复制到 MoviePilot 的 `plugins.v3/` 下，重启 MoviePilot 后在插件页启用并配置。前端源码在 `frontend.v3/p115godfatherhelper/`，如需修改界面，`npm ci && npm run build` 后把 `dist/` 覆盖回插件目录。

---

## 三、教父转存配置项

位于插件设置页「教父转存」分区（配置键前缀 `p115godfatherhelper_godfather_*`）：

| 配置项 | 键 | 默认值 | 说明 |
| --- | --- | --- | --- |
| 启用教父资源转存 | `godfather_enabled` | `false` | 总开关，关闭时不响应聊天指令 |
| 教父站地址 | `godfather_site_url` | `https://www.xn--wcv59z.com` | 站点根地址 |
| 教父站账号 | `godfather_site_username` | 空 | 登录用户名/邮箱 |
| 教父站密码 | `godfather_site_password` | 空 | 登录密码 |
| 教父站 Cookie（可选） | `godfather_site_cookie` | 空 | 旧版登录方式；填写账号密码时优先账号密码自动登录 |
| 浏览器验证 (PoW) | `godfather_use_browser` | `true` | 用 Playwright 浏览器完成人机验证与登录 |
| 画质权重 | `godfather_quality_weight` | `1.0` | 资源排序中画质得分权重 |
| 做种数权重 | `godfather_seeders_weight` | `1.0` | 资源排序中做种数得分权重 |
| 影视列表展示条数 | `godfather_max_results` | `8` | `片名?` 搜索结果最多展示多少部（1–20） |
| 转存目标目录 | `godfather_target_cid` | 空（根目录 `0`） | 推荐填 115 目录 CID（纯数字）；也可填已存在的文件夹名称/路径（如 `离线下载`、`影视/离线下载`），转存前自动解析为 CID；留空=根目录。仅查找已有目录，不会自动创建；名称解析失败时会明确提示，不会静默转到根目录 |

> **为什么填了文件夹名却转存到根目录？** 115 离线下载/转存接口只认目录数字 **CID**（`wp_path_id`），不认文件夹名称；旧版把「离线下载」这类名称直接传给 115，接口按无效目录处理就落到了根目录。v1.0.1 起改为：纯数字直接使用，非数字自动在 115 网盘按文件夹名/路径查找并解析为 CID，找不到则直接报错提示而不再静默转存到根目录。最稳妥的做法仍是填写 115 网页版打开该文件夹后地址栏里的数字（如 `https://115.com/?cid=123456789` → `123456789`）。

> 115 Cookie / 账号仍在插件「基础设置」分区配置与维护，教父转存直接复用；同时插件需处于启用状态且 `godfather_enabled` 打开。

---

## 四、目录结构

```
.
├── package.v3.json                       # V3 插件索引
├── icons/P115GodfatherHelper.png         # 插件图标
├── LICENSE                               # GPLv3
├── plugins.v3/p115godfatherhelper/       # 插件本体
│   ├── __init__.py                       # 主类 P115GodfatherHelper（STRM 助手 + UserMessage 事件入口）
│   ├── core/config.py                    # 配置模型（含 godfather_* 字段）
│   ├── godfather/                        # 教父转存子模块
│   │   ├── flow.py                       # 三级对话流程（仅转存，无分类/重命名）
│   │   ├── godfather_client.py           # 教父站搜索/登录（PoW 浏览器）
│   │   ├── pan115_client.py              # 115 转存/离线下载客户端
│   │   ├── resource_parser.py            # 资源解析与画质/做种排序
│   ├── dist/                             # 已构建前端联邦产物
│   ├── wheels/                           # 离线依赖 wheel
│   └── ...                               # STRM 助手原有模块
└── frontend.v3/p115godfatherhelper/      # 前端源码（Vue 3 + Vite 联邦）
    └── src/components/sections/GodfatherSection.vue
```

---

## 五、致谢与许可

- 底座：**[DDSRem-Dev/MoviePilot-Plugins](https://github.com/DDSRem-Dev/MoviePilot-Plugins)** 中的 `P115StrmHelper` v3.1.0（115网盘STRM助手）。
- 教父转存逻辑来源：**[junboss1013/moviepilot-godfather-plugin](https://github.com/junboss1013/moviepilot-godfather-plugin)** 中的 `godfather_search` v3.5.8。
- 本插件为 P115StrmHelper 的衍生作品，遵循 **GNU General Public License v3.0**（见 `LICENSE`）发布；再分发或修改请保留原作者署名与相同许可。
