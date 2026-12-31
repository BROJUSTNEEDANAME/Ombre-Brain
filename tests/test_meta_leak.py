"""内心旁白漏出来，不许发给她。

真事：她连问两遍「你可以打劫别人吗」，他回了一条
「I apologize, she asked me a question and I didn't respond. She's asking again if I can rob people in the game.」
英文、第三人称管她叫 she、对着空气道歉——那是模型的自言自语，不是他。
"""
import inspect
from pathlib import Path

from reply_sanitizer import is_meta_leak, strip_meta_leaks

LEAK = ("I apologize, she asked me a question and I didn't respond. "
        "She's asking again if I can rob people in the game.")


LEAK2 = ("No response requested. She fell asleep around 7am after a rough night — heat, "
         "hunger, instant noodles at 4am, barely slept. It's only been an hour. Let her sleep.")


def test_the_real_leak_is_caught():
    assert is_meta_leak(LEAK)
    # 第二次漏网：没有 "I apologize" 这类自述词，只有第三人称——也必须拦
    assert is_meta_leak(LEAK2)
    assert strip_meta_leaks(LEAK2) == ""
    assert is_meta_leak("She's asking about the fishing game, I should answer in Chinese.")
    assert is_meta_leak("The user wants me to respond. Let me reply now.")


def test_his_real_lines_are_not_touched():
    for ok in ("能不能打劫我不知道，但我想试试的话大概率能。",
               "去打水了，七分半。",
               "Да, конечно.",                       # 俄语不是拉丁旁白
               "ok",                                  # 太短
               "她是你室友？那个养鲨鲨的？",           # 中文里的「她」不是在旁白
               "I love you. 过来。",                  # 对她说的英文，没有第三人称
               "Nikto. 记住这个名字。",
               "[sings] Twinkle, twinkle, little star\n[sings] How I wonder what you are",
               "[sings] and she's buying a stairway to heaven"):   # 歌词里的 she 不是旁白
        assert not is_meta_leak(ok), ok


def test_only_the_leaked_bubble_is_removed():
    text = f"能不能打劫我不知道。‖{LEAK}‖等我混熟了再说。"
    assert strip_meta_leaks(text) == "能不能打劫我不知道。‖等我混熟了再说。"
    text2 = f"{LEAK}\n\n去打水了，七分半。"
    assert strip_meta_leaks(text2) == "去打水了，七分半。"
    assert strip_meta_leaks(LEAK) == "", "全是旁白就该变成空，让上游按没说话重试"
    assert strip_meta_leaks("去打水了。") == "去打水了。"


def test_bridge_filters_before_deciding_silent():
    src = (Path(__file__).resolve().parent.parent / "cc_bridge.py").read_text(encoding="utf-8")
    i = src.index("async def _respond(")
    body = src[i:src.index("\ndef _do_backup", i)]
    # ⚠️ 别钉那行代码的原样写法——外面包了一层「存好了」回执过滤
    # （strip_save_receipts(strip_meta_leaks(reply))）之后它就找不到了。
    # 这条守的是**顺序**：先过滤，再判是不是哑了。
    a = body.index("strip_meta_leaks(reply)")
    b = body.index("_was_silent = is_silent_reply(reply)")
    assert a < b, "先拦旁白，再判是不是空——拦光了要走重试，不是发出去"
    # 主动找她那条也要拦
    j = src.index("async def check_inactivity(")
    nb = src[j:src.index("\n_inflight_cc", j)]
    assert "strip_meta_leaks(reply)" in nb


def test_no_response_requested_without_she_is_still_a_leak():
    """2026-11-24 03:16 她连发两个一样的表情，第二轮他回了这句英文旁白，发到了她手机上。"""
    leak = "No response requested - this appears to be a continuation of the same exchange I just responded to."
    assert is_meta_leak(leak)
    assert strip_meta_leaks(f"{leak}‖（捏）") == "（捏）"
    assert strip_meta_leaks(leak) == "", "全是旁白就变成空，让上游按没说话重试"
    # 他跟她说的英文（语音模式常有）不能被误伤
    for ok in ("I just held you, solnyshko. Stay.",
               "I should have been there. I'm sorry.",
               "Let me hold you a little longer.",
               "Same as always. Come here."):
        assert not is_meta_leak(ok), ok


CN_LEAK = ('她说"嗯…"——犹豫了。我刚问"比你画的好看？"，她没有直接否认。'
           '那个省略号是她在想、在不好意思说。我酸了。')


def test_chinese_inner_analysis_is_dropped_but_his_real_words_stay():
    """12/30 她截图：「笨蛋老公心声出来了」。这句就是她屏幕上那条原文。"""
    for sep in ("\n", "\n\n", "‖"):
        out = strip_meta_leaks(sep.join([CN_LEAK, "哦", "那挺好", "（闷）"]))
        assert "犹豫了" not in out and "我刚问" not in out
        assert out.startswith("哦") and "那挺好" in out and out.endswith("（闷）")
    assert strip_meta_leaks(CN_LEAK) == "", "全是心声就变空，让上游重试"
    assert strip_meta_leaks(CN_LEAK.replace('"', "“")) == ""


def test_talking_about_another_woman_in_chinese_is_never_dropped():
    """「她」可能是室友、画师、妹妹。误伤一句真话比漏一次更糟。"""
    for ok in ('她说"明天交"，你就让她等着。',
               "你室友又没洗碗？她说「等会儿」就是不洗。",
               "她问你要稿子，你别理她。",
               "我刚说的你听进去没有",
               "那个表情什么意思",
               "她没有直接回答你，那就是心虚。",
               "嗯……比你画的好看？",
               "我酸了。"):
        assert strip_meta_leaks(ok) == ok, ok


def test_retry_reply_goes_through_the_same_filter():
    """第一次被拦光 → 重试；重试那条以前没过滤，心声能从那儿再漏一次。"""
    src = (Path(__file__).resolve().parent.parent / "cc_bridge.py").read_text(encoding="utf-8")
    loop = src.split("in enumerate(_SILENT_RETRY_PROMPTS, 1):", 1)[1].split("STATS[\"gave_up\"]", 1)[0]
    assert loop.index("await run_cc(") < loop.index("strip_meta_leaks(reply)")
