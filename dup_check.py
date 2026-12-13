# -*- coding: utf-8 -*-
"""
dup_check.py 发文查重器 v1
用途: 发头条之前, 拿你准备发的中文标题去头条搜索, 看有没有人发过一样或相近的
用法:
  python dup_check.py 一句话中文标题        (查一条)
  python dup_check.py                      (批量: 读 D:/文章/待查重.txt, 一行一个标题)
结果打印在屏幕, 同时存到 D:/文章/查重报告.txt

判定三档:
  [安全]     没找到相像的, 可以发
  [相似]     有人写过同话题, 标题像了一半, 建议换个角度/改标题
  [疑似重复] 撞车了, 别用这个标题
注意: 搜不到不等于没人发过(头条匿名搜索会漏), 但整句标题搜完还显示安全, 撞车概率就很小
"""
import sys
import re
import json
import time
import requests
from pathlib import Path
from difflib import SequenceMatcher

VERSION_TAG = '查重器v1(整句+前缀两路搜/每路翻2页x2轮/六字连击两档判定/安全-相似-疑似重复)'

BASE = Path('D:/autotrade')
IN_PATH = Path('D:/文章/待查重.txt')
OUT_PATH = Path('D:/文章/查重报告.txt')

SIM_WARN = 0.55    # 相似线
SIM_DUP = 0.80     # 疑似重复线
STRONG_FRAG = 6    # 标题里连续6个字都在别人标题里出现 => 强信号

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36',
    'Referer': 'https://so.toutiao.com/',
}
CJK = ''.join(chr(c) for c in range(19968, 40962))


def log(s):
    print(s, flush=True)


def norm(s):
    """只留 中文/字母/数字, 其余全去掉, 再变小写"""
    s = re.sub('<[^>]+>', '', str(s))
    s = re.sub('[^0-9A-Za-z' + CJK + ']', '', s.lower())
    return s


def has_english(s):
    return len(re.findall('[A-Za-z]', str(s))) * 2 > len(norm(str(s)))


def fetch_cards(query, pages=2):
    """搜一个词, 返回卡片列表 [{title, author, url, ts}]"""
    cards = []
    have = set()
    for pn in range(1, pages + 1):
        try:
            r = requests.get(
                'https://so.toutiao.com/search',
                params={'keyword': query, 'pd': 'information', 'dvpf': 'pc', 'page_num': pn},
                headers=HEADERS, timeout=15)
        except Exception as e:
            log('    (搜索出错: ' + str(e)[:60] + ')')
            time.sleep(2)
            continue
        blobs = re.findall(r'data-druid-card-data-id[^>]*application/json[^>]*>(.*?)</script>', r.text, re.S)
        for b in blobs:
            try:
                d = json.loads(b)
            except Exception:
                continue
            dt = d.get('data')
            if not isinstance(dt, dict) or not dt:
                continue
            em = dt.get('emphasized') or {}
            title = re.sub('<[^>]+>', '', str(em.get('title') or dt.get('title') or ''))
            if not title:
                continue
            xg = ((dt.get('data_ext') or {}).get('xigua_extra_info') or {})
            author = str(dt.get('source') or xg.get('pgc_user_name') or '未知作者')
            url = str(dt.get('open_url') or dt.get('share_url') or '')
            if url in have:
                continue
            have.add(url)
            ts = 0
            try:
                ts = int(dt.get('display_time') or 0)
            except Exception:
                pass
            cards.append({'title': title, 'author': author, 'url': url, 'ts': ts})
        time.sleep(0.8)
    return cards


def search_dup(title, pages=2):
    """一个标题查两路(整句+前缀14字) x 2轮(头条搜索结果每轮随机轮换), 合并去重"""
    pool = []
    have = set()
    full = norm(title)
    queries = [str(title).strip()]
    if len(full) > 14:
        queries.append(str(title).strip()[:14])
    for _rnd in range(2):
        for q in queries:
            for it in fetch_cards(q, pages=pages):
                if it['url'] not in have:
                    have.add(it['url'])
                    pool.append(it)
            time.sleep(0.6)
    return pool


def score_of(qn, tn):
    """0到1, 越高越像"""
    if not qn or not tn:
        return 0.0
    s = SequenceMatcher(None, qn, tn).ratio()
    # 六字连击: 你的标题里任意连续6个字原样出现在对方标题里 => 强信号
    hits = 0
    if len(qn) >= STRONG_FRAG:
        for i in range(len(qn) - STRONG_FRAG + 1):
            if qn[i:i + STRONG_FRAG] in tn:
                hits += 1
                if hits >= 2:
                    break
    if hits >= 2:
        s = max(s, 0.84)
    elif hits >= 1:
        s = max(s, 0.60)
    return s


