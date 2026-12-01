# -*- coding: utf-8 -*-
# fix_vidroute.py - 修 vid_news.py 的 AI 密钥分流(vidroute1)
# 问题: 旧代码把所有密钥全塞给 ModelScope 一个接口, 导致
#   1) sk- 开头的智谱密钥去 ModelScope 必然 401
#   2) glm-4.5-flash / glm-4.7-flash 是智谱的模型, 在 ModelScope 报 Invalid model id
# 改成: ms- 密钥走 ModelScope(GLM-5.2 / Qwen3.5-27B); sk- 密钥走智谱官方(glm-4.5-flash / glm-4.7-flash)
#       就算 ModelScope 令牌过期, 智谱免费模型也能把稿写出来
# 用法: python ./fix_vidroute.py   (和 vid_news.py 同一目录)
# 可重复运行; 打之前自动备份
import base64
import time
from pathlib import Path

MARK = 'vidroute1'
B64 = (
'IyB2aWRyb3V0ZTEKZGVmIGFpX2NhbGwocHJvbXB0KToKICAgIGltcG9ydCByZXF1ZXN0cwogICAga2V5cyA9IGZpbmRfa2V5cygp'
'CiAgICBpZiBub3Qga2V5czoKICAgICAgICByYWlzZSBSdW50aW1lRXJyb3IoJ+ayoeaJvuWIsEFJ5a+G6ZKlOiDmiJHopoHlnKgg'
'bmV3c19waXBlbGluZS5weSDnrYnmlofku7bph4zmib4gbXMtIOaIliBzay0g5byA5aS055qE5a+G6ZKlLCDmsqHmib7liLAnKQog'
'ICAgdGFnMSA9IGNocig2MCkgKyAndGhpbmsnICsgY2hyKDYyKQogICAgdGFnMiA9IGNocig2MCkgKyAnL3RoaW5rJyArIGNocig2'
'MikKICAgIG1zX2tleXMgPSBbayBmb3IgayBpbiBrZXlzIGlmIGsuc3RhcnRzd2l0aCgnbXMtJyldCiAgICBza19rZXlzID0gW2sg'
'Zm9yIGsgaW4ga2V5cyBpZiBrLnN0YXJ0c3dpdGgoJ3NrLScpXQogICAgcm91dGVzID0gW10KICAgIGlmIG1zX2tleXM6CiAgICAg'
'ICAgcm91dGVzLmFwcGVuZChbJ2h0dHBzOi8vYXBpLWluZmVyZW5jZS5tb2RlbHNjb3BlLmNuL3YxL2NoYXQvY29tcGxldGlvbnMn'
'LAogICAgICAgICAgICAgICAgICAgICAgIFsnWmhpcHVBSS9HTE0tNS4yJywgJ1F3ZW4vUXdlbjMuNS0yN0InXSwgbXNfa2V5c10p'
'CiAgICBpZiBza19rZXlzOgogICAgICAgIHJvdXRlcy5hcHBlbmQoWydodHRwczovL29wZW4uYmlnbW9kZWwuY24vYXBpL3BhYXMv'
'djQvY2hhdC9jb21wbGV0aW9ucycsCiAgICAgICAgICAgICAgICAgICAgICAgWydnbG0tNC41LWZsYXNoJywgJ2dsbS00LjctZmxh'
'c2gnXSwgc2tfa2V5c10pCiAgICBpZiBub3Qgcm91dGVzOgogICAgICAgIHJhaXNlIFJ1bnRpbWVFcnJvcign5a+G6ZKl5YmN57yA'
'5LiN6K6k6K+GLCDmib7liLDnmoTlr4bpkqXlvIDlpLQ6ICcgKyAnLCAnLmpvaW4oa1s6NF0gKyAnLi4uJyBmb3IgayBpbiBrZXlz'
'KSkKICAgIGxhc3RfZXJyID0gJycKICAgIHRyaWVzID0gMAogICAgZm9yIHJuZCBpbiByYW5nZSgyKToKICAgICAgICBmb3IgdXJs'
'LCBtb2RlbHMsIGtzIGluIHJvdXRlczoKICAgICAgICAgICAgZm9yIGtleSBpbiBrczoKICAgICAgICAgICAgICAgIGZvciBtb2Rl'
'bCBpbiBtb2RlbHM6CiAgICAgICAgICAgICAgICAgICAgdHJpZXMgKz0gMQogICAgICAgICAgICAgICAgICAgIHRyeToKICAgICAg'
'ICAgICAgICAgICAgICAgICAgbG9nKCcgICBBSeWwneivlSgnICsgc3RyKHRyaWVzKSArICcpOiAnICsgbW9kZWwpCiAgICAgICAg'
'ICAgICAgICAgICAgICAgIHBheSA9IHsnbW9kZWwnOiBtb2RlbCwgJ21heF90b2tlbnMnOiAyMDAwLAogICAgICAgICAgICAgICAg'
'ICAgICAgICAgICAgICAgJ21lc3NhZ2VzJzogW3sncm9sZSc6ICd1c2VyJywgJ2NvbnRlbnQnOiBwcm9tcHR9XX0KICAgICAgICAg'
'ICAgICAgICAgICAgICAgaWYgJ21vZGVsc2NvcGUnIGluIHVybDoKICAgICAgICAgICAgICAgICAgICAgICAgICAgIHBheVsnZW5h'
'YmxlX3RoaW5raW5nJ10gPSBGYWxzZQogICAgICAgICAgICAgICAgICAgICAgICByID0gcmVxdWVzdHMucG9zdCh1cmwsIGhlYWRl'
'cnM9eydBdXRob3JpemF0aW9uJzogJ0JlYXJlciAnICsga2V5fSwKICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAg'
'ICAgICAganNvbj1wYXksIHRpbWVvdXQ9MjQwKQogICAgICAgICAgICAgICAgICAgICAgICBpZiByLnN0YXR1c19jb2RlICE9IDIw'
'MDoKICAgICAgICAgICAgICAgICAgICAgICAgICAgIGJvZHkgPSByLnRleHRbOjE4MF0ucmVwbGFjZShjaHIoMTApLCAnICcpCiAg'
'ICAgICAgICAgICAgICAgICAgICAgICAgICBsYXN0X2VyciA9IG1vZGVsICsgJyBIVFRQJyArIHN0cihyLnN0YXR1c19jb2RlKSAr'
'ICcg5pyN5Yqh5Zmo6K+0OiAnICsgYm9keQogICAgICAgICAgICAgICAgICAgICAgICAgICAgbG9nKCcgICDlpLHotKU6ICcgKyBs'
'YXN0X2VycikKICAgICAgICAgICAgICAgICAgICAgICAgICAgIGNvbnRpbnVlCiAgICAgICAgICAgICAgICAgICAgICAgIHR4dCA9'
'IHIuanNvbigpWydjaG9pY2VzJ11bMF1bJ21lc3NhZ2UnXVsnY29udGVudCddIG9yICcnCiAgICAgICAgICAgICAgICAgICAgICAg'
'IHR4dCA9IHJlLnN1Yih0YWcxICsgJy4qPycgKyB0YWcyLCAnJywgdHh0LCBmbGFncz1yZS5TKQogICAgICAgICAgICAgICAgICAg'
'ICAgICB0eHQgPSB0eHQuc3RyaXAoKS5zdHJpcChjaHIoOTYpKS5zdHJpcCgpCiAgICAgICAgICAgICAgICAgICAgICAgIGlmIGxl'
'bih0eHQpID49IDYwOgogICAgICAgICAgICAgICAgICAgICAgICAgICAgbG9nKCcgICBBSeWGmeeov+aIkOWKnzogJyArIG1vZGVs'
'KQogICAgICAgICAgICAgICAgICAgICAgICAgICAgcmV0dXJuIHR4dAogICAgICAgICAgICAgICAgICAgICAgICBsYXN0X2VyciA9'
'IG1vZGVsICsgJyDlhoXlrrnlpKrnn60oJyArIHN0cihsZW4odHh0KSkgKyAn5a2XKScKICAgICAgICAgICAgICAgICAgICAgICAg'
'bG9nKCcgICDlpLHotKU6ICcgKyBsYXN0X2VycikKICAgICAgICAgICAgICAgICAgICBleGNlcHQgRXhjZXB0aW9uIGFzIGU6CiAg'
'ICAgICAgICAgICAgICAgICAgICAgIGxhc3RfZXJyID0gbW9kZWwgKyAnICcgKyBzdHIoZSlbOjE0MF0KICAgICAgICAgICAgICAg'
'ICAgICAgICAgbG9nKCcgICDlpLHotKU6ICcgKyBsYXN0X2VycikKICAgIHJhaXNlIFJ1bnRpbWVFcnJvcign5omA5pyJ5qih5Z6L'
'6YO95aSx6LSlLCDmnIDlkI7kuIDkuKrplJnor686ICcgKyBsYXN0X2VycikK'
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
    s, e = find_func(lines, 'ai_call')
    if s is None:
        print('[失败] 没找到 ai_call 函数, 把 vid_news.py 内容发我')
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
    print('[补丁] ai_call 密钥分流: ms-走ModelScope, sk-走智谱官方, 两轮重试')
    print('[完成] 再跑一次 python ./vid_news.py')


main()
