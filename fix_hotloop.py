# -*- coding: utf-8 -*-
# fix_hotloop.py - 热榜二创接入自动循环 + 国外新闻暂停开关:
#   1 每轮开始时自动读 热榜文件夹 里的 热榜最新.txt 挑话题写一篇热榜二创
#     (连火X轮的优先, 同轮数按榜单名次; 写过的记进 hot_written.json 永不重写)
#   2 配置里加 rss_enabled=false: 只写热榜, 不抓不发国外新闻(你现在要的模式)
#   写完的热榜二创存在 文章 目录下的 热榜二创 文件夹
#   想恢复国外新闻: news_config.json 里把 "rss_enabled": false 改成 true
# 用法: python fix_hotloop.py   (可重复运行, 打过的自动跳过)
import base64
import json
import time
from pathlib import Path

PAYLOADS = [
    ('# hotloop1', 'class SkipReason(Exception):', 'def run_once(cfg, cat_filter=None):', 'IyBob3Rsb29wMQpIT1RfU1RBVEVfUEFUSCA9IEJBU0VfRElSIC8gImhvdF93cml0dGVuLmpzb24iCgoKZGVmIGhvdF9sb2FkX3N0YXRlKCk6CiAgICBpZiBIT1RfU1RBVEVfUEFUSC5leGlzdHMoKToKICAgICAgICB0cnk6CiAgICAgICAgICAgIGQgPSBqc29uLmxvYWRzKEhPVF9TVEFURV9QQVRILnJlYWRfdGV4dChlbmNvZGluZz0idXRmLTgiKSkKICAgICAgICAgICAgaWYgaXNpbnN0YW5jZShkLCBkaWN0KToKICAgICAgICAgICAgICAgIHJldHVybiBkCiAgICAgICAgZXhjZXB0IEV4Y2VwdGlvbjoKICAgICAgICAgICAgcGFzcwogICAgcmV0dXJuIHt9CgoKZGVmIGhvdF9zYXZlX3N0YXRlKHN0KToKICAgIHRyeToKICAgICAgICBIT1RfU1RBVEVfUEFUSC53cml0ZV90ZXh0KGpzb24uZHVtcHMoc3QsIGVuc3VyZV9hc2NpaT1GYWxzZSksIGVuY29kaW5nPSJ1dGYtOCIpCiAgICBleGNlcHQgRXhjZXB0aW9uOgogICAgICAgIHBhc3MKCgpkZWYgaG90X3JlYWRfYm9hcmQoY2ZnKToKICAgICIiIuivu+eDreamnOacgOaWsC50eHQgLT4gWyjov57ngavova7mlbAsIOWQjeasoSwg6K+d6aKY5qCH6aKYKSwgLi4uXTsg5paH5Lu25LiN5a2Y5ZyoL+ino+aekOS4jeWHuui/lOWbnltdIiIiCiAgICBwID0gUGF0aChjZmcuZ2V0KCJvdXRfZGlyIikgb3IgIi4iKSAvICLng63mppwiIC8gIueDreamnOacgOaWsC50eHQiCiAgICB0cnk6CiAgICAgICAgdHh0ID0gcC5yZWFkX3RleHQoZW5jb2Rpbmc9InV0Zi04IikKICAgIGV4Y2VwdCBFeGNlcHRpb246CiAgICAgICAgcHJpbnQoIiAgW+eDreamnF0g5rKh5om+5YiwIiwgc3RyKHApLCAiIChob3RfZ3JhYi5weei/mOayoei3kei/h+aIluayoeW8gGxvb3A/KSIpCiAgICAgICAgcmV0dXJuIFtdCiAgICBvdXQgPSBbXQogICAgZm9yIGxuIGluIHR4dC5zcGxpdGxpbmVzKCk6CiAgICAgICAgcyA9IGxuLnN0cmlwKCkKICAgICAgICBpZiBsZW4ocykgPCAzIG9yIG5vdCBzWzBdLmlzZGlnaXQoKToKICAgICAgICAgICAgY29udGludWUKICAgICAgICBpID0gMAogICAgICAgIHdoaWxlIGkgPCBsZW4ocykgYW5kIHNbaV0uaXNkaWdpdCgpOgogICAgICAgICAgICBpICs9IDEKICAgICAgICBpZiBpID49IGxlbihzKSBvciBzW2ldICE9ICIgIjoKICAgICAgICAgICAgY29udGludWUKICAgICAgICByYW5rID0gaW50KHNbOmldKQogICAgICAgIHJlc3QgPSBzW2k6XS5zdHJpcCgpCiAgICAgICAgZmlyZSA9IDAKICAgICAgICBpZiByZXN0LnN0YXJ0c3dpdGgoIlvngasiKSBhbmQgIui9rl0iIGluIHJlc3Q6CiAgICAgICAgICAgIGogPSByZXN0LmZpbmQoIui9rl0iKQogICAgICAgICAgICBtaWQgPSByZXN0WzI6al0KICAgICAgICAgICAgaWYgbWlkLmlzZGlnaXQoKToKICAgICAgICAgICAgICAgIGZpcmUgPSBpbnQobWlkKQogICAgICAgICAgICByZXN0ID0gcmVzdFtqICsgMjpdLnN0cmlwKCkKICAgICAgICBpZiByZXN0OgogICAgICAgICAgICBvdXQuYXBwZW5kKChmaXJlLCByYW5rLCByZXN0KSkKICAgIHJldHVybiBvdXQKCgpkZWYgcnVuX2hvdF9yb3VuZChjZmcpOgogICAgIiIi5q+P6L2u6Ieq5Yqo5LuO54Ot5qac5oyR6K+d6aKY5YaZ54Ot5qac5LqM5Yib44CCCiAgICDkvJjlhYjlhpnov57ngavova7mlbDlpJrnmoQo5oyB57ut5LiK5qacPeecn+a1gemHjyk7IOWGmei/h+eahOivnemimOiusOi/m2hvdF93cml0dGVuLmpzb27msLjkuI3ph43lhpnjgIIKICAgIG5ld3NfY29uZmlnLmpzb27ph4zliqAgImhvdF9lbmFibGVkIjogZmFsc2Ug5Y+v5YWz5o6JOyBob3RfcGVyX3JvdW5kPeavj+i9ruWGmeWHoOevhzsgaG90X21pbl9maXJlPeacgOWwkei/nueBq+WHoOi9ruaJjeWGmSIiIgogICAgaWYgY2ZnLmdldCgiaG90X2VuYWJsZWQiKSBpcyBGYWxzZToKICAgICAgICByZXR1cm4gMAogICAgcGVyID0gaW50KGNmZy5nZXQoImhvdF9wZXJfcm91bmQiKSBvciAxKQogICAgbWluX2ZpcmUgPSBpbnQoY2ZnLmdldCgiaG90X21pbl9maXJlIikgb3IgMikKICAgIGJvYXJkID0gaG90X3JlYWRfYm9hcmQoY2ZnKQogICAgaWYgbm90IGJvYXJkOgogICAgICAgIHJldHVybiAwCiAgICBzdCA9IGhvdF9sb2FkX3N0YXRlKCkKICAgIHBvb2wgPSBbdCBmb3IgdCBpbiBib2FyZCBpZiB0WzJdIG5vdCBpbiBzdF0KICAgIGlmIG5vdCBwb29sOgogICAgICAgIHJldHVybiAwCiAgICBxdWFsaWZpZWQgPSBbdCBmb3IgdCBpbiBwb29sIGlmIHRbMF0gPj0gbWluX2ZpcmVdCiAgICBpZiBxdWFsaWZpZWQ6CiAgICAgICAgcG9vbCA9IHF1YWxpZmllZCAgICMg6L+Y5pyJ6L+e54Gr6K+d6aKY5rKh5YaZ5pe25Y+q5YaZ6L+e54Gr55qEOyDov57ngavnmoTlhajlhpnlrozkuobmiY3mjInlkI3mrKHlhZzlupXlhpnmlrDor53popgKICAgIHBvb2wgPSBzb3J0ZWQocG9vbCwga2V5PWxhbWJkYSB0OiAoLXRbMF0sIHRbMV0pKQogICAgZG9uZV9uID0gMAogICAgZm9yIGZpcmUsIHJhbmssIHRvcGljIGluIHBvb2w6CiAgICAgICAgaWYgZG9uZV9uID49IHBlcjoKICAgICAgICAgICAgYnJlYWsKICAgICAgICBpZiB0b3BpYyBpbiBzdDoKICAgICAgICAgICAgY29udGludWUKICAgICAgICBwcmludCgiIikKICAgICAgICBwcmludCgiPj4+IOeDreamnOiHquWKqOS6jOWImyBbIiArICgoIueBqyIgKyBzdHIoZmlyZSkgKyAi6L2uIikgaWYgZmlyZSBlbHNlICLmlrDkuIrmppwiKSArICJdOiIsIHRvcGljWzo1MF0pCiAgICAgICAgdHJ5OgogICAgICAgICAgICByZXdyaXRlX2hvdF90b3BpYyhjZmcsIHRvcGljKQogICAgICAgICAgICBzdFt0b3BpY10gPSBpbnQodGltZS50aW1lKCkpCiAgICAgICAgICAgIGhvdF9zYXZlX3N0YXRlKHN0KQogICAgICAgICAgICBkb25lX24gKz0gMQogICAgICAgIGV4Y2VwdCBBSUJ1c3kgYXMgZToKICAgICAgICAgICAgcHJpbnQoIiAiLCBlLCAiKOeDreamnOS6jOWIm+eVmeWIsOS4i+S4gOi9ruWGjeivlSkiKQogICAgICAgICAgICBicmVhawogICAgICAgIGV4Y2VwdCBFeGNlcHRpb24gYXMgZToKICAgICAgICAgICAgcHJpbnQoIiAg54Ot5qac6L+Z56+H5Ye65LqG6Zeu6aKYLCDorrDotKbot7Pov4c6IiwgZS5fX2NsYXNzX18uX19uYW1lX18sIHN0cihlKVs6ODBdKQogICAgICAgICAgICBzdFt0b3BpY10gPSBpbnQodGltZS50aW1lKCkpCiAgICAgICAgICAgIGhvdF9zYXZlX3N0YXRlKHN0KQogICAgICAgICAgICBkb25lX24gKz0gMQogICAgcmV0dXJuIGRvbmVfbgoKCmNsYXNzIFNraXBSZWFzb24oRXhjZXB0aW9uKToKICAgICIiIuaWh+eroOacrOi6q+eahOmXrumimCjmipPkuI3liLAv5aSq55+t562JKSwg55u05o6l5pS+5byD6K+l5p2hIiIiCgoKIyDov57nu60y6L2u5aSx6LSlIC0+IOawuOS5heaUvuW8g+ivpeadoSjpgb/lhY3mr4/ova7pg73mkp7lkIzkuIDpnaLlopkpCkZBSUxfQ09VTlRTID0ge30='),
    ('# hotloop2', '    seen = seen_load()', '    keys = [k for k in (cfg.get("category_keys")', 'ICAgIHNlZW4gPSBzZWVuX2xvYWQoKQogICAgIyBob3Rsb29wMjog5q+P6L2u5YWI6Ieq5Yqo5YaZ54Ot5qac5LqM5YibKOi/nueBq+ivnemimOS8mOWFiCksIOWGjeaKk+WbveWkluaWsOmXuwogICAgIyDlhbPpl63ng63mppw6IG5ld3NfY29uZmlnLmpzb27ph4zliqAgImhvdF9lbmFibGVkIjogZmFsc2UgOyDmr4/ova7nr4fmlbA6ICJob3RfcGVyX3JvdW5kIjogMQogICAgdHJ5OgogICAgICAgIHJ1bl9ob3Rfcm91bmQoY2ZnKQogICAgZXhjZXB0IEV4Y2VwdGlvbiBhcyBfaGU6CiAgICAgICAgcHJpbnQoIiAg54Ot5qac5LqM5Yib6L+Z6L2u5rKh5YaZ5oiQKOS4jeW9seWTjeato+W4uOaKk+WPlik6IiwgX2hlLl9fY2xhc3NfXy5fX25hbWVfXykKICAgIGlmIGNmZy5nZXQoInJzc19lbmFibGVkIikgaXMgRmFsc2U6CiAgICAgICAgcHJpbnQoInJzc19lbmFibGVkPWZhbHNlOiDmnKzova7lj6rlhpnng63mppzkuozliJssIOS4jeaKk+WbveWkluaWsOmXuyIpCiAgICAgICAgc2Vlbl9zYXZlKHNlZW4pCiAgICAgICAgcmV0dXJuIDA='),
    ('# hotloop3', '    "fresh_hours": 6,', '    "ai_api_key":', 'ICAgICJmcmVzaF9ob3VycyI6IDYsCiAgICAjIGhvdGxvb3AzOiDng63mppzmqKHlvI/pu5jorqTlvIA7IHJzc19lbmFibGVkPWZhbHNlPeWPquWGmeeDreamnOS4jeaKk+WbveWkluaWsOmXuyjmlLl0cnVl5oGi5aSNKQogICAgImhvdF9lbmFibGVkIjogVHJ1ZSwKICAgICJob3RfcGVyX3JvdW5kIjogMSwKICAgICJob3RfbWluX2ZpcmUiOiAyLAogICAgInJzc19lbmFibGVkIjogRmFsc2Us'),
]


