# -*- coding: utf-8 -*-
"""
猎奇解说视频流水线(全自动成品竖屏视频, 动态画面版v2)
流程: 抓国外猎奇新闻RSS(CBS猎奇频道/Futurism/LiveScience/NYPost) ->
     AI写成抖音悬疑解说词(标题+10-14句短句+6个动态镜头描述) ->
     edge-tts配音 -> 每个镜头一段画面:
       优先智谱CogVideoX-Flash(免费)生成会动的视频段(竖屏, 最长10秒),
       生成失败自动退回智谱CogView静态图+镜头运动兜底, 再不行深色底图 ->
     竖屏1080x1920逐段拼接 -> 烧录大字幕 -> 合成成品mp4

运行: python weird_video.py          (猎奇解说: 出一支就退出)
     python weird_video.py --news    (新闻大事件讲解: 双主播对话+原因拆解)
     python weird_video.py --loop    (循环, 每2小时自动出一支)
     两个模式可叠加: python weird_video.py --news --loop
依赖: pip install requests feedparser beautifulsoup4 edge-tts imageio-ffmpeg pillow
AI密钥: 自动读同目录 news_config.json 里的 ai_api_key(智谱) / ms_api_key(魔搭) / sf_api_key(硅基流动)
成品保存在: D:/视频简报/猎奇视频/日期/猎奇_xxx.mp4 (附解说稿.txt)
"""

import argparse
import asyncio
import hashlib
import json
import random
import re
import subprocess
import sys
import time
import traceback
from datetime import date
from pathlib import Path

import requests
import feedparser
from bs4 import BeautifulSoup

BS = chr(92)   # 反斜杠字符统一用它拼, 避免文件里出现字面反斜杠

# --------------------------------------------------------------------------
# 配置
# --------------------------------------------------------------------------
BASE = Path(__file__).resolve().parent
CFG_PATH = BASE / "news_config.json"
SEEN_PATH = BASE / "weird_seen.json"
OUT_ROOT = Path("D:/视频简报/猎奇视频")
VOICE = "zh-CN-YunxiNeural"
VOICE_A = "zh-CN-YunxiNeural"      # 男主播
VOICE_B = "zh-CN-XiaoxiaoNeural"   # 女主播
VOICE_N = "zh-CN-YunjianNeural"    # 旁白拆解(独立音色, 浑厚纪录片解说感; 必须和主播音色不同, 分屏靠音色区分说话人)
VOICES = {"A": VOICE_A, "B": VOICE_B}
# 语 气 冲 击 感: 语速加快+音调略抬, edge-tts听起来会像主播带情绪在讲, 而不是念稿
TTS_RATE = "+12%"     # 语速(+12%快一点, 像解说节奏, 太快可改成+6%)
TTS_PITCH = "+6Hz"    # 音调略抬高, 提气
TTS_VOLUME = "+4%"    # 音量略大
OUT_NEWS_ROOT = Path("D:/视频简报/新闻解说")
W, H, FPS = 1080, 1920, 25
N_SHOTS = 18          # 一支视频用几个镜头(多镜头快切才像抖音讲解, 每个镜头先出静图兜底, 再尝试AI视频段)
VERSION_TAG = "快切v2(14-18镜头/单镜头最长9秒/新闻人物三道拦截/物料不重样)"   # 启动横幅会打印, 一眼确认跑的是新代码
CV_MODEL = "cogvideox-flash"   # 智谱免费视频生成模型(和CogView同一个key)
MIN_TEXT = 300        # 原文正文少于这个字数就换下一篇
FRESH_HOURS = 36      # 只抓最近36小时的猎奇新闻
LOOP_MINUTES = 120

BROWSER_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

# 关键词过滤器: None=纯猎奇源不过滤; 列表=标题命中任意一个词才算猎奇
FEEDS = [
    ("CBS猎奇", "https://www.cbsnews.com/latest/rss/strange", None),
    ("Futurism", "https://futurism.com/feed", None),
    ("LiveScience", "https://www.livescience.com/feeds.xml",
     ["mystery", "mysterious", "ancient", "unsolved", "baffled", "archaeolog",
      "curse", "ghost", "alien", "ufo", "cryptid", "weird", "strange",
      "secret", "hidden", "lost", "discovery", "legend"]),
    ("NYPost", "https://nypost.com/feed/",
     ["alien", "ufo", "mystery", "mysterious", "bizarre", "strange", "weird",
      "creepy", "unsolved", "bigfoot", "ghost", "cryptid", "paranormal",
      "unexplained", "haunted", "curse", "sighting", "baffl", "wild video",
      "stranded", "missing"]),
]

# 标题里出现这些词的新闻直接不要(涉政涉军风险话题)
SKIP_WORDS = ["election", "president", "trump", "biden", "putin", "war",
              "military", "missile", "police shoot", "killed", "dead",
              "shooting", "attack", "gaza", "israel", "ukraine"]

# ---- 新闻大事件讲解模式(--news)的选题源: 复用文章流水线验证过国内能连的源 ----
NEWS_FEEDS = [
    ("CNBC财经", "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100003114"),
    ("BBC世界", "https://feeds.bbci.co.uk/news/world/rss.xml"),
    ("AlJazeera", "https://www.aljazeera.com/xml/rss/all.xml"),
    ("NPR世界", "https://feeds.npr.org/1004/rss.xml"),
    ("DW世界", "https://rss.dw.com/rdf/rss-en-world"),
]
NEWS_FRESH_HOURS = 20
NEWS_SKIP = ["horoscope", "quiz", "recipe", "obituary", " crossword", "puzzle"]
# 热度词: 命中越多越优先做(大跌/暴涨/创纪录/紧急/警告/大规模这类有冲击力的)
HEAT_WORDS = ["crash", "plunge", "plummet", "slump", "rout", "collapse", "surge",
              "soar", "spike", "jump", "record", "historic", "biggest", "largest",
              "first time", "emergency", "ban", "billion", "trillion", "million",
              "warns", "crisis", "outage", "earthquake", "hurricane", "typhoon",
              "wildfire", "flood", "strike", "protest", "stimulus", "rate cut",
              "rate hike", "inflation", "bitcoin", "crypto", "opec", "oil price",
              "gold", "breaking", "massive", "shut down", "recall", "shortage"]


def heat_score(title):
    s = str(title).lower()
    return sum(2 for w in HEAT_WORDS if w in s)


def collect_news_items():
    now_ts = int(time.time())
    import calendar
    out = []
    for name, url in NEWS_FEEDS:
        try:
            d = feedparser.parse(url)
            n = 0
            for e in d.entries:
                link = getattr(e, "link", None)
                title = (getattr(e, "title", "") or "").strip()
                if not link or not title:
                    continue
                low = title.lower()
                if any(w in low for w in NEWS_SKIP):
                    continue
                ts = 0
                for attr in ("published_parsed", "updated_parsed"):
                    st = getattr(e, attr, None)
                    if st:
                        ts = calendar.timegm(st)
                        break
                if ts and now_ts - ts > NEWS_FRESH_HOURS * 3600 + 900:
                    continue
                out.append({"title": title, "link": link, "ts": ts,
                            "src": name, "heat": heat_score(title)})
                n += 1
            log("[源] " + name + ": 抓到 " + str(n) + " 条新闻")
        except Exception as e:
            log("[源] " + name + " 抓取失败: " + str(e)[:80])
    return out

VID_SYSTEM = (
    "你是抖音百万播放的悬疑解说号主播, 专门讲国外猎奇新闻(外星人/未解之谜/离奇事件)。"
    "给你一篇外文新闻原文素材, 把它写成一条60-90秒的悬疑解说短视频文案。"
    "语气铁律(最高优先级): 这是配音稿, 念出来必须有冲击感, 绝对不许平稳叙述腔。 "
    "每一句都要短促有力, 大量使用反问(不是吗/对吧/你敢信)和惊叹句, 关键转折用'但是/结果/没想到/更离谱的是'开头; "
    "开场第一句必须像炸雷, 直接把最猛的事实砸出来; 句子像钉子一样一句一个信息点, 拒绝任何铺垫和绕弯。"
    "铁律: 只用素材里的事实, 素材没有的不编造; 不确定的说法用'据说/目击者称/有研究者认为'弱化; "
    "不许出现'震惊/惊呆/速看'等夸张词; 涉政治军事的话一律不写。"
)

VID_USER_TMPL = """
新闻标题: {title}

正文素材:
{body}

请严格输出JSON(不要多余文字), 格式:
{{
  "title": "视频标题, 20-30个字, 悬念钩子风, 不用震惊体, 不带序号",
  "lines": ["解说短句", "解说短句", "(一共写10-14句, 每句不超过28个字, 第一句必须是钩子开场, 最后一句是给观众的互动提问)"],
  "shots": ["特写实拍镜头描述", "特写实拍镜头描述", "(一共写8-10个, 每个不超过40个字的中文镜头描述, 仿照新闻纪录片实拍: 手指特写敲击键盘/手指点着报纸标题/交易大屏红绿数字闪烁特写/鈔票微距/深夜城市大屏, 每个镜头要有清晰主体+强烈光影, 东西在动或镜头在推拉移动, 画面里绝不出现任何文字字母数字)"]
}}

要求: lines里的短句连起来念就是完整解说词, 要有起承转合: 钩子开场 -> 事件经过 -> 细节展开 -> 转折悬念 -> 留给观众的互动提问。
shots是拍视频用的分镜头, 要跟解说内容对得上且按解说顺序排, 每个镜头2-4句解说换一个画面(快切节奏), 特写优先: 讲到数字就写大屏特写, 讲到人就写手部/背影特写, 讲到钱就写鈔票硬币微距, 每个镜头都要有动感(东西在动/镜头在动)。
"""


