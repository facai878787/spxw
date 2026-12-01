# -*- coding: utf-8 -*-
# fix_vidtrans.py  给 vid_news.py 升级解说稿: 抓英文字幕, AI先翻译原意再中文解读
# 效果: 下载时顺带抓英文字幕; 解说稿不再只靠标题, 而是基于视频里实际说的话;
#       没字幕的视频自动退回标题简介模式, 不会卡住
# 用法: vid_news 没在跑时执行: python ./fix_vidtrans.py  (可重复跑)
from pathlib import Path
import base64
import json
import time

MARK = '# vidtrans1'
B64 = (
       'eyJicyI6ICIjIHZpZHRyYW5zMVxuZGVmIGJ1aWxkX3NjcmlwdF90eHQoc3Rvcmllcyk6XG4g'
       'ICAgbGluZXMgPSBbJ1x1NGY2MFx1NjYyZlx1NTZmZFx1OTY0NVx1NjViMFx1OTVmYlx1ODlj'
       'Nlx1OTg5MVx1ODllM1x1OGJmNFx1NTQ1OFx1MzAwMlx1NmJjZlx1Njc2MVx1N2QyMFx1Njc1'
       'MFx1OTY0NFx1NjcwOVx1NGUwMFx1NmJiNVx1ODljNlx1OTg5MVx1NTM5Zlx1NjU4NyhcdTgy'
       'ZjFcdTY1ODdcdTgxZWFcdTUyYThcdTViNTdcdTVlNTUsIFx1NTNlZlx1ODBmZFx1NjcwOVx1'
       'OGJjNlx1NTIyYlx1OTUxOVx1OGJlZilcdTMwMDInXVxuICAgIGxpbmVzLmFwcGVuZCgnXHU4'
       'OTgxXHU2YzQyOiBcdTYwM2JcdTUxNzEzODBcdTUyMzA0ODBcdTViNTc7IFx1NWYwMFx1NTcz'
       'YVx1NzY3ZFx1NGUwMFx1NTNlNVx1OGJkZFx1NzBiOVx1NjYwZVx1OGZkOVx1NjYyZlx1NGVj'
       'YVx1NjVlNVx1NTZmZFx1OTY0NVx1NjViMFx1OTVmYlx1N2I4MFx1NjJhNTsnKVxuICAgIGxp'
       'bmVzLmFwcGVuZCgnXHU2YmNmXHU2NzYxXHU2NWIwXHU5NWZiOiBcdTUxNDhcdTc1MjgxXHU1'
       'MjMwMlx1NTNlNVx1NGUyZFx1NjU4N1x1NjI4YVx1NTM5Zlx1NjU4N1x1NjEwZlx1NjAxZFx1'
       'N2ZmYlx1OGJkMVx1OGJiMlx1NTFjNihcdThjMDFcdTMwMDFcdTUzZDFcdTc1MWZcdTRlODZc'
       'dTRlYzBcdTRlNDhcdTMwMDFcdTUxNzNcdTk1MmVcdTY1NzBcdTViNTcpOycpXG4gICAgbGlu'
       'ZXMuYXBwZW5kKCdcdTUxOGRcdTc1MjgxXHU1MjMwMlx1NTNlNVx1NGUyZFx1NjU4N1x1NTNl'
       'M1x1OGJlZFx1ODllM1x1OGJmYlx1ODBjY1x1NjY2Zlx1NjIxNlx1NWY3MVx1NTRjZDsgXHU1'
       'MzlmXHU2NTg3XHU1OTJhXHU3N2VkXHU2MjE2XHU3NzBiXHU0ZTBkXHU2MWMyXHU1YzMxXHU2'
       'MzA5XHU2ODA3XHU5ODk4XHU3YjgwXHU0ZWNiXHU1MTk5LCBcdTRlMGRcdTg5ODFcdTdmMTZc'
       'dTkwMjA7JylcbiAgICBsaW5lcy5hcHBlbmQoJ1x1Njc2MVx1NGUwZVx1Njc2MVx1NGU0Ylx1'
       'OTVmNFx1ODFlYVx1NzEzNlx1OGZjN1x1NmUyMTsgXHU3ZWQzXHU1YzNlXHU0ZTAwXHU1M2U1'
       'XHU4YmRkXHU1ZjE1XHU1YmZjXHU1MTczXHU2Y2U4KFx1NjYwZVx1NTkyOVx1N2VlN1x1N2Vl'
       'ZFx1NWUyNlx1NGY2MFx1NzcwYilcdTMwMDInKVxuICAgIGxpbmVzLmFwcGVuZCgnXHU0ZTBk'
       'XHU1MWZhXHU3M2IwXHU2NzY1XHU2ZTkwXHUzMDAxXHU3ZjE2XHU4YmQxXHUzMDAxXHU4YmIw'
       'XHU4MDA1XHU1NDBkXHUzMDAxXHU3ZjUxXHU1NzQwXHUzMDAyXHU0ZTBkXHU4OTgxXHU2ODA3'
       'XHU5ODk4XHUzMDAxXHU0ZTBkXHU4OTgxXHU1ZThmXHU1M2Y3XHUzMDAxXHU0ZTBkXHU4OTgx'
       'XHU4ODY4XHU2MGM1XHUzMDAxXHU0ZTBkXHU4OTgxXHU0ZWZiXHU0ZjU1XHU4OWUzXHU5MWNh'
       'LCBcdTUzZWFcdThmOTNcdTUxZmFcdTZiNjNcdTY1ODdcdTMwMDJcdTdkMjBcdTY3NTA6Jylc'
       'biAgICBmb3IgaSwgciBpbiBlbnVtZXJhdGUoc3RvcmllcywgMSk6XG4gICAgICAgIGxpbmVz'
       'LmFwcGVuZChzdHIoaSkgKyAnLiBbJyArIHIuZ2V0KCdjaGFubmVsJywgJycpLnJzcGxpdCgn'
       'LycsIDIpWy0yXSArICddICcgKyByWyd0aXRsZSddKVxuICAgICAgICBkID0gcmUuc3ViKCdo'
       'dHRwcz86Ly9bXiBdKycsICcgJywgci5nZXQoJ2Rlc2MnLCAnJykpXG4gICAgICAgIGQgPSBy'
       'ZS5zdWIoJ1snICsgY2hyKDkpICsgY2hyKDEwKSArIGNocigxMykgKyAnIF0rJywgJyAnLCBk'
       'KS5zdHJpcCgpXG4gICAgICAgIGlmIGQ6XG4gICAgICAgICAgICBsaW5lcy5hcHBlbmQoJyAg'
       'IFx1N2I4MFx1NGVjYjogJyArIGRbOjIwMF0pXG4gICAgICAgIGVuID0gKHIuZ2V0KCdlbicp'
       'IG9yICcnKS5zdHJpcCgpXG4gICAgICAgIGlmIGVuOlxuICAgICAgICAgICAgbGluZXMuYXBw'
       'ZW5kKCcgICBcdTg5YzZcdTk4OTFcdTUzOWZcdTY1ODcoXHU4MmYxXHU2NTg3LCBcdTY0NThc'
       'dTkwMDkpOiAnICsgZW5bOjE1MDBdKVxuICAgICAgICBlbHNlOlxuICAgICAgICAgICAgbGlu'
       'ZXMuYXBwZW5kKCcgICBcdTg5YzZcdTk4OTFcdTUzOWZcdTY1ODc6IChcdTZjYTFcdTYyZmZc'
       'dTUyMzBcdTViNTdcdTVlNTUsIFx1NjMwOVx1NjgwN1x1OTg5OFx1N2I4MFx1NGVjYlx1NTE5'
       'OSknKVxuICAgIHJldHVybiBhaV9jYWxsKGNocigxMCkuam9pbihsaW5lcykpXG5cbiIsICJk'
       'bCI6ICIjIHZpZHRyYW5zMVxuZGVmIGRvd25sb2FkX2NsaXAociwgZGF5X2RpciwgY29va2ll'
       'cyk6XG4gICAgZGVzdCA9IHN0cihkYXlfZGlyIC8gKCdjbGlwXycgKyByWydpZCddICsgJy4l'
       'KGV4dClzJykpXG4gICAgdXJsID0gJ2h0dHBzOi8vd3d3LnlvdXR1YmUuY29tL3dhdGNoP3Y9'
       'JyArIHJbJ2lkJ11cbiAgICBmbXQgPSBbJy1mJywgJ2J2KltoZWlnaHQ8PTcyMF0rYmEvYlto'
       'ZWlnaHQ8PTcyMF0vYiddXG4gICAgc3VicyA9IFsnLS13cml0ZS1hdXRvLXN1YnMnLCAnLS1z'
       'dWItbGFuZ3MnLCAnZW4uKicsICctLXN1Yi1mb3JtYXQnLCAnc3J0L3Z0dC9iZXN0J11cbiAg'
       'ICBzZWMgPSBmbXQgKyBzdWJzICsgWyctLWRvd25sb2FkLXNlY3Rpb25zJywgJyowLScgKyBz'
       'dHIoQ0ZHWydjbGlwX3NlY29uZHMnXSksXG4gICAgICAgICAgICAgICAgICctLWZvcmNlLWtl'
       'eWZyYW1lcy1hdC1jdXRzJ11cbiAgICBmdWxsID0gZm10ICsgc3VicyArIFsnLS1tYXgtZmls'
       'ZXNpemUnLCAnNDAwTSddXG4gICAgbGFkZGVyID0gWyhGYWxzZSwgc2VjKSwgKEZhbHNlLCBm'
       'dWxsKSwgKFRydWUsIHNlYyksIChUcnVlLCBmdWxsKV1cbiAgICBsYXN0ID0gJydcbiAgICBs'
       'b2NrID0gRmFsc2VcbiAgICBmb3IgY2ssIHQgaW4gbGFkZGVyOlxuICAgICAgICByYywgb3V0'
       'ID0gc2goeXRkbHBfY21kKGNrIG9yIGNvb2tpZXMpICsgWyctLW1lcmdlLW91dHB1dC1mb3Jt'
       'YXQnLCAnbXA0JyxcbiAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAgICAg'
       'ICAgICAgICAnLS1uby1wbGF5bGlzdCcsICctbycsIGRlc3RdICsgdCArIFt1cmxdLCA0MjAp'
       'XG4gICAgICAgIGZvciBleHQgaW4gKCcubXA0JywgJy5ta3YnLCAnLndlYm0nKTpcbiAgICAg'
       'ICAgICAgIHAgPSBkYXlfZGlyIC8gKCdjbGlwXycgKyByWydpZCddICsgZXh0KVxuICAgICAg'
       'ICAgICAgaWYgcC5leGlzdHMoKSBhbmQgcC5zdGF0KCkuc3Rfc2l6ZSA+IDEwMDAwMDpcbiAg'
       'ICAgICAgICAgICAgICByWydlbiddID0gZXh0cmFjdF9zdWJzKHIsIGRheV9kaXIpXG4gICAg'
       'ICAgICAgICAgICAgaWYgclsnZW4nXTpcbiAgICAgICAgICAgICAgICAgICAgbG9nKCcgICBc'
       'dTgyZjFcdTY1ODdcdTViNTdcdTVlNTVcdTVkZjJcdTYyOTNcdTUyMzAgJyArIHN0cihsZW4o'
       'clsnZW4nXSkpICsgJyBcdTViNTcsIEFJXHU0ZjFhXHU1MTQ4XHU3ZmZiXHU4YmQxXHU1MThk'
       'XHU4OWUzXHU4YmZiJylcbiAgICAgICAgICAgICAgICByZXR1cm4gcFxuICAgICAgICBsb3cg'
       'PSBvdXQubG93ZXIoKVxuICAgICAgICBsYXN0ID0gb3V0LnN0cmlwKCkuc3BsaXRsaW5lcygp'
       'Wy0xXVs6MTIwXSBpZiBvdXQuc3RyaXAoKSBlbHNlICcnXG4gICAgICAgIGlmICdjb3VsZCBu'
       'b3QgY29weScgaW4gbG93OlxuICAgICAgICAgICAgbG9jayA9IFRydWVcbiAgICAgICAgaWYg'
       'KCdzaWduIGluIHRvIGNvbmZpcm0nIGluIGxvdykgb3IgKCdub3QgYSBib3QnIGluIGxvdyk6'
       'XG4gICAgICAgICAgICBsb2coJyAgIFlvdVR1YmVcdTg5ODFcdTRlYmFcdTY3M2FcdTlhOGNc'
       'dThiYzEsIFx1NjM2Mlx1NWUyNmNvb2tpZXNcdTc2ODRcdTY1YjlcdTVmMGZcdTUxOGRcdThi'
       'ZDUoRWRnZVx1NTE2OFx1NTE3MyBcdTYyMTYgXHU1ZGYyXHU2NzA5eXRfY29va2llcy50eHQp'
       'Li4uJylcbiAgICBpZiBsb2NrOlxuICAgICAgICBsb2coJyAgIFtcdTYzZDBcdTc5M2FdIEVk'
       'Z2VcdTc2ODRjb29raWVcdTY1ODdcdTRlZjZcdTg4YWJcdTUzNjBcdTc1Mjg6IFx1NTI5ZVx1'
       'NmNkNVx1NGUwMCB0YXNra2lsbCAvRiAvSU0gbXNlZGdlLmV4ZSBcdTU0MGVcdTkxY2RcdThk'
       'ZDE7JylcbiAgICAgICAgbG9nKCcgICBbXHU2M2QwXHU3OTNhXSBcdTUyOWVcdTZjZDVcdTRl'
       'OGMgXHU1YmZjXHU1MWZheXRfY29va2llcy50eHRcdTY1M2VcdTUyMzBcdTY3MmNcdTY1ODdc'
       'dTRlZjZcdTU5MzksIFx1NGVlNVx1NTQwZVx1NGUwZFx1NzUyOFx1NTE4ZFx1NTE3M1x1NmQ0'
       'Zlx1ODljOFx1NTY2OFx1MzAwMicpXG4gICAgbG9nKCcgICBcdTRlMGJcdThmN2RcdTU5MzFc'
       'dThkMjU6ICcgKyBsYXN0KVxuICAgIHJldHVybiBOb25lXG5cbiIsICJzYiI6ICIjIHZpZHRy'
       'YW5zMVxuZGVmIHN0cmlwX3N1YnMocmF3KTpcbiAgICBvdXQgPSBbXVxuICAgIGZvciBsbiBp'
       'biByYXcuc3BsaXRsaW5lcygpOlxuICAgICAgICBzID0gbG4uc3RyaXAoKVxuICAgICAgICBp'
       'ZiBub3QgczpcbiAgICAgICAgICAgIGNvbnRpbnVlXG4gICAgICAgIGlmIHMuc3RhcnRzd2l0'
       'aCgnV0VCVlRUJykgb3Igcy5zdGFydHN3aXRoKCdLaW5kOicpIG9yIHMuc3RhcnRzd2l0aCgn'
       'TGFuZ3VhZ2U6Jyk6XG4gICAgICAgICAgICBjb250aW51ZVxuICAgICAgICBpZiAnLS0+JyBp'
       'biBzOlxuICAgICAgICAgICAgY29udGludWVcbiAgICAgICAgdCA9IHMucmVwbGFjZShjaHIo'
       'MzgpICsgJ25ic3A7JywgJyAnKS5yZXBsYWNlKGNocigzOCkgKyAnYW1wOycsIGNocigzOCkp'
       'XG4gICAgICAgIHQgPSB0LnJlcGxhY2UoY2hyKDM4KSArICdndDsnLCBjaHIoNjIpKS5yZXBs'
       'YWNlKGNocigzOCkgKyAnbHQ7JywgY2hyKDYwKSlcbiAgICAgICAgdCA9IHJlLnN1YignPFte'
       'Pl0rPicsICcnLCB0KVxuICAgICAgICB0ID0gdC5zdHJpcCgpXG4gICAgICAgIGlmIG5vdCB0'
       'IG9yIHQuaXNkaWdpdCgpOlxuICAgICAgICAgICAgY29udGludWVcbiAgICAgICAgaWYgbGVu'
       'KHQpIDwgMjpcbiAgICAgICAgICAgIGNvbnRpbnVlXG4gICAgICAgIGlmIG91dCBhbmQgb3V0'
       'Wy0xXSA9PSB0OlxuICAgICAgICAgICAgY29udGludWVcbiAgICAgICAgb3V0LmFwcGVuZCh0'
       'KVxuICAgIHR4dCA9ICcgJy5qb2luKG91dClcbiAgICB0eHQgPSByZS5zdWIoJyB7Mix9Jywg'
       'JyAnLCB0eHQpXG4gICAgcmV0dXJuIHR4dC5zdHJpcCgpXG5cblxuZGVmIGV4dHJhY3Rfc3Vi'
       'cyhyLCBkYXlfZGlyKTpcbiAgICBiZXN0ID0gJydcbiAgICB0cnk6XG4gICAgICAgIGNhbmRz'
       'ID0gbGlzdChkYXlfZGlyLmdsb2IoJ2NsaXBfJyArIHJbJ2lkJ10gKyAnKicpKVxuICAgIGV4'
       'Y2VwdCBFeGNlcHRpb246XG4gICAgICAgIHJldHVybiAnJ1xuICAgIGZvciBwIGluIGNhbmRz'
       'OlxuICAgICAgICBuID0gcC5uYW1lLmxvd2VyKClcbiAgICAgICAgaWYgKG5vdCBuLmVuZHN3'
       'aXRoKCcuc3J0JykpIGFuZCAobm90IG4uZW5kc3dpdGgoJy52dHQnKSk6XG4gICAgICAgICAg'
       'ICBjb250aW51ZVxuICAgICAgICB0cnk6XG4gICAgICAgICAgICByYXcgPSBwLnJlYWRfdGV4'
       'dChlbmNvZGluZz0ndXRmLTgnLCBlcnJvcnM9J2lnbm9yZScpXG4gICAgICAgIGV4Y2VwdCBF'
       'eGNlcHRpb246XG4gICAgICAgICAgICBjb250aW51ZVxuICAgICAgICB0eHQgPSBzdHJpcF9z'
       'dWJzKHJhdylcbiAgICAgICAgaWYgbGVuKHR4dCkgPiBsZW4oYmVzdCk6XG4gICAgICAgICAg'
       'ICBiZXN0ID0gdHh0XG4gICAgcmV0dXJuIGJlc3RcblxuIn0='
       )
