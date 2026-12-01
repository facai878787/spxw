# -*- coding: utf-8 -*-
# fix_vidkeys.py - 修 vid_news.py 找密钥时把密钥截断的 bug(vidkeys1)
# 问题: 找密钥的规则只认字母数字, 遇到密钥里的连字符(-)或点号(.)就截断,
#       拿半截密钥去请求, 服务器报 401 令牌已过期/Authentication failed
#       实测: 47字的密钥只抓到19字, 50字的只抓到25字
# 改成: 连字符和点号也算密钥的一部分, 完整密钥原样送去认证
# 用法: python ./fix_vidkeys.py   (和 vid_news.py 同一目录)
# 可重复运行; 打之前自动备份
import base64
import time
from pathlib import Path

MARK = 'vidkeys1'
B64 = (
'IyB2aWRrZXlzMQpkZWYgZmluZF9rZXlzKCk6CiAgICBmb3VuZCA9IFtdCiAgICBzeW0gPSAnW0EtWmEtejAtOScgKyBjaHIoNDUp'
'ICsgY2hyKDQ2KSArICddJwogICAgcGF0cyA9IFtyZS5jb21waWxlKCdtcy0nICsgc3ltICsgJ3sxNix9JyksIHJlLmNvbXBpbGUo'
'J3NrLScgKyBzeW0gKyAnezE2LH0nKV0KICAgIGZpbGVzID0gbGlzdChCQVNFLmdsb2IoJyoucHknKSkgKyBsaXN0KEJBU0UuZ2xv'
'YignKi5qc29uJykpCiAgICBmb3IgcCBpbiBmaWxlczoKICAgICAgICBuID0gcC5uYW1lLmxvd2VyKCkKICAgICAgICBpZiAnLmJh'
'a18nIGluIG46CiAgICAgICAgICAgIGNvbnRpbnVlCiAgICAgICAgdHJ5OgogICAgICAgICAgICB0eHQgPSBwLnJlYWRfdGV4dChl'
'bmNvZGluZz0ndXRmLTgnLCBlcnJvcnM9J2lnbm9yZScpCiAgICAgICAgZXhjZXB0IEV4Y2VwdGlvbjoKICAgICAgICAgICAgY29u'
'dGludWUKICAgICAgICBmb3IgcGF0IGluIHBhdHM6CiAgICAgICAgICAgIGZvciBtIGluIHBhdC5maW5kYWxsKHR4dCk6CiAgICAg'
'ICAgICAgICAgICB3aGlsZSBtIGFuZCAobVstMV0gPT0gY2hyKDQ1KSBvciBtWy0xXSA9PSBjaHIoNDYpKToKICAgICAgICAgICAg'
'ICAgICAgICBtID0gbVs6LTFdCiAgICAgICAgICAgICAgICBpZiBtIG5vdCBpbiBmb3VuZDoKICAgICAgICAgICAgICAgICAgICBm'
'b3VuZC5hcHBlbmQobSkKICAgIHJldHVybiBmb3VuZAo='
)


def find_func(lines, name):
    start = None
    for i in range(len(lines)):
        if lines[i].startswith('def ' + name + '('):
            start = i
            break
    if start is None:
        return None, None
    j = start + 1
    while j < len(lines):
        s = lines[j]
        if s.strip() and (not s.startswith(' ')) and (not s.startswith(chr(9))):
            break
        j += 1
    return start, j


def main():
    base = Path(__file__).resolve().parent
    tgt = base / 'vid_news.py'
    if not tgt.exists():
        print('[失败] 没找到 vid_news.py, 把本脚本放到和它同一目录再运行')
        return
    src = tgt.read_text(encoding='utf-8')
    if ('# ' + MARK) in src:
        print('[OK] ' + MARK + ' 已打过, 不用重复运行')
        return
    try:
        compile(src, tgt.name, 'exec')
    except SyntaxError as e:
        print('[失败] vid_news.py 本身编译不过, 行号 ' + str(e.lineno) + ': ' + repr(e.text))
        return
    lines = src.split(chr(10))
    s, e = find_func(lines, 'find_keys')
    if s is None:
        print('[失败] 没找到 find_keys 函数, 把 vid_news.py 内容发我')
        return
    new_block = base64.b64decode(B64).decode('utf-8').split(chr(10))
    lines[s:e] = new_block
    out = chr(10).join(lines)
    try:
        compile(out, tgt.name, 'exec')
    except SyntaxError as err:
        bad = out.split(chr(10))[err.lineno - 1] if err.lineno else ''
        print('[失败] 补丁后编译不过, 已取消写入. 行号 ' + str(err.lineno) + ': ' + repr(bad[:120]))
        return
    stamp = str(int(time.time()))
    bak = tgt.with_name(tgt.name + '.bak_' + MARK + stamp)
    bak.write_text(src, encoding='utf-8')
    tgt.write_text(out, encoding='utf-8')
    print('[备份] 原文件存为 ' + bak.name)
    print('[补丁] find_keys 修好: 密钥里的连字符/点号不再截断, 完整送去认证')
    print('[完成] 再跑一次 python ./vid_news.py')


main()