# ---- 新闻大事件讲解模式(--news)专用提示词: 双主播对话开场 + 旁白拆解 ----
NEWS_SYSTEM = (
    "你是抖音百万播放级新闻解读号的主播团队写手, 擅长把刚发生的国内外大事件讲成让人一秒都不想划走的解说视频。"
    "你会收到一篇英文新闻原文素材, 把它写成一条90-150秒的新闻大事件解说视频口播稿。"
    "最高铁律: 这是配音频稿, 念出来必须顺嘴带劲, 绝不许新闻联播式平稳腔, 也绝不许翻译腔。"
    "写完自己默读一遍, 读着拗口或绕的句子删掉重写; 据称/据悉/值得注意的是/与此同时这类书面词一律禁用。"
    "黄金3秒: 第一句必须直接把素材里最炸的事实或数字砸出来, 再挂上悬念, "
    "禁止大家好/近日/就在昨天这类废话开场; "
    "钩子链: 每隔3-4句埋一个新悬念或追问拖住观众(但真正让人后背发凉的是.../事情远没有这么简单/更狠的还在后面), "
    "一个悬念接一个悬念, 直到结尾才全部揭开; "
    "语气: 句子短促, 多用你直接跟观众说话, 反问和惊叹交替; 数字念得掷地有声, 关键数字单独成句砸出来; "
    "转折用但是/结果/没想到/更劲爆的是; 层层递进用表面看是...其实真正的原因是...。"
    "拆解是整支视频的灵魂, 观众就是冲着看懂了来的: 原因分析必须分层递进——"
    "表面原因(直接触发的事) -> 深层原因(背后积累的矛盾/资金/政策) -> 谁在博弈、谁受益谁吃亏, "
    "每一层都用大白话讲透, 让观众有哦原来如此的感觉; "
    "落点永远要回到普通观众关心的东西上: 钱包/物价/工作/生活/安全。"
    "铁律: 只用素材里的事实, 素材没有的不编造; 数字必须来自素材; "
    "别人的观点要带据报道/分析认为/专家表示这类归属; "
    "全程禁止任何投资建议(不许说应该买入/卖出/抄底/赶紧抛); 涉军事冲突只陈述事实不站队不猜测。"
)

NEWS_USER_TMPL = """
新闻标题: {title}

正文素材:
{body}

请严格输出JSON(不要多余文字), 格式:
{{
  "title": "视频标题, 22-32个字, 悬念钩子风, 不用震惊体, 不带序号",
  "lines": [
    {{"s": "A", "t": "男主播钩子开场, 直接抛出素材里最炸的一个事实或数字"}},
    {{"s": "B", "t": "女主播接话, 补上关键的时间地点或第二个硬细节"}},
    {{"s": "A", "t": "男主播追问式悬念, 引出后面拆解"}},
    {{"s": "旁白", "t": "从这里开始进入正片拆解"}}
  ],
  "shots": ["特写实拍镜头描述", "特写实拍镜头描述", "(一共写14-18个, 每个不超过40个字的中文镜头描述, 仿照新闻纪录片实拍: 手指特写点屏幕/交易大屏红绿数字闪烁/鈔票硬币微距/人群背影/深夜城市大屏, 按解说顺序排, 每个镜头有清晰主体+强烈光影, 东西在动或镜头在推拉, 禁止一片漆黑, 画面里绝不出现文字字母数字)"]
}}

shots也是重点: 每1-2句解说就换一个画面, 一个画面绝不停留超过8秒(快切节奏像抖音新闻讲解), 特写优先——讲到数字写交易大屏红绿数字特写, 讲到事件写手部/人群/城市夜景特写, 禁止写大而空的远景。
lines要求(最重要):
- 一共写16-24句, 每句t不超过30个字;
- 开头A和B对话4-6句, 像两个主播搭档炸场搭话: A第一句就是黄金3秒勾子(最炸的事实/数字+悬念), B接上补关键细节, A再抛反问追问, B给出劲爆答案; 把'发生了什么'用最猛的数字和事实砸出来, 对话要像真人接话不许客套;
- 对话之后全部用"旁白"(s填旁白)详细拆解: 事件经过 -> 为什么会发生(原因拆解是重头戏, 至少6句, 分层递进: 直接原因是什么 -> 深层原因是什么 -> 背后谁受益谁吃亏, 用'第一...第二...第三...'或'表面看是...但真正的原因是...'展开) -> 影响到谁 -> 后续应该盯什么;
- 最后一句旁白向观众提问互动;
- 所有数字/人名/机构名必须来自素材, 素材没有的推测一律用'分析认为/据说'弱化;
- 全稿默读一遍, 念着要顺嘴好听: 短句为主, 一句话只说一件事, 拗口就重写;
- 结尾两句: 倒数第二句预告后续('这事后续肯定还有变化, 点个关注盯住'), 最后一句向观众提问互动。
"""


def log(msg):
    print(time.strftime("[%H:%M:%S] ") + str(msg))


def load_json(path, default):
    if Path(path).exists():
        try:
            return json.loads(Path(path).read_text(encoding="utf-8"))
        except Exception:
            pass
    return default


