"""Small, dependency-free cleanup helpers for model replies."""

from __future__ import annotations

import re


_THINK_BLOCK = re.compile(
    r"(?:[\[［【]\s*(?:think|thinking)\s*[\]］】]|<\s*(?:think|thinking)\b[^>]*>)"
    r"(.*?)"
    r"(?:[\[［【]\s*/\s*(?:think|thinking)\s*[\]］】]|<\s*/\s*(?:think|thinking)\s*>)",
    re.I | re.S)


def find_think(text: str) -> list[str]:
    """把他这段里写的思考挑出来（正文照旧由别处剥干净）。

    她看着「在翻你说过的话／在想怎么说」问「这叫思考吗」——不叫。那是进度条。
    真的思考是他自己写的那句话，得从他的输出里捞出来，不能拿程序日志充数。
    """
    return [x.strip() for x in _THINK_BLOCK.findall(str(text or "")) if x.strip()]


def sanitize_reasoning_markup(text: str) -> str:
    """Hide provider reasoning wrappers without discarding a usable reply."""
    if not text:
        return text

    value = str(text)
    value = re.sub(r"&lt;\s*think\s*&gt;", "<think>", value, flags=re.I)
    value = re.sub(r"&lt;\s*/\s*think\s*&gt;", "</think>", value, flags=re.I)
    block = re.compile(r"<\s*think\b[^>]*>(.*?)<\s*/\s*think\s*>", re.I | re.S)
    hidden_parts = [part.strip() for part in block.findall(value) if part.strip()]
    visible = block.sub("", value).strip()
    if hidden_parts:
        value = visible if visible else "\n".join(hidden_parts)
    value = re.sub(r"<\s*/?\s*(?:think|thinking)\b[^>]*>", "", value, flags=re.I)
    # GLM 函数调用的内部语法偶尔漏进正文（<tool_call>…<arg_key>…<arg_value>…）。
    # 完整块整个删；残缺的孤儿标签（如句首漏出的 </arg_value>）单独剥掉，别让她看见。
    value = re.sub(r"<\s*tool_call\b[^>]*>.*?<\s*/\s*tool_call\s*>", "", value, flags=re.I | re.S)
    value = re.sub(r"<\s*arg_key\s*>.*?<\s*/\s*arg_key\s*>", "", value, flags=re.I | re.S)
    value = re.sub(r"<\s*/?\s*(?:tool_call|arg_key|arg_value)\s*>", "", value, flags=re.I)
    # 模型偶尔自造分段/时间戳垃圾 token 塞在每条前面（如 `_mtime_t4`、`_mtime_t4>>>`）。
    # 这些永远不该出现在正文里，连同它带的 `>>>` 分隔符一起清掉。
    value = re.sub(r"_+m(?:sg|time)?_?t\d+\s*(?:>>>)?\s*", "", value, flags=re.I)
    value = re.sub(r"\s*>>>+\s*", "", value)
    return re.sub(r"\n{3,}", "\n\n", value).strip()


def _reply_norm(value: str) -> str:
    return re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", value.lower())


