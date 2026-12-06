# -*- coding: utf-8 -*-
"""
爆款学样器: 抓头条里"普通人写的爆款文", 过滤掉新华网这类大媒体和官方号,
把高热度的标题/作者/热度/开头/链接整理成一个参考文件, 写热榜文章前看一眼照着学。

用法(在 D:/autotrade 下):
  python viral_watch.py                 按热榜话题跑一遍(读 D:/文章/热榜/热榜最新.txt)
  python viral_watch.py --topic "话题"   只查一个话题
  python viral_watch.py --loop          常驻循环, 每小时自动跑一遍(配合热榜抓取窗口)
结果存: D:/文章/热榜/爆款参考.txt (记事本打开)

说明: 头条搜索页里拿不到作者的粉丝数, 所以"粉丝超1万不要"这条
      v1 用大媒体/官方号黑名单代替, 普通人号的文基本都能留下来。
依赖: pip install requests
"""
import argparse
import json
import re
import time
from pathlib import Path

import requests

BOARD = Path("D:/文章/热榜/热榜最新.txt")
OUT = Path("D:/文章/热榜/爆款参考.txt")
SEEN_PATH = Path(__file__).resolve().parent / "viral_seen.json"

TOP_TOPICS = 5      # 一次最多查几个热榜话题
PER_TOPIC = 5       # 每个话题留几篇爆款
PAGES = 5           # 每个话题翻几页搜索(头条搜索不按热度排, 只有多翻页才能捞到爆文)
MIN_HEAT = 150      # 地板线: 热度分(阅读+点赞x3+评论x10)低于这个=没人看的死文, 直接扔
MIN_ENGAGE = 5      # 地板线2: 赞>=5 或 评>=2 或 阅读>=150 至少占一样
HOT_READ = 10000    # 真爆款线(任意一条达标标[爆]): 阅读1万+ 或 赞200+ 或 评50+
HOT_DIGG = 200
HOT_CMT = 50
                    # 说明: 头条搜索每轮结果随机轮换, 真爆款(10万+阅读)藏在登录墙后面,
                    # 所以每个话题搜两遍合并捞, 文件里按热度从高到低排+[爆]标记

MAX_KEEP = 3000     # 去重账本最多记多少条

UA = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"),
    "Accept-Language": "zh-CN,zh;q=0.9",
}

# 大媒体/官方号黑名单: 名字里带这些字的一律不要(你要的是普通人写的)
BAD_WORDS = [
    "新华", "人民网", "人民资讯", "央视", "环球", "光明网", "澎湃", "日报", "晚报",
    "时报", "卫视", "通讯社", "中新", "央广", "参考消息", "官方", "网评", "电视",
    "广播", "搜狐", "网易", "腾讯", "新浪", "凤凰", "百度", "界面", "财新",
    "第一财经", "每日经济", "21世纪", "证券", "经济观察", "中国新闻", "观察者",
    "共青团", "妇联", "工会", "报社", "杂志", "出版社", "研究院", "协会",
]


def heat_of(d):
    """热度分: 阅读为主, 点赞x3, 评论x10(评论最金贵, 说明真有人聊)
    兼容两种键名(卡片原始键read_count/整理后的read)"""
    rd = int(d.get("read") or d.get("read_count") or 0)
    dg = int(d.get("digg") or d.get("digg_count") or 0)
    cm = int(d.get("cmt") or d.get("comment_count") or 0)
    return rd + dg * 3 + cm * 10


def fmt_n(n):
    n = int(n or 0)
    if n >= 10000:
        s = str(round(n / 10000.0, 1))
        if s.endswith(".0"):
            s = s[:-2]
        return s + "万"
    return str(n)


def read_board_topics(board_path, top_n):
    """从热榜快照里拿话题标题(格式: 01 [火3轮] 标题 或 04 标题)"""
    p = Path(board_path)
    try:
        txt = p.read_text(encoding="utf-8")
    except Exception:
        return []
    out = []
    for ln in txt.splitlines():
        s = ln.strip()
        if len(s) < 3 or not s[0].isdigit():
            continue
        i = 0
        while i < len(s) and s[i].isdigit():
            i += 1
        if i >= len(s) or s[i] != " ":
            continue
        rest = s[i:].strip()
        if rest.startswith("[火") and "]" in rest:
            rest = rest[rest.find("]") + 1:].strip()
        if rest and rest not in out:
            out.append(rest)
        if len(out) >= top_n:
            break
    return out