def save_json(path, data):
    Path(path).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def seen_key(link):
    return hashlib.md5(str(link).strip().encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------
# 抓取
# --------------------------------------------------------------------------
def collect_items():
    now_ts = int(time.time())
    out = []
    for name, url, words in FEEDS:
        try:
            d = feedparser.parse(url)
            n = 0
            for e in d.entries:
                link = getattr(e, "link", None)
                title = (getattr(e, "title", "") or "").strip()
                if not link or not title:
                    continue
                low = title.lower()
                if any(w in low for w in SKIP_WORDS):
                    continue
                if words and not any(w in low for w in words):
                    continue
                ts = 0
                for attr in ("published_parsed", "updated_parsed"):
                    st = getattr(e, attr, None)
                    if st:
                        import calendar
                        ts = calendar.timegm(st)
                        break
                if ts and now_ts - ts > FRESH_HOURS * 3600 + 900:
                    continue
                out.append({"title": title, "link": link, "ts": ts, "src": name})
                n += 1
            log("[源] " + name + ": 抓到 " + str(n) + " 条合格猎奇新闻")
        except Exception as e:
            log("[源] " + name + " 抓取失败: " + str(e)[:80])
    return out


def fetch_article(url):
    """抓原文正文 + 页面里的候选配图(兜底用) + 页面里的事件视频直链(真实现场画面)"""
    r = requests.get(url, headers=BROWSER_HEADERS, timeout=30)
    if r.status_code != 200:
        raise RuntimeError("原文页 HTTP " + str(r.status_code))
    soup = BeautifulSoup(r.text, "html.parser")
    for t in soup(["script", "style", "nav", "header", "footer", "aside", "form"]):
        t.decompose()
    ps = [p.get_text(" ", strip=True) for p in soup.find_all("p")]
    txt = chr(10).join(p for p in ps if len(p) > 20)
    imgs = []
    for m in soup.find_all("meta", attrs={"property": "og:image"}):
        if m.get("content"):
            imgs.append(m.get("content"))
    for img in soup.find_all("img"):
        u = img.get("src") or img.get("data-src")
        if u and u.startswith("http") and u.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
            imgs.append(u)
    # 事件视频四路找: mp4直链 / m3u8流 / Brightcove播放器(AlJazeera等大站都用) / 内嵌YouTube
    # 关键线索大多藏在script/JSON-LD里, 所以直接在原始HTML上正则, 不受上面decompose影响
    raw = r.text
    vids = []
    for m in soup.find_all("meta", attrs={"property": ["og:video:secure_url", "og:video:url", "og:video"]}):
        if m.get("content"):
            vids.append(m.get("content"))
    for v in soup.find_all("video"):
        if v.get("src"):
            vids.append(v.get("src"))
        for s in v.find_all("source"):
            if s.get("src"):
                vids.append(s.get("src"))
    vids += re.findall(r'https?://[^"<> ]+[.]mp4[^"<> ]*', raw)
    vids += re.findall(r'https?://[^"<> ]+[.]m3u8[^"<> ]*', raw)
    vids += re.findall(r'https?://players[.]brightcove[.]net/[^"<> ]+videoId=[0-9]+', raw)
    vids += ["https://www.youtube.com/watch?v=" + y
             for y in re.findall(r'youtube[.]com/embed/([A-Za-z0-9_-]{6,20})', raw)]
    out_v = []
    for u in vids:
        if not u:
            continue
        if u.startswith("//"):
            u = "https:" + u
        if not u.startswith("http"):
            continue
        # JSON里转义的斜杠和&符号还原, 否则下载会404
        u = u.replace(chr(92) + "/", "/").replace(chr(92) + "u0026", "&")
        if u not in out_v:
            out_v.append(u)
    # mp4/m3u8直链优先, 播放器链接殿后; 最多4条
    out_v.sort(key=lambda x: 0 if (".mp4" in x.lower() or ".m3u8" in x.lower()) else 1)
    return txt, imgs[:6], out_v[:4]


# --------------------------------------------------------------------------
# AI 调用(读 news_config.json 的密钥, 多家接力)
# --------------------------------------------------------------------------
def build_models(cfg):
    models = []
    if (cfg.get("ai_api_key") or "").strip():
        models.append(("zhipu", "glm-4.7-flash", cfg["ai_api_key"]))
        models.append(("zhipu", "glm-4.5-flash", cfg["ai_api_key"]))
    if (cfg.get("ms_api_key") or "").strip():
        models.append(("ms", "ZhipuAI/GLM-5.2", cfg["ms_api_key"]))
        models.append(("ms", "Qwen/Qwen3.5-27B", cfg["ms_api_key"]))
    if (cfg.get("sf_api_key") or "").strip():
        models.append(("sf", "deepseek-ai/DeepSeek-V3", cfg["sf_api_key"]))
    return models


BUSY_PAT = re.compile("1305|访问量过大|busy|exhausted|overloaded", re.I)


def call_ai(cfg, messages, temperature=0.6, max_tokens=4000):
    models = build_models(cfg)
    if not models:
        raise RuntimeError("news_config.json 里没有可用的AI密钥(需要 ai_api_key 或 ms_api_key)")
    for prov, model, key in models + models:
        try:
            if prov == "ms":
                r = requests.post(
                    "https://api-inference.modelscope.cn/v1/chat/completions",
                    headers={"Authorization": "Bearer " + key,
                             "Content-Type": "application/json"},
                    json={"model": model, "messages": messages, "enable_thinking": False,
                          "temperature": temperature, "max_tokens": max_tokens},
                    timeout=180)
            elif prov == "sf":
                r = requests.post(
                    "https://api.siliconflow.cn/v1/chat/completions",
                    headers={"Authorization": "Bearer " + key,
                             "Content-Type": "application/json"},
                    json={"model": model, "messages": messages,
                          "temperature": temperature, "max_tokens": max_tokens},
                    timeout=180)
            else:
                r = requests.post(
                    "https://open.bigmodel.cn/api/paas/v4/chat/completions",
                    headers={"Authorization": "Bearer " + key,
                             "Content-Type": "application/json"},
                    json={"model": model, "messages": messages,
                          "temperature": temperature, "max_tokens": max_tokens},
                    timeout=180)
        except requests.exceptions.RequestException:
            log("  [" + model + "] 网络异常, 换下一个模型")
            continue
        if r.status_code == 200:
            try:
                content = r.json()["choices"][0]["message"]["content"]
            except Exception:
                log("  [" + model + "] 返回结构异常, 换下一个")
                continue
            if content and content.strip():
                return content
            continue
        if r.status_code in (429, 503) or BUSY_PAT.search(r.text[:300]):
            log("  [" + model + "] 模型繁忙, 换下一个")
            time.sleep(5)
            continue
        log("  [" + model + "] 不可用(" + str(r.status_code) + "), 换下一个")
    raise RuntimeError("所有AI模型都不可用, 稍后再跑一次")


def _close_brackets(s):
    while s.endswith(BS):
        s = s[:-1]
    stack = []
    in_str = False
    esc = False
    for ch in s:
        if in_str:
            if esc:
                esc = False
            elif ch == BS:
                esc = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch in "{[":
                stack.append(ch)
            elif ch in "}]":
                if stack:
                    stack.pop()
    tail = '"' if in_str else ""
    for c in reversed(stack):
        tail += "}" if c == "{" else "]"
    return s + tail


def parse_json_block(text):
    def _loads(s):
        for c in (s, re.sub("," + BS + "s*([" + BS + "]}])", BS + "1", s)):
            try:
                v = json.loads(c, strict=False)
            except Exception:
                continue
            if isinstance(v, dict):
                return v
        return None

    i = text.find("{")
    if i < 0:
        raise ValueError("AI回复里没有JSON")
    j = text.rfind("}")
    s0 = text[i:j + 1] if j > i else text[i:]
    v = _loads(_close_brackets(s0))
    if v is not None:
        return v
    quotes = [q for q, ch in enumerate(s0) if ch == '"']
    for cut in reversed(quotes[-80:]):
        v = _loads(_close_brackets(s0[:cut]))
        if v is not None:
            return v
    raise ValueError("AI回复JSON无法解析")


# --------------------------------------------------------------------------
# 配图 + AI动态视频段
# --------------------------------------------------------------------------
def ai_image_gen(key, prompt, path, tries=3):
    """智谱CogView-3-Flash(免费)生成一张横版图; 限流/失败自动重试, 全败返回None"""
    if not (key or "").strip():
        return None
    full = (prompt[:1000]
            + ", 写实实拍感, 新闻纪实摄影质感, 特写镜头, 微距细节丰富, 画面主体清晰突出, "
              "强烈光影明暗对比, 电影质感, 深色背景高光主体, "
              "画面里绝对不出现任何文字字母数字或AI字样, 无水印无边框")
    for k in range(tries):
        try:
            r = requests.post(
                "https://open.bigmodel.cn/api/paas/v4/images/generations",
                headers={"Authorization": "Bearer " + key},
                json={"model": "cogview-3-flash", "prompt": full, "size": "1344x768"},
                timeout=120)
            u = (r.json().get("data") or [{}])[0].get("url", "")
            if not u:
                log("   [AI静图] 没返回图(第" + str(k + 1) + "次), 15秒后重试")
                time.sleep(15)
                continue
            ir = requests.get(u, headers={"User-Agent": "Mozilla/5.0"}, timeout=90)
            if len(ir.content) < 5000:
                time.sleep(10)
                continue
            Path(path).write_bytes(ir.content)
            return path
        except Exception:
            time.sleep(15)
    return None


def download_image(url, path):
    try:
        r = requests.get(url, headers=BROWSER_HEADERS, timeout=60)
        if r.status_code == 200 and len(r.content) > 8000:
            ct = (r.headers.get("Content-Type") or "")
            if "image" in ct or url.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
                Path(path).write_bytes(r.content)
                return path
    except Exception:
        pass
    return None


def cogvideo_gen(key, prompt, path):
    """智谱CogVideoX-Flash(免费)生成一段会动的竖屏视频, 成功返回本地文件, 失败返回None
    异步接口: 提交任务 -> 轮询 async-result -> 下载mp4"""
    if not (key or "").strip():
        return None
    try:
        task_id = ""
        for k in range(3):
            r = requests.post(
                "https://open.bigmodel.cn/api/paas/v4/videos/generations",
                headers={"Authorization": "Bearer " + key},
                json={"model": CV_MODEL,
                      "prompt": prompt[:800],
                      "quality": "quality",
                      "with_audio": False,
                      "size": "1080x1920",
                      "fps": 30,
                      "duration": 10},
                timeout=60)
            data = r.json()
            task_id = data.get("id") or ""
            if task_id:
                break
            log("   [AI视频] 提交受限(第" + str(k + 1) + "次), 30秒后重试: " + r.text[:80])
            time.sleep(30)
        if not task_id:
            return None
        for _ in range(60):
            time.sleep(10)
            q = requests.get(
                "https://open.bigmodel.cn/api/paas/v4/async-result/" + task_id,
                headers={"Authorization": "Bearer " + key}, timeout=60)
            qd = q.json()
            st = str(qd.get("task_status") or "")
            if st == "SUCCESS":
                vr = qd.get("video_result") or []
                u = (vr[0].get("url") if vr else "") or ""
                if not u:
                    return None
                cr = requests.get(u, timeout=180)
                if len(cr.content) < 50000:
                    return None
                Path(path).write_bytes(cr.content)
                return path
            if st == "FAIL":
                log("   [AI视频] 该镜头生成失败, 退回静态画面")
                return None
        log("   [AI视频] 等待超时, 该镜头退回静态画面")
        return None
    except Exception as e:
        log("   [AI视频] 异常, 该镜头退回静态画面: " + str(e)[:70])
        return None


def cogvideo_img2vid(key, prompt, img_path, path):
    """智谱CogVideoX图生视频(免费): 传入一张图让画面动起来; 异步轮询, 失败返回None"""
    if not (key or "").strip():
        return None
    try:
        import base64
        b64 = base64.b64encode(Path(img_path).read_bytes()).decode()
        task_id = ""
        for k in range(3):
            r = requests.post(
                "https://open.bigmodel.cn/api/paas/v4/videos/generations",
                headers={"Authorization": "Bearer " + key},
                json={"model": CV_MODEL,
                      "prompt": prompt[:800],
                      "image_url": "data:image/jpeg;base64," + b64,
                      "quality": "quality",
                      "with_audio": False,
                      "duration": 10},
                timeout=60)
            data = r.json()
            task_id = data.get("id") or ""
            if task_id:
                break
            log("   [主播动态] 提交受限(第" + str(k + 1) + "次), 30秒后重试: " + r.text[:80])
            time.sleep(30)
        if not task_id:
            return None
        for _ in range(60):
            time.sleep(10)
            q = requests.get(
                "https://open.bigmodel.cn/api/paas/v4/async-result/" + task_id,
                headers={"Authorization": "Bearer " + key}, timeout=60)
            qd = q.json()
            st = str(qd.get("task_status") or "")
            if st == "SUCCESS":
                vr = qd.get("video_result") or []
                u = (vr[0].get("url") if vr else "") or ""
                if not u:
                    return None
                cr = requests.get(u, timeout=180)
                if len(cr.content) < 50000:
                    return None
                Path(path).write_bytes(cr.content)
                return path
            if st == "FAIL":
                log("   [主播动态] 生成失败, 退回静态主播图")
                return None
        log("   [主播动态] 等待超时, 退回静态主播图")
        return None
    except Exception as e:
        log("   [主播动态] 异常, 退回静态主播图: " + str(e)[:70])
        return None


ANCHOR_DYN_PROMPT = (
    "电视新闻直播现场, 两位新闻主播正在实时播报新闻: 男主播和女主播轮流开口说话, "
    "有自然的手势动作, 点头, 眼神交流和互相配合的互动, 表情生动专业真实, "
    "新闻演播室灯光稳定, 镜头固定不动, 真人实拍质感")


def ensure_anchor_dyn(cfg):
    """生成(或复用缓存)动态演播室片段: 双主播有手势/互动, 10秒循环用; 失败返回None"""
    adir = BASE / "anchors"
    dyn = adir / "anchor_dyn.mp4"
    if dyn.exists() and dyn.stat().st_size > 100000:
        return dyn
    imgs = ensure_anchors(cfg)
    if not imgs:
        return None
    duo = adir / "duo.jpg"
    log("   [主播动态] 正在用AI让主播动起来(首次约1-3分钟, 之后永久缓存)...")
    got = cogvideo_img2vid(str(cfg.get("ai_api_key") or ""), ANCHOR_DYN_PROMPT, duo, dyn)
    if got and dyn.exists() and dyn.stat().st_size > 100000:
        return dyn
    return None


def fallback_image(path):
    """啥图都没有时的最后兜底: 星空图(深蓝紫渐变+满天星+光晕), 保证不空屏"""
    from PIL import Image, ImageDraw, ImageFilter
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    top = (random.randint(15, 35), random.randint(10, 30), random.randint(45, 80))
    bot = (random.randint(2, 10), random.randint(2, 12), random.randint(18, 40))
    for y in range(H):
        k = y / float(H)
        d.line([(0, y), (W, y)],
               fill=tuple(int(a + (b - a) * k) for a, b in zip(top, bot)))
    # 一团光晕当星云
    glow = Image.new("RGB", (W, H), (0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gx, gy = random.randint(W // 4, 3 * W // 4), random.randint(H // 4, H // 2)
    gr = random.randint(200, 380)
    gc = (random.randint(40, 90), random.randint(30, 70), random.randint(90, 150))
    gd.ellipse([gx - gr, gy - gr, gx + gr, gy + gr], fill=gc)
    glow = glow.filter(ImageFilter.GaussianBlur(120))
    img = Image.blend(img, Image.composite(glow, img, glow.convert("L")), 0.5)
    d = ImageDraw.Draw(img)
    # 满天星
    for _ in range(240):
        x, y = random.randint(0, W - 1), random.randint(0, H - 1)
        s = random.choice([1, 1, 1, 2, 2, 3])
        b = random.randint(140, 255)
        d.ellipse([x, y, x + s, y + s], fill=(b, b, min(255, b + 15)))
    # 一颗带十字光芒的亮星
    bx, by = random.randint(W // 4, 3 * W // 4), random.randint(H // 5, H // 2)
    d.ellipse([bx - 6, by - 6, bx + 6, by + 6], fill=(255, 255, 250))
    d.line([bx - 40, by, bx + 40, by], fill=(220, 220, 255), width=2)
    d.line([bx, by - 40, bx, by + 40], fill=(220, 220, 255), width=2)
    img = img.filter(ImageFilter.GaussianBlur(0.6))
    img.save(str(path))
    return path


def shot_queries(cfg, shots, topic=""):
    """把每个中文镜头描述翻译成素材库可搜的英文实拍搜索词; 每条强制带新闻主题词防无关风景; 没配置/失败返回[]"""
    if not (str(cfg.get("pixabay_api_key") or "").strip()
            or str(cfg.get("pexels_api_key") or "").strip()):
        return []
    try:
        out = call_ai(cfg, [
            {"role": "system", "content":
                "你是视频素材库搜索助手。把每个中文镜头描述变成2-5个"
                "英文单词的实拍素材搜索词(用于Pixabay/Pexels视频库), "
                "搜索词要描述真实世界里会有的实拍画面。"
                "硬规则1: 每条搜索词都必须包含这条新闻主题的英文说法(主题在用户消息第一行给出, "
                "例如主题是比特币就要带bitcoin或cryptocurrency), 保证画面紧扣新闻主题。"
                "硬规则2: 严禁与主题无关的万金油词——city night / urban skyline / nature / "
                "forest / ocean / sky / cows / farm / soil / sunset 一律不准出现; "
                "画面必须和这条新闻说的是同一件事, 想不到贴题的搜索词就输出空字符串。"
                "硬规则3: 禁用有歧义的英文词——mining会搜到真实挖土矿场(加密货币挖矿要用"
                "cryptocurrency coins), apple会搜到水果。"
                "硬规则4: 搜索词必须是场景/物件/环境/动作(如比特币硬币特写、交易图表屏幕、"
                "服务器机房), 严禁人物类词(reporter/journalist/interview/speech/politician/"
                "press conference/anchor/man/woman/person/talking/speaker/crowd face等), "
                "人物讲话镜头会被自动弃用。"
                "只输出JSON, 不要多余文字。"},
            {"role": "user", "content":
                "这条新闻的主题(每条英文搜索词都必须包含它的英文说法): " + str(topic or "未知")
                + chr(10) + "镜头列表:" + chr(10).join(
                    str(i + 1) + ". " + str(s) for i, s in enumerate(shots))
                + chr(10) + chr(10) + "只输出JSON, 格式: {queries: [[镜头1搜索词A, 镜头1搜索词B], [镜头2搜索词A, 镜头2搜索词B], ...]}, "
                "每个镜头给2个不同角度的搜索词(第一个搜不到还有备用), "
                "子数组数量必须和镜头数一致, 主题是比特币时应类似: "
                "[[bitcoin chart crash, cryptocurrency trading screen], "
                "[bitcoin coins closeup, crypto digital wallet]]"},
        ], temperature=0.3, max_tokens=1200)
        data = parse_json_block(out)
        qs = []
        for x in (data.get("queries") or []):
            if isinstance(x, list):
                pair = [str(i).strip() for i in x if str(i).strip()]
                qs.append(pair or [])
            elif str(x).strip():
                qs.append([str(x).strip()])
        return qs[:len(shots)]
    except Exception as e:
        log("   [实拍素材] 搜索词翻译失败, 本轮不用实拍库: " + str(e)[:60])
        return []


def clip_person_heavy(cfg, path):
    """用免费视觉模型glm-4v-flash看一眼片段中间帧: 画面主体是不是人物(讲话/采访/演讲/人脸特写); 是->True"""
    import base64
    key = str(cfg.get("ai_api_key") or "").strip()
    if not key:
        return False
    frame = None
    try:
        import imageio_ffmpeg
        ff = imageio_ffmpeg.get_ffmpeg_exe()
        frame = Path(path).with_suffix(".frame.jpg")
        dur = 0.0
        try:
            pr = subprocess.run([ff, "-hide_banner", "-i", str(path)],
                                capture_output=True, text=True, timeout=60)
            pat = "Duration: (" + BS + "d+):(" + BS + "d+):(" + BS + "d+)"
            m = re.search(pat, pr.stderr or "")
            if m:
                dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))
        except Exception:
            pass
        ss = max(0.5, dur * 0.4)
        subprocess.run([ff, "-y", "-loglevel", "error", "-ss", str(round(ss, 2)),
                        "-i", str(path), "-frames:v", "1", str(frame)],
                       capture_output=True, timeout=90)
        if not frame.exists():
            return False
        b64 = base64.b64encode(frame.read_bytes()).decode()
        r = requests.post(
            str(cfg.get("ai_url") or "https://open.bigmodel.cn/api/paas/v4/chat/completions"),
            headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
            json={"model": "glm-4v-flash", "max_tokens": 10,
                  "messages": [{"role": "user", "content": [
                      {"type": "image_url",
                       "image_url": {"url": "data:image/jpeg;base64," + b64}},
                      {"type": "text",
                       "text": "这个视频画面主体是不是人物(讲话/采访/演讲/人脸特写)? 只回答两个字: 是 或 否"}]}]},
            timeout=60)
        txt = ""
        try:
            ch = (r.json().get("choices") or [{}])[0].get("message") or {}
            txt = str(ch.get("content") or "").strip()
        except Exception:
            txt = ""
        return ("否" not in txt) and ("是" in txt)
    except Exception:
        return False
    finally:
        if frame is not None:
            try:
                frame.unlink()
            except Exception:
                pass


def pixabay_find(key, query, path, cfg=None):
    """Pixabay免费实拍视频库(可商用无水印): 搜竖屏实拍片段下载; 下载后用视觉模型筛掉人物讲话镜头; 失败返回None"""
    try:
        r = requests.get(
            "https://pixabay.com/api/videos/",
            params={"key": key, "q": query, "video_type": "film", "per_page": 30},
            headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
        if r.status_code != 200:
            log("   [实拍素材] Pixabay搜索失败 HTTP " + str(r.status_code)
                + " (密钥不对或限流, 自动改用AI画面)")
            return None
        hits = r.json().get("hits") or []
        # 相关性过滤: 素材的tags必须和搜索词有词根交集, 否则跳过(防止搜bitcoin出来奶牛/挖土)
        q_words = [w for w in re.split(r"[^a-zA-Z0-9]+", str(query).lower()) if len(w) >= 4]
        related = []
        for v in hits:
            tags = str(v.get("tags") or "").lower()
            if any(w in tags for w in q_words):
                related.append(v)
        hits = related or hits
        random.shuffle(hits)
        cands = []
        for v in hits:
            if int(v.get("duration") or 0) > 60:
                continue
            vd = v.get("videos") or {}
            for sz in ("large", "medium"):
                f = vd.get(sz) or {}
                w = int(f.get("width") or 0)
                h = int(f.get("height") or 0)
                # 横竖屏都收(竖屏成品会自动裁9:16), 可用池子大好几倍
                if w >= 540 and h >= 540 and f.get("url"):
                    cands.append((min(w, h), f.get("url")))
        cands.sort(key=lambda x: -x[0])
        for _, link in cands[:6]:
            ir = requests.get(link, headers={"User-Agent": "Mozilla/5.0"}, timeout=180)
            if len(ir.content) > 200000:
                Path(path).write_bytes(ir.content)
                if cfg is not None and clip_person_heavy(cfg, path):
                    log("   [实拍素材] 这条是人物讲话镜头, 自动换下一条(不要新闻人物脸)")
                    try:
                        Path(path).unlink()
                    except Exception:
                        pass
                    continue
                return path
        return None
    except Exception as e:
        log("   [实拍素材] Pixabay下载失败: " + str(e)[:60])
        return None


def pexels_find(key, query, path, cfg=None):
    """Pexels免费实拍视频库(可商用无水印): 搜竖屏实拍片段下载; 人物镜头自动跳过; 失败返回None"""
    try:
        r = requests.get(
            "https://api.pexels.com/videos/search",
            params={"query": query, "orientation": "portrait", "per_page": 8},
            headers={"Authorization": key}, timeout=30)
        if r.status_code != 200:
            log("   [实拍素材] 搜索失败 HTTP " + str(r.status_code)
                + " (密钥不对或限流, 自动改用AI画面)")
            return None
        vids = r.json().get("videos") or []
        random.shuffle(vids)
        cands = []
        for v in vids:
            if int(v.get("duration") or 0) > 60:
                continue
            for f in (v.get("video_files") or []):
                w = int(f.get("width") or 0)
                h = int(f.get("height") or 0)
                if w >= 540 and h >= 900 and h > w:
                    cands.append((1 if f.get("quality") == "hd" else 0, w, f.get("link") or ""))
        cands.sort(key=lambda x: (-x[0], -x[1]))
        for _, _, link in cands[:5]:
            ir = requests.get(link, headers={"User-Agent": "Mozilla/5.0"}, timeout=120)
            if len(ir.content) > 200000:
                Path(path).write_bytes(ir.content)
                if cfg is not None and clip_person_heavy(cfg, path):
                    log("   [实拍素材] 这条是人物讲话镜头, 自动换下一条")
                    try:
                        Path(path).unlink()
                    except Exception:
                        pass
                    continue
                return path
        return None
    except Exception as e:
        log("   [实拍素材] 下载失败: " + str(e)[:60])
        return None


def _img_person_heavy(cfg, path):
    """用免费视觉模型看一张图: 画面主体是不是新闻人物(讲话/采访/演讲/人脸特写); 是->True"""
    import base64
    key = str(cfg.get("ai_api_key") or "").strip()
    if not key:
        return False
    try:
        b64 = base64.b64encode(Path(path).read_bytes()).decode()
        r = requests.post(
            str(cfg.get("ai_url") or "https://open.bigmodel.cn/api/paas/v4/chat/completions"),
            headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
            json={"model": "glm-4v-flash", "max_tokens": 10,
                  "messages": [{"role": "user", "content": [
                      {"type": "image_url",
                       "image_url": {"url": "data:image/jpeg;base64," + b64}},
                      {"type": "text",
                       "text": "这个画面主体是不是新闻人物(讲话/采访/演讲/人脸特写)? 只回答两个字: 是 或 否"}]}]},
            timeout=60)
        txt = ""
        try:
            ch = (r.json().get("choices") or [{}])[0].get("message") or {}
            txt = str(ch.get("content") or "").strip()
        except Exception:
            txt = ""
        return ("否" not in txt) and ("是" in txt)
    except Exception:
        return False


def _split_event_segments(ff, raw, day_dir, tag, out, max_seg=6):
    """把下载好的事件视频拆成每10秒一段, 最多max_seg段, 成功的段加进out"""
    for si in range(max_seg):
        seg = day_dir / (tag + "_" + str(si) + ".mp4")
        try:
            subprocess.run([ff, "-y", "-loglevel", "error", "-ss", str(10 + si * 10),
                            "-t", "10", "-i", str(raw),
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                            "-an", "-r", str(FPS), str(seg)], check=True,
                           capture_output=True, timeout=120)
        except Exception:
            continue
        if seg.exists() and seg.stat().st_size > 200000:
            out.append(seg)


def _ytdlp_ready():
    try:
        import yt_dlp   # noqa: F401
        return True
    except Exception:
        return False


def fetch_event_clips(cfg, day_dir, ev_urls):
    """下载原文页里的事件视频, 拆成10秒片段(总共最多8段);
    支持三种来源: mp4直链 / m3u8流(ffmpeg直接拉) / Brightcove和YouTube播放器(用免费下载器yt-dlp);
    这些是"真发生的现场画面", 优先于素材库; 失败返回[]"""
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    out = []
    urls = list(ev_urls or [])[:4]
    # mp4/m3u8直链在前, 播放器链接殿后(更稳)
    urls.sort(key=lambda x: 0 if (".mp4" in x.lower() or ".m3u8" in x.lower()) else 1)
    for vi, u in enumerate(urls):
        if len(out) >= 8:
            break
        kind = "mp4" if ".mp4" in u.lower() else ("m3u8" if ".m3u8" in u.lower()
               else ("bc" if "brightcove" in u.lower() else "yt"))
        try:
            raw = day_dir / ("event_raw_" + str(vi) + ".mp4")
            if kind == "mp4":
                rr = requests.get(u, headers={"User-Agent": "Mozilla/5.0",
                                              "Referer": u}, timeout=60, stream=True)
                if rr.status_code != 200:
                    continue
                n = 0
                with open(raw, "wb") as f:
                    for chunk in rr.iter_content(65536):
                        f.write(chunk)
                        n += len(chunk)
                        if n > 40 * 1024 * 1024:
                            break
            elif kind == "m3u8":
                subprocess.run([ff, "-y", "-loglevel", "error",
                                "-headers", "User-Agent: Mozilla/5.0",
                                "-i", u, "-t", "40",
                                "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                                "-an", "-r", str(FPS), str(raw)],
                               check=True, capture_output=True, timeout=240)
            else:
                if not _ytdlp_ready():
                    log("   [事件视频] 第一次需要装免费下载组件yt-dlp, 正在自动安装(只装一次)...")
                    try:
                        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "yt-dlp"],
                                       timeout=300)
                    except Exception:
                        pass
                    if not _ytdlp_ready():
                        log("   [事件视频] yt-dlp没装上(检查网络), 这篇先用照片和素材库")
                        continue
                # 只拿前60秒+限制720p, 用imageio自带的ffmpeg做转码
                cmd = [sys.executable, "-m", "yt_dlp",
                       "--ffmpeg-location", ff,
                       "-f", "b[height<=720]/bv*[height<=720]+ba/b",
                       "--download-sections", "*0-60",
                       "--no-playlist", "--max-filesize", "45M",
                       "-o", str(day_dir / ("event_raw_" + str(vi) + ".%(ext)s")),
                       u]
                subprocess.run(cmd, capture_output=True, timeout=300)
                got = [g for g in day_dir.glob("event_raw_" + str(vi) + ".*")
                       if g.suffix.lower() in (".mp4", ".mkv", ".webm", ".ts")]
                if not got:
                    log("   [事件视频] 播放器里的视频下载失败(可能有地区限制), 换下一个来源")
                    continue
                raw = got[0]
            if not raw.exists() or raw.stat().st_size < 1000000:
                continue
            got_segs = []
            _split_event_segments(ff, raw, day_dir, "event_" + str(vi), got_segs)
            try:
                raw.unlink()
            except Exception:
                pass
            # 人物拦截: 是新闻人物(主播/讲话/采访/人脸特写)的片段直接扔掉, 永远不进成片
            for seg in got_segs:
                if clip_person_heavy(cfg, seg):
                    log("   [事件视频] 一段画面里有新闻人物(讲话/采访/人脸特写), 已丢弃")
                    try:
                        seg.unlink()
                    except Exception:
                        pass
                else:
                    out.append(seg)
        except Exception as e:
            log("   [事件视频] 单个来源失败(不影响出片): " + str(e)[:60])
    if out:
        log("   [事件视频] 原文页里抓到真实现场视频, 已拆成" + str(len(out)) + "段真实画面")
    else:
        log("   [事件视频] 原文页没有能下载的现场视频, 改用原文现场照片+实拍素材库")
    return out


def make_visuals(cfg, day_dir, shots, article_imgs, article_vids=None, title=""):
    """每个镜头优先级: 原文事件视频片段 -> 原文现场照片 -> 素材库实拍视频 -> 复用真实片段 -> AI兜底
    返回 (stills, clips, srcs); 拿不到的位置clips是None, srcs标注来源"""
    key = cfg.get("ai_api_key") or ""
    pk = str(cfg.get("pixabay_api_key") or "").strip()
    pk2 = str(cfg.get("pexels_api_key") or "").strip()
    queries = shot_queries(cfg, shots, topic=title) if (pk or pk2) else []
    event_clips = fetch_event_clips(cfg, day_dir, article_vids)
    if article_imgs:
        log("[画面] 原文里找到" + str(min(6, len(article_imgs))) + "张现场照片, 优先当画面(比AI图真实)")
    # 物料队列: 事件片段和现场照片交替排成一队, 每个只用一次(绝不重样); 队列用完才走素材库
    pool = []
    for k in range(max(len(event_clips), len(article_imgs))):
        if k < len(event_clips):
            pool.append(("clip", event_clips[k]))
        if k < len(article_imgs):
            pool.append(("photo", k))
    log("[画面] 物料排片: 事件视频片段" + str(len(event_clips)) + "段 + 现场照片" + str(len(article_imgs))
        + "张, 一隔一穿插每个只用一次; 不够的镜头按解说词去素材库找")
    n_shot = min(N_SHOTS, max(len(shots), 1))
    stills, clips, srcs = [], [], []
    for i, sp in enumerate(shots[:n_shot]):
        clip = None
        src = ""
        still_ph = None
        # 先从物料队列取(事件片段/现场照片, 一隔一, 不重样)
        if i < len(pool):
            kind, val = pool[i]
            if kind == "clip":
                clip = val
                src = "实拍"
            else:
                ph = download_image(article_imgs[val], day_dir / ("src_" + str(i).zfill(2) + ".png"))
                if ph:
                    if _img_person_heavy(cfg, ph):
                        log("  镜头" + str(i + 1) + " 原文照片里是新闻人物, 丢弃改走素材库")
                        try:
                            Path(ph).unlink()
                        except Exception:
                            pass
                    else:
                        still_ph = ph
                        src = "实拍"
        # 素材库实拍视频(按这个镜头的解说内容搜, 每个镜头搜索词都不同)
        if not clip and not still_ph and pk and i < len(queries):
            for q in queries[i]:
                clip = pixabay_find(pk, q, day_dir / ("real_" + str(i).zfill(2) + ".mp4"), cfg)
                if clip:
                    src = "实拍"
                    break
        if not clip and not still_ph and pk2 and i < len(queries):
            for q in queries[i]:
                clip = pexels_find(pk2, q, day_dir / ("real_" + str(i).zfill(2) + ".mp4"), cfg)
                if clip:
                    src = "实拍"
                    break
        # AI画面最后兜底: 库里没搜到就复用本支已抓到的真实片段(隔开的, 不会相邻重样)
        if not clip and not still_ph and any(clips):
            have = [k for k in range(len(clips)) if clips[k]]
            clip = clips[have[i % len(have)]]
            src = "实拍"
        if not clip and not still_ph:
            clip = cogvideo_gen(key, sp, day_dir / ("clip_" + str(i).zfill(2) + ".mp4"))
            if clip:
                src = "AI动态"
        if still_ph:
            still = still_ph
        elif clip:
            # 有动态片段时静图用不上, 不浪费AI生图时间
            still = fallback_image(day_dir / ("fb_" + str(i).zfill(2) + ".png"))
        else:
            still = ai_image_gen(key, sp, day_dir / ("img_" + str(i).zfill(2) + ".png"))
            if not still and i < len(article_imgs):
                still = download_image(article_imgs[i], day_dir / ("src_" + str(i).zfill(2) + ".png"))
            if not still:
                still = fallback_image(day_dir / ("fb_" + str(i).zfill(2) + ".png"))
        if not src:
            src = "AI静图"
        stills.append(still)
        clips.append(clip)
        srcs.append(src)
        extra = ("  [搜索词: " + "/".join(queries[i][:2]) + "]") if (queries and i < len(queries) and queries[i]) else ""
        log("  镜头" + str(i + 1) + "/" + str(n_shot) + " [" + src + "]" + extra)
    return stills[:n_shot], clips[:n_shot], srcs[:n_shot]


# --------------------------------------------------------------------------
# 配音 + 字幕 (照搬vid_news的成熟做法)
# --------------------------------------------------------------------------
def synth(text, path, voice=None):
    import edge_tts

    async def go():
        c = edge_tts.Communicate(text, voice or VOICE,
                                 rate=TTS_RATE, pitch=TTS_PITCH,
                                 volume=TTS_VOLUME)
        await c.save(str(path))

    asyncio.run(go())


def wav_dur(p):
    import wave
    w = wave.open(str(p))
    n = w.getnframes()
    rate = w.getframerate()
    w.close()
    return n / float(rate)


def tts_all(say, day_dir):
    # say = [(voice, text), ...]  奇葩模式单主播, 新闻模式双主播(男A/女B/旁白)
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    items = []
    for i, (vo, s) in enumerate(say):
        mp3 = day_dir / ("tts_" + str(i).zfill(3) + ".mp3")
        wav = day_dir / ("tts_" + str(i).zfill(3) + ".wav")
        ok = False
        for attempt in (1, 2):
            try:
                synth(s, mp3, vo)
                ok = True
                break
            except Exception as e:
                log("   配音重试" + str(attempt) + ": " + str(e)[:70])
                time.sleep(1.5)
        if not ok or not mp3.exists():
            log("   跳过一句: " + s[:20])
            continue
        subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(mp3),
                        "-ar", "16000", "-ac", "1", str(wav)], check=True)
        # 第4个元素=说话人身份: A=男主播 B=女主播 其余=旁白(供分屏画面用)
        sp = "A" if vo == VOICE_A else ("B" if vo == VOICE_B else "旁白")
        items.append((s, wav_dur(wav), wav, sp))
    if not items:
        raise RuntimeError("一句配音都没成功")
    return items


def concat_wavs(items, day_dir):
    import wave
    out = day_dir / "narration.wav"
    w = wave.open(str(out), "wb")
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(16000)
    gap = bytes(4800)
    first = True
    for it in items:
        p = it[2]
        r = wave.open(str(p))
        w.writeframes(r.readframes(r.getnframes()))
        r.close()
        if not first:
            w.writeframes(gap)
        first = False
    w.close()
    return out


def srt_time(sec):
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return str(h).zfill(2) + ":" + str(m).zfill(2) + ":" + str(s).zfill(2) + "," + str(ms).zfill(3)


def wrap_caption(s, width=15):
    """字幕自动换行: 一行最多width个字, 超了就在标点处折行(没有标点就硬折), 防止一句话超出屏幕"""
    s = str(s).strip()
    if len(s) <= width:
        return s
    out = []
    cur = ""
    for ch in s:
        cur += ch
        if len(cur) >= width or (len(cur) >= width - 5 and ch in '，。！？、；：,.!?;:'):
            out.append(cur)
            cur = ""
    if cur:
        out.append(cur)
    return chr(10).join(out)


def make_subs(items, day_dir):
    # 读到哪句放哪句: 一句话拆成几行, 每行按字数比例分配时间片, 屏幕上永远只有一行
    lines = []
    cues = []
    t = 0.35
    idx = 0
    for it in items:
        s, d = it[0], it[1]
        sp = it[3] if len(it) > 3 else "旁白"
        end = t + d
        segs = wrap_caption(s).split(chr(10))
        total_chars = sum(len(x) for x in segs) or 1
        tcur = t
        for j, ln in enumerate(segs):
            lend = end if j == len(segs) - 1 else tcur + d * (len(ln) / float(total_chars))
            lines.append(str(idx + 1))
            lines.append(srt_time(tcur) + " --> " + srt_time(lend))
            lines.append(ln)
            lines.append("")
            tf = day_dir / ("cap_" + str(idx).zfill(3) + ".txt")
            tf.write_text(ln, encoding="utf-8")
            cues.append((tf.name, round(tcur, 2), round(lend, 2), sp))
            tcur = lend
            idx += 1
        t = end + 0.3
    p = day_dir / "subs.srt"
    p.write_text(chr(10).join(lines), encoding="utf-8")
    return p, cues


def find_fontfile():
    cands = []
    names = ["msyh.ttc", "msyhbd.ttc", "msyh.ttf", "simhei.ttf", "simsun.ttc",
             "Deng.ttf", "msjh.ttc", "NotoSansSC.otf"]
    for name in names:
        cands.append(str(Path("C:/Windows/Fonts") / name))
    for d in (BASE / "fonts", BASE):
        dd = Path(d)
        if dd.is_dir():
            for q in sorted(dd.glob("*.ttc")) + sorted(dd.glob("*.ttf")) + sorted(dd.glob("*.otf")):
                cands.append(str(q))
    for c in cands:
        if c and Path(c).exists():
            return str(c)
    return ""


# --------------------------------------------------------------------------
# 视频合成 (竖屏1080x1920, 画面缓慢放大, 大字幕烧录)
# --------------------------------------------------------------------------
def ff_esc_path(p):
    return str(p).replace(BS, "/").replace(":", BS + ":")


# --------------------------------------------------------------------------
# 双主播演播室分屏 (新闻模式专用): 说话人是谁就把谁的画面叠加到上方, 旁白时全屏实拍
# --------------------------------------------------------------------------
ANCHOR_PROMPT = (
    "电视新闻演播室双人播报场景: 一男一女两位新闻主播并肩坐在主播台后面对镜头, "
    "画面左边是深蓝色西装短发男主播, 画面右边是米白色正装齐肩发女主播, "
    "两人都是上半身入镜, 表情专业自然, 背景是真实新闻演播室有大屏幕和灯光, "
    "真人实拍质感, 画面里绝对不出现任何文字字母数字或AI字样, 无水印无边框")


def ensure_anchors(cfg):
    """生成(或复用缓存)男女主播形象: 一张双人图左右裁开; 失败返回None"""
    try:
        from PIL import Image
    except Exception:
        return None
    adir = BASE / "anchors"
    try:
        adir.mkdir(exist_ok=True)
    except Exception:
        return None
    pa = adir / "anchor_a.jpg"
    pb = adir / "anchor_b.jpg"
    if pa.exists() and pb.exists():
        return (pa, pb)
    duo = adir / "duo.jpg"
    if not duo.exists():
        got = ai_image_gen(str(cfg.get("ai_api_key") or ""), ANCHOR_PROMPT, duo, tries=3)
        if not got:
            return None
    try:
        im = Image.open(duo).convert("RGB")
        w, h = im.size
        im.crop((0, 0, int(w * 0.54), h)).save(pa, quality=92)
        im.crop((int(w * 0.46), 0, w, h)).save(pb, quality=92)
        return (pa, pb)
    except Exception as e:
        log("   [主播] 主播图裁剪失败: " + str(e)[:60])
        return None


def anchor_window_clip(img, total, day_dir, tag):
    """把主播形象做成缓慢推近的动态窗口视频(1080x660), 放在画面上方, 看着不像死图"""
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    seg = day_dir / (tag + ".mp4")
    vf = ("scale=1080:660:force_original_aspect_ratio=increase,"
          "crop=1080:660,"
          "zoompan=z='min(zoom+0.0004,1.10)':d=1:"
          "x='iw/2-(iw/zoom/2)':y='max(0,ih/3-(ih/zoom/3))':"
          "s=1080x660:fps=" + str(FPS) + ",setsar=1")
    try:
        subprocess.run([ff, "-y", "-loglevel", "error", "-loop", "1",
                        "-t", str(round(total + 1.0, 2)), "-i", str(img),
                        "-vf", vf, "-an", "-c:v", "libx264", "-preset", "veryfast",
                        "-crf", "20", "-pix_fmt", "yuv420p", "-r", str(FPS), str(seg)],
                       check=True)
        if seg.exists() and seg.stat().st_size > 10000:
            return seg
    except Exception as e:
        log("   [主播] 主播窗口合成失败: " + str(e)[:60])
    return None


def apply_anchors(cfg, base, ranges_a, ranges_b, total, day_dir):
    """男主播说话时叠男主播窗口, 女主播说话时叠女主播窗口, 旁白时全屏实拍画面
    优先用动态演播室片段(主播有手势互动), 失败退回静态图推近"""
    if not ensure_anchors(cfg):
        log("[主播] 主播形象没生成成功(生图失败/没填ai_api_key), 这版用纯画面")
        return base
    dyn = ensure_anchor_dyn(cfg)

    def expr(rs):
        return "+".join("between(t," + str(a) + "," + str(b) + ")" for a, b in rs) or "0"

    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    newbase = day_dir / "base_aw.mp4"
    if dyn:
        # 动态版: 一个输入, 男主播=裁左54%, 女主播=裁右46%, 循环铺满全片
        fc = ("[1:v]crop=iw*54/100:ih:0:0,scale=1080:660,setsar=1,format=yuv420p[wa];"
              "[1:v]crop=iw*46/100:ih:iw*54/100:0,scale=1080:660,setsar=1,format=yuv420p[wb];"
              "[0:v][wa]overlay=0:0:enable='" + expr(ranges_a) + "'[v1];"
              "[v1][wb]overlay=0:0:enable='" + expr(ranges_b) + "'[vout]")
        subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(base),
                        "-stream_loop", "-1", "-t", str(round(total + 1.0, 2)),
                        "-i", str(dyn),
                        "-filter_complex", fc, "-map", "[vout]", "-an",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
                        "-pix_fmt", "yuv420p", "-t", str(round(total + 0.5, 2)),
                        str(newbase)], check=False)
        if newbase.exists() and newbase.stat().st_size > 100000:
            log("   [主播] 动态演播室(主播会动有互动): 男主播" + str(len(ranges_a))
                + "段, 女主播" + str(len(ranges_b)) + "段, 其余全屏实拍")
            return newbase
        log("   [主播] 动态版合成失败, 退回静态图")
    imgs = ensure_anchors(cfg)
    aclip = anchor_window_clip(imgs[0], total, day_dir, "awin_a")
    bclip = anchor_window_clip(imgs[1], total, day_dir, "awin_b")
    if not aclip or not bclip:
        return base
    log("   [主播] 静态主播图: 男主播" + str(len(ranges_a)) + "段, 女主播"
        + str(len(ranges_b)) + "段, 其余时间全屏实拍画面")
    fc = ("[1:v]format=yuv420p[wa];[2:v]format=yuv420p[wb];"
          "[0:v][wa]overlay=0:0:enable='" + expr(ranges_a) + "'[v1];"
          "[v1][wb]overlay=0:0:enable='" + expr(ranges_b) + "'[vout]")
    subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(base),
                    "-i", str(aclip), "-i", str(bclip),
                    "-filter_complex", fc, "-map", "[vout]", "-an",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
                    "-pix_fmt", "yuv420p", "-t", str(round(total + 0.5, 2)),
                    str(newbase)], check=False)
    if newbase.exists() and newbase.stat().st_size > 100000:
        return newbase
    log("[主播] 主播分屏合成失败, 这版用纯画面")
    return base