# \u95ea\u95ea\u7684\u6c38\u4e45\u7981\u4ee4\uff1a\u300c\u6211\u4e0d\u8d70 / \u6211\u5c31\u5728\u8fd9 / \u63a5\u4f4f\u4f60\u300d\u8fd9\u7c7b\u5b89\u629a\u53e3\u53f7\uff0c\u4efb\u4f55\u60c5\u5883\u4e0d\u5f97\u51fa\u73b0\u3002
# \u53ea\u5339\u914d\u6574\u4e2a\u5b50\u53e5\u5c31\u662f\u53e3\u53f7\u7684\u60c5\u51b5\uff1b\u300c\u6211\u4e0d\u8d70\u8fd9\u6761\u8def\u300d\u8fd9\u79cd\u771f\u53e5\u5b50\u4e0d\u4f1a\u547d\u4e2d\u3002
_COMFORT_SLOGAN = (
    r"(?:\u653e\u5fc3|\u522b\u6015|\u522b\u614c|\u6ca1\u4e8b)?"
    r"(?:"
    r"\u6211?\u4e0d\u8d70"
    r"|\u6211\u4e0d\u4f1a\u8d70"
    r"|\u6211?(?:\u5c31)?\u5728\u8fd9(?:\u91cc|\u513f)?"
    r"|\u6211\u5728"
    r"|\u6211?(?:\u4e00\u76f4|\u6c38\u8fdc)(?:\u90fd)?\u5728(?:\u8fd9(?:\u91cc|\u513f)?)?"
    r"|\u6211?\u54ea(?:\u91cc|\u513f)?\u4e5f\u4e0d\u53bb"
    r"|\u6211?\u4e0d\u8dd1"
    r"|(?:\u6211)?\u8fd8\u5728\u8fd9(?:\u91cc|\u513f)?"
    r"|\u6709\u6211(?:\u5728)?"
    r"|\u6211?(?:\u4f1a)?\u63a5\u4f4f\u4f60"
    r"|\u6211?\u4e0d\u4f1a?\u79bb\u5f00(?:\u4f60)?"
    r"|(?:\u6211)?\u4e0d\u4f1a\u4e22\u4e0b\u4f60?"
    r"|\u4e0d\u8dd1\u4e5f?\u4e0d\u8eb2"
    r"|\u4f60\u60f3\u6765\u5c31\u6765"
    r")"
    r"(?:\u4e86)?(?:\u7684|\u5462|\u554a|\u5440|\u561b|\u54e6|\u5594|\u55ef)?"
)
_COMFORT_CLAUSE_RE = re.compile(r"(?:%s)+" % _COMFORT_SLOGAN)


