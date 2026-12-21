"""
教父资源转存（精简版流程）。

仅保留「搜索 → 选片 → 取资源 → 转存 115」三级对话能力：
  - 发送「片名？」→ 展示影视列表
  - 回复「选N？」→ 展示该影视的资源列表（可分页）
  - 回复「取N？」→ 将资源转存/离线下载到 115 指定目录（默认根目录）

按要求已移除原插件的「自动分类 / 自动建目录 / 自动重命名」逻辑：
不再创建 影视库/电影/电视剧/片名 (年份)/Season XX 等目录，
所有转存统一落到设置的目标目录 CID（留空即 115 根目录）。

115 Cookie 复用主插件（115网盘STRM助手）基础设置中的 `cookies`。
"""

import re
import time
from typing import Any, Dict, List, Optional, Tuple

from app.sdk.logging import logger

from ..core.config import configer
from .godfather_client import GodfatherClient
from .pan115_client import Pan115Client
from .resource_parser import sort_resources



class GodfatherFlow:
    """教父站资源搜索与 115 转存流程（无自动分类/重命名）。"""

    _CN_NUM = {
        "零": 0,
        "〇": 0,
        "一": 1,
        "二": 2,
        "两": 2,
        "三": 3,
        "四": 4,
        "五": 5,
        "六": 6,
        "七": 7,
        "八": 8,
        "九": 9,
    }

    def __init__(self, plugin: Any):
        self._plugin = plugin
        self._site_client: Optional[GodfatherClient] = None
        self._site_sig: Optional[Tuple[Any, ...]] = None
        self._pan_client: Optional[Pan115Client] = None
        self._pan_cookie: Optional[str] = None
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._page_size = 8
        self._target_cache: Dict[str, Tuple[str, float]] = {}

    # -------------------------------------------------- 生命周期
    def close(self) -> None:
        for client in (self._site_client, self._pan_client):
            if client is not None:
                try:
                    client.close()
                except Exception:
                    pass
        self._site_client = None
        self._site_sig = None
        self._pan_client = None
        self._pan_cookie = None
        self._cache.clear()
        self._target_cache.clear()

    # -------------------------------------------------- 配置读取
    @property
    def enabled(self) -> bool:
        return bool(getattr(configer, "godfather_enabled", False))

    def _site_signature(self) -> Tuple[Any, ...]:
        return (
            getattr(configer, "godfather_site_url", "") or GodfatherClient.DEFAULT_BASE,
            getattr(configer, "godfather_site_username", "") or "",
            getattr(configer, "godfather_site_password", "") or "",
            getattr(configer, "godfather_site_cookie", "") or "",
            bool(getattr(configer, "godfather_use_browser", True)),
        )

    def _get_site_client(self) -> Optional[GodfatherClient]:
        sig = self._site_signature()
        if self._site_client is not None and self._site_sig == sig:
            return self._site_client
        if self._site_client is not None:
            try:
                self._site_client.close()
            except Exception:
                pass
            self._site_client = None
        site_url, username, password, cookie, use_browser = sig
        try:
            self._site_client = GodfatherClient(
                cookie=cookie,
                username=username,
                password=password,
                base_url=site_url or GodfatherClient.DEFAULT_BASE,
                use_browser=use_browser,
            )
            self._site_sig = sig
        except Exception as e:
            logger.error(f"教父站客户端初始化失败: {e}")
            self._site_client = None
        return self._site_client

    def _get_pan115(self) -> Optional[Pan115Client]:
        cookie = (getattr(configer, "cookies", "") or "").strip()
        if not cookie or "=" not in cookie:
            return None
        if self._pan_client is not None and self._pan_cookie == cookie:
            return self._pan_client
        if self._pan_client is not None:
            try:
                self._pan_client.close()
            except Exception:
                pass
        try:
            self._pan_client = Pan115Client(cookie=cookie)
            self._pan_cookie = cookie
        except Exception as e:
            logger.error(f"115 客户端初始化失败: {e}")
            self._pan_client = None
            self._pan_cookie = None
        return self._pan_client

    # -------------------------------------------------- 消息入口
    def handle_event(self, event: Any) -> None:
        if not self.enabled:
            return
        event_data = (event.event_data if event else None) or {}
        text = (event_data.get("text") or "").strip()
        if not text:
            return
        # 分享链接 / 离线链接/命令由主插件自己的处理器负责，这里不抢
        low = text.lower()
        if (
            text.startswith("/")
            or "http://" in low
            or "https://" in low
            or "magnet:" in low
            or "115.com" in low
        ):
            return

        userid = event_data.get("userid")
        channel = event_data.get("channel")

        # 智能机器人(AI)模式：主程序只把「带问号」的消息派发给插件，
        # 因此所有指令统一以 ?/？ 结尾才处理，避免与主程序抢答。
        if not (text.endswith("？") or text.endswith("?")):
            return
        clean = text.rstrip("？?").strip()
        if not clean:
            return

        cache = self._cache.get(userid)
        if cache and time.time() - cache.get("timestamp", 0) > 1800:
            self._cache.pop(userid, None)
            cache = None

        # ① 翻页：上一页 / 下一页（须带问号）
        if clean in ("上一页", "下一页", "上页", "下页", "前一页", "后一页"):
            if cache and cache.get("stage") == "resource":
                delta = -1 if clean in ("上一页", "上页", "前一页") else 1
                self._handle_page(delta, channel, userid)
            else:
                self._send(
                    channel,
                    userid,
                    "提示",
                    "请先发送「片名?」并选择一部影视。",
                )
            return

        # ② 返回影视列表：返回? / 上一步? / 影视列表?
        if clean in ("返回", "返回列表", "上一步", "影视列表", "重新选择"):
            if cache and cache.get("stage") == "resource":
                self._show_media_list(userid, channel, cache)
            else:
                self._send(channel, userid, "提示", "请先发送「片名?」搜索影视。")
            return

        # ③ 序号指令：选N? 选影视，取N? 转存资源
        seqs = self._parse_indices(clean)
        if seqs:
            if not cache:
                self._send(
                    channel,
                    userid,
                    "提示",
                    "请先发送「片名?」搜索，再回复「选N?」。",
                )
                return
            if cache.get("stage") == "media":
                self._handle_select_media(seqs[0], channel, userid)
            else:
                self._handle_pick(seqs, channel, userid)
            return

        # ④ 关键词搜索
        self._handle_search(clean, channel, userid)

    # -------------------------------------------------- 工具
    @staticmethod
    def _safe_int(value: Any, default: int) -> int:
        try:
            return int(float(value))
        except (TypeError, ValueError):
            return default

    @staticmethod
    def _safe_float(value: Any, default: float) -> float:
        try:
            return float(value)
        except (TypeError, ValueError):
            return default

    def _send(self, channel: Any, userid: Any, title: str, text: str) -> None:
        try:
            self._plugin.post_message(
                channel=channel, title=title, text=text, userid=userid
            )
        except Exception as e:
            logger.error(f"教父转存发送消息失败: {e}")

    def _configure_ok(self, channel: Any, userid: Any) -> bool:
        client = self._get_site_client()
        if not client:
            self._send(
                channel,
                userid,
                "配置错误",
                "教父站客户端未初始化，请检查是否启用教父转存并填写配置。",
            )
            return False
        username = (getattr(configer, "godfather_site_username", "") or "").strip()
        password = (getattr(configer, "godfather_site_password", "") or "").strip()
        cookie = (getattr(configer, "godfather_site_cookie", "") or "").strip()
        if not (username and password) and not cookie:
            self._send(
                channel,
                userid,
                "缺少登录凭据",
                "请先在插件配置「教父转存」中填写教父站账号和密码（或 Cookie）再搜索。",
            )
            return False
        return True

    @classmethod
    def _cn_to_int(cls, s: str) -> Optional[int]:
        """中文数字转 int，支持到 99（如 二/十二/二十一）。失败返回 None。"""
        s = (s or "").strip()
        if not s:
            return None
        if s.isdigit():
            return int(s)
        if "十" in s:
            left, _, right = s.partition("十")
            tens = cls._CN_NUM.get(left, 1) if left else 1
            ones = cls._CN_NUM.get(right, 0) if right else 0
            return tens * 10 + ones
        if all(c in cls._CN_NUM for c in s):
            n = 0
            for c in s:
                n = n * 10 + cls._CN_NUM[c]
            return n
        return None

    @classmethod
    def _parse_indices(cls, text: str) -> List[int]:
        """解析序号列表，须已去掉问号。支持单序号、多选、范围。"""
        s = (text or "").strip()
        s = re.sub(r"^(?:选|取|选择|下载|转存|要|来|给|#|＃|第)\s*", "", s)
        s = re.sub(r"\s*(?:部|个|条|张|个资源|部影视)$", "", s).strip()
        if not s:
            return []

        result: List[int] = []
        for part in re.split(r"[,，、\s]+", s):
            part = part.strip()
            if not part:
                continue
            m = re.fullmatch(r"(.+?)\s*(?:-|~|－|—|到|至)\s*(.+)", part)
            if m:
                a = cls._cn_to_int(m.group(1))
                b = cls._cn_to_int(m.group(2))
                if a is not None and b is not None and a <= b and (b - a) <= 100:
                    result.extend(range(a, b + 1))
                    continue
            n = cls._cn_to_int(part)
            if n is not None and n > 0:
                result.append(n)
        seen = set()
        uniq: List[int] = []
        for n in result:
            if n not in seen:
                seen.add(n)
                uniq.append(n)
        return uniq

    @staticmethod
    def _media_card_label(title: str) -> str:
        """影视卡片展示名：站点真实标题，仅把结尾裸年份规范为 (YYYY)。"""
        raw = (title or "未命名影视").strip()
        mm = re.search(r"^(.*?)[\s._-]+((?:19|20)\d{2})\s*$", raw)
        return f"{mm.group(1).strip()} ({mm.group(2)})" if mm else raw

    # -------------------------------------------------- 流程
    def _handle_search(self, keyword: str, channel: Any, userid: Any) -> None:
        """第一级：模糊搜索 → 展示影视列表，不取资源。"""
        if not self._configure_ok(channel, userid):
            return
        self._send(channel, userid, "教父搜索", f"🔍 正在搜索「{keyword}」的影视列表…")
        site_client = self._get_site_client()
        if not site_client:
            return

        media_list, msg = site_client.search_media_list(keyword)
        if not media_list:
            self._send(channel, userid, "无结果", f"❌ {msg}")
            return

        self._cache[userid] = {
            "stage": "media",
            "keyword": keyword,
            "media_list": media_list,
            "timestamp": time.time(),
        }
        max_results = max(1, min(20, self._safe_int(getattr(configer, "godfather_max_results", 8), 8)))
        lines = [f"🎬 「{keyword}」影视列表（共 {len(media_list)} 部）：", ""]
        for i, m in enumerate(media_list, 1):
            if i > max_results:
                break
            lines.append(f"{i}. {self._media_card_label(m.get('title'))}")
        if len(media_list) > max_results:
            lines.append(f"...（仅展示前 {max_results} 部）")
        lines += [
            "",
            "💡 回复「选N?」查看其资源列表，如「选2?」（记得带问号）；发「片名?」重新搜索。",
        ]
        self._send(channel, userid, "影视列表", "\n".join(lines))

    def _show_media_list(self, userid: str, channel: Any, cache: Dict) -> None:
        media_list = cache.get("media_list", [])
        keyword = cache.get("keyword", "")
        max_results = max(1, min(20, self._safe_int(getattr(configer, "godfather_max_results", 8), 8)))
        lines = [f"🎬 「{keyword}」影视列表（共 {len(media_list)} 部）：", ""]
        for i, m in enumerate(media_list, 1):
            if i > max_results:
                break
            lines.append(f"{i}. {self._media_card_label(m.get('title'))}")
        lines += ["", "💡 回复「选N?」查看其资源列表，如「选2?」。"]
        self._send(channel, userid, "影视列表", "\n".join(lines))

    def _handle_select_media(self, number: int, channel: Any, userid: Any) -> None:
        """第二级：按影视序号 → 精确取该影视资源 → 展示第 1 页。"""
        cache = self._cache.get(userid, {})
        media_list = cache.get("media_list", [])
        if not (1 <= number <= len(media_list)):
            self._send(
                channel,
                userid,
                "序号错误",
                f"请输入 1-{len(media_list)} 之间的影视序号。",
            )
            return
        media = media_list[number - 1]
        title = media.get("title") or cache.get("keyword", "影视")
        if not self._configure_ok(channel, userid):
            return
        self._send(channel, userid, "精确搜索", f"🔍 正在获取「{title}」的资源…")
        site_client = self._get_site_client()
        if not site_client:
            return

        resources, msg = site_client.search_media_resources(media.get("path", ""))
        if not resources:
            self._send(channel, userid, "无结果", f"❌ {msg}")
            return

        quality_weight = self._safe_float(getattr(configer, "godfather_quality_weight", 1.0), 1.0)
        seeders_weight = self._safe_float(getattr(configer, "godfather_seeders_weight", 1.0), 1.0)
        ranked = sort_resources(resources, quality_weight, seeders_weight)
        self._cache[userid] = {
            "stage": "resource",
            "keyword": cache.get("keyword", ""),
            "media": media,
            "title": title,
            "resources": ranked,
            "page": 1,
            "timestamp": time.time(),
        }
        lines = self._format_resource_page(userid)
        self._send(channel, userid, f"资源列表 · {title[:24]}", "\n".join(lines))

    def _format_resource_page(self, userid: str) -> List[str]:
        """按当前页把资源格式化为带【全局序号】的列表（不触发转存）。"""
        cache = self._cache[userid]
        resources = cache["resources"]
        page = cache.get("page", 1)
        total = len(resources)
        page_size = self._page_size
        total_pages = max(1, (total + page_size - 1) // page_size)
        page = max(1, min(page, total_pages))
        start = (page - 1) * page_size
        end = min(start + page_size, total)

        title = cache.get("title") or cache.get("keyword", "")
        lines = [
            f"🎬 「{title}」资源列表（共 {total} 条，第 {page}/{total_pages} 页）：",
            "",
        ]
        for idx in range(start, end):
            r = resources[idx]
            num = idx + 1
            if r["type"] == "115":
                src = f"💾115 {r.get('quality_label') or ''}"
                extra = f"🔑 {r.get('receive_code') or '无码'}"
            else:
                src = f"🧲磁力 {r.get('quality_label') or ''} 做种{r.get('seeders', 0)}"
                extra = f"📦 {r.get('size') or '-'}"
            lines.append(f"【{num}】{src}")
            lines.append(f"     {extra}  {r.get('title', '')[:30]}")
        lines += [
            "",
            f"💡 回复「取N?」转存，如「取7?」；一次多选「取1,3,5?」或「取1-5?」；「上一页?/下一页?」翻页（当前 {page}/{total_pages}）；「返回?」换影视。",
        ]
        return lines

    def _handle_page(self, delta: int, channel: Any, userid: Any) -> None:
        cache = self._cache.get(userid)
        if not cache or cache.get("stage") != "resource":
            self._send(channel, userid, "提示", "请先选择一部影视。")
            return
        resources = cache.get("resources", [])
        total_pages = max(1, (len(resources) + self._page_size - 1) // self._page_size)
        new_page = max(1, min(cache.get("page", 1) + delta, total_pages))
        cache["page"] = new_page
        cache["timestamp"] = time.time()
        lines = self._format_resource_page(userid)
        self._send(channel, userid, "资源列表（翻页）", "\n".join(lines))

    def _handle_pick(self, numbers: List[int], channel: Any, userid: Any) -> None:
        """第三级：按全局序号转存资源，支持一次多个序号批量转存。"""
        cache = self._cache.get(userid)
        if not cache or cache.get("stage") != "resource":
            self._send(channel, userid, "提示", "请先发送「片名?」并选择影视。")
            return
        resources = cache.get("resources", [])
        if isinstance(numbers, int):
            numbers = [numbers]
        total = len(resources)
        valid = [n for n in numbers if 1 <= n <= total]
        invalid = [n for n in numbers if not (1 <= n <= total)]
        if not valid:
            self._send(channel, userid, "序号错误", f"请输入 1-{total} 之间的序号。")
            return
        kw = cache.get("title") or cache.get("keyword", "")

        pan115 = self._get_pan115()
        if not pan115:
            lines = []
            for n in valid:
                r = resources[n - 1]
                lines.append(f"【{n}】💾 {r['title']}\n🔗 {r['url']}")
            extra = (
                f"\n\n⚠️ 序号 {','.join(map(str, invalid))} 超出范围已忽略。"
                if invalid
                else ""
            )
            self._send(
                channel,
                userid,
                "资源链接",
                "\n\n".join(lines)
                + extra
                + "\n\n请先在主插件「基础设置」中配置 115 Cookie，配置后即可自动转存。",
            )
            return

        lines = []
        ok_count = 0
        for n in valid:
            resource = resources[n - 1]
            result = self._execute(resource, kw)
            lines.append(f"【{n}】{result}")
            if result.startswith("✅"):
                ok_count += 1
        head = (
            f"批量转存 {len(valid)} 条，成功 {ok_count} 条："
            if len(valid) > 1
            else "转存结果："
        )
        if invalid:
            head += f"\n⚠️ 序号 {','.join(map(str, invalid))} 超出 1-{total} 已忽略"
        self._send(channel, userid, "转存结果", head + "\n" + "\n\n".join(lines))

    def _resolve_target_cid(self, pan115: Any) -> Optional[str]:
        """
        解析目标目录：纯数字 CID 直接使用；文件夹名/路径通过 115 列表接口解析为 CID；
        留空返回根目录 "0"；解析失败返回 None（避免静默落到根目录）。
        """
        raw = str(getattr(configer, "godfather_target_cid", "") or "").strip().strip("/")
        if not raw:
            return "0"
        if raw.isdigit():
            return raw
        now = time.time()
        cached = self._target_cache.get(raw)
        if cached and now - cached[1] < 300:
            return cached[0]
        resolver = getattr(pan115, "resolve_folder_cid", None)
        if not callable(resolver):
            return None
        try:
            cid = resolver(raw)
        except Exception as e:
            logger.warning(f"解析 115 目标目录失败: {e}")
            return None
        cid = str(cid).strip() if cid not in (None, "") else None
        if cid and cid.isdigit():
            self._target_cache[raw] = (cid, now)
            return cid
        return None

    def _execute(self, resource: Optional[Dict], keyword: str = "") -> str:
        """转存到固定目标目录（默认 115 根目录），不做自动分类/建目录/重命名。"""
        if not resource:
            return "❌ 无可转存资源"
        pan115 = self._get_pan115()
        if not pan115:
            return "❌ 未配置有效的 115 Cookie"

        target_cid = self._resolve_target_cid(pan115)
        if target_cid is None:
            raw_target = str(getattr(configer, "godfather_target_cid", "") or "").strip()
            return (
                f"❌ 未找到 115 转存目录「{raw_target}」\n"
                "请在插件设置「转存目标目录」中填写 115 目录的纯数字 CID，"
                "或与 115 网盘中完全一致的文件夹名称/路径（如 离线下载 或 影视/离线下载）；"
                "留空则转存到根目录。"
            )
        try:
            if resource["type"] == "115":
                result = pan115.receive_share(resource["url"], target_cid)
            else:
                result = pan115.add_offline_task(resource["url"], target_cid)
        except Exception as e:
            logger.error(f"教父转存执行失败: {e}")
            return f"❌ 转存异常: {e}"

        success = bool(result.get("state"))
        icon = "✅" if success else "❌"
        return (
            f"{icon} {result.get('msg', '')}\n"
            f"📁 资源：{resource.get('title', '')[:50]}\n"
            f"💾 类型：{'115网盘转存' if resource['type'] == '115' else '115离线下载'}"
        )
