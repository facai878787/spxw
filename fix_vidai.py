# -*- coding: utf-8 -*-
# fix_vidai.py - 修 vid_news.py 的 AI 写稿调用(vidai1)
# 问题: 之前 AI 全挂时只报"所有模型都失败", 一个原因都不打, 没法判断是密钥/模型忙/内容太长
# 改成: 每次尝试都打印 用了哪个模型+失败原因, 失败信息带上服务器原话, 两轮重试, 超时加到240秒
# 用法: python ./fix_vidai.py   (放到 D 盘 autotrade 文件夹里, 和 vid_news.py 同一目录)
# 可重复运行, 打过会提示已打过; 打之前自动备份原文件
import base64
import time
from pathlib import Path

MARK = 'vidai1'
B64 = (
'IyB2aWRhaTEKZGVmIGFpX2NhbGwocHJvbXB0KToKICAgIGltcG9ydCByZXF1ZXN0cwogICAga2V5cyA9IGZpbmRfa2V5cygpCiAg'
'ICBpZiBub3Qga2V5czoKICAgICAgICByYWlzZSBSdW50aW1lRXJyb3IoJ+ayoeaJvuWIsEFJ5a+G6ZKlOiDmiJHopoHlnKggbmV3'
'c19waXBlbGluZS5weSDnrYnmlofku7bph4zmib4gbXMtIOaIliBzay0g5byA5aS055qE5a+G6ZKlLCDmsqHmib7liLAnKQogICAg'
'dGFnMSA9IGNocig2MCkgKyAndGhpbmsnICsgY2hyKDYyKQogICAgdGFnMiA9IGNocig2MCkgKyAnL3RoaW5rJyArIGNocig2MikK'
'ICAgIGxhc3RfZXJyID0gJycKICAgIHRyaWVzID0gMAogICAgZm9yIHJuZCBpbiByYW5nZSgyKToKICAgICAgICBmb3Iga2V5IGlu'
'IGtleXM6CiAgICAgICAgICAgIGZvciBtb2RlbCBpbiBNT0RFTFM6CiAgICAgICAgICAgICAgICB0cmllcyArPSAxCiAgICAgICAg'
'ICAgICAgICB0cnk6CiAgICAgICAgICAgICAgICAgICAgbG9nKCcgICBBSeWwneivlSgnICsgc3RyKHRyaWVzKSArICcpOiAnICsg'
'bW9kZWwpCiAgICAgICAgICAgICAgICAgICAgciA9IHJlcXVlc3RzLnBvc3QoCiAgICAgICAgICAgICAgICAgICAgICAgICdodHRw'
'czovL2FwaS1pbmZlcmVuY2UubW9kZWxzY29wZS5jbi92MS9jaGF0L2NvbXBsZXRpb25zJywKICAgICAgICAgICAgICAgICAgICAg'
'ICAgaGVhZGVycz17J0F1dGhvcml6YXRpb24nOiAnQmVhcmVyICcgKyBrZXl9LAogICAgICAgICAgICAgICAgICAgICAgICBqc29u'
'PXsnbW9kZWwnOiBtb2RlbCwgJ21heF90b2tlbnMnOiAyMDAwLCAnZW5hYmxlX3RoaW5raW5nJzogRmFsc2UsCiAgICAgICAgICAg'
'ICAgICAgICAgICAgICAgICAgICdtZXNzYWdlcyc6IFt7J3JvbGUnOiAndXNlcicsICdjb250ZW50JzogcHJvbXB0fV19LAogICAg'
'ICAgICAgICAgICAgICAgICAgICB0aW1lb3V0PTI0MCkKICAgICAgICAgICAgICAgICAgICBpZiByLnN0YXR1c19jb2RlICE9IDIw'
'MDoKICAgICAgICAgICAgICAgICAgICAgICAgYm9keSA9IHIudGV4dFs6MTgwXS5yZXBsYWNlKGNocigxMCksICcgJykKICAgICAg'
'ICAgICAgICAgICAgICAgICAgbGFzdF9lcnIgPSBtb2RlbCArICcgSFRUUCcgKyBzdHIoci5zdGF0dXNfY29kZSkgKyAnIOacjeWK'
'oeWZqOivtDogJyArIGJvZHkKICAgICAgICAgICAgICAgICAgICAgICAgbG9nKCcgICDlpLHotKU6ICcgKyBsYXN0X2VycikKICAg'
'ICAgICAgICAgICAgICAgICAgICAgY29udGludWUKICAgICAgICAgICAgICAgICAgICB0eHQgPSByLmpzb24oKVsnY2hvaWNlcydd'
'WzBdWydtZXNzYWdlJ11bJ2NvbnRlbnQnXSBvciAnJwogICAgICAgICAgICAgICAgICAgIHR4dCA9IHJlLnN1Yih0YWcxICsgJy4q'
'PycgKyB0YWcyLCAnJywgdHh0LCBmbGFncz1yZS5TKQogICAgICAgICAgICAgICAgICAgIHR4dCA9IHR4dC5zdHJpcCgpLnN0cmlw'
'KGNocig5NikpLnN0cmlwKCkKICAgICAgICAgICAgICAgICAgICBpZiBsZW4odHh0KSA+PSA2MDoKICAgICAgICAgICAgICAgICAg'
'ICAgICAgbG9nKCcgICBBSeWGmeeov+aIkOWKnzogJyArIG1vZGVsKQogICAgICAgICAgICAgICAgICAgICAgICByZXR1cm4gdHh0'
'CiAgICAgICAgICAgICAgICAgICAgbGFzdF9lcnIgPSBtb2RlbCArICcg5YaF5a655aSq55+tKCcgKyBzdHIobGVuKHR4dCkpICsg'
'J+WtlyknCiAgICAgICAgICAgICAgICAgICAgbG9nKCcgICDlpLHotKU6ICcgKyBsYXN0X2VycikKICAgICAgICAgICAgICAgIGV4'
'Y2VwdCBFeGNlcHRpb24gYXMgZToKICAgICAgICAgICAgICAgICAgICBsYXN0X2VyciA9IG1vZGVsICsgJyAnICsgc3RyKGUpWzox'
'NDBdCiAgICAgICAgICAgICAgICAgICAgbG9nKCcgICDlpLHotKU6ICcgKyBsYXN0X2VycikKICAgIHJhaXNlIFJ1bnRpbWVFcnJv'
'cign5omA5pyJ5qih5Z6L6YO95aSx6LSlLCDmnIDlkI7kuIDkuKrplJnor686ICcgKyBsYXN0X2VycikK'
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
        print('[失败] vid_news.py 本身编译不过, 先别打补丁, 行号 ' + str(e.lineno) + ': ' + repr(e.text))
        return
    lines = src.split(chr(10))
    s, e = find_func(lines, 'ai_call')
    if s is None:
        print('[失败] 没找到 ai_call 函数, vid_news.py 版本可能不对, 把文件内容发我')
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
    print('[补丁] ai_call 升级: 每次尝试打印原因, 失败带服务器原话, 两轮重试, 超时240秒')
    print('[完成] 再跑一次 python ./vid_news.py 试试')


main()