def build_video(stills, clips, total, day_dir):
    """每个镜头一段, 段时长 = 解说总长 / 段数;
    有AI动态视频段就用视频段(不够长自动循环), 没有就用静图缓慢放大(Ken Burns)"""
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    n = len(stills)
    each = max(3.0, total / float(n) + 0.6)
    each = min(each, 9.0)
    punch = ",eq=contrast=1.09:saturation=1.22,vignette=angle=PI/5"
    vf2 = ("scale=" + str(W) + ":" + str(H) + ":force_original_aspect_ratio=increase,"
           "crop=" + str(W) + ":" + str(H) + punch + ",setsar=1")
    segs = []
    for i in range(n):
        seg = day_dir / ("seg_" + str(i).zfill(2) + ".mp4")

        def _enc(inp, loop_input, vf, extra_pre):
            args = [ff, "-y", "-loglevel", "error"] + extra_pre
            args += ["-t", str(round(each, 2)), "-i", str(inp)]
            if loop_input:
                args = [ff, "-y", "-loglevel", "error", "-stream_loop", "-1"]
                args += ["-t", str(round(each, 2)), "-i", str(inp)]
            args += ["-vf", vf, "-an", "-c:v", "libx264", "-preset", "veryfast",
                     "-crf", "20", "-pix_fmt", "yuv420p", "-r", str(FPS), str(seg)]
            subprocess.run(args, check=False)
            return seg.exists() and seg.stat().st_size > 10000

        # 优先AI动态视频段: 不够长就循环播放补足
        clip = clips[i] if i < len(clips) else None
        if clip and _enc(clip, True, vf2 + ",fps=" + str(FPS), []):
            segs.append(seg)
            continue
        # 静图运镜兜底: 四种方向轮换(推进/拉远/左摇/右摇), 快切节奏更有冲击感
        src = stills[i % len(stills)]
        moves = [
            # 0 推进(中间)
            "zoompan=z='min(zoom+0.0018,1.18)':d=1:"
            "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':",
            # 1 拉远(从大到小: 初始1.18往回退)
            "zoompan=z='max(1.18-0.0018*on,1.0)':d=1:"
            "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':",
            # 2 推进+左移
            "zoompan=z='min(zoom+0.0018,1.18)':d=1:"
            "x='iw/2-(iw/zoom/2)-on*2':y='ih/2-(ih/zoom/2)':",
            # 3 推进+右移
            "zoompan=z='min(zoom+0.0018,1.18)':d=1:"
            "x='iw/2-(iw/zoom/2)+on*2':y='ih/2-(ih/zoom/2)':",
        ]
        zoom = (moves[i % 4] + "s=" + str(W) + "x" + str(H) + ":fps=" + str(FPS))
        vf = ("scale=" + str(W) + ":" + str(H) + ":force_original_aspect_ratio=increase,"
              "crop=" + str(W) + ":" + str(H) + "," + zoom + punch + ",setsar=1")
        if _enc(src, False, vf, ["-loop", "1"]):
            segs.append(seg)
            continue
        # 不放大直接缩放, 再不行用底图兜底
        if _enc(src, False, vf2, ["-loop", "1"]):
            segs.append(seg)
            continue
        log("   画面段" + str(i) + "失败, 用底图兜底")
        fb = fallback_image(day_dir / ("re_fb_" + str(i) + ".png"))
        if _enc(fb, False, vf2, ["-loop", "1"]):
            segs.append(seg)
            # 画面段失败: 不放大直接缩放, 再不行用底图兜底
            vf2 = ("scale=" + str(W) + ":" + str(H) + ":force_original_aspect_ratio=increase,"
                   "crop=" + str(W) + ":" + str(H) + ",setsar=1")
            subprocess.run([ff, "-y", "-loglevel", "error",
                            "-loop", "1", "-t", str(round(each, 2)), "-i", str(src),
                            "-vf", vf2, "-an", "-c:v", "libx264", "-preset", "veryfast",
                            "-crf", "23", "-pix_fmt", "yuv420p", "-r", str(FPS), str(seg)],
                           check=False)
            if seg.exists() and seg.stat().st_size > 10000:
                segs.append(seg)
            else:
                log("   画面段" + str(i) + "失败, 用底图兜底")
                fb = fallback_image(day_dir / ("re_fb_" + str(i) + ".png"))
                subprocess.run([ff, "-y", "-loglevel", "error",
                                "-loop", "1", "-t", str(round(each, 2)), "-i", str(fb),
                                "-vf", vf2, "-an", "-c:v", "libx264", "-preset", "veryfast",
                                "-crf", "23", "-pix_fmt", "yuv420p", "-r", str(FPS), str(seg)],
                               check=False)
                if seg.exists() and seg.stat().st_size > 10000:
                    segs.append(seg)
    if not segs:
        raise RuntimeError("一个画面段都没合成出来")
    lst = day_dir / "list.txt"
    lst.write_text(chr(10).join("file '" + s.name + "'" for s in segs) + chr(10),
                   encoding="utf-8")
    base = day_dir / "base.mp4"
    subprocess.run([ff, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                    "-i", str(lst), "-c", "copy", str(base)], check=True)
    return base


