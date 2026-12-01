# -*- coding: utf-8 -*-
# fix_videjs.py  给 vid_news.py 打补丁: yt-dlp 命令加 --remote-components ejs:github
# 作用: 让 yt-dlp 自动下载JS解题脚本包, 解决 n challenge / No video formats found
# 用法: python ./fix_videjs.py  (可重复跑, 打过会提示)
from pathlib import Path
import time

MARK = '# videjs1'
NL = chr(10)
NEW = (MARK + NL
       + 'def ytdlp_cmd(cookies):' + NL
       + '    args = [sys.executable, ' + chr(39) + '-m' + chr(39) + ', ' + chr(39) + 'yt_dlp' + chr(39) + ', ' + chr(39) + '--no-warnings' + chr(39) + ',' + NL
       + '            ' + chr(39) + '--remote-components' + chr(39) + ', ' + chr(39) + 'ejs:github' + chr(39) + ',' + NL
       + '            ' + chr(39) + '--ffmpeg-location' + chr(39) + ', ffexe()]' + NL
       + '    if cookies:' + NL
       + '        ckfile = BASE / ' + chr(39) + 'yt_cookies.txt' + chr(39) + NL
       + '        if ckfile.exists():' + NL
       + '            args += [' + chr(39) + '--cookies' + chr(39) + ', str(ckfile)]' + NL
       + '        else:' + NL
       + '            args += [' + chr(39) + '--cookies-from-browser' + chr(39) + ', ' + chr(39) + 'edge' + chr(39) + ']' + NL
       + '    return args' + NL
       + NL + NL)


def main():
    target = Path(__file__).resolve().parent / 'vid_news.py'
    if not target.exists():
        print('[失败] 找不到 ' + str(target) + ', 确认本脚本和 vid_news.py 在同一个文件夹')
        return
    text = target.read_text(encoding='utf-8')
    if MARK in text:
        print('[OK] videjs1 已打过, 不用重复运行')
        return
    if ('def ytdlp_cmd(' not in text) or ('def botcheck(' not in text):
        print('[失败] vid_news.py 里找不到要替换的函数, 把本输出发我')
        return
    start = text.index('def ytdlp_cmd(')
    end = text.index('def botcheck(', start)
    newtext = text[:start] + NEW + text[end:]
    try:
        compile(newtext, 'vid_news.py', 'exec')
    except SyntaxError as e:
        print('[失败] 编译不过, 行', e.lineno, ':', repr(e.text))
        return
    bak = target.with_name('vid_news.py.bak_ejs1' + str(int(time.time())))
    bak.write_text(text, encoding='utf-8')
    target.write_text(newtext, encoding='utf-8')
    print('[备份] 原文件存为 ' + bak.name)
    print('[补丁] ytdlp命令已加 --remote-components ejs:github (自动下载JS解题脚本)')
    print('[完成] 现在直接跑: python ./vid_news.py')


if __name__ == '__main__':
    main()
