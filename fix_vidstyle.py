# -*- coding: utf-8 -*-
# fix_vidstyle.py - 节目形态升级:
#   1 开场白: "欢迎收看, 今天给你讲X条国际新闻" + 点出第一条
#   2 每条新闻开头自动带串场句("第二条新闻..." / "接下来看第三条"), 条与条衔接自然
#   3 max_stories 改为 5 条, 每条约130字 => 成片2分半到3分钟
#   4 下载窗口 100秒 -> 180秒, 每条新闻画面选择余地更大(更多真实场景, 少些讲话镜头)
#   5 新增3个频道: SkyNews / France24英语 / Daily Dose of Internet(生活趣事)
# 用法: python fix_vidstyle.py   (可重复运行, 打过的自动跳过)
import base64
import json
import time
from pathlib import Path

PAYLOADS = [
    ('# vidstyle3', 'def build_script_txt', 'def split_sents', 'IyB2aWRzdHlsZTMKZGVmIGJ1aWxkX3NjcmlwdF90eHQoc3Rvcmllcyk6CiAgICBsaW5lcyA9IFsn5L2g5piv5Zu96ZmF5paw6Ze76KeG6aKR6Kej6K+05ZGY44CC55So5aSn55m96K+d6K6yLCDlg4/ot5/mnIvlj4vogYrlpKnkuIDmoLcsIOaZrumAmuS6uuS4gOWQrOWwseaHguOAguavj+adoee0oOadkOmZhOacieS4gOauteinhumikeWOn+aWhyjoi7Hmlofoh6rliqjlrZfluZUsIOWPr+iDveacieivhuWIq+mUmeivrynjgIInXQogICAgbG8gPSBsZW4oc3RvcmllcykgKiAxMjAKICAgIGhpID0gbGVuKHN0b3JpZXMpICogMTQwCiAgICBsaW5lcy5hcHBlbmQoJ+imgeaxgjog5oC75YWxJyArIHN0cihsbykgKyAn5YiwJyArIHN0cihoaSkgKyAn5a2XKOWFsScgKyBzdHIobGVuKHN0b3JpZXMpKSArICfmnaHmlrDpl7ssIOavj+adoee6pjEzMOWtlyk7JykKICAgIGxpbmVzLmFwcGVuZCgn5byA5Zy655m95Lik5Y+l6K+dOiDmrKLov47mlLbnnIssIOS7iuWkqee7meS9oOiusicgKyBzdHIobGVuKHN0b3JpZXMpKSArICfmnaHlm73pmYXmlrDpl7ssIOmhuuS+v+eCueS4gOS4i+esrOS4gOadoeaYr+S7gOS5iDsnKQogICAgbGluZXMuYXBwZW5kKCfmr4/mnaHmlrDpl7vnmoTlvIDlpLTopoHmnInov4fmuKHlj6XngrnmmI7mnaHmlbAsIOavlOWmgicgKyBjaHIoMzQpICsgJ+esrOS6jOadoeaWsOmXuywgLi4uJyArIGNocigzNCkgKyAn5oiWJyArIGNocigzNCkgKyAn5o6l5LiL5p2l55yL56ys5LiJ5p2hJyArIGNocigzNCkgKyAnLCDorqnkurrmuIXmpZrmjaLmnaHkuoY7JykKICAgIGxpbmVzLmFwcGVuZCgn5q+P5p2h5paw6Ze7OiDlhYjnlKgx5YiwMuWPpeS4reaWh+aKiuWOn+aWh+aEj+aAnee/u+ivkeiusuWHhijosIHjgIHlj5HnlJ/kuobku4DkuYjjgIHlhbPplK7mlbDlrZcpOycpCiAgICBsaW5lcy5hcHBlbmQoJ+WGjeivtOWkp+eZveivneWPo+ivreino+ivu+iDjOaZr+aIluW9seWTjSjor7Tkurror50sIOaZrumAmuS6uuS4gOWQrOWwseaHgik7IOWOn+aWh+WkquefreaIlueci+S4jeaHguWwseaMieagh+mimOeugOS7i+WGmSwg5LiN6KaB57yW6YCgOycpCiAgICBsaW5lcy5hcHBlbmQoJ+acgOWQjuS4gOadoeiusuWujCwg57uT5bC+5LiA5Y+l6K+d5byV5a+85YWz5rOoKOaYjuWkqee7p+e7reW4puS9oOeciynjgIInKQogICAgbGluZXMuYXBwZW5kKCfkuI3lh7rnjrDlnKjmnaXmupDjgIHnvJbor5HjgIHorrDogIXlkI3jgIHnvZHlnYDjgILkuI3opoHmoIfpopjjgIHkuI3opoHluo/lj7fjgIHkuI3opoHooajmg4XjgIHkuI3opoHku7vkvZXop6Pph4osIOWPqui+k+WHuuato+aWh+OAgue0oOadkDonKQogICAgZm9yIGksIHIgaW4gZW51bWVyYXRlKHN0b3JpZXMsIDEpOgogICAgICAgIGxpbmVzLmFwcGVuZChzdHIoaSkgKyAnLiBbJyArIHIuZ2V0KCdjaGFubmVsJywgJycpLnJzcGxpdCgnLycsIDIpWy0yXSArICddICcgKyByWyd0aXRsZSddKQogICAgICAgIGQgPSByZS5zdWIoJ2h0dHBzPzovL1teIF0rJywgJyAnLCByLmdldCgnZGVzYycsICcnKSkKICAgICAgICBkID0gcmUuc3ViKCdbJyArIGNocig5KSArIGNocigxMCkgKyBjaHIoMTMpICsgJyBdKycsICcgJywgZCkuc3RyaXAoKQogICAgICAgIGlmIGQ6CiAgICAgICAgICAgIGxpbmVzLmFwcGVuZCgnICAg566A5LuLOiAnICsgZFs6MjAwXSkKICAgICAgICBlbiA9IChyLmdldCgnZW4nKSBvciAnJykuc3RyaXAoKQogICAgICAgIGlmIGVuOgogICAgICAgICAgICBsaW5lcy5hcHBlbmQoJyAgIOinhumikeWOn+aWhyjoi7HmlocsIOaRmOmAiSk6ICcgKyBlbls6MTUwMF0pCiAgICAgICAgZWxzZToKICAgICAgICAgICAgbGluZXMuYXBwZW5kKCcgICDop4bpopHljp/mloc6ICjmsqHmi7/liLDlrZfluZUsIOaMieagh+mimOeugOS7i+WGmSknKQogICAgcmV0dXJuIGFpX2NhbGwoY2hyKDEwKS5qb2luKGxpbmVzKSkK'),
]
NEW_CHANNELS = [
    'https://www.youtube.com/@SkyNews/videos',
    'https://www.youtube.com/@France24_en/videos',
    'https://www.youtube.com/@DailyDoseOfInternet/videos',
]