P = json.loads(base64.b64decode(B64).decode('utf-8'))


def find_func(lines, name):
    for i, l in enumerate(lines):
        if l.startswith('def ' + name + '('):
            return i
    return -1


def func_end(lines, start):
    for j in range(start + 1, len(lines)):
        s = lines[j]
        if s.strip() and (not s[0].isspace()):
            return j
    return len(lines)


def main():
    target = Path(__file__).resolve().parent / 'vid_news.py'
    if not target.exists():
        print('[失败] 找不到 vid_news.py, 确认在同一文件夹')
        return
    text = target.read_text(encoding='utf-8')
    if MARK in text:
        print('[OK] vidtrans1 已打过, 不用重复运行')
        return
    for need in ('def download_clip(', 'def build_script_txt(', 'def find_keys('):
        if need not in text:
            print('[失败] vid_news.py 里找不到 ' + need + ', 把本输出发我')
            return
    try:
        compile(text, 'vid_news.py', 'exec')
    except SyntaxError as e:
        print('[失败] 原文件编译不过: 行', e.lineno)
        return
    lines = text.split(chr(10))
    s = find_func(lines, 'download_clip')
    e = func_end(lines, s)
    lines = lines[:s] + P['dl'].split(chr(10)) + lines[e:]
    s = find_func(lines, 'build_script_txt')
    e = func_end(lines, s)
    lines = lines[:s] + P['bs'].split(chr(10)) + lines[e:]
    s = find_func(lines, 'find_keys')
    lines = lines[:s] + P['sb'].split(chr(10)) + lines[s:]
    newtext = chr(10).join(lines)
    try:
        compile(newtext, 'vid_news.py', 'exec')
    except SyntaxError as e:
        print('[失败] 新代码编译不过: 行', e.lineno, ':', repr(e.text))
        return
    bak = target.with_name('vid_news.py.bak_trans1' + str(int(time.time())))
    bak.write_text(text, encoding='utf-8')
    target.write_text(newtext, encoding='utf-8')
    print('[备份] 原文件存为 ' + bak.name)
    print('[补丁] 下载时抓英文字幕 + 解说稿改为先翻译原意再中文解读')
    print('[完成] 直接跑: python ./vid_news.py')


if __name__ == '__main__':
    main()