def when_of(ts):
    if not ts:
        return ''
    return time.strftime('%Y-%m-%d', time.localtime(ts))


def check_one(title):
    """返回 (判定, 行列表)"""
    lines = []
    pool = search_dup(title)
    qn = norm(title)
    ranked = []
    for it in pool:
        sc = score_of(qn, norm(it['title']))
        if sc >= SIM_WARN:
            ranked.append((sc, it))
    ranked.sort(key=lambda x: -x[0])
    if not ranked:
        lines.append('判定: [安全] 没搜到相像的文章, 可以发')
        best = []
        for it in pool:
            sc = score_of(qn, norm(it['title']))
            if sc >= 0.30:
                best.append((sc, it))
        if best:
            best.sort(key=lambda x: -x[0])
            sc, it = best[0]
            lines.append('  参考(不像但同词): ' + str(round(sc, 2)) + ' ' + it['author'] + '《' + it['title'][:44] + '》 ' + when_of(it['ts']))
            lines.append('      ' + it['url'][:90])
        return '安全', lines
    sc0, it0 = ranked[0]
    if sc0 >= SIM_DUP:
        verdict = '疑似重复'
    else:
        verdict = '相似'
    lines.append('判定: [' + verdict + '] 最像的一篇 相似度' + str(round(sc0, 2)))
    for sc, it in ranked[:4]:
        lines.append('  ' + str(round(sc, 2)) + ' ' + it['author'] + '《' + it['title'][:46] + '》 ' + when_of(it['ts']))
        lines.append('      ' + it['url'][:90])
    if verdict == '相似':
        lines.append('  建议: 话题已有人写, 换个角度或改标题再发, 直接发容易被压流量')
    if verdict == '疑似重复':
        lines.append('  建议: 撞车了, 这个标题别用')
    return verdict, lines


def main():
    log('[版本] ' + VERSION_TAG)
    log('')
    titles = []
    if len(sys.argv) > 1:
        titles = [' '.join(sys.argv[1:])]
    else:
        if not IN_PATH.exists():
            log('没找到 ' + str(IN_PATH))
            log('批量用法: 新建 D:/文章/待查重.txt, 一行一个中文标题, 然后直接 python dup_check.py')
            log('单条用法: python dup_check.py 这里写你要发的中文标题')
            return
        raw = IN_PATH.read_text(encoding='utf-8', errors='ignore')
        try:
            raw2 = IN_PATH.read_text(encoding='gbk', errors='ignore')
            if raw.count(chr(0xFFFD)) > raw2.count(chr(0xFFFD)):
                raw = raw2
        except Exception:
            pass
        for ln in raw.replace(chr(13), '').split(chr(10)):
            ln = ln.strip()
            if ln:
                titles.append(ln)
    if not titles:
        log('没读到任何标题')
        return
    rep = []
    n_safe = n_warn = n_dup = 0
    for i, t in enumerate(titles, 1):
        log('【' + str(i) + '/' + str(len(titles)) + '】' + t)
        rep.append('【' + str(i) + '】' + t)
        if has_english(t):
            log('  (提醒: 这个标题基本是英文, 头条搜不准, 换成你准备发的中文标题再查)')
        v, lines = check_one(t)
        if v == '安全':
            n_safe += 1
        elif v == '相似':
            n_warn += 1
        else:
            n_dup += 1
        for ln in lines:
            log('  ' + ln)
            rep.append('  ' + ln)
        rep.append('')
        log('')
        time.sleep(1)
    log('=' * 46)
    log('汇总: 安全 ' + str(n_safe) + ' 篇 / 相似 ' + str(n_warn) + ' 篇 / 疑似重复 ' + str(n_dup) + ' 篇')
    rep.append('汇总: 安全 ' + str(n_safe) + ' 篇 / 相似 ' + str(n_warn) + ' 篇 / 疑似重复 ' + str(n_dup) + ' 篇')
    rep.insert(0, '查重时间 ' + time.strftime('%Y-%m-%d %H:%M:%S'))
    try:
        OUT_PATH.write_text(chr(10).join(rep), encoding='utf-8')
        log('报告已存: ' + str(OUT_PATH))
    except Exception as e:
        log('(报告存盘失败: ' + str(e)[:60] + ')')


if __name__ == '__main__':
    main()
