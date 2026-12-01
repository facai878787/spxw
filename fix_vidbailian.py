# -*- coding: utf-8 -*-
# fix_vidbailian.py - 给视频简报加第二条免费AI线路: 阿里云百炼(通义千问)
#   1 find_keys 认识 ali-sk- 开头的百炼密钥(别的密钥照旧)
#   2 ai_call 模型顺序: ModelScope -> 阿里云百炼(qwen-flash/qwen-plus) -> 智谱
#   3 引导把百炼密钥存进 ai_keys.py (密钥文件, 别传仓库别发人)
# 用法: python fix_vidbailian.py   (可重复运行, 打过的自动跳过)
import base64
import time
from pathlib import Path

PAYLOADS = [
    ('# vidbail1', 'def find_keys', '# vidai1', 'IyB2aWRiYWlsMQpkZWYgZmluZF9rZXlzKCk6CiAgICBmb3VuZCA9IFtdCiAgICBzeW0gPSAnW0EtWmEtejAtOScgKyBjaHIoNDUpICsgY2hyKDQ2KSArICddJwogICAgYWxpX3BhdCA9IHJlLmNvbXBpbGUoJ2FsaS1zay0nICsgc3ltICsgJ3sxNix9JykKICAgIHBhdHMgPSBbcmUuY29tcGlsZSgnbXMtJyArIHN5bSArICd7MTYsfScpLCByZS5jb21waWxlKCdzay0nICsgc3ltICsgJ3sxNix9JyldCiAgICBmaWxlcyA9IGxpc3QoQkFTRS5nbG9iKCcqLnB5JykpICsgbGlzdChCQVNFLmdsb2IoJyouanNvbicpKQogICAgZm9yIHAgaW4gZmlsZXM6CiAgICAgICAgbiA9IHAubmFtZS5sb3dlcigpCiAgICAgICAgaWYgJy5iYWtfJyBpbiBuOgogICAgICAgICAgICBjb250aW51ZQogICAgICAgIHRyeToKICAgICAgICAgICAgdHh0ID0gcC5yZWFkX3RleHQoZW5jb2Rpbmc9J3V0Zi04JywgZXJyb3JzPSdpZ25vcmUnKQogICAgICAgIGV4Y2VwdCBFeGNlcHRpb246CiAgICAgICAgICAgIGNvbnRpbnVlCiAgICAgICAgZm9yIG0gaW4gYWxpX3BhdC5maW5kYWxsKHR4dCk6CiAgICAgICAgICAgIHdoaWxlIG0gYW5kIChtWy0xXSA9PSBjaHIoNDUpIG9yIG1bLTFdID09IGNocig0NikpOgogICAgICAgICAgICAgICAgbSA9IG1bOi0xXQogICAgICAgICAgICBpZiBtIG5vdCBpbiBmb3VuZDoKICAgICAgICAgICAgICAgIGZvdW5kLmFwcGVuZChtKQogICAgICAgIGZvciBwYXQgaW4gcGF0czoKICAgICAgICAgICAgZm9yIG0gaW4gcGF0LmZpbmRhbGwodHh0KToKICAgICAgICAgICAgICAgIHdoaWxlIG0gYW5kIChtWy0xXSA9PSBjaHIoNDUpIG9yIG1bLTFdID09IGNocig0NikpOgogICAgICAgICAgICAgICAgICAgIG0gPSBtWzotMV0KICAgICAgICAgICAgICAgIGlmICgnYWxpLScgKyBtKSBpbiB0eHQ6CiAgICAgICAgICAgICAgICAgICAgY29udGludWUKICAgICAgICAgICAgICAgIGlmIG0gbm90IGluIGZvdW5kOgogICAgICAgICAgICAgICAgICAgIGZvdW5kLmFwcGVuZChtKQogICAgcmV0dXJuIGZvdW5kCg=='),
    ('# vidbail2', 'def ai_call', 'def build_script_txt', 'IyB2aWRiYWlsMgpkZWYgYWlfY2FsbChwcm9tcHQpOgogICAgaW1wb3J0IHJlcXVlc3RzCiAgICBrZXlzID0gZmluZF9rZXlzKCkKICAgIGlmIG5vdCBrZXlzOgogICAgICAgIHJhaXNlIFJ1bnRpbWVFcnJvcign5rKh5om+5YiwQUnlr4bpkqU6IOaIkeimgeWcqCAqLnB5IC8gKi5qc29uIOmHjOaJviBtcy0gLyBzay0gLyBhbGktc2stIOW8gOWktOeahOWvhumSpSwg5rKh5om+5YiwJykKICAgIHRhZzEgPSBjaHIoNjApICsgJ3RoaW5rJyArIGNocig2MikKICAgIHRhZzIgPSBjaHIoNjApICsgJy90aGluaycgKyBjaHIoNjIpCiAgICBtc19rZXlzID0gW2sgZm9yIGsgaW4ga2V5cyBpZiBrLnN0YXJ0c3dpdGgoJ21zLScpXQogICAgYWxpX2tleXMgPSBba1s0Ol0gZm9yIGsgaW4ga2V5cyBpZiBrLnN0YXJ0c3dpdGgoJ2FsaS1zay0nKV0KICAgIHNrX2tleXMgPSBbayBmb3IgayBpbiBrZXlzIGlmIGsuc3RhcnRzd2l0aCgnc2stJyldCiAgICByb3V0ZXMgPSBbXQogICAgaWYgbXNfa2V5czoKICAgICAgICByb3V0ZXMuYXBwZW5kKFsnaHR0cHM6Ly9hcGktaW5mZXJlbmNlLm1vZGVsc2NvcGUuY24vdjEvY2hhdC9jb21wbGV0aW9ucycsCiAgICAgICAgICAgICAgICAgICAgICAgWydaaGlwdUFJL0dMTS01LjInLCAnUXdlbi9Rd2VuMy41LTI3QiddLCBtc19rZXlzXSkKICAgIGlmIGFsaV9rZXlzOgogICAgICAgIHJvdXRlcy5hcHBlbmQoWydodHRwczovL2Rhc2hzY29wZS5hbGl5dW5jcy5jb20vY29tcGF0aWJsZS1tb2RlL3YxL2NoYXQvY29tcGxldGlvbnMnLAogICAgICAgICAgICAgICAgICAgICAgIFsncXdlbi1mbGFzaCcsICdxd2VuLXBsdXMnXSwgYWxpX2tleXNdKQogICAgaWYgc2tfa2V5czoKICAgICAgICByb3V0ZXMuYXBwZW5kKFsnaHR0cHM6Ly9vcGVuLmJpZ21vZGVsLmNuL2FwaS9wYWFzL3Y0L2NoYXQvY29tcGxldGlvbnMnLAogICAgICAgICAgICAgICAgICAgICAgIFsnZ2xtLTQuNS1mbGFzaCcsICdnbG0tNC43LWZsYXNoJ10sIHNrX2tleXNdKQogICAgaWYgbm90IHJvdXRlczoKICAgICAgICByYWlzZSBSdW50aW1lRXJyb3IoJ+WvhumSpeWJjee8gOS4jeiupOivhiwg5om+5Yiw55qE5a+G6ZKl5byA5aS0OiAnICsgJywgJy5qb2luKGtbOjZdICsgJy4uLicgZm9yIGsgaW4ga2V5cykpCiAgICBsYXN0X2VyciA9ICcnCiAgICB0cmllcyA9IDAKICAgIGZvciBybmQgaW4gcmFuZ2UoMik6CiAgICAgICAgZm9yIHVybCwgbW9kZWxzLCBrcyBpbiByb3V0ZXM6CiAgICAgICAgICAgIGZvciBrZXkgaW4ga3M6CiAgICAgICAgICAgICAgICBmb3IgbW9kZWwgaW4gbW9kZWxzOgogICAgICAgICAgICAgICAgICAgIHRyaWVzICs9IDEKICAgICAgICAgICAgICAgICAgICB0cnk6CiAgICAgICAgICAgICAgICAgICAgICAgIGxvZygnICAgQUnlsJ3or5UoJyArIHN0cih0cmllcykgKyAnKTogJyArIG1vZGVsKQogICAgICAgICAgICAgICAgICAgICAgICBwYXkgPSB7J21vZGVsJzogbW9kZWwsICdtYXhfdG9rZW5zJzogMjAwMCwKICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICdtZXNzYWdlcyc6IFt7J3JvbGUnOiAndXNlcicsICdjb250ZW50JzogcHJvbXB0fV19CiAgICAgICAgICAgICAgICAgICAgICAgIGlmICdtb2RlbHNjb3BlJyBpbiB1cmwgb3IgJ2Rhc2hzY29wZScgaW4gdXJsOgogICAgICAgICAgICAgICAgICAgICAgICAgICAgcGF5WydlbmFibGVfdGhpbmtpbmcnXSA9IEZhbHNlCiAgICAgICAgICAgICAgICAgICAgICAgIHIgPSByZXF1ZXN0cy5wb3N0KHVybCwgaGVhZGVycz17J0F1dGhvcml6YXRpb24nOiAnQmVhcmVyICcgKyBrZXl9LAogICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICBqc29uPXBheSwgdGltZW91dD0yNDApCiAgICAgICAgICAgICAgICAgICAgICAgIGlmIHIuc3RhdHVzX2NvZGUgIT0gMjAwOgogICAgICAgICAgICAgICAgICAgICAgICAgICAgYm9keSA9IHIudGV4dFs6MTgwXS5yZXBsYWNlKGNocigxMCksICcgJykKICAgICAgICAgICAgICAgICAgICAgICAgICAgIGxhc3RfZXJyID0gbW9kZWwgKyAnIEhUVFAnICsgc3RyKHIuc3RhdHVzX2NvZGUpICsgJyDmnI3liqHlmajor7Q6ICcgKyBib2R5CiAgICAgICAgICAgICAgICAgICAgICAgICAgICBsb2coJyAgIOWksei0pTogJyArIGxhc3RfZXJyKQogICAgICAgICAgICAgICAgICAgICAgICAgICAgY29udGludWUKICAgICAgICAgICAgICAgICAgICAgICAgdHh0ID0gci5qc29uKClbJ2Nob2ljZXMnXVswXVsnbWVzc2FnZSddWydjb250ZW50J10gb3IgJycKICAgICAgICAgICAgICAgICAgICAgICAgdHh0ID0gcmUuc3ViKHRhZzEgKyAnLio/JyArIHRhZzIsICcnLCB0eHQsIGZsYWdzPXJlLlMpCiAgICAgICAgICAgICAgICAgICAgICAgIHR4dCA9IHR4dC5zdHJpcCgpLnN0cmlwKGNocig5NikpLnN0cmlwKCkKICAgICAgICAgICAgICAgICAgICAgICAgaWYgbGVuKHR4dCkgPj0gNjA6CiAgICAgICAgICAgICAgICAgICAgICAgICAgICBsb2coJyAgIEFJ5YaZ56i/5oiQ5YqfOiAnICsgbW9kZWwpCiAgICAgICAgICAgICAgICAgICAgICAgICAgICByZXR1cm4gdHh0CiAgICAgICAgICAgICAgICAgICAgICAgIGxhc3RfZXJyID0gbW9kZWwgKyAnIOWGheWuueWkquefrSgnICsgc3RyKGxlbih0eHQpKSArICflrZcpJwogICAgICAgICAgICAgICAgICAgICAgICBsb2coJyAgIOWksei0pTogJyArIGxhc3RfZXJyKQogICAgICAgICAgICAgICAgICAgIGV4Y2VwdCBFeGNlcHRpb24gYXMgZToKICAgICAgICAgICAgICAgICAgICAgICAgbGFzdF9lcnIgPSBtb2RlbCArICcgJyArIHN0cihlKVs6MTQwXQogICAgICAgICAgICAgICAgICAgICAgICBsb2coJyAgIOWksei0pTogJyArIGxhc3RfZXJyKQogICAgcmFpc2UgUnVudGltZUVycm9yKCfmiYDmnInmqKHlnovpg73lpLHotKUsIOacgOWQjuS4gOS4qumUmeivrzogJyArIGxhc3RfZXJyKQoKIyB2aWR0cmFuczEjIHZpZHN0eWxlMQoKCiMgdmlkc3R5bGUyCgoKIyB2aWRzdHlsZTMK'),
]


