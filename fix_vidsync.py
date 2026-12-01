# -*- coding: utf-8 -*-
# fix_vidsync.py - 修"视频换了但解说稿还是旧的"导致画面配音对不上(vidsync1)
# 问题: 当天文件夹里已有 解说稿.txt 时直接复用, 不检查视频换没换;
#       同一天跑第二次换了新视频, 画面是新的、配音字幕是旧的, 完全对不上
# 改成: 解说稿旁边存一份视频清单指纹(解说稿.ids.txt),
#       视频清单一致才复用旧稿(省AI额度); 换了视频就自动重新AI写, 画面配音字幕永远同步
# 用法: python ./fix_vidsync.py   (和 vid_news.py 同一目录)
# 可重复运行; 打之前自动备份
import base64
import time
from pathlib import Path

MARK = 'vidsync1'
B64 = (
'IyB2aWRzeW5jMQpkZWYgaWRzX2xpbmUoZ290KToKICAgIHJldHVybiAnfCcuam9pbihzb3J0ZWQoclsnaWQnXSBmb3IgciBpbiBn'
'b3QpKQoKCmRlZiBzY3JpcHRfZm9yKGdvdCwgZGF5X2Rpciwgb3ZlcnJpZGUpOgogICAgaWRzZiA9IGRheV9kaXIgLyAn6Kej6K+0'
'56i/Lmlkcy50eHQnCiAgICBpZiBub3Qgb3ZlcnJpZGUuZXhpc3RzKCk6CiAgICAgICAgcmV0dXJuIE5vbmUKICAgIHRyeToKICAg'
'ICAgICB0eHQgPSBvdmVycmlkZS5yZWFkX3RleHQoZW5jb2Rpbmc9J3V0Zi04JykKICAgIGV4Y2VwdCBFeGNlcHRpb246CiAgICAg'
'ICAgcmV0dXJuIE5vbmUKICAgIGlmIG5vdCB0eHQuc3RyaXAoKToKICAgICAgICByZXR1cm4gTm9uZQogICAgdHJ5OgogICAgICAg'
'IHdhbnQgPSBpZHNmLnJlYWRfdGV4dChlbmNvZGluZz0ndXRmLTgnKS5zdHJpcCgpCiAgICBleGNlcHQgRXhjZXB0aW9uOgogICAg'
'ICAgIHdhbnQgPSAnJwogICAgaWYgd2FudCAhPSBpZHNfbGluZShnb3QpOgogICAgICAgIGxvZygnICAg5pen6Kej6K+056i/5ZKM'
'5LuK5aSp55qE6KeG6aKR5a+55LiN5LiKKOS4iuasoei3kei/h+S4gOasoSksIOiHquWKqOmHjeaWsEFJ5YaZJykKICAgICAgICBy'
'ZXR1cm4gTm9uZQogICAgbG9nKCcgICDnlKjnjrDmiJDnmoQg6Kej6K+056i/LnR4dCAo6KeG6aKR5rKh5Y+YLCDnm7TmjqXlpI3n'
'lKgpJykKICAgIHJldHVybiB0eHQKCgpkZWYgbWFpbigpOgogICAgdGVzdCA9ICctLXRlc3QnIGluIHN5cy5hcmd2CiAgICBnbG9i'
'YWwgQ0ZHCiAgICBDRkcgPSBkaWN0KERFRkFVTFRfQ0ZHKQogICAgQ0ZHLnVwZGF0ZShsb2FkX2pzb24oQ0ZHX1BBVEgsIHt9KSkK'
'ICAgIHNhdmVfanNvbihDRkdfUEFUSCwgQ0ZHKQogICAgZmZleGUoKQogICAgdG9kYXkgPSBkYXRlLnRvZGF5KCkuaXNvZm9ybWF0'
'KCkKICAgIGRheV9kaXIgPSBQYXRoKENGR1snb3V0X3Jvb3QnXSkgLyB0b2RheQogICAgZGF5X2Rpci5ta2RpcihwYXJlbnRzPVRy'
'dWUsIGV4aXN0X29rPVRydWUpCiAgICBvdmVycmlkZSA9IGRheV9kaXIgLyAn6Kej6K+056i/LnR4dCcKICAgIGlmIHRlc3Q6CiAg'
'ICAgICAgbG9nKCc9PSDmtYvor5XmqKHlvI86IOS4jeiBlOe9kSwg55So5YGH55S76Z2i6aqM6K+B5ZCI5oiQ6ZO+ID09JykKICAg'
'ICAgICBpbXBvcnQgaW1hZ2Vpb19mZm1wZWcKICAgICAgICBmZiA9IGltYWdlaW9fZmZtcGVnLmdldF9mZm1wZWdfZXhlKCkKICAg'
'ICAgICBzdG9yaWVzID0gW3snaWQnOiAnZmFrZScgKyBzdHIoaSksICd0aXRsZSc6ICfmtYvor5XmlrDpl7snICsgc3RyKGkpLCAn'
'ZHVyJzogMjAwLAogICAgICAgICAgICAgICAgICAgICdjaGFubmVsJzogJ2h0dHBzOi8vd3d3LnlvdXR1YmUuY29tL0B0ZXN0L3Zp'
'ZGVvcyd9IGZvciBpIGluIHJhbmdlKDMpXQogICAgICAgIGNsaXBzID0gW10KICAgICAgICBmb3IgaSBpbiByYW5nZSgzKToKICAg'
'ICAgICAgICAgYyA9IGRheV9kaXIgLyAoJ2NsaXBfZmFrZScgKyBzdHIoaSkgKyAnLm1wNCcpCiAgICAgICAgICAgIHN1YnByb2Nl'
'c3MucnVuKFtmZiwgJy15JywgJy1sb2dsZXZlbCcsICdlcnJvcicsCiAgICAgICAgICAgICAgICAgICAgICAgICAgICAnLWYnLCAn'
'bGF2ZmknLCAnLWknLCAndGVzdHNyYz1kdXJhdGlvbj00MDpzaXplPTEyODB4NzIwOnJhdGU9MzAnLAogICAgICAgICAgICAgICAg'
'ICAgICAgICAgICAgJy1waXhfZm10JywgJ3l1djQyMHAnLCBzdHIoYyldLCBjaGVjaz1UcnVlKQogICAgICAgICAgICBjbGlwcy5h'
'cHBlbmQoYykKICAgICAgICBpZiBvdmVycmlkZS5leGlzdHMoKToKICAgICAgICAgICAgdHh0ID0gb3ZlcnJpZGUucmVhZF90ZXh0'
'KGVuY29kaW5nPSd1dGYtOCcpCiAgICAgICAgZWxzZToKICAgICAgICAgICAgdHh0ID0gKCfov5nph4zmmK/ku4rml6Xlm73pmYXm'
'lrDpl7vnroDmiqUsIOaIkeS7rOWFiOeci+esrOS4gOadoeOAguesrOS6jOadoea2iOaBr+WQjOagt+WAvOW+l+WFs+azqOOAgicK'
'ICAgICAgICAgICAgICAgICAgJ+acgOWQjuS4gOadoeeci+WujOiusOW+l+eCueS4quWFs+azqCwg5piO5aSp57un57ut5bim5L2g'
'55yL5Zu96ZmF5aSn5LqL44CCJykKICAgICAgICAgICAgb3ZlcnJpZGUud3JpdGVfdGV4dCh0eHQsIGVuY29kaW5nPSd1dGYtOCcp'
'CiAgICAgICAgc2VudHMgPSBzcGxpdF9zZW50cyh0eHQpCiAgICAgICAgbG9nKCfop6Por7Tlj6XmlbA6ICcgKyBzdHIobGVuKHNl'
'bnRzKSkpCiAgICAgICAgaXRlbXMgPSB0dHNfYWxsKHNlbnRzLCBkYXlfZGlyKQogICAgICAgIGlmIG5vdCBpdGVtczoKICAgICAg'
'ICAgICAgcmFpc2UgUnVudGltZUVycm9yKCfkuIDlj6XphY3pn7Ppg73msqHnlJ/miJAnKQogICAgICAgIG5hcnJhdGlvbiA9IGNv'
'bmNhdF93YXZzKGl0ZW1zLCBkYXlfZGlyKQogICAgICAgIHNydCwgY3VlcyA9IG1ha2Vfc3VicyhpdGVtcywgZGF5X2RpcikKICAg'
'ICAgICB0b3RhbCA9IHN1bShkIGZvciBfLCBkLCBfIGluIGl0ZW1zKSArIDAuMyAqIGxlbihpdGVtcykKICAgICAgICBiYXNlID0g'
'YnVpbGRfdmlkZW8oc3RvcmllcywgY2xpcHMsIHRvdGFsLCBkYXlfZGlyKQogICAgICAgIG91dCA9IGZpbmFsX21peChiYXNlLCBu'
'YXJyYXRpb24sIGN1ZXMsIGRheV9kaXIsICfmtYvor5XlkIjmiJAubXA0JykKICAgICAgICBsb2coJ1vlrozmiJBdIOa1i+ivleeJ'
'hzogJyArIHN0cihvdXQpKQogICAgICAgIGxvZygn55So5pKt5pS+5Zmo5omT5byA55yL55yL55S76Z2i44CB5aOw6Z+z44CB5a2X'
'5bmV5piv5ZCm6YO95q2j5bi4LCDnhLblkI7miornu5PmnpzlkYror4nmiJHjgIInKQogICAgICAgIHJldHVybgogICAgbG9nKCc9'
'PSDnrKwx5q2lOiBZb3VUdWJl6L+e6YCa5qOA5p+lID09JykKICAgIGNvb2tpZXMgPSBkb2N0b3IoKQogICAgbG9nKCc9PSDnrKwy'
'5q2lOiDmipPlkITpopHpgZPmnIDmlrDop4bpopEgPT0nKQogICAgc3RvcmllcyA9IHBpY2tfc3Rvcmllcyhjb29raWVzKQogICAg'
'aWYgbGVuKHN0b3JpZXMpIDwgMjoKICAgICAgICBsb2coJ1vku4rlpKnntKDmnZDkuI3lpJ9dIOWQhOmikemBkzI05bCP5pe25YaF'
'55qE5paw6KeG6aKR5LiN6LazMuadoSjmiJbpg73lj5Hov4fkuoYpLCDmmI7lpKnlho3ot5HjgIInKQogICAgICAgIHJldHVybgog'
'ICAgbG9nKCc9PSDnrKwz5q2lOiDkuIvovb3niYfmrrUgPT0nKQogICAgY2xpcHMgPSBbXQogICAgZ290ID0gW10KICAgIGZvciBy'
'IGluIHN0b3JpZXM6CiAgICAgICAgYyA9IGRvd25sb2FkX2NsaXAociwgZGF5X2RpciwgY29va2llcykKICAgICAgICBpZiBjOgog'
'ICAgICAgICAgICBjbGlwcy5hcHBlbmQoYykKICAgICAgICAgICAgZ290LmFwcGVuZChyKQogICAgICAgIGVsc2U6CiAgICAgICAg'
'ICAgIGxvZygnICAg6Lez6L+HOiAnICsgclsndGl0bGUnXVs6NDBdKQogICAgaWYgbGVuKGdvdCkgPCAyOgogICAgICAgIGxvZygn'
'W+S4i+i9veWksei0peWkquWkml0g5oqK5LiK6Z2i6L6T5Ye65Y+R5oiR44CCJykKICAgICAgICByZXR1cm4KICAgIGxvZygnPT0g'
'56ysNOatpTogQUnlhpnkuK3mlofop6Por7TnqL8gPT0nKQogICAgdHh0ID0gc2NyaXB0X2Zvcihnb3QsIGRheV9kaXIsIG92ZXJy'
'aWRlKQogICAgaWYgdHh0IGlzIE5vbmU6CiAgICAgICAgdHh0ID0gYnVpbGRfc2NyaXB0X3R4dChnb3QpCiAgICAgICAgb3ZlcnJp'
'ZGUud3JpdGVfdGV4dCh0eHQsIGVuY29kaW5nPSd1dGYtOCcpCiAgICAgICAgKGRheV9kaXIgLyAn6Kej6K+056i/Lmlkcy50eHQn'
'KS53cml0ZV90ZXh0KGlkc19saW5lKGdvdCksIGVuY29kaW5nPSd1dGYtOCcpCiAgICAgICAgbG9nKCcgICDop6Por7TnqL/lt7Ll'
'rZgoQUnmlrDlhpkpOiAnICsgc3RyKG92ZXJyaWRlKSkKICAgIGxvZygnPT0g56ysNeatpTogQUnphY3pn7MgPT0nKQogICAgc2Vu'
'dHMgPSBzcGxpdF9zZW50cyh0eHQpCiAgICBsb2coJyAgIOWFsSAnICsgc3RyKGxlbihzZW50cykpICsgJyDlj6UnKQogICAgaXRl'
'bXMgPSB0dHNfYWxsKHNlbnRzLCBkYXlfZGlyKQogICAgaWYgbm90IGl0ZW1zOgogICAgICAgIHJhaXNlIFJ1bnRpbWVFcnJvcign'
'6YWN6Z+z5YWo5aSx6LSlLCDmiorovpPlh7rlj5HmiJEnKQogICAgbmFycmF0aW9uID0gY29uY2F0X3dhdnMoaXRlbXMsIGRheV9k'
'aXIpCiAgICBzcnQsIGN1ZXMgPSBtYWtlX3N1YnMoaXRlbXMsIGRheV9kaXIpCiAgICB0b3RhbCA9IHN1bShkIGZvciBfLCBkLCBf'
'IGluIGl0ZW1zKSArIDAuMyAqIGxlbihpdGVtcykKICAgIGxvZygnPT0g56ysNuatpTog5ZCI5oiQKOeUu+mdoivphY3pn7Mr5a2X'
'5bmVKSA9PScpCiAgICBiYXNlID0gYnVpbGRfdmlkZW8oZ290LCBjbGlwcywgdG90YWwsIGRheV9kaXIpCiAgICBvdXQgPSBmaW5h'
'bF9taXgoYmFzZSwgbmFycmF0aW9uLCBjdWVzLCBkYXlfZGlyLCAn5paw6Ze7566A5oqlXycgKyB0b2RheS5yZXBsYWNlKCctJywg'
'JycpICsgJy5tcDQnKQogICAgc3QgPSBsb2FkX2pzb24oU1RBVEVfUEFUSCwgeydkb25lJzoge319KQogICAgZm9yIHIgaW4gZ290'
'OgogICAgICAgIHN0Wydkb25lJ11bclsnaWQnXV0gPSB7J3RpdGxlJzogclsndGl0bGUnXSwgJ2RhdGUnOiB0b2RheX0KICAgIHNh'
'dmVfanNvbihTVEFURV9QQVRILCBzdCkKICAgIGxvZygnW+WujOaIkF0g5oiQ54mHOiAnICsgc3RyKG91dCkpCiAgICBsb2coJ+Wk'
'p+WwjzogJyArIHN0cihyb3VuZChvdXQuc3RhdCgpLnN0X3NpemUgLyAxMDQ4NTc2LjAsIDEpKSArICdNQiAg5pe26ZW/57qmICcK'
'ICAgICAgICArIHN0cihpbnQodG90YWwpKSArICfnp5InKQogICAgbG9nKCfmkq3mlL7mo4Dmn6XmsqHpl67popjnmoTor50sIOaJ'
'i+WKqOS4iuS8oOWktOadoeinhumikeivleivleWuoeaguOWSjOa1gemHjywg5oqK57uT5p6c5ZGK6K+J5oiR44CCJykKCgo='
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
    s, e = find_func(lines, 'main')
    if s is None:
        print('[失败] 没找到 main 函数, 把 vid_news.py 内容发我')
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
    print('[补丁] 解说稿复用加了视频指纹: 视频换了就自动重新AI写, 画面配音字幕同步')
    print('[完成] 今天对不上的那条: 删掉 视频简报 文件夹里今天的 解说稿.txt 再重跑一次就全是新的')


main()
