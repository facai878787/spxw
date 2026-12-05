# -*- coding: utf-8 -*-
# hot_grab.py - 头条热榜采集机: 每小时抓一次热榜, 帮你挑"有人看"的题目来二创
#   不碰AI, 只抓榜单
# 用法:
#   python hot_grab.py          抓一次就退出
#   python hot_grab.py loop     每小时自动一轮(窗口开着, 停止按 Ctrl+C)
# 产出:
#   D:/文章/热榜/热榜最新.txt   <- 每轮覆盖, 打开就能看到当前热榜(带上榜次数标记)
#   D:/文章/热榜/热榜记录.txt   <- 每轮追加一份快照, 留档
# 提示: 标了[火X轮]的是连续几个小时都上榜的话题, 二创价值最高
import json
import time
import urllib.request
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent
OUT = Path('D:/文章/热榜')
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36'


def log(s):
    print('[' + datetime.now().strftime('%H:%M:%S') + '] ' + str(s), flush=True)


def load_json(p, dft):
    try:
        return json.loads(p.read_text(encoding='utf-8'))
    except Exception:
        return dft


def fetch_board():
    url = 'https://www.toutiao.com/hot-event/hot-board/?origin=toutiao_pc'
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        j = json.loads(r.read().decode('utf-8', 'ignore'))
    items = j.get('data') or []
    rows = []
    for it in items:
        t = str(it.get('Title') or '').strip()
        if not t:
            continue
        rows.append({'title': t,
                     'hot': int(it.get('HotValue') or 0),
                     'url': str(it.get('Url') or ''),
                     'label': str(it.get('InterestCategory') or it.get('Label') or '')})
    return rows


def one_round():
    OUT.mkdir(parents=True, exist_ok=True)
    stp = BASE / 'hot_grab_state.json'
    st = load_json(stp, {'seen': {}})
    seen = st.get('seen') if isinstance(st.get('seen'), dict) else {}
    now = datetime.now()
    nows = now.strftime('%Y-%m-%d %H:%M')
    try:
        rows = fetch_board()
    except Exception as e:
        log('热榜没抓到: ' + str(e)[:120])
        return 0
    log('热榜抓到 ' + str(len(rows)) + ' 条')
    lines = ['=' * 56, '热榜快照 ' + nows + '  (共' + str(len(rows)) + '条)', '=' * 56]
    for i, r in enumerate(rows[:30], 1):
        s = seen.get(r['title'])
        if s is None:
            seen[r['title']] = {'first': nows, 'count': 1, 'last': nows}
            tag = ''
        else:
            s['count'] = int(s.get('count') or 1) + 1
            s['last'] = nows
            tag = ' [火' + str(s['count']) + '轮]'
        lines.append('%02d%s  %s' % (i, tag, r['title']))
        lines.append('    热度 ' + str(round(r['hot'] / 10000.0)) + '万' + ('  分类:' + r['label'] if r['label'] else '') + '  ' + r['url'])
    txt = chr(10).join(lines) + chr(10)
    (OUT / '热榜最新.txt').write_text(txt, encoding='utf-8')
    with open(OUT / '热榜记录.txt', 'a', encoding='utf-8') as f:
        f.write(txt + chr(10))
    st['seen'] = seen
    stp.write_text(json.dumps(st, ensure_ascii=False), encoding='utf-8')
    fires = sum(1 for r in rows[:30] if seen.get(r['title'], {}).get('count', 1) > 1)
    log('其中连续上榜[火]的话题 ' + str(fires) + ' 个 (二创首选)')
    log('已写入: ' + str(OUT / '热榜最新.txt'))
    return len(rows)


def main():
    log('头条热榜采集机启动')
    one_round()
    if sys_argv_loop():
        while True:
            for left in range(3600, 0, -300):
                time.sleep(min(300, left))
            log('--- 新的一轮 ---')
            one_round()


def sys_argv_loop():
    import sys
    return sys.argv[1:2] == ['loop']


if __name__ == '__main__':
    main()