def fix_config(cfgp):
    """给 news_config.json 写入热榜模式开关: 热榜开启, 每轮1篇, 连火2轮才写, 国外新闻暂停"""
    if not cfgp.exists():
        print('[OK] news_config.json 还不存在, 首次跑主程序时会自动生成(默认就是热榜模式)')
        return
    try:
        cfg = json.loads(cfgp.read_text(encoding='utf-8'))
    except Exception as e:
        print('[停] news_config.json 读不出来, 不动它(配置补丁跳过):', str(e)[:80])
        return
    if not isinstance(cfg, dict):
        print('[停] news_config.json 格式不对, 不动它(配置补丁跳过)')
        return
    changed = []
    if int(cfg.get('hot_per_round') or 0) != 1:
        cfg['hot_per_round'] = 1
        changed.append('每轮热榜1篇')
    if int(cfg.get('hot_min_fire') or 0) != 2:
        cfg['hot_min_fire'] = 2
        changed.append('连火2轮才写')
    if cfg.get('hot_enabled') is not True:
        cfg['hot_enabled'] = True
        changed.append('热榜模式开')
    if cfg.get('rss_enabled') is not False:
        cfg['rss_enabled'] = False
        changed.append('国外新闻暂停')
    if not changed:
        print('[OK] 配置已是热榜模式, 跳过')
        return
    bak = cfgp.with_name(cfgp.name + '.bak_hotloop' + str(int(time.time())))
    bak.write_text(cfgp.read_text(encoding='utf-8'), encoding='utf-8')
    cfgp.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding='utf-8')
    print('[补丁] 配置更新:', ', '.join(changed))
    print('[备份] 原配置存为', bak.name)


