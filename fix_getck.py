# -*- coding: utf-8 -*-
# fix_getck.py  一次性把YouTube登录状态导出到 yt_cookies.txt
# 效果: 导出成功后, 以后跑 vid_news.py 完全不用关Edge浏览器
# 用法: python ./fix_getck.py   (Edge开着也先试试, 只有被挡才需要关)
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
OUT = BASE / 'yt_cookies.txt'
TESTURL = 'https://www.youtube.com/@Reuters/videos'


def main():
    if OUT.exists() and OUT.stat().st_size > 1000:
        print('[OK] yt_cookies.txt 已经有了, 不用重复导出(想重导就先删掉它)')
        return
    args = [sys.executable, '-m', 'yt_dlp', '--no-warnings',
            '--cookies-from-browser', 'edge',
            '--cookies', str(OUT),
            '--skip-download', '--flat-playlist', '--playlist-end', '1',
            TESTURL]
    print('[导出] 正在从Edge导出YouTube登录状态(约10-40秒)...')
    try:
        r = subprocess.run(args, capture_output=True, text=True,
                           errors='replace', timeout=180)
        out = (r.stdout or '') + (r.stderr or '')
    except Exception as e:
        out = ''
        print('[出错] ' + str(e))
    low = (out or '').lower()
    if OUT.exists() and OUT.stat().st_size > 1000:
        txt = OUT.read_text(encoding='utf-8', errors='ignore')
        if '.youtube.com' in txt or 'youtube' in txt:
            print('[OK] yt_cookies.txt 导出成功, 大小 ' + str(OUT.stat().st_size) + ' 字节')
            print('[OK] 以后跑 vid_news.py 再也不用关Edge了!')
            print('[OK] 可以顺手跑一下: python ./vid_news.py --test 试试完整合成链')
            return
        OUT.unlink()
        print('[警告] 导出的文件里没有YouTube的cookie, 可能你平时用的Edge没登录YouTube。')
        print('  先在自己的Edge里打开 youtube.com 并登录, 然后再跑一遍本脚本。')
        return
    if 'could not copy' in low:
        print('[被挡] Edge正开着, 登录文件被占用, 导不出去。就这一次:')
        print('  第1步 在PowerShell里执行: taskkill /F /IM msedge.exe')
        print('  第2步 再跑一遍: python ./fix_getck.py')
        print('  (导出成功后, 以后就不用再关Edge了)')
        return
    if 'sign in to confirm' in low or 'not a bot' in low:
        print('[被拦] YouTube还是要求人机验证, cookies可能没带上或账号没登录。')
        print('  确认自己常用的Edge能正常看YouTube(登录状态), 再跑一遍本脚本。')
        return
    print('[失败] 最后的错误信息:')
    lines = [l for l in (out or '').strip().splitlines() if l.strip()]
    print('  ' + (lines[-1][:180] if lines else '没有输出'))
    print('  把上面全部输出照原样发我。')


if __name__ == '__main__':
    main()