def ensure_small(out, limit_mb=22):
    """成品超过22MB就自动压小(画质基本无感, 抖音 anyway 会再压一遍)"""
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    limit = limit_mb * 1024 * 1024
    try:
        if out.stat().st_size <= limit:
            return out
        log("[压缩] 成品" + str(round(out.stat().st_size / 1048576, 1)) + "MB超过"
            + str(limit_mb) + "MB, 自动压小...")
        tmp = out.with_suffix(".small.mp4")
        combos = [(None, "23"), (None, "26"), ("scale=810:1440", "26"),
                  ("scale=810:1440", "29")]
        for vf, crf in combos:
            try:
                args = [ff, "-y", "-loglevel", "error", "-i", str(out)]
                if vf:
                    args += ["-vf", vf]
                args += ["-c:v", "libx264", "-preset", "veryfast", "-crf", crf,
                         "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart",
                         str(tmp)]
                subprocess.run(args, check=True)
            except Exception:
                continue
            if tmp.exists() and tmp.stat().st_size <= limit:
                break
        if tmp.exists():
            out.unlink()
            tmp.replace(out)
            log("[压缩] 完成: " + str(round(out.stat().st_size / 1048576, 1)) + "MB")
    except Exception as e:
        log("[压缩] 出小问题(不影响成品): " + str(e)[:60])
    return out


