# -*- coding: utf-8 -*-
# fix_vidsilent.py  给 vid_news.py 打补丁: 有yt_cookies.txt时, 详情直接带cookie去拿
# 效果: 不再先裸试一次被拦再重试(省时间, 不刷屏); 没有cookie文件时行为不变
# 用法: python ./fix_vidsilent.py  (可重复跑, 打过会提示)
from pathlib import Path
import time

MARK = '# vidsilent1'
NL = chr(10)
NEW = (MARK + NL
       + 'def video_detail(vid, cookies):' + NL
       + "    url = 'https://www.youtube.com/watch?v=' + vid" + NL
       + '    ck = cookies or (BASE / ' + chr(39) + 'yt_cookies.txt' + chr(39) + ').exists()' + NL
       + '    rc, out = sh(ytdlp_cmd(ck) + [' + chr(39) + '--skip-download' + chr(39) + ', ' + chr(39) + '--dump-single-json' + chr(39) + ', ' + chr(39) + '--no-playlist' + chr(39) + ', url], 120)' + NL
       + '    if rc != 0 and botcheck(out) and not ck:' + NL
       + '        log(' + chr(39) + '   详情被拦, 换带cookies的方式重试(Edge要全关或先导出yt_cookies.txt)...' + chr(39) + ')' + NL
       + '        return video_detail(vid, True)' + NL
       + '    if rc != 0:' + NL
       + '        return None' + NL
       + '    try:' + NL
       + '        j = json.loads(out)' + NL
       + '    except Exception:' + NL
       + '        return None' + NL
       + '    return j' + NL
       + NL + NL)


def main():
    target = Path(__file__).resolve().parent / 'vid_news.py'
    if not target.exists():
        print('[失败] 找不到 ' + str(target) + ', 确认本脚本和 vid_news.py 在同一个文件夹')
        return
    text = target.read_text(encoding='utf-8')
    if MARK in text:
        print('[OK] vidsilent1 已打过, 不用重复运行')
        return
    if ('def video_detail(' not in text) or ('def pick_stories(' not in text):
        print('[失败] vid_news.py 里找不到要替换的函数, 把本输出发我')
        return
    start = text.index('def video_detail(')
    end = text.index('def pick_stories(', start)
    newtext = text[:start] + NEW + text[end:]
    try:
        compile(newtext, 'vid_news.py', 'exec')
    except SyntaxError as e:
        print('[失败] 编译不过, 行', e.lineno, ':', repr(e.text))
        return
    bak = target.with_name('vid_news.py.bak_silent1' + str(int(time.time())))
    bak.write_text(text, encoding='utf-8')
    target.write_text(newtext, encoding='utf-8')
    print('[备份] 原文件存为 ' + bak.name)
    print('[补丁] 详情改为: 有yt_cookies.txt就直接带cookie, 不再先裸试')
    print('[完成] 现在直接跑: python ./vid_news.py')


if __name__ == '__main__':
    main()