def ensure_key_file(kf):
    if kf.exists():
        try:
            if 'ali-sk-' in kf.read_text(encoding='utf-8', errors='ignore'):
                print('[OK] ai_keys.py 里已有百炼密钥, 跳过')
                return
        except Exception:
            pass
    print('[密钥] 配置阿里云百炼密钥 (不想现在配就直接关掉窗口, 以后再跑本脚本)')
    print('       密钥位置: https://bailian.console.aliyun.com 右上角进控制台, API-KEY管理 里创建, sk-开头')
    try:
        k = input('把密钥原样粘进来后回车 (直接回车=跳过): ').strip()
    except Exception:
        k = ''
    if not k:
        print('[跳过] 没输入密钥, 以后想配再跑一次 python fix_vidbailian.py')
        return
    if not k.startswith('sk-') or len(k) < 20:
        print('[停] 密钥应以 sk- 开头且比较长, 你粘的看着不对, 没有保存')
        return
    kf.write_text('ALI_KEY = "ali-' + k + '"' + chr(10), encoding='utf-8')
    print('[OK] 密钥已存进 ai_keys.py (自动带 ali- 前缀, 程序会认)')
    print('[提醒] ai_keys.py 是密钥文件, 千万别传到GitHub仓库, 别发给别人')


def main():
    here = Path(__file__).resolve().parent
    p = here / 'vid_news.py'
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
    if changed:
        try:
            compile(t, 'vid_news.py', 'exec')
        except SyntaxError as e:
            lines = t.split(chr(10))
            ln = lines[e.lineno - 1] if 0 < e.lineno <= len(lines) else ''
            print('[停] 打补丁后编译失败, 已放弃写盘. 行', e.lineno, repr(ln))
            return
        bak = p.with_name(p.name + '.bak_vidbail' + str(int(time.time())))
        bak.write_text(orig, encoding='utf-8')
        p.write_text(t, encoding='utf-8')
        print('[备份] 原文件存为', bak.name)
    else:
        print('[OK] vid_news.py 补丁都已打过')
    ensure_key_file(here / 'ai_keys.py')
    print('[完成] 重跑 python ./vid_news.py 生效; AI会先ModelScope再用百炼')


if __name__ == '__main__':
    main()