def final_mix(base, narration, cues, day_dir, out_name):
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    fontfile = find_fontfile()
    out = day_dir / out_name
    vf = None
    if fontfile:
        log("[字幕] 烧录字幕, 用字体: " + fontfile)
        ffesc = ff_esc_path(fontfile)
        parts = []
        q = chr(39)
        for cue in cues:
            tf, t0, t1 = cue[0], cue[1], cue[2]
            parts.append("drawtext=fontfile=" + q + ffesc + q
                         + ":textfile=" + q + tf + q
                         + ":fontcolor=white:borderw=3:bordercolor=black"
                         + ":expansion=none"
                         + ":fontsize=58:x=(w-text_w)/2:y=h-th-300"
                         + ":enable=" + q + "between(t," + str(t0) + "," + str(t1) + ")" + q)
        vf = ",".join(parts)
    else:
        log("[提醒] 没找到中文字体文件, 这版不烧字幕(字幕文件仍会生成)")

    args = [ff, "-y", "-loglevel", "error", "-i", str(base), "-i", str(narration)]
    if vf:
        args += ["-vf", vf]
    args += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
             "-c:a", "aac", "-b:a", "128k", "-shortest", str(out)]
    try:
        subprocess.run(args, check=True, cwd=str(day_dir))
    except Exception as e:
        # 字幕烧录万一失败(字幕文本里有奇怪符号等), 降级成无字幕版本, 保住整支视频
        log("[提醒] 烧字幕失败(" + str(e)[:60] + "), 自动改成无字幕版本继续出片")
        args = [ff, "-y", "-loglevel", "error", "-i", str(base), "-i", str(narration)]
        args += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
                 "-c:a", "aac", "-b:a", "128k", "-shortest", str(out)]
        subprocess.run(args, check=True, cwd=str(day_dir))
    if not out.exists() or out.stat().st_size < 100000:
        raise RuntimeError("合成失败, 最终文件过小或不存在")
    return ensure_small(out)