def search_cards(topic, pages=5):
    """搜头条文章卡片(多翻页捞爆文), 返回[{url, author, title, summary, read, digg, cmt, ts}]"""
    kw = requests.utils.quote(str(topic or "").strip()[:40])
    if not kw:
        return []
    items = []
    seen_url = set()
    for pn in range(1, max(1, int(pages)) + 1):
        try:
            r = requests.get(
                "https://so.toutiao.com/search?keyword=" + kw
                + "&pd=information&dvpf=pc&page_num=" + str(pn),
                headers=UA, timeout=25)
        except Exception as e:
            print("  [搜索失败]", e.__class__.__name__, "- 下次再试")
            continue
        if r.status_code != 200:
            continue
        blobs = re.findall(
            r'<script data-druid-card-data-id[^>]*type="application/json"[^>]*>(.*?)</script>',
            r.text, re.S)
        for b in blobs:
            try:
                data = (json.loads(b).get("data") or {})
            except Exception:
                continue
            url = str(data.get("article_url") or "")
            if "/group/" not in url or url in seen_url:
                continue
            disp = data.get("display") or {}
            em = disp.get("emphasized") or {}
            title = str((disp.get("title") or {}).get("text") or "").strip()
            for tg in ("<em>", "</em>", "<em/>"):
                title = title.replace(tg, "")
            author = str(em.get("source") or data.get("media_name") or "").strip()
            if not title or not author:
                continue
            seen_url.add(url)
            summ = str(em.get("summary") or "").strip()
            for tg in ("<em>", "</em>", "<em/>"):
                summ = summ.replace(tg, "")
            items.append({
                "url": url,
                "author": author,
                "title": title,
                "summary": summ,
                "read": int(data.get("read_count") or 0),
                "digg": int(data.get("digg_count") or 0),
                "cmt": int(data.get("comment_count") or 0),
                "ts": int(data.get("publish_time") or 0),
            })
        time.sleep(1)
    return items


def is_hot(it):
    """真爆款线: 阅读1万+ 或 赞200+ 或 评50+"""
    return (it["read"] >= HOT_READ or it["digg"] >= HOT_DIGG
            or it["cmt"] >= HOT_CMT)


def pass_gate(it):
    """硬门槛: 热度分达标 且 互动底线至少占一样(赞/评/阅读), 冷文一律不要"""
    if heat_of(it) < MIN_HEAT:
        return False
    if not (it["digg"] >= MIN_ENGAGE or it["cmt"] >= 2 or it["read"] >= 150):
        return False
    return True


def filter_cards(items):
    """四层过滤: 1 大媒体黑名单  2 硬门槛扔冷文  3 按热度排序"""
    out = []
    n_cold = 0
    for it in items:
        bad = ""
        for w in BAD_WORDS:
            if w in it["author"]:
                bad = w
                break
        if bad:
            continue
        if not pass_gate(it):
            n_cold += 1
            continue
        out.append(it)
    if n_cold:
        print("  已扔掉 " + str(n_cold) + " 篇冷文(热度/互动不达标)")
    out.sort(key=lambda x: -heat_of(x))
    return out


def load_seen():
    if SEEN_PATH.exists():
        try:
            d = json.loads(SEEN_PATH.read_text(encoding="utf-8"))
            if isinstance(d, list):
                return set(d)
        except Exception:
            pass
    return set()


def save_seen(seen):
    try:
        if len(seen) > MAX_KEEP:
            seen = set(sorted(seen)[-MAX_KEEP:])
        SEEN_PATH.write_text(json.dumps(sorted(seen)), encoding="utf-8")
    except Exception:
        pass