def main():
    p = Path(__file__).resolve().parent / 'news_pipeline.py'
    if not p.exists():
        print('[停] 没找到 news_pipeline.py, 请把本文件放在 D:' + chr(92) + 'autotrade 下再运行')
        return
    fix_config(p.with_name('news_config.json'))
    orig = p.read_text(encoding='utf-8')
    try:
        compile(orig, 'news_pipeline.py', 'exec')
    except SyntaxError as e:
        lines = orig.split(chr(10))
        ln = lines[e.lineno - 1] if 0 < e.lineno <= len(lines) else ''
        print('[停] 原 news_pipeline.py 本身就编译不过, 行', e.lineno, repr(ln))
        return
    if '# newshot2' not in orig:
        print('[停] 请先运行 fix_newshot.py (热榜二创的写作功能在里面), 再运行本补丁')
        return
    t = orig
    changed = 0
    for mark, start, end, b64 in PAYLOADS:
        if mark in t:
            print('[OK]', mark[2:], '已打过, 跳过')
            continue
        new = base64.b64decode(b64).decode('utf-8').strip(chr(10))
        lines = t.split(chr(10))
        i1 = -1
        i2 = -1
        for i, ln in enumerate(lines):
            if ln.startswith(start) and i1 < 0:
                i1 = i
            if ln.startswith(end) and i2 < 0:
                i2 = i
        if i1 < 0 or i2 < 0 or i2 <= i1:
            print('[停] 没找到替换边界:', start, '->', end, ' (news_pipeline.py 版本不对?)')
            return
        t = chr(10).join(lines[:i1]).rstrip() + chr(10) + chr(10) + chr(10) + new.strip(chr(10)) + chr(10) + chr(10) + chr(10) + chr(10).join(lines[i2:])
        changed += 1
        print('[补丁]', mark[2:], '已替换:', start)
    if changed == 0:
        print('[完成] 全部补丁都已打过, 无需操作')
        return
    try:
        compile(t, 'news_pipeline.py', 'exec')
    except SyntaxError as e:
        lines = t.split(chr(10))
        ln = lines[e.lineno - 1] if 0 < e.lineno <= len(lines) else ''
        print('[停] 打补丁后编译失败, 已放弃写盘. 行', e.lineno, repr(ln))
        return
    bak = p.with_name(p.name + '.bak_hotloop' + str(int(time.time())))
    bak.write_text(orig, encoding='utf-8')
    p.write_text(t, encoding='utf-8')
    print('[备份] 原文件存为', bak.name)
    print('[完成] 直接重跑 python ./news_pipeline.py:')
    print('  每轮先自动写热榜二创(连火话题优先), 国外新闻已暂停不再抓')


if __name__ == '__main__':
    main()