# --------------------------------------------------------------------------
# 单支视频
# --------------------------------------------------------------------------
def clean_name(t):
    t = re.sub('[' + BS + '/:*?"<>|' + ']', '', str(t)).strip()
    return (t[:22] or "猎奇") .replace(" ", "")


def run_video(mode="weird"):
    # mode: "weird"=猎奇解说(单主播), "news"=新闻大事件讲解(双主播对话开场+旁白拆解)
    is_news = (mode == "news")
    tag = "新闻" if is_news else "猎奇"
    log("[版本] " + VERSION_TAG + "  (如果你看不到这行, 说明跑的是旧文件, 请重新下载)")
    out_root = OUT_NEWS_ROOT if is_news else OUT_ROOT
    cfg = load_json(CFG_PATH, {})
    seen = load_json(SEEN_PATH, {})
    # 启动自检: 密钥读没读到当场说明白, 不用到出片统计才发现
    if str(cfg.get("pixabay_api_key") or "").strip():
        log("[实拍] Pixabay密钥: 已配置")
    else:
        log('[实拍] Pixabay密钥: 未检测到! 实拍画面全走AI(想要真人实拍, 把密钥填进')
        log('       D:/autotrade/news_config.json, 加一行: ' + chr(34) + 'pixabay_api_key'
            + chr(34) + ': ' + chr(34) + '你的密钥' + chr(34) + ',)')
    log("=" * 56)
    if is_news:
        log(" 新闻大事件讲解视频 (抓热闻 -> AI双主播解说词 -> 配图配音 -> 竖屏成品)")
    else:
        log(" 猎奇解说视频流水线 (抓新闻 -> AI解说词 -> 配图配音 -> 竖屏成品)")
    log("=" * 56)
    if is_news:
        items = collect_news_items()
        # 双保险去重: 链接记过账的、标题记过账的都跳过(同一篇新闻换链接也不会重做)
        items = [it for it in items if seen_key(it["link"]) not in seen
                 and seen_key(it["title"]) not in seen]
        items.sort(key=lambda x: -int(x.get("heat", 0)))   # 热度词命中最多的优先
        if not items:
            log("最近" + str(NEWS_FRESH_HOURS) + "小时没有没做过的大新闻, 稍后再跑")
            return None
    else:
        items = collect_items()
        # 双保险去重: 链接+标题都查账
        items = [it for it in items if seen_key(it["link"]) not in seen
                 and seen_key(it["title"]) not in seen]
        if not items:
            log("最近" + str(FRESH_HOURS) + "小时没有没做过的猎奇新闻, 稍后再跑")
            return None
        random.shuffle(items)
    day_dir = out_root / date.today().isoformat()
    day_dir.mkdir(parents=True, exist_ok=True)
    picked = None
    text = ""
    imgs = []
    ev_vids = []
    for it in items[:6]:
        try:
            log("[选材] " + it["title"][:70] + "  (" + it["src"] + ")")
            t0, im0, vid0 = fetch_article(it["link"])
            if len(t0) >= MIN_TEXT:
                picked, text, imgs, ev_vids = it, t0, im0, vid0
                break
            log("   正文太短(" + str(len(t0)) + "字), 换下一篇")
        except Exception as e:
            log("   抓取失败: " + str(e)[:70])
    if not picked:
        log("候选6篇全都抓不到可用正文, 本轮放弃(已看的都记了账, 下轮自动换新)")
        for it in items[:6]:
            seen[seen_key(it["link"])] = int(time.time())
        save_json(SEEN_PATH, seen)
        return None
    # ---- AI写解说词 ----
    sys_p = NEWS_SYSTEM if is_news else VID_SYSTEM
    usr_p = NEWS_USER_TMPL if is_news else VID_USER_TMPL
    log("[AI] 正在写" + ("双主播新闻讲解词..." if is_news else "抖音悬疑解说词..."))
    data = None
    last_err = None
    for attempt in range(3):
        try:
            out = call_ai(cfg, [
                {"role": "system", "content": sys_p},
                {"role": "user", "content": usr_p.format(
                    title=picked["title"], body=text[:6000])},
            ], temperature=0.7, max_tokens=3000)
            data = parse_json_block(out)
            raw_lines = data.get("lines") or []
            ipr = [str(x).strip() for x in (data.get("shots") or []) if str(x).strip()]
            vtitle = str(data.get("title", "")).strip()
            if is_news:
                # 双主播格式: [{"s":"A"/"B"/"旁白","t":"句子"},...]
                say = []
                for x in raw_lines:
                    if isinstance(x, dict):
                        sp = str(x.get("s", "") or "旁白").strip()
                        t = str(x.get("t", "") or "").strip()
                    else:
                        sp = "旁白"
                        t = str(x).strip()
                    if t:
                        # 旁白用独立音色VOICE_N(不能和男主播共用, 否则分屏分不清谁在说话)
                        say.append((VOICES.get(sp) or VOICE_N, t))
                plain = [t for _, t in say]
                if len(plain) >= 8 and ipr:
                    data["say"] = say[:26]
                    data["lines"] = plain[:26]
                    data["image_prompts"] = ipr
                    data["title"] = vtitle or picked["title"]
                    break
                raise ValueError("对话句数/画面描述数量不够")
            lines = [str(x).strip() for x in raw_lines if str(x).strip()]
            if len(lines) >= 5 and ipr:
                data["lines"], data["image_prompts"] = lines, ipr
                data["title"] = vtitle or picked["title"]
                data["say"] = [(VOICE, s) for s in lines]
                break
            raise ValueError("解说词/画面描述数量不够")
        except Exception as e:
            last_err = e
            log("   第" + str(attempt + 1) + "次解析失败: " + str(e)[:70])
    if not data or len(data.get("lines", [])) < 5:
        raise RuntimeError("AI解说词3次都没写好: " + str(last_err))
    lines = data["lines"]
    say = data["say"]
    vtitle = data["title"]
    if is_news and len(say) < 26:
        # 兜底: 结尾必须有引导关注, AI忘写了就自动补一句(插在互动提问前面)
        tail_txt = "".join(str(x[1]) for x in say[-2:])
        if ("关注" not in tail_txt) and ("關注" not in tail_txt):
            say.insert(len(say) - 1, (VOICE_N, "这事后续肯定还有变化, 点个关注盯住。"))
            lines = [str(x[1]) for x in say]
            log("[AI] 结尾没写引导关注, 已自动补上")
    log("[AI] 解说词OK: " + str(len(lines)) + "句, 标题: " + vtitle[:40])
    # ---- 画面 ----
    log("[画面] " + str(min(N_SHOTS, len(data["shots"]))) + "个镜头: 先出静图兜底, 再逐个生成AI动态画面...")
    image_paths, clips, vsrc = make_visuals(cfg, day_dir, data["shots"], imgs, ev_vids, title=vtitle)
    # ---- 配音 ----
    log("[配音] edge-tts 逐句合成" + ("(男主播A+女主播B+旁白)..." if is_news else "..."))
    tts_items = tts_all(say, day_dir)
    narration = concat_wavs(tts_items, day_dir)
    total = wav_dur(narration)
    log("[配音] 解说总长 " + str(round(total, 1)) + " 秒")
    # ---- 字幕 ----
    subs, cues = make_subs(tts_items, day_dir)
    # ---- 合成 ----
    log("[合成] 竖屏画面逐段生成...")
    base = build_video(image_paths, clips, total, day_dir)
    # ---- 双主播分屏(新闻模式): 默认关闭(观众反馈画面里放人物反而别扭),
    # 想要的话在news_config.json加 "anchor_on": true 再开 ----
    if is_news and str(cfg.get("anchor_on") or "").strip().lower() in ("1", "true", "yes", "on"):
        ranges_a = [(c[1], c[2]) for c in cues if c[3] == "A"]
        ranges_b = [(c[1], c[2]) for c in cues if c[3] == "B"]
        if ranges_a or ranges_b:
            log("[主播] 双主播演播室分屏合成中(说话人出现/旁白时切全屏实拍)...")
            try:
                base = apply_anchors(cfg, base, ranges_a, ranges_b, total, day_dir)
            except Exception as e:
                log("[主播] 分屏出小问题, 用无主播版继续: " + str(e)[:60])
    out_name = tag + "_" + clean_name(vtitle) + ".mp4"
    final = final_mix(base, narration, cues, day_dir, out_name)
    # ---- 解说稿存档 ----
    doc = ["标题: " + vtitle, "来源: " + picked["title"] + "  " + picked["link"], "",
           "解说词:"]
    if is_news:
        # 新闻模式带说话人标签, 方便你发布时写文案/置顶评论
        for vo, s in say:
            sp = "旁白"
            for k, v in VOICES.items():
                if v == vo:
                    sp = k
                    break
            doc.append(sp + ": " + s)
    else:
        doc += [str(i + 1) + ". " + s for i, s in enumerate(lines)]
    (day_dir / (tag + "_" + clean_name(vtitle) + "_解说稿.txt")).write_text(
        chr(10).join(doc), encoding="utf-8")
    (day_dir / "subs.srt").write_text(subs.read_text(encoding="utf-8"), encoding="utf-8")
    n_real = sum(1 for s in vsrc if s == "实拍")
    n_dyn = sum(1 for s in vsrc if s == "AI动态")
    tip = ""
    if not str(cfg.get("pixabay_api_key") or "").strip() and n_real < N_SHOTS:
        tip = "(想要更多实拍就去pixabay.com注册拿免费密钥填进news_config.json的pixabay_api_key)"
    log("画面统计: 真人实拍 " + str(n_real) + "/" + str(max(1, len(vsrc)))
        + ", AI动态 " + str(n_dyn) + "/" + str(max(1, len(vsrc)))
        + ", 其余AI静图/兜底" + tip)
    seen[seen_key(picked["link"])] = int(time.time())
    seen[seen_key(picked["title"])] = int(time.time())   # 标题也记账, 防止同一篇换链接被重做
    save_json(SEEN_PATH, seen)
    log("")
    log("✔ 成品已保存: " + str(final))
    log("  解说稿在同目录 解说稿.txt, 字幕在 subs.srt")
    return final


def main():
    mode = "news" if "--news" in sys.argv else "weird"
    if "--loop" in sys.argv:
        mname = "新闻讲解" if mode == "news" else "猎奇解说"
        print("循环模式(" + mname + "): 每 " + str(LOOP_MINUTES) + " 分钟出一支, Ctrl+C 退出")
        while True:
            try:
                run_video(mode)
            except KeyboardInterrupt:
                print("已手动停止")
                return
            except Exception:
                traceback.print_exc()
            time.sleep(LOOP_MINUTES * 60)
    else:
        run_video(mode)


if __name__ == "__main__":
    main()