def append_out(lines):
    p = Path(OUT)
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        if p.exists() and p.stat().st_size > 400000:
            old = p.read_text(encoding="utf-8")
            p.write_text(old[len(old) // 2:], encoding="utf-8")
    except Exception:
        pass
    with open(p, "a", encoding="utf-8") as f:
        for ln in lines:
            f.write(ln + chr(10))


def run_topic(topic, seen):
    """查一个话题, 返回(留 few 篇爆款, 本轮新增行数)"""
    print("话题:", topic[:50])
    raw = []
    have = set()
    for _pass in range(2):   # 头条搜索每轮结果随机轮换, 搜两遍合并才容易撞上爆款
        for it in search_cards(topic, pages=PAGES):
            if it["url"] not in have:
                have.add(it["url"])
                raw.append(it)
        time.sleep(1)
    items = filter_cards(raw)
    if not items:
        print("  没抓到普通人的文章(可能全是大媒体, 或网络抖动)")
        return 0
    new_lines = []
    kept = 0
    hot_shown = 0
    for it in items:
        if kept >= PER_TOPIC:
            break
        h = heat_of(it)
        if h >= MIN_HEAT:
            hot_shown += 1
        key = it["url"].rstrip("/").split("/")[-1]
        if key in seen:
            continue
        seen.add(key)
        kept += 1
        when = ""
        if it["ts"]:
            when = time.strftime("%m-%d %H:%M", time.localtime(it["ts"]))
        tag = "[爆] " if is_hot(it) else ""
        new_lines.append(" " + str(kept) + ". " + tag + "[阅 " + fmt_n(it["read"]) + " 赞 "
                         + fmt_n(it["digg"]) + " 评 " + fmt_n(it["cmt"]) + " "
                         + when + "] " + it["author"])
        new_lines.append("    标题: " + it["title"][:60])
        if it["summary"]:
            new_lines.append("    开头: " + it["summary"][:90])
        new_lines.append("    链接: " + it["url"])
    if not new_lines:
        print("  这轮没有新文章(都记过账了)")
        return 0
    block = ["【话题】" + topic] + new_lines + [""]
    append_out(block)
    for ln in block:
        print("  " + ln if not ln.startswith("【") else ln)
    if hot_shown == 0:
        print("  (提示: 这个话题暂时没抓到高热度文, 新话题刚出都冷, 过几小时再跑就有)")
    return len(new_lines)


def run_once(board_path, out_path, top_n, only_topic):
    global OUT
    if out_path:
        OUT = Path(out_path)
    t0 = time.strftime("%Y-%m-%d %H:%M:%S")
    print("=" * 50)
    print("爆款学样器", t0)
    if only_topic:
        topics = [only_topic]
    else:
        topics = read_board_topics(board_path, top_n)
        if not topics:
            print("没读到热榜快照:", board_path)
            print('先跑 hot_grab.py 抓热榜, 或用 --topic ' + chr(34) + '话题标题' + chr(34) + ' 单独查')
            return 0
    seen = load_seen()
    total = 0
    for tp in topics:
        try:
            total += run_topic(tp, seen)
        except Exception as e:
            print("  这个话题出了小问题, 跳过:", e.__class__.__name__, str(e)[:60])
    save_seen(seen)
    print("本轮新增", total, "条参考 ->", OUT)
    return total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic", default="", help="只查这一个话题")
    ap.add_argument("--top", type=int, default=TOP_TOPICS, help="一次查几个热榜话题")
    ap.add_argument("--loop", action="store_true", help="常驻循环, 每小时跑一遍")
    ap.add_argument("--board", default=str(BOARD), help="热榜快照文件路径")
    ap.add_argument("--out", default="", help="参考文件输出路径")
    args = ap.parse_args()
    if args.loop:
        print("循环模式: 每小时跑一遍, Ctrl+C 退出")
        while True:
            try:
                run_once(args.board, args.out, args.top, args.topic)
            except KeyboardInterrupt:
                print("已手动停止")
                return
            except Exception as e:
                print("本轮出错, 下轮继续:", e.__class__.__name__, str(e)[:80])
            time.sleep(3600)
    else:
        run_once(args.board, args.out, args.top, args.topic)


if __name__ == "__main__":
    main()