def fix_config(cfgp):
    existed = cfgp.exists()
    try:
        cfg = json.loads(cfgp.read_text(encoding='utf-8')) if existed else {}
    except Exception:
        cfg = {}
    if not isinstance(cfg, dict):
        cfg = {}
    changed = []
    chs = [c for c in (cfg.get('channels') or []) if isinstance(c, str)]
    if not chs:
        chs = ['https://www.youtube.com/@Reuters/videos',
               'https://www.youtube.com/@dwnews/videos',
               'https://www.youtube.com/@CNBC/videos',
               'https://www.youtube.com/@aljazeeraenglish/videos']
    for c in NEW_CHANNELS:
        if c not in chs:
            chs.append(c)
            changed.append(c.rsplit('/', 2)[-2])
    if chs:
        cfg['channels'] = chs
    if int(cfg.get('max_stories') or 0) != 5:
        cfg['max_stories'] = 5
        changed.append('max_stories=5')
    if int(cfg.get('clip_seconds') or 0) < 180:
        cfg['clip_seconds'] = 180
        changed.append('clip_seconds=180')
    if not changed and existed:
        print('[OK] 配置已是最新, 跳过')
        return
    if existed:
        bak = cfgp.with_name(cfgp.name + '.bak_vidstyle' + str(int(time.time())))
        bak.write_text(cfgp.read_text(encoding='utf-8'), encoding='utf-8')
        print('[备份] 原配置存为', bak.name)
    cfgp.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding='utf-8')
    print('[补丁] 配置更新: ' + ', '.join(changed))


def main():
    p = Path(__file__).resolve().parent / 'vid_news.py'
    if not p.exists():
        print('[停] 没找到 vid_news.py, 请把本文件放在 D:' + chr(92) + 'autotrade 下再运行')
        return
    fix_config(p.with_name('vid_config.json'))
    orig = p.read_text(encoding='utf-8')
    try:
        compile(orig, 'vid_news.py', 'exec')
    except SyntaxError as e:
        lines = orig.split(chr(10))
        ln = lines[e.lineno - 1] if 0 < e.lineno <= len(lines) else ''
        print('[停] 原 vid_news.py 本身就编译不过, 行', e.lineno, repr(ln))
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
            print('[停] 没找到替换边界:', start, '->', end, ' (vid_news.py 版本不对?)')
            return
        t = chr(10).join(lines[:i1]).rstrip() + chr(10) + chr(10) + chr(10) + new.strip(chr(10)) + chr(10) + chr(10) + chr(10) + chr(10).join(lines[i2:])
        changed += 1
        print('[补丁]', mark[2:], '已替换:', start)
    if changed == 0:
        print('[完成] 全部补丁都已打过, 无需操作')
        return
    try:
        compile(t, 'vid_news.py', 'exec')
    except SyntaxError as e:
        lines = t.split(chr(10))
        ln = lines[e.lineno - 1] if 0 < e.lineno <= len(lines) else ''
        print('[停] 打补丁后编译失败, 已放弃写盘. 行', e.lineno, repr(ln))
        return
    bak = p.with_name(p.name + '.bak_vidstyle' + str(int(time.time())))
    bak.write_text(orig, encoding='utf-8')
    p.write_text(t, encoding='utf-8')
    print('[备份] 原文件存为', bak.name)
    print('[完成] 直接重跑 python ./vid_news.py')


if __name__ == '__main__':
    main()
