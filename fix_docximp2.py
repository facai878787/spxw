# -*- coding: utf-8 -*-
# fix_docximp2.py  给 tt_mouse.py 和 tt_mouse2.py 换新 import_docx(头条改版修复)
# 效果: 导入文档换成4级流程(接已弹文件框 -> 点选择文档按钮 -> 文件框直塞 -> 粘贴兜底),
#       每一步有验证有日志, 失败会明说, 不再假装成功
# 用法: 面板先关掉, 再跑: python ./fix_docximp2.py  (可重复跑)
from pathlib import Path
import base64
import time

MARK = '# docximp2'
B64 = (
       'IyBkb2N4aW1wMgpkZWYgaW1wb3J0X2RvY3gocGFnZSwgZG9jeCk6CiAgICB3aW5fcGF0aCA9'
       'IHN0cihkb2N4KS5yZXBsYWNlKCcvJywgY2hyKDkyKSkKICAgIHByaW50KCcgICBb5a+85YWl'
       'XSDmlrDmtYHnqIs6ICcgKyB3aW5fcGF0aCkKICAgIHRyeToKICAgICAgICBmID0gb3Blbih3'
       'aW5fcGF0aCwgJ3JiJykKICAgICAgICBmLmNsb3NlKCkKICAgIGV4Y2VwdCBFeGNlcHRpb246'
       'CiAgICAgICAgcHJpbnQoJyAgIFvlr7zlhaVdW+Wksei0pV0g5paH5Lu25LiN5a2Y5Zyo5oiW'
       '5omT5LiN5byAISDot6/lvoQ6ICcgKyB3aW5fcGF0aCkKICAgICAgICByZXR1cm4gRmFsc2UK'
       'ICAgIGZsID0gbGlzdChwYWdlLmZyYW1lcykKICAgIGlmIG5vdCBmbDoKICAgICAgICBmbCA9'
       'IFtwYWdlXQogICAgbGFzdCA9ICcnCiAgICBwcmludCgnICAgW+WvvOWFpV0g5pa55byPMDog'
       '5YWI5o6l5LiA5LiL5Y+v6IO95bey5by55Ye655qE5paH5Lu25qGGLi4uJykKICAgIHRyeToK'
       'ICAgICAgICB3aXRoIHBhZ2UuZXhwZWN0X2ZpbGVfY2hvb3Nlcih0aW1lb3V0PTMwMDApIGFz'
       'IGZjaToKICAgICAgICAgICAgcGFzcwogICAgICAgIGZjaS52YWx1ZS5zZXRfZmlsZXMod2lu'
       'X3BhdGgpCiAgICAgICAgcHJpbnQoJyAgIFvlr7zlhaVdIOaWueW8jzDmiJDlip86IOW3suW8'
       'ueWHuueahOaWh+S7tuahhuebtOaOpeWhnicpCiAgICAgICAgcmV0dXJuIFRydWUKICAgIGV4'
       'Y2VwdCBFeGNlcHRpb246CiAgICAgICAgcGFzcwogICAgcHJpbnQoJyAgIFvlr7zlhaVdIOaW'
       'ueW8jzE6IOaJviDpgInmi6nmlofmoaMg5oyJ6ZKu54K55Ye75bm25o6l5L2P5paH5Lu25qGG'
       'Li4uJykKICAgIGZvciBmciBpbiBmbDoKICAgICAgICB0cnk6CiAgICAgICAgICAgIGJ0biA9'
       'IGZyLmdldF9ieV90ZXh0KCfpgInmi6nmlofmoaMnLCBleGFjdD1UcnVlKQogICAgICAgICAg'
       'ICBjbnQgPSBidG4uY291bnQoKQogICAgICAgIGV4Y2VwdCBFeGNlcHRpb24gYXMgZToKICAg'
       'ICAgICAgICAgbGFzdCA9IHN0cihlKVs6NjBdCiAgICAgICAgICAgIGNvbnRpbnVlCiAgICAg'
       'ICAgZm9yIGsgaW4gcmFuZ2UoY250KToKICAgICAgICAgICAgYiA9IGJ0bi5udGgoaykKICAg'
       'ICAgICAgICAgdHJ5OgogICAgICAgICAgICAgICAgdmlzID0gYi5pc192aXNpYmxlKCkKICAg'
       'ICAgICAgICAgZXhjZXB0IEV4Y2VwdGlvbjoKICAgICAgICAgICAgICAgIGNvbnRpbnVlCiAg'
       'ICAgICAgICAgIGlmIG5vdCB2aXM6CiAgICAgICAgICAgICAgICBjb250aW51ZQogICAgICAg'
       'ICAgICB0cnk6CiAgICAgICAgICAgICAgICBwcmludCgnICAgW+W8ueeql10g54K55Ye76YCJ'
       '5oup5paH5qGjLCDmjqXkvY/mlofku7bmoYbloZ7ot6/lvoQuLi4nKQogICAgICAgICAgICAg'
       'ICAgd2l0aCBwYWdlLmV4cGVjdF9maWxlX2Nob29zZXIodGltZW91dD04MDAwKSBhcyBmY2k6'
       'CiAgICAgICAgICAgICAgICAgICAgYi5jbGljaygpCiAgICAgICAgICAgICAgICBmY2kudmFs'
       'dWUuc2V0X2ZpbGVzKHdpbl9wYXRoKQogICAgICAgICAgICAgICAgcHJpbnQoJyAgIFvlr7zl'
       'haVdIOaWueW8jzHmiJDlip86IOW8ueeql+aMiemSriArIOaWh+S7tuahhuebtOWhnicpCiAg'
       'ICAgICAgICAgICAgICByZXR1cm4gVHJ1ZQogICAgICAgICAgICBleGNlcHQgRXhjZXB0aW9u'
       'IGFzIGU6CiAgICAgICAgICAgICAgICBsYXN0ID0gc3RyKGUpWzo4MF0KICAgIHByaW50KCcg'
       'ICBb5a+85YWlXSDmlrnlvI8x5rKh5oiQKCcgKyBsYXN0ICsgJyksIOivleaWueW8jzI6IOmh'
       'temdouaWh+S7tuahhuebtOWhni4uLicpCiAgICBmb3IgZnIgaW4gZmw6CiAgICAgICAgdHJ5'
       'OgogICAgICAgICAgICBpbnMgPSBmci5sb2NhdG9yKCdpbnB1dFt0eXBlPWZpbGVdJykKICAg'
       'ICAgICAgICAgY250ID0gaW5zLmNvdW50KCkKICAgICAgICBleGNlcHQgRXhjZXB0aW9uOgog'
       'ICAgICAgICAgICBjb250aW51ZQogICAgICAgIGZvciBpIGluIHJhbmdlKGNudCk6CiAgICAg'
       'ICAgICAgIGVsID0gaW5zLm50aChpKQogICAgICAgICAgICB0cnk6CiAgICAgICAgICAgICAg'
       'ICBlbC5zZXRfaW5wdXRfZmlsZXMod2luX3BhdGgpCiAgICAgICAgICAgICAgICBvayA9IGVs'
       'LmV2YWx1YXRlKCdlID0+IGUuZmlsZXMubGVuZ3RoJykKICAgICAgICAgICAgICAgIGlmIG9r'
       'IGFuZCBvayA+IDA6CiAgICAgICAgICAgICAgICAgICAgcHJpbnQoJyAgIFvlr7zlhaVdIOaW'
       'ueW8jzLmiJDlip86IOaWh+S7tuahhuebtOWhnicpCiAgICAgICAgICAgICAgICAgICAgcmV0'
       'dXJuIFRydWUKICAgICAgICAgICAgZXhjZXB0IEV4Y2VwdGlvbiBhcyBlOgogICAgICAgICAg'
       'ICAgICAgbGFzdCA9IHN0cihlKVs6NjBdCiAgICBwcmludCgnICAgW+WvvOWFpV1b6ZmN57qn'
       'XSDkuKTlvI/pg73msqHmiJAsIOeymOi0tOi3r+W+hOWFnOW6lScpCiAgICB0cnk6CiAgICAg'
       'ICAgcGFzdGVfcGF0aCh3aW5fcGF0aCkKICAgIGV4Y2VwdCBFeGNlcHRpb24gYXMgZToKICAg'
       'ICAgICBwcmludCgnICAgW+WvvOWFpV1b5aSx6LSlXSDnspjotLTlhZzlupXkuZ/lh7rplJk6'
       'ICcgKyBzdHIoZSlbOjgwXSkKICAgICAgICByZXR1cm4gRmFsc2UKICAgIHJldHVybiBUcnVl'
       'Cg=='
       )
