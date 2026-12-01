# -*- coding: utf-8 -*-
# fix_vidff.py - ffmpeg崩溃自救:
#   1 YouTube字幕限流(429)时, 等40秒后跳过字幕只下画面, 视频不浪费(AI按标题简介写)
#   2 下载加自动重试(--retries 3), 每档之间歇6秒, 不再连环轰炸YouTube
#   3 原有4档下载顺序保留, 末尾加2档"无字幕"兜底
# 用法: python fix_vidff.py   (可重复运行, 打过自动跳过)
import base64
import time
from pathlib import Path

PAYLOADS = [
    ('# vidlim2', 'def download_clip', 'def strip_subs', 'IyB2aWRsaW0yCmRlZiBkb3dubG9hZF9jbGlwKHIsIGRheV9kaXIsIGNvb2tpZXMpOgogICAgZGVzdCA9IHN0cihkYXlfZGlyIC8gKCdjbGlwXycgKyByWydpZCddICsgJy4lKGV4dClzJykpCiAgICB1cmwgPSAnaHR0cHM6Ly93d3cueW91dHViZS5jb20vd2F0Y2g/dj0nICsgclsnaWQnXQogICAgZm10ID0gWyctZicsICdidipbaGVpZ2h0PD03MjBdK2JhL2JbaGVpZ2h0PD03MjBdL2InXQogICAgc3VicyA9IFsnLS13cml0ZS1hdXRvLXN1YnMnLCAnLS1zdWItbGFuZ3MnLCAnZW4uKicsICctLXN1Yi1mb3JtYXQnLCAnc3J0L3Z0dC9iZXN0J10KICAgIGNvbW1vbiA9IFsnLS1yZXRyaWVzJywgJzMnLCAnLS1mcmFnbWVudC1yZXRyaWVzJywgJzMnXQogICAgc2VjID0gZm10ICsgc3VicyArIFsnLS1kb3dubG9hZC1zZWN0aW9ucycsICcqMC0nICsgc3RyKENGR1snY2xpcF9zZWNvbmRzJ10pLAogICAgICAgICAgICAgICAgICAgICAgICAnLS1mb3JjZS1rZXlmcmFtZXMtYXQtY3V0cyddCiAgICBub3NlYyA9IGZtdCArIFsnLS1kb3dubG9hZC1zZWN0aW9ucycsICcqMC0nICsgc3RyKENGR1snY2xpcF9zZWNvbmRzJ10pXQogICAgcHJvZyA9IFsnLWYnLCAnYltoZWlnaHQ8PTcyMF0vYicsICctLW1heC1maWxlc2l6ZScsICczMDBNJ10KICAgIGZ1bGwgPSBmbXQgKyBzdWJzICsgWyctLW1heC1maWxlc2l6ZScsICc0MDBNJ10KICAgIGxhZGRlciA9IFsoRmFsc2UsIHNlYyksIChUcnVlLCBzZWMpLCAoRmFsc2UsIG5vc2VjKSwgKFRydWUsIG5vc2VjKSwKICAgICAgICAgICAgICAoRmFsc2UsIHByb2cpLCAoVHJ1ZSwgcHJvZyksIChGYWxzZSwgZnVsbCksIChUcnVlLCBmdWxsKV0KICAgIGxhc3QgPSAnJwogICAgbG9jayA9IEZhbHNlCiAgICBpID0gMAogICAgd2hpbGUgaSA8IGxlbihsYWRkZXIpOgogICAgICAgIGNrLCB0ID0gbGFkZGVyW2ldCiAgICAgICAgcmMsIG91dCA9IHNoKHl0ZGxwX2NtZChjayBvciBjb29raWVzKSArIGNvbW1vbgogICAgICAgICAgICAgICAgICAgICArIFsnLS1tZXJnZS1vdXRwdXQtZm9ybWF0JywgJ21wNCcsICctLW5vLXBsYXlsaXN0JywgJy1vJywgZGVzdF0KICAgICAgICAgICAgICAgICAgICAgKyB0ICsgW3VybF0sIDQyMCkKICAgICAgICBmb3IgZXh0IGluICgnLm1wNCcsICcubWt2JywgJy53ZWJtJyk6CiAgICAgICAgICAgIHAgPSBkYXlfZGlyIC8gKCdjbGlwXycgKyByWydpZCddICsgZXh0KQogICAgICAgICAgICBpZiBwLmV4aXN0cygpIGFuZCBwLnN0YXQoKS5zdF9zaXplID4gMTAwMDAwOgogICAgICAgICAgICAgICAgclsnZW4nXSA9IGV4dHJhY3Rfc3VicyhyLCBkYXlfZGlyKSBvciAnJwogICAgICAgICAgICAgICAgaWYgclsnZW4nXToKICAgICAgICAgICAgICAgICAgICBsb2coJyAgIOiLseaWh+Wtl+W5leW3suaKk+WIsCAnICsgc3RyKGxlbihyWydlbiddKSkgKyAnIOWtlywgQUnkvJrlhYjnv7vor5Hlho3op6Por7snKQogICAgICAgICAgICAgICAgZWxzZToKICAgICAgICAgICAgICAgICAgICBsb2coJyAgIOWtl+W5lei/measoeiiq1lvdVR1YmXpmZDmtYHmsqHnu5ksIEFJ5oyJ5qCH6aKY566A5LuL5YaZLCDop4bpopHkuI3mtarotLknKQogICAgICAgICAgICAgICAgcmV0dXJuIHAKICAgICAgICBsb3cgPSBvdXQubG93ZXIoKQogICAgICAgIGxhc3QgPSBvdXQuc3RyaXAoKS5zcGxpdGxpbmVzKClbLTFdWzoxMjBdIGlmIG91dC5zdHJpcCgpIGVsc2UgJycKICAgICAgICBpZiAnY291bGQgbm90IGNvcHknIGluIGxvdzoKICAgICAgICAgICAgbG9jayA9IFRydWUKICAgICAgICBpZiAoJ2h0dHAgZXJyb3IgNDI5JyBpbiBsb3cpIG9yICgndG9vIG1hbnkgcmVxdWVzdHMnIGluIGxvdyk6CiAgICAgICAgICAgIGlmIGkgPCAyOgogICAgICAgICAgICAgICAgbG9nKCcgICBZb3VUdWJl6ZmQ5rWBKDQyOSk6IOWtl+W5leWFiOS4jeimgeS6hiwg562JNDDnp5Llj6rkuIvnlLvpnaIuLi4nKQogICAgICAgICAgICAgICAgdGltZS5zbGVlcCg0MCkKICAgICAgICAgICAgICAgIGkgPSAyCiAgICAgICAgICAgICAgICBjb250aW51ZQogICAgICAgICAgICBsb2coJyAgIOi/mOaYrzQyOSwg6L+Z5p2h5YWI5pS+5byDJykKICAgICAgICAgICAgYnJlYWsKICAgICAgICBpZiAnZmZtcGVnIGV4aXRlZCcgaW4gbG93OgogICAgICAgICAgICBpZiBpIDwgNDoKICAgICAgICAgICAgICAgIGxvZygnICAgZmZtcGVn5YiH5q615bSp5LqGLCDmjaLkuI3nlKjliIfmrrXnmoTmlrnlvI/lho3or5UuLi4nKQogICAgICAgICAgICAgICAgaSA9IDQKICAgICAgICAgICAgICAgIGNvbnRpbnVlCiAgICAgICAgICAgIGlmIGkgPCA2OgogICAgICAgICAgICAgICAgbG9nKCcgICDov5jmmK/ltKksIOaNouWNleaWh+S7tuaVtOauteaWueW8j+WGjeivlS4uLicpCiAgICAgICAgICAgICAgICBpID0gNgogICAgICAgICAgICAgICAgY29udGludWUKICAgICAgICBpZiAoJ3NpZ24gaW4gdG8gY29uZmlybScgaW4gbG93KSBvciAoJ25vdCBhIGJvdCcgaW4gbG93KToKICAgICAgICAgICAgbG9nKCcgICBZb3VUdWJl6KaB5Lq65py66aqM6K+BLCDmjaLluKZjb29raWVz55qE5pa55byP5YaN6K+VKEVkZ2XlhajlhbMg5oiWIOW3suaciXl0X2Nvb2tpZXMudHh0KS4uLicpCiAgICAgICAgdGltZS5zbGVlcCg2KQogICAgICAgIGkgKz0gMQogICAgaWYgbG9jazoKICAgICAgICBsb2coJyAgIFvmj5DnpLpdIEVkZ2XnmoRjb29raWXmlofku7booqvljaDnlKg6IOWKnuazleS4gCB0YXNra2lsbCAvRiAvSU0gbXNlZGdlLmV4ZSDlkI7ph43ot5E7JykKICAgICAgICBsb2coJyAgIFvmj5DnpLpdIOWKnuazleS6jCDlr7zlh7p5dF9jb29raWVzLnR4dOaUvuWIsOacrOaWh+S7tuWkuSwg5Lul5ZCO5LiN55So5YaN5YWz5rWP6KeI5Zmo44CCJykKICAgIGxvZygnICAg5LiL6L295aSx6LSlOiAnICsgbGFzdCkKICAgIHJldHVybiBOb25lCgoKIyB2aWR0cmFuczEK'),
]


def main():
    p = Path(__file__).resolve().parent / 'vid_news.py'
    if not p.exists():
        print('[停] 没找到 vid_news.py, 请把本文件放在 D:' + chr(92) + 'autotrade 下再运行')
        return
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
    bak = p.with_name(p.name + '.bak_vidff' + str(int(time.time())))
    bak.write_text(orig, encoding='utf-8')
    p.write_text(t, encoding='utf-8')
    print('[备份] 原文件存为', bak.name)
    print('[完成] 直接重跑 python ./vid_news.py')


if __name__ == '__main__':
    main()