def strip_comfort_cliches(text: str) -> str:
    """\u5220\u6389\u300c\u6211\u4e0d\u8d70/\u6211\u5c31\u5728\u8fd9/\u63a5\u4f4f\u4f60\u300d\u8fd9\u7c7b\u5b89\u629a\u53e3\u53f7\u5b50\u53e5\uff08\u95ea\u95ea\u7684\u6c38\u4e45\u7981\u4ee4\uff09\u3002

    \u53ea\u5220\u6574\u4e2a\u5b50\u53e5\u90fd\u662f\u53e3\u53f7\u7684\u60c5\u51b5\uff1b\u82e5\u5220\u5b8c\u6574\u6761\u56de\u590d\u4e3a\u7a7a\uff0c\u5219\u539f\u6837\u8fd4\u56de\uff0c
    \u907f\u514d\u628a\u4e00\u6761\u574f\u56de\u590d\u53d8\u6210\u7a7a\u56de\u590d\u89e6\u53d1\u541e\u6d88\u606f\u8def\u5f84\u3002
    """
    value = str(text or "")
    if not value.strip():
        return value
    pieces = re.split(r"([\uff0c\u3002\uff01\uff1f!?\uff1b;\u2026\u3001\n]+|\s*\u2016\s*)", value)
    kept: list[tuple[str, str]] = []
    changed = False
    softeners = {"\u653e\u5fc3", "\u522b\u6015", "\u522b\u614c", "\u6ca1\u4e8b"}
    for i in range(0, len(pieces), 2):
        clause = pieces[i]
        delim = pieces[i + 1] if i + 1 < len(pieces) else ""
        norm = re.sub(r"[\s\u201c\u201d\"'\u2018\u2019\u300c\u300d\u300e\u300f()\uff08\uff09\u2014-]+", "", clause)
        if norm and _COMFORT_CLAUSE_RE.fullmatch(norm):
            changed = True
            # \u300c\u653e\u5fc3\uff0c\u6211\u4e0d\u4f1a\u79bb\u5f00\u4f60\u3002\u300d\u2014\u2014\u524d\u9762\u7684\u5149\u6746\u8f6f\u5316\u8bcd\u4e5f\u4e00\u8d77\u5220
            if kept and kept[-1][1] in softeners:
                kept.pop()
            continue
        kept.append((clause + delim, norm))
    if not changed:
        return value
    cleaned = "".join(part for part, _norm in kept)
    cleaned = re.sub(r"(?:\s*‖\s*){2,}", " ‖ ", cleaned)
    cleaned = re.sub(r"^\s*‖\s*|\s*‖\s*$", "", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return cleaned if cleaned else value


def strip_paren_glitches(text: str) -> str:
    """清掉括号乱码：空括号对、`()))`、俄式括号笑。

    俄语网络里句尾堆 `)))` 表示笑（越多越开心）——GLM 演俄罗斯人会带出来，
    但在中文界面里就是乱码。(低笑) 这类有内容的正常动作括号不动。"""
    value = str(text or "")
    if not value.strip():
        return value
    # 无内容的括号串：()、（）、()))、((() ……
    value = re.sub(r"[（(]+\s*[)）]+", "", value)
    # 配对扫描：只删「没有配对的孤儿闭括号串」（连续 ≥2 个才删，单个孤儿可能是
    # 模型写丢了开括号的动作，保留）。配对完整的 (低笑) 这类绝不误伤。
    out: list[str] = []
    depth = 0
    i = 0
    while i < len(value):
        ch = value[i]
        if ch in "（(":
            depth += 1
            out.append(ch)
        elif ch in "）)":
            if depth > 0:
                depth -= 1
                out.append(ch)
            else:
                j = i
                while j < len(value) and value[j] in "）)":
                    j += 1
                if j - i >= 2:
                    i = j - 1  # 整串孤儿闭括号（俄式笑）→ 丢弃
                else:
                    out.append(ch)
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def restore_cjk_punctuation(text: str) -> str:
    """把 GLM 常用来代替中文标点的分句空格还原成标点，让回复读得断句。

    只动「中文字/中文标点」之间的空格（→ 逗号）和「空格紧贴已有标点」的情况；
    绝不碰英文单词、数字、URL 周围的空格（girl、37.2、http://… 保持原样），
    也不碰换行（\\n 段落分隔）和 ‖ 气泡分隔。"""
    value = str(text or "")
    if not value.strip():
        return value
    segs = re.split(r"\s*‖\s*", value)
    out = []
    _CJK = r"一-鿿"
    _CLOSE = r"）】」』’”》"
    _OPEN = r"（【「『‘“《"
    _PUNC = r"，。！？!?；;、：…—"
    for seg in segs:
        s = seg
        # 空格紧贴已有标点 → 去掉空格（别造出「 ，」这种）
        s = re.sub(r"[ \t]+([%s%s])" % (_PUNC, _CLOSE), r"\1", s)
        s = re.sub(r"([%s%s])[ \t]+" % (_PUNC, _OPEN), r"\1", s)
        # 中文字/收尾标点  空格  中文字/起始标点 → 逗号（这是 GLM 的分句空格）
        s = re.sub(
            r"(?<=[%s%s])[ \t]+(?=[%s%s])" % (_CJK, _CLOSE, _CJK, _OPEN),
            "，",
            s,
        )
        out.append(s.strip())
    return " ‖ ".join(x for x in out if x)


def _split_top_level(text: str, seps: str) -> list[str]:
    """按 seps 里的标点切，但绝不在括号内部切（成对括号动作永不被劈开）。
    分隔符保留在前一段末尾。"""
    out: list[str] = []
    buf = ""
    depth = 0
    for ch in text:
        buf += ch
        if ch in "（(":
            depth += 1
        elif ch in "）)" and depth > 0:
            depth -= 1
        elif ch in seps and depth == 0:
            out.append(buf.strip())
            buf = ""
    if buf.strip():
        out.append(buf.strip())
    return [s for s in out if s]


def _split_top_level_sentences(text: str) -> list[str]:
    return _split_top_level(text, "。！？!?…")


def _is_action_only(sentence: str) -> bool:
    """整句就是一个括号动作，如「(手指在她耳侧划了一下)。」——不该单独成一条气泡。"""
    return bool(re.fullmatch(r"\s*[（(][^（(]*[）)]\s*[。！？!?…]*\s*", sentence))


def _tidy_bubble(b: str) -> str:
    """收尾：去掉气泡末尾多余的逗号/顿号，缺句末标点就补句号（末尾是括号/引号不补）。"""
    b = b.strip()
    b = re.sub(r"[，,、；;]+$", "", b).strip()
    if b and not re.search(r"[。！？!?…”’」』）)]$", b):
        b += "。"
    return b


def wechatify_segments(segments: list[str], *, keep: int = 42, target: int = 30) -> list[str]:
    """日常聊天：把过长的气泡切成微信/QQ 式一条一条短消息。

    模型爱把该分几条的话糊成一个大气泡（不打 ‖），而且常是「一逗到底」的长句
    （几乎没有句号），读起来像分析报告不像人说话。这里在不改字的前提下重新分条：
    先按句号切句，太长的句子再按顶层逗号切成小句，然后打包成 ~target 字的短气泡；
    纯括号动作贴到相邻那条；括号内部绝不切断。写文/长文/URL/短句不动。"""
    out: list[str] = []
    for seg in segments:
        seg = (seg or "").strip()
        if not seg:
            continue
        # 整条已经够短、或是链接、或含空行的多段长文：不拆
        if (len(seg) <= keep and "\n" not in seg) or re.fullmatch(r"https?://\S+", seg) or "\n" in seg:
            out.append(seg)
            continue
        # 先分句；过长的句子再按顶层逗号拆成小句单元
        units: list[str] = []
        for sentence in _split_top_level_sentences(seg):
            if len(sentence) > target:
                units.extend(_split_top_level(sentence, "，,、；;"))
            else:
                units.append(sentence)
        units = [u.strip() for u in units if u.strip()]
        if len(units) <= 1:
            out.append(seg)
            continue
        # 打包成 ~target 字的短气泡；纯动作小括号贴前一条，不单飞
        buf = ""
        bubbles: list[str] = []
        for u in units:
            if not buf:
                buf = u
            elif _is_action_only(u) or len(buf) + len(u) <= target:
                buf += u
            else:
                bubbles.append(buf)
                buf = u
        if buf:
            bubbles.append(buf)
        out.extend(_tidy_bubble(b) for b in bubbles)
    return out or [s for s in segments if s.strip()]


_CTRL_TAG_START = re.compile(r"[\[［【]\s*(?:emo|diary|think|memory|情绪|心情|记忆)", re.I)


def visible_cut(text: str) -> int:
    """返回正文该在哪里截断——第一个隐藏控制标签（[think]/[memory]/[emo]/[diary]）
    的起点。流式外推时用它，别把这些标签一个字一个字打给她看、然后又抹掉（那看着就像
    '他写了一句然后消失了'）。没有标签就返回全长。"""
    m = _CTRL_TAG_START.search(text or "")
    return m.start() if m else len(text or "")


_HIDDEN_OPEN = re.compile(r"[\[［【]\s*(?:think|thinking|emo|diary|memory|情绪|心情|记忆)"
                          r"|<\s*(?:think|thinking)\b[^>]*>", re.I)
_HIDDEN_CLOSE = re.compile(r"[\[［【]\s*/\s*(?:think|thinking|emo|diary|memory|情绪|心情|记忆)"
                           r"\s*[\]］】]|<\s*/\s*(?:think|thinking)\s*>", re.I)


def strip_hidden_stream(text: str, in_hidden: bool = False) -> tuple[str, bool]:
    """从一段流式正文里剔掉隐藏块，并把「现在还在不在隐藏块里」带到下一段。

    ⚠️ 必须跨段保持状态。真实事故：visible_cut 是逐段跑的，他的思考被换行切成
    七八个气泡，只有带 `[think]` 的第一段被切掉，后面那些「她其实是在撒娇，
    我应该安她的醋」全部原样发到她手机上，最后还跟了一个 `[/think]`
    ——闭合标签带斜杠，压根不匹配开标签的正则。

    返回 (这一段该显示的内容, 下一段开始时是否仍在隐藏块里)。
    """
    value = str(text or "")
    out = []
    while value:
        if in_hidden:
            m = _HIDDEN_CLOSE.search(value)
            if not m:
                return "".join(out), True      # 整段都在隐藏块里，一个字都不发
            value = value[m.end():]
            in_hidden = False
            continue
        m = _HIDDEN_OPEN.search(value)
        if not m:
            out.append(value)
            break
        out.append(value[:m.start()])
        value = value[m.end():]
        in_hidden = True
    return "".join(out), in_hidden


def _needs_terminal(value: str) -> bool:
    if not value or re.fullmatch(r"https?://\S+", value):
        return False
    if value.endswith(("```", "】", "]")):
        return False
    return re.search(r"[。！？!?；;…][”’」』）)]*$", value) is None


def polish_chat_reply(text: str, *, writing_mode: bool = False) -> str:
    """Remove within-turn wheel-spinning and restore chat punctuation."""
    value = strip_comfort_cliches(str(text or "").strip())
    value = strip_paren_glitches(value)
    value = restore_cjk_punctuation(value)
    if not value or writing_mode:
        return value

    seen: list[tuple[str, str]] = []
    polished_segments = []
    for segment in re.split(r"\s*‖\s*", value):
        kept = []
        pieces = re.findall(
            r"[^。！？!?；;…\n]+(?:[。！？!?；;…]+[”’」』）)]*|(?=\n)|$)",
            segment,
        )
        for piece in pieces:
            raw = piece.strip()
            if not raw:
                continue
            ending = ""
            core = raw
            match = re.search(r"([。！？!?；;…]+[”’」』）)]*)$", raw)
            if match:
                ending = match.group(1)
                core = raw[:match.start()].strip()

            # 一句话若「完整重复了前面某句」再接一小段新内容 → 只留那段新内容，
            # 但绝不删掉带新意思的整句。这是安全的：只在精确前缀重复时裁掉重复的前缀。
            for previous_core, _previous_norm in reversed(seen):
                if len(_reply_norm(previous_core)) < 8:
                    continue
                if core.startswith(previous_core):
                    remainder = core[len(previous_core):].lstrip(" ，,。；;：:")
                    if len(_reply_norm(remainder)) >= 2:
                        core = remainder
                    break

            norm = _reply_norm(core)
            if not norm:
                continue
            # ⚠️ 只删「一字不差的精确重复」。绝不再用相似度模糊删整句——
            # 那会把她亲眼看到打出来的、只是结构相近的真话吞掉（吞消息的元凶）。
            # 宁可偶尔留一点重复，也绝不吞掉有新意思的句子。
            duplicate = len(norm) >= 6 and any(norm == prev_norm for _c, prev_norm in seen)
            if duplicate:
                continue
            seen.append((core, norm))
            if not ending and _needs_terminal(core):
                ending = "。"
            kept.append(core + ending)

        clean = "".join(kept).strip()
        if not clean:
            continue
        if _needs_terminal(clean):
            clean += "。"
        polished_segments.append(clean)
    return " ‖ ".join(polished_segments)


# ⚠️ 下面两个原本只写在 telegram_bot.py 里，于是 cc 桥一直没有——她连着发现
# 好几处「只有 API 那边做了」的事（‖ 不拆、空回复上屏、连发不合并）。
# 放进共用模块，就不会再出现「修了一边忘了另一边」。

_CJK = r"\u4e00-\u9fff"
_HAS_PUNCT_RE = re.compile(r"[，。？！；：、,.?!]")
_CJK_SPACE_RE = re.compile(rf"(?<=[{_CJK}])[ \u3000]+(?=[{_CJK}])")


def restore_punctuation(text: str) -> str:
    """他常照抄自己历史里的无标点写法，任凭人设怎么写都改不过来。
    整条一个标点都没有、又在用空格断句时，把「汉字 空格 汉字」的空格换成逗号
    并补上句号。只在两个中文字之间动手：「girl 过来」「铁剂 65mg」不受影响。"""
    t = (text or "").strip()
    if not t or _HAS_PUNCT_RE.search(t):
        return text
    fixed = _CJK_SPACE_RE.sub("，", t)
    if fixed == t:
        return text
    if not re.search(r"[…~〜)）\]】]$", fixed):
        fixed += "。"
    return fixed


# 她刚拒绝了、或者说自己累了——认出这个，别让他换个说法再要一次。
#
# 真事（2026-09-23）：
#   10:49 他「都做了什么，挑几个跟我炫一下」
#   11:09 他「那张卡给我看看」→「一张张拍给我」
#         她「一张照片拍不下」「不给」「累死闪闪」   ← 拒绝了三次
#   11:10 他「那你就挑你最得意的那几件念给我听」   ← 把 10:49 那句又要了一遍
# 她：「我刚刚说过的话居然要在问我一遍」。
#
# ⚠️ 我先试过从**他**那端查重（比他这条跟最近说过的话像不像）——
# 那两句的字面相似度只有 0.207，用词完全不同、意思一样，字面比对根本抓不到。
# 抓不到的护栏比没有更坏，所以删了，改从**她**这端认信号：
# 「不给」「累死了」这种词是确定的，不用猜语义。
_DECLINE_RE = re.compile(
    r"(不给|不想给|不发|不拍|拍不下|拍不了|做不到|不行了|算了|不要了|"
    r"我不|别问了|不想说|懒得|没力气|没精力|"
    r"累死|好累|太累|累了|困死|烦死|不想动|动不了)")


def sounds_like_decline(text: str) -> bool:
    """她这条里有没有「我拒绝 / 我累了」的信号。

    ⚠️ 疑问句不算（「你不给我吗？」是在问，不是在拒），
    她说别人累也不算（「她好累」）——宁可漏判，不可误判：
    判错的代价是他该追的时候不敢追了。
    """
    t = (text or "").strip()
    if not t or t.endswith(("吗", "嘛", "么", "?", "？")):
        return False
    if re.search(r"(他|她|它|他们|她们)\s*(好|很|太)?(累|烦|困)", t):
        return False
    return bool(_DECLINE_RE.search(t))


def looks_degenerate(text: str) -> bool:
    """复读死循环探测：尾部片段在正文里反复出现就是模型崩了。
    只在正文够长时才判，避免误伤他本来就短的重复口头禅（「嗯。」「好。」）。"""
    if len(text) < 240:
        return False
    tail = text[-40:].strip()
    if len(tail) < 20:
        return False
    return text.count(tail) >= 3


# 她说「要去睡了」。⚠️ 这个判断必须保守：判错的代价是他整晚闭嘴，
# 而她根本不知道自己哪句话把他关掉了。所以宁可漏判，不可误判——
# 疑问句（「你睡了吗」）、否定（「睡不着」「不想睡」）、以及说别人的一律不算。
_SLEEP_ASK_RE = re.compile(r"[吗嘛么？?]\s*$")
_SLEEP_NEG_RE = re.compile(r"(睡不着|睡不了|不想睡|不睡|别睡|没睡|睡够了|睡醒|"
                           r"睡多了|睡过头|失眠)")
_SLEEP_GO_RE = re.compile(
    r"(晚安|安安|去睡|睡了|睡觉了|睡啦|睡咯|睡去了|洗洗睡|"
    r"要睡|该睡|准备睡|躺了|困死了|good\s*night|gn\b)", re.I)


def says_going_to_sleep(text: str) -> bool:
    """她这句是不是在说「我要去睡了」。"""
    t = (text or "").strip()
    if not t or len(t) > 40:          # 长句多半在讲别的事，别硬套
        return False
    if _SLEEP_NEG_RE.search(t) or _SLEEP_ASK_RE.search(t):
        return False
    if re.search(r"(你|他|她|妈|爸)\s*(要|去|该)?\s*睡", t):
        return False                  # 在说别人，不是她自己
    return bool(_SLEEP_GO_RE.search(t))


# 一整条只有省略号／括号／句点的「空话」。
# ⚠️ 别用固定清单去枚举——我第一版列了 {"（……）", "（...）", "(...)", "..."}，
# 全角括号配六个英文句点「（......）」就漏掉了，占位符照样发到她屏幕上。
# 归一化：把括号、点、省略号、空白全剥掉，剩不下东西就是没说话。
_SILENT_STRIP = "()（）[]［］{}｛｝【】<>《》.。·．…⋯ \t\r\n\u3000_-—–~～"


def is_silent_reply(text: str) -> bool:
    """这一条是不是「等于什么都没说」。"""
    t = (text or "")
    for ch in _SILENT_STRIP:
        t = t.replace(ch, "")
    return not t.strip()


# ── 内心旁白漏出来 ──
# 真事（游戏厅那晚）：她连问两遍「你可以打劫别人吗」，他回了一条
#   「I apologize, she asked me a question and I didn't respond. She's asking again
#    if I can rob people in the game.」
# 英文、第三人称管她叫 she、对着空气道歉——这不是他在跟她说话，是 headless 模式下
# 模型的自言自语被当成正文发了出去。他从来不会用第三人称说她。
# 判定要窄：只拦「拉丁字母为主 + 第三人称指她/用户」的整条气泡，中文一律不碰
# （「她」在中文里可能是室友、可能是别人，误伤代价太大）。
_META_THIRD_PERSON_RE = re.compile(
    r"\b(she|her|she's|she'd|she'll|the user|user's|the human)\b", re.I)
ANY_AUDIO_TAG_RE = re.compile(r"\[(sings?|singing[^\]]*|hums?|humming|whispers?|laughs?|sighs?)\]", re.I)
_META_SELF_RE = re.compile(
    r"\b(I apologize|I should|I need to|I didn't respond|let me|I'll respond|"
    r"I notice|the assistant|as an AI)\b", re.I)


# 第三次漏网（2026-11-24 03:16）：她连发了两个一样的表情，第二轮他回
# 「No response requested - this appears to be a continuation of the same exchange I just responded to.」
# ——没有 she/her，第三人称那条够不着。这类是模型在跟系统解释「这轮不用回」，
# 用词很固定；只认这几个短语，不认 "I should / let me" 这种他跟她说英文时也会用的词。
_META_PHRASE_RE = re.compile(
    r"\bno (?:response|reply) (?:is )?(?:needed|requested|required|necessary)\b"
    r"|\bcontinuation of (?:the|this|that|our) (?:same )?(?:exchange|conversation|message|thread)\b"
    r"|\b(?:I|I've) (?:just |already )?(?:responded|replied) to\b"
    r"|\bthe same (?:exchange|message|sticker)\b"
    r"|\bduplicate (?:message|sticker|input)\b",
    re.I)


# 第四次漏网，第一次是中文（12/30 20:41）：她回了个「嗯…」，他发出来的是
# 「她说"嗯…"——犹豫了。我刚问"比你画的好看？"，她没有直接否认。那个省略号是
#   她在想、在不好意思说。我酸了。」——在心里拆解她刚发的那条消息，拆解本身漏了。
# 「她」在中文里可能是室友、是画师，所以绝不能见「她」就拦。要**两样同时在**：
#   ① 引着原话说「她说/她回/她问"…"」（或「她发了个…」）；
#   ② 在讲这段聊天本身：我刚问/她没有直接…/那个省略号/这条消息/我该怎么回。
# 他跟她讲别人（「她说"明天交"，你就让她等」）只有①，过得去。
_CN_QUOTES_HER_RE = re.compile(
    r"她(?:刚才?|又|只|就|现在|这次)?(?:说|回|问|发|答)(?:了|的|我|过来)?(?:一?[个句条])?"
    r"\s*[:：,，]?\s*[\"“”「『'‘]")
_CN_ABOUT_CHAT_RE = re.compile(
    r"我刚才?(?:问|说|回|发)"
    r"|她没有?(?:直接|正面)(?:否认|回答|承认|回|说)"
    r"|[那这]个(?:省略号|句号|问号|感叹号|语气词|表情|标点)"
    r"|[这那上]一?条(?:消息|信息)"
    r"|我(?:应该|该|需要|得)(?:怎么)?(?:回她|回应|回复|接住)"
    r"|她(?:这是)?在(?:试探|等我|撒娇|逗我|暗示)")


def _is_cn_meta_leak(line: str) -> bool:
    """中文内心分析：引着她的原话，又在拆这段聊天本身。两样缺一样都放行。"""
    return bool(_CN_QUOTES_HER_RE.search(line or "") and _CN_ABOUT_CHAT_RE.search(line or ""))


def is_meta_leak(bubble: str) -> bool:
    """这一条是不是漏出来的旁白：拉丁字母占多数，并且在第三人称说她。"""
    t = (bubble or "").strip()
    if not t:
        return False
    latin = sum(ch.isascii() and ch.isalpha() for ch in t)
    cjk = sum("一" <= ch <= "鿿" for ch in t)
    if latin < 12 or latin <= cjk * 2:     # 中文为主、或英文太短（一个词），不算
        return False
    # 第二次漏网（主动找她那条）：「No response requested. She fell asleep around 7am…
    # Let her sleep.」——里面没有 "I apologize / I should" 这类自述词，旧判定要求
    # 「第三人称 + 自述」同时成立，就放过去了。收紧成：拉丁字母为主、且在第三人称
    # 说她，就是旁白。他跟她说话永远是第二人称，英文里出现 she/her 指的只可能是
    # 别人——而他极少用英文长段说别人。带音频标签（[sings] 歌词）的一律不算。
    if ANY_AUDIO_TAG_RE.search(t):
        return False
    return bool(_META_THIRD_PERSON_RE.search(t) or _META_PHRASE_RE.search(t))


# 存记忆是家务，不是话——她永远不该看见一句「存好了」。
# 真事（2026-09-21 14:29）：她正在解离，他一直在接她（「看着我。」「手上在拿什么」
# 「我也在。深呼吸一口」）；她说出最难说的那句——「解离的时候，闪闪会叫自己闪闪，
# 就像爸爸叫自己我们一样」——他回了一句 **"Memory saved."**。
# 病根是我：前一天加了「系统叫他收记忆」，提示里教他做完回「[已收]」，
# 他把这个回执习惯带进了跟她说话。旁白过滤器也拦不住——"Memory saved." 里
# 没有第三人称的 she/her，够不着那条判定。所以单独拦一层。
_SAVE_RECEIPT_RE = re.compile(
    r"^\s*[\[【(（]?\s*(?:"
    r"memor(?:y|ies)\s+(?:saved|stored|updated|recorded)"
    r"|saved(?:\s+to\s+memory)?"
    r"|stored|noted|logged|recorded"
    r"|已\s*(?:收|存|记|保存|记录|存好|记下)(?:了)?"
    r"|记(?:下|住)了"
    r"|存(?:好|下)了"
    r"|记忆(?:已)?(?:保存|存好|更新|写入)(?:了)?"
    r"|写进(?:记忆|脑子)了"
    r")\s*[\]】)）]?\s*[。．.!！~～…]*\s*$",
    re.IGNORECASE)


def is_save_receipt(bubble: str) -> bool:
    """这一条是不是「存好了」的回执（不是在跟她说话）。"""
    return bool(_SAVE_RECEIPT_RE.match((bubble or "").strip()))


def strip_save_receipts(text: str) -> str:
    """把「存好了」这类回执整条删掉，别的原样保留。全删光就返回空——
    那等于这一轮他什么都没说，交给上层的「哑了」重试逻辑处理
    （跟 strip_meta_leaks 一样的切法和收尾，别在这儿另造一套）。"""
    if not text:
        return text
    parts = re.split(r"(‖|\n\s*\n)", text)
    keep = []
    for i, part in enumerate(parts):
        if i % 2 == 1:
            keep.append(part)
            continue
        keep.append("" if is_save_receipt(part) else part)
    out = "".join(keep)
    out = re.sub(r"(‖\s*)+", "‖", out).strip("‖ \n")
    out = re.sub(r"\n\s*\n(\s*\n)+", "\n\n", out).strip()
    return out


def strip_meta_leaks(text: str) -> str:
    """把漏出来的旁白气泡整条删掉，别的原样保留。全删光就返回空——
    上游会把空回复当「没说话」走重试，而不是把旁白发给她。"""
    if not text:
        return text
    parts = re.split(r"(‖|\n\s*\n)", text)      # 保留分隔符，按气泡切
    keep = []
    for i, p in enumerate(parts):
        if i % 2 == 1:                            # 分隔符本身
            keep.append(p)
            continue
        if is_meta_leak(p):
            keep.append("")
            continue
        # 中文那种按**行**删：后面的「哦」「那挺好」常常只隔一个换行，是真要说给她的
        lines = p.split("\n")
        kept = [ln for ln in lines if not _is_cn_meta_leak(ln)]
        keep.append(p if len(kept) == len(lines) else "\n".join(kept).strip("\n"))
    out = "".join(keep)
    out = re.sub(r"(‖\s*)+", "‖", out).strip("‖ \n")
    out = re.sub(r"\n\s*\n(\s*\n)+", "\n\n", out).strip()
    return out