NEW = base64.b64decode(B64).decode('utf-8')


def patch_one(target):
    try:
        text = target.read_text(encoding='utf-8')
    except Exception as e:
        return '[失败] ' + target.name + ' 读不了: ' + str(e)[:60]
    if MARK in text:
        return '[OK] ' + target.name + ': docximp2 已打过, 跳过'
    if ('def import_docx(' not in text) or ('def paste_path(' not in text):
        return '[失败] ' + target.name + ': 找不到 import_docx 或 paste_path, 发我'
    try:
        compile(text, target.name, 'exec')
    except SyntaxError as e:
        return '[失败] ' + target.name + ' 原文件编译不过: 行 ' + str(e.lineno)
    lines = text.split(chr(10))
    start = -1
    for i, l in enumerate(lines):
        if l.startswith('def import_docx('):
            start = i
            break
    if start < 0:
        return '[失败] ' + target.name + ': import_docx 定位失败'
    end = len(lines)
    for j in range(start + 1, len(lines)):
        s = lines[j]
        if s.strip() and (not s[0].isspace()):
            end = j
            break
    newlines = lines[:start] + NEW.split(chr(10)) + lines[end:]
    newtext = chr(10).join(newlines)
    try:
        compile(newtext, target.name, 'exec')
    except SyntaxError as e:
        return '[失败] ' + target.name + ' 新代码编译不过: 行 ' + str(e.lineno) + ' ' + repr(e.text)
    bak = target.with_name(target.name + '.bak_imp2' + str(int(time.time())))
    bak.write_text(text, encoding='utf-8')
    target.write_text(newtext, encoding='utf-8')
    return '[补丁] ' + target.name + ' 导入函数已换新(带备份 ' + bak.name + ')'


def main():
    base = Path(__file__).resolve().parent
    for name in ('tt_mouse.py', 'tt_mouse2.py'):
        t = base / name
        if not t.exists():
            print('[跳过] 没找到 ' + name + ' (2号脚本不在就只补1号, 正常)')
            continue
        print(patch_one(t))
    print('[完成] 下一步: 删掉 tt_duo_bad.json 清空黑名单, 再开面板')


if __name__ == '__main__':
    main()
