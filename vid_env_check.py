# -*- coding: utf-8 -*-
# vid_env_check.py - 视频简报环境检测(装三件套), 可重复运行
# 检测并自动安装: yt-dlp(抓视频) / edge-tts(AI中文配音) / imageio-ffmpeg(剪辑合成)
# 最后探测 YouTube 连通性(只取信息不下载)
import subprocess
import sys


def run_cmd(args, timeout=120):
    try:
        r = subprocess.run(args, capture_output=True, text=True,
                           encoding='utf-8', errors='replace', timeout=timeout)
        return r.returncode, (r.stdout or '') + (r.stderr or '')
    except Exception as e:
        return 1, str(e)


def have_mod(name):
    try:
        __import__(name)
        return True
    except Exception:
        return False


def pip_install(pkg):
    print('[安装] ' + pkg + ' ...')
    rc, out = run_cmd([sys.executable, '-m', 'pip', 'install', '-q', pkg], 300)
    if rc != 0:
        rc, out = run_cmd([sys.executable, '-m', 'pip', 'install', '-q', '--user', pkg], 300)
    return rc == 0


def report(name, ok, detail):
    print(('[OK] ' if ok else '[不通] ') + name + ':' + detail)
    return ok


def main():
    print('==== 视频简报环境检测(装三件套) ====')
    print('Python:', sys.version.split()[0], sys.executable)
    results = []

    if not have_mod('yt_dlp'):
        pip_install('yt-dlp')
    rc, out = run_cmd([sys.executable, '-m', 'yt_dlp', '--version'])
    results.append(report('yt-dlp 抓视频工具', rc == 0, out.strip().splitlines()[-1] if out.strip() else '没装上'))

    if not have_mod('edge_tts'):
        pip_install('edge-tts')
    results.append(report('edge-tts AI中文配音', have_mod('edge_tts'), '已装' if have_mod('edge_tts') else '没装上'))

    if not have_mod('imageio_ffmpeg'):
        pip_install('imageio-ffmpeg')
    ff = ''
    try:
        import imageio_ffmpeg
        ff = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        pass
    ok = False
    if ff:
        rc, out = run_cmd([ff, '-version'], 60)
        ok = rc == 0
    results.append(report('ffmpeg 剪辑合成', ok, ff if ff else '没装上'))

    rc, out = run_cmd([sys.executable, '-m', 'yt_dlp', '--skip-download', '--no-warnings',
                       'https://www.youtube.com/watch?v=OPBhA2dFkS8'], 90)
    bad = ('Sign in to confirm' in out) or ('ERROR' in out)
    results.append(report('YouTube 连通性', not bad,
                          (out.strip().splitlines()[-1][:120] if out.strip() else '未知')
                          if bad else '通'))

    print('==== 汇总 ====')
    npass = sum(1 for r in results if r)
    print('通过 ' + str(npass) + '/' + str(len(results)))
    fails = []
    for name, r in zip(['yt-dlp 抓视频工具', 'edge-tts AI中文配音', 'ffmpeg 剪辑合成', 'YouTube 连通性'], results):
        if not r:
            fails.append(name)
    if fails:
        print('不通的: ' + ', '.join(fails) + ' - 把上面全部输出照原样发我, 我给你解决办法')
    else:
        print('全部就绪! 下一步给你 视频合成 脚本(抓素材->解说稿->配音->合成)')


if __name__ == '__main__':
    main()
