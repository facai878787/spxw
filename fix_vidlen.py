# -*- coding: utf-8 -*-
# fix_vidlen.py - 时长修复:
#   1 max_stories 改为 6 条 (原配置自动备份)
#   2 每条解说加长到约130字 (6条约800字 => 成片3分钟上下)
#   3 6小时内不够6条时, 自动从24小时内补足6条凑时长(日志会写明补了几条)
#   4 顺手消掉合成时的Pillow弃用警告
# 用法: python fix_vidlen.py   (可重复运行, 打过的自动跳过)
import base64
import json
import time
from pathlib import Path

PAYLOADS = [
    ('# vidstyle2', 'def build_script_txt', 'def split_sents', 'IyB2aWRzdHlsZTIKZGVmIGJ1aWxkX3NjcmlwdF90eHQoc3Rvcmllcyk6CiAgICBsaW5lcyA9IFsn5L2g5piv5Zu96ZmF5paw6Ze76KeG6aKR6Kej6K+05ZGY44CC55So5aSn55m96K+d6K6yLCDlg4/ot5/mnIvlj4vogYrlpKnkuIDmoLcsIOaZrumAmuS6uuS4gOWQrOWwseaHguOAguavj+adoee0oOadkOmZhOacieS4gOauteinhumikeWOn+aWhyjoi7Hmlofoh6rliqjlrZfluZUsIOWPr+iDveacieivhuWIq+mUmeivrynjgIInXQogICAgbG8gPSBsZW4oc3RvcmllcykgKiAxMjAKICAgIGhpID0gbGVuKHN0b3JpZXMpICogMTQwCiAgICBsaW5lcy5hcHBlbmQoJ+imgeaxgjog5oC75YWxJyArIHN0cihsbykgKyAn5YiwJyArIHN0cihoaSkgKyAn5a2XKOWFsScgKyBzdHIobGVuKHN0b3JpZXMpKSArICfmnaHmlrDpl7ssIOavj+adoee6pjEzMOWtlyk7IOW8gOWcuueZveS4gOWPpeivneeCueaYjui/meaYr+S7iuaXpeWbvemZheaWsOmXu+eugOaKpTsnKQogICAgbGluZXMuYXBwZW5kKCfmr4/mnaHmlrDpl7s6IOWFiOeUqDHliLAy5Y+l5Lit5paH5oqK5Y6f5paH5oSP5oCd57+76K+R6K6y5YeGKOiwgeOAgeWPkeeUn+S6huS7gOS5iOOAgeWFs+mUruaVsOWtlyk7JykKICAgIGxpbmVzLmFwcGVuZCgn5YaN6K+05aSn55m96K+d5Y+j6K+t6Kej6K+76IOM5pmv5oiW5b2x5ZONKOivtOS6uuivnSwg5pmu6YCa5Lq65LiA5ZCs5bCx5oeCKTsg5Y6f5paH5aSq55+t5oiW55yL5LiN5oeC5bCx5oyJ5qCH6aKY566A5LuL5YaZLCDkuI3opoHnvJbpgKA7JykKICAgIGxpbmVzLmFwcGVuZCgn5p2h5LiO5p2h5LmL6Ze06Ieq54S26L+H5rihOyDnu5PlsL7kuIDlj6Xor53lvJXlr7zlhbPms6go5piO5aSp57un57ut5bim5L2g55yLKeOAgicpCiAgICBsaW5lcy5hcHBlbmQoJ+S4jeWHuueOsOadpea6kOOAgee8luivkeOAgeiusOiAheWQjeOAgee9keWdgOOAguS4jeimgeagh+mimOOAgeS4jeimgeW6j+WPt+OAgeS4jeimgeihqOaDheOAgeS4jeimgeS7u+S9leino+mHiiwg5Y+q6L6T5Ye65q2j5paH44CC57Sg5p2QOicpCiAgICBmb3IgaSwgciBpbiBlbnVtZXJhdGUoc3RvcmllcywgMSk6CiAgICAgICAgbGluZXMuYXBwZW5kKHN0cihpKSArICcuIFsnICsgci5nZXQoJ2NoYW5uZWwnLCAnJykucnNwbGl0KCcvJywgMilbLTJdICsgJ10gJyArIHJbJ3RpdGxlJ10pCiAgICAgICAgZCA9IHJlLnN1YignaHR0cHM/Oi8vW14gXSsnLCAnICcsIHIuZ2V0KCdkZXNjJywgJycpKQogICAgICAgIGQgPSByZS5zdWIoJ1snICsgY2hyKDkpICsgY2hyKDEwKSArIGNocigxMykgKyAnIF0rJywgJyAnLCBkKS5zdHJpcCgpCiAgICAgICAgaWYgZDoKICAgICAgICAgICAgbGluZXMuYXBwZW5kKCcgICDnroDku4s6ICcgKyBkWzoyMDBdKQogICAgICAgIGVuID0gKHIuZ2V0KCdlbicpIG9yICcnKS5zdHJpcCgpCiAgICAgICAgaWYgZW46CiAgICAgICAgICAgIGxpbmVzLmFwcGVuZCgnICAg6KeG6aKR5Y6f5paHKOiLseaWhywg5pGY6YCJKTogJyArIGVuWzoxNTAwXSkKICAgICAgICBlbHNlOgogICAgICAgICAgICBsaW5lcy5hcHBlbmQoJyAgIOinhumikeWOn+aWhzogKOayoeaLv+WIsOWtl+W5lSwg5oyJ5qCH6aKY566A5LuL5YaZKScpCiAgICByZXR1cm4gYWlfY2FsbChjaHIoMTApLmpvaW4obGluZXMpKQoKCg=='),
    ('# vidfresh3', 'def pick_stories', 'def download_clip', 'IyB2aWRmcmVzaDMKZGVmIHBpY2tfc3Rvcmllcyhjb29raWVzKToKICAgIGZyZXNoID0gaW50KENGRy5nZXQoJ2ZyZXNoX2hvdXJzJywgNikpCiAgICB1c2VkID0gc2V0KGxvYWRfanNvbihTVEFURV9QQVRILCB7fSkuZ2V0KCdkb25lJywge30pLmtleXMoKSkKICAgIHBvb2wgPSBbXQogICAgZm9yIGNoIGluIENGR1snY2hhbm5lbHMnXToKICAgICAgICByb3dzID0gbGlzdF9jaGFubmVsKGNoLCBjb29raWVzKQogICAgICAgIGxvZygn6aKR6YGTICcgKyBjaC5yc3BsaXQoJy8nLCAyKVstMl0gKyAnIOaKk+WIsCAnICsgc3RyKGxlbihyb3dzKSkgKyAnIOadoScpCiAgICAgICAgZm9yIHIgaW4gcm93czoKICAgICAgICAgICAgaWYgclsnaWQnXSBpbiB1c2VkOgogICAgICAgICAgICAgICAgY29udGludWUKICAgICAgICAgICAgaWYgbm90ICg0NSA8PSByWydkdXInXSA8PSA5MDApOgogICAgICAgICAgICAgICAgY29udGludWUKICAgICAgICAgICAgclsnY2hhbm5lbCddID0gY2gKICAgICAgICAgICAgcG9vbC5hcHBlbmQocikKICAgIHBvb2wuc29ydChrZXk9bGFtYmRhIHI6IHN0cihyLmdldCgndHMnKSBvciByWydpZCddKSwgcmV2ZXJzZT1UcnVlKQoKICAgIGRlZiBjb2xsZWN0KGhvdXJzLCBjYXAsIHNraXBfaWRzKToKICAgICAgICBkZXRhaWwgPSBbXQogICAgICAgIHBlcl9jaCA9IHt9CiAgICAgICAgbl9vbGQgPSAwCiAgICAgICAgbl9mYWlsID0gMAogICAgICAgIGxpbWl0ID0gY2FwICogOCArIDEwCiAgICAgICAgZm9yIHIgaW4gcG9vbDoKICAgICAgICAgICAgaWYgbGVuKGRldGFpbCkgPj0gY2FwIG9yIGxlbihkZXRhaWwpICsgbl9vbGQgKyBuX2ZhaWwgPj0gbGltaXQ6CiAgICAgICAgICAgICAgICBicmVhawogICAgICAgICAgICBpZiByWydpZCddIGluIHNraXBfaWRzOgogICAgICAgICAgICAgICAgY29udGludWUKICAgICAgICAgICAgaWYgcGVyX2NoLmdldChyWydjaGFubmVsJ10sIDApID49IDI6CiAgICAgICAgICAgICAgICBjb250aW51ZQogICAgICAgICAgICBqID0gdmlkZW9fZGV0YWlsKHJbJ2lkJ10sIGNvb2tpZXMpCiAgICAgICAgICAgIGlmIG5vdCBqOgogICAgICAgICAgICAgICAgbl9mYWlsICs9IDEKICAgICAgICAgICAgICAgIGNvbnRpbnVlCiAgICAgICAgICAgIHRzID0gc3RyKGouZ2V0KCd0aW1lc3RhbXAnKSBvciByLmdldCgndHMnKSBvciAnJykKICAgICAgICAgICAgb2sgPSBGYWxzZQogICAgICAgICAgICBpZiB0cy5yZXBsYWNlKCcuJywgJycpLmlzZGlnaXQoKToKICAgICAgICAgICAgICAgIGFnZSA9ICh0aW1lLnRpbWUoKSAtIGZsb2F0KHRzKSkgLyAzNjAwLjAKICAgICAgICAgICAgICAgIG9rID0gMCA8PSBhZ2UgPD0gaG91cnMKICAgICAgICAgICAgICAgIGlmIG5vdCBvazoKICAgICAgICAgICAgICAgICAgICBuX29sZCArPSAxCiAgICAgICAgICAgICAgICAgICAgY29udGludWUKICAgICAgICAgICAgZWxzZToKICAgICAgICAgICAgICAgIHVkID0gc3RyKGouZ2V0KCd1cGxvYWRfZGF0ZScpIG9yICcnKQogICAgICAgICAgICAgICAgZDAgPSAoZGF0ZS50b2RheSgpIC0gdGltZWRlbHRhKGRheXM9KDEgaWYgaG91cnMgPiAxMiBlbHNlIDApKSkuc3RyZnRpbWUoJyVZJW0lZCcpCiAgICAgICAgICAgICAgICBpZiB1ZCAhPSBkMDoKICAgICAgICAgICAgICAgICAgICBuX29sZCArPSAxCiAgICAgICAgICAgICAgICAgICAgY29udGludWUKICAgICAgICAgICAgclsndGl0bGUnXSA9IGouZ2V0KCd0aXRsZScpIG9yIHJbJ3RpdGxlJ10KICAgICAgICAgICAgclsnZGVzYyddID0gKGouZ2V0KCdkZXNjcmlwdGlvbicpIG9yICcnKVs6NTAwXQogICAgICAgICAgICByWydkdXInXSA9IGludChqLmdldCgnZHVyYXRpb24nKSBvciByWydkdXInXSkKICAgICAgICAgICAgcGVyX2NoW3JbJ2NoYW5uZWwnXV0gPSBwZXJfY2guZ2V0KHJbJ2NoYW5uZWwnXSwgMCkgKyAxCiAgICAgICAgICAgIGRldGFpbC5hcHBlbmQocikKICAgICAgICAgICAgc2tpcF9pZHMuYWRkKHJbJ2lkJ10pCiAgICAgICAgICAgIGxvZygn6YCJ5LitOiAnICsgclsndGl0bGUnXVs6NjBdKQogICAgICAgIGxvZygn6L+Z5LiA6L2uKOmZkCcgKyBzdHIoaG91cnMpICsgJ+Wwj+aXtuWGhSk6IOmAieS4rSAnICsgc3RyKGxlbihkZXRhaWwpKSArICcg5p2hLCDlpKrml6fnmoQgJyArIHN0cihuX29sZCkgKyAnIOadoSwg6K+m5oOF5ouJ5LiN5Yiw55qEICcgKyBzdHIobl9mYWlsKSArICcg5p2hJykKICAgICAgICByZXR1cm4gZGV0YWlsCgogICAgcGlja2VkID0gc2V0KCkKICAgIGRldGFpbCA9IGNvbGxlY3QoZnJlc2gsIENGR1snbWF4X3N0b3JpZXMnXSwgcGlja2VkKQogICAgaWYgbGVuKGRldGFpbCkgPCBDRkdbJ21heF9zdG9yaWVzJ106CiAgICAgICAgbG9nKCcgICAnICsgc3RyKGZyZXNoKSArICflsI/ml7blhoXlj6rmnIkgJyArIHN0cihsZW4oZGV0YWlsKSkgKyAnIOadoSwg5LuOMjTlsI/ml7blhoXooaUgJyArIHN0cihDRkdbJ21heF9zdG9yaWVzJ10gLSBsZW4oZGV0YWlsKSkgKyAnIOadoeWHkeaXtumVvycpCiAgICAgICAgZGV0YWlsICs9IGNvbGxlY3QoMjQsIENGR1snbWF4X3N0b3JpZXMnXSAtIGxlbihkZXRhaWwpLCBwaWNrZWQpCiAgICByZXR1cm4gZGV0YWlsCgojIHZpZGxpbTEKCgojIHZpZGxpbTI='),
    ('# vidsub3', 'def ff_subs_visible', 'def ff_esc_path', 'IyB2aWRzdWIzCmRlZiBmZl9zdWJzX3Zpc2libGUoZmYsIGJhc2UsIG91dCwgYXQsIGRheV9kaXIpOgogICAgZjEgPSBkYXlfZGlyIC8gJ2Noa19iYXNlLnBuZycKICAgIGYyID0gZGF5X2RpciAvICdjaGtfb3V0LnBuZycKICAgIGlmIG5vdCBmZl9mcmFtZV9hdChmZiwgYmFzZSwgYXQsIGYxLCBkYXlfZGlyKToKICAgICAgICByZXR1cm4gVHJ1ZQogICAgaWYgbm90IGZmX2ZyYW1lX2F0KGZmLCBvdXQsIGF0LCBmMiwgZGF5X2Rpcik6CiAgICAgICAgcmV0dXJuIFRydWUKICAgIHJhdGlvID0gLTEuMAogICAgdHJ5OgogICAgICAgIGZyb20gUElMIGltcG9ydCBJbWFnZQogICAgICAgIGltMSA9IEltYWdlLm9wZW4oc3RyKGYxKSkuY29udmVydCgnTCcpCiAgICAgICAgaW0yID0gSW1hZ2Uub3BlbihzdHIoZjIpKS5jb252ZXJ0KCdMJykKICAgICAgICB3ID0gbWluKGltMS5zaXplWzBdLCBpbTIuc2l6ZVswXSkKICAgICAgICBoID0gbWluKGltMS5zaXplWzFdLCBpbTIuc2l6ZVsxXSkKICAgICAgICBib3ggPSAoMCwgaW50KGggKiAwLjcyKSwgdywgaCkKICAgICAgICBjMSA9IGltMS5jcm9wKGJveCkKICAgICAgICBjMiA9IGltMi5jcm9wKGJveCkKICAgICAgICB0cnk6CiAgICAgICAgICAgIGQxID0gbGlzdChjMS5nZXRfZmxhdHRlbmVkX2RhdGEoKSkKICAgICAgICAgICAgZDIgPSBsaXN0KGMyLmdldF9mbGF0dGVuZWRfZGF0YSgpKQogICAgICAgIGV4Y2VwdCBFeGNlcHRpb246CiAgICAgICAgICAgIGQxID0gbGlzdChjMS5nZXRkYXRhKCkpCiAgICAgICAgICAgIGQyID0gbGlzdChjMi5nZXRkYXRhKCkpCiAgICAgICAgaWYgZDEgYW5kIGxlbihkMSkgPT0gbGVuKGQyKToKICAgICAgICAgICAgbiA9IDAKICAgICAgICAgICAgZm9yIGEsIGIgaW4gemlwKGQxLCBkMik6CiAgICAgICAgICAgICAgICBpZiBhYnMoYSAtIGIpID4gNDA6CiAgICAgICAgICAgICAgICAgICAgbiArPSAxCiAgICAgICAgICAgIHJhdGlvID0gbiAvIGZsb2F0KGxlbihkMSkpCiAgICBleGNlcHQgRXhjZXB0aW9uOgogICAgICAgIHJhdGlvID0gLTEuMAogICAgdHJ5OgogICAgICAgIGYxLnVubGluaygpCiAgICAgICAgZjIudW5saW5rKCkKICAgIGV4Y2VwdCBFeGNlcHRpb246CiAgICAgICAgcGFzcwogICAgaWYgcmF0aW8gPCAwOgogICAgICAgIHJldHVybiBUcnVlCiAgICByZXR1cm4gcmF0aW8gPiAwLjAwOA=='),
]


def fix_config(cfgp):
    existed = cfgp.exists()
    try:
        cfg = json.loads(cfgp.read_text(encoding='utf-8')) if existed else {}
    except Exception:
        cfg = {}
    if not isinstance(cfg, dict):
        cfg = {}
    if cfg.get('max_stories') == 6 and existed:
        print('[OK] max_stories 已是 6')
        return
    if existed:
        bak = cfgp.with_name(cfgp.name + '.bak_vidlen' + str(int(time.time())))
        bak.write_text(cfgp.read_text(encoding='utf-8'), encoding='utf-8')
        print('[备份] 原配置存为', bak.name)
    cfg['max_stories'] = 6
    cfgp.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding='utf-8')
    print('[补丁] max_stories 改为 6' + ('' if existed else ' (新建了 vid_config.json)'))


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
    bak = p.with_name(p.name + '.bak_vidlen' + str(int(time.time())))
    bak.write_text(orig, encoding='utf-8')
    p.write_text(t, encoding='utf-8')
    print('[备份] 原文件存为', bak.name)
    print('[完成] 直接重跑 python ./vid_news.py')


if __name__ == '__main__':
    main()
