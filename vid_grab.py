# -*- coding: utf-8 -*-
# vid_grab.py - 素材采集机: 6小时内新新闻, 每条下载 视频mp4 + 单独的字幕txt
#   不碰AI, 不配音, 不合成视频
# 用法:
#   python vid_grab.py          跑一轮就退出
#   python vid_grab.py loop     每小时自动再来一轮(窗口开着, 停止按 Ctrl+C)
# 存放位置: D:/视频简报/素材/当天日期/
#   01_新闻标题.mp4        <- 视频本体
#   01_新闻标题_字幕.txt   <- 这条视频的英文字幕(单独文件)
# 另有一份清单: D:/视频简报/素材记录.txt
import json
import re
import subprocess
import sys
import time
from datetime import date, datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent
SEP = '@#SEP#@'
DEFAULTS = {'fresh_hours': 6, 'max_stories': 5,
            'out_root': 'D:/视频简报',
            'channels': ['https://www.youtube.com/@AFP/videos',
                         'https://www.youtube.com/@Reuters/videos']}
BAD_CHARS = '[' + chr(92) + '/:*?' + chr(34) + '<>|]'


def log(s):
    print('[' + datetime.now().strftime('%H:%M:%S') + '] ' + str(s), flush=True)


def sh(args, timeout):
    try:
        r = subprocess.run(args, capture_output=True, text=True,
                           encoding='utf-8', errors='ignore', timeout=timeout)
        return r.returncode, (r.stdout or '') + (r.stderr or '')
    except Exception as e:
        return 1, str(e)


def load_json(p, dft):
    try:
        return json.loads(p.read_text(encoding='utf-8'))
    except Exception:
        return dft


def ffexe():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return 'ffmpeg'


def ytdlp_cmd(cookies):
    args = [sys.executable, '-m', 'yt_dlp', '--no-warnings',
            '--remote-components', 'ejs:github',
            '--ffmpeg-location', ffexe()]
    if cookies:
        ck = BASE / 'yt_cookies.txt'
        if ck.exists():
            args += ['--cookies', str(ck)]
        else:
            args += ['--cookies-from-browser', 'edge']
    return args


def botcheck(out):
    low = (out or '').lower()
    return ('sign in to confirm' in low) or ('not a bot' in low)


def list_channel(ch, cookies):
    args = ytdlp_cmd(cookies) + ['--skip-download', '--flat-playlist',
                                 '--playlist-end', '15', '--print',
                                 '%(id)s' + SEP + '%(title)s' + SEP + '%(duration)s' + SEP + '%(timestamp)s', ch]
    rc, out = sh(args, 120)
    if rc != 0 and botcheck(out) and not cookies:
        return list_channel(ch, True)
    rows = []
    if rc != 0:
        log('   频道没抓到: ' + ch.rsplit('/', 2)[-2])
        return rows
    for ln in out.splitlines():
        parts = ln.split(SEP)
        if len(parts) >= 3 and parts[0].strip():
            try:
                dur = int(float(parts[2]))
            except Exception:
                dur = 0
            ts = parts[3].strip() if len(parts) >= 4 else ''
            if ts in ('NA', 'None'):
                ts = ''
            rows.append({'id': parts[0].strip(), 'title': parts[1].strip(), 'dur': dur, 'ts': ts})
    return rows


def video_detail(vid, cookies):
    url = 'https://www.youtube.com/watch?v=' + vid
    ck = cookies or (BASE / 'yt_cookies.txt').exists()
    rc, out = sh(ytdlp_cmd(ck) + ['--skip-download', '--dump-single-json', '--no-playlist', url], 120)
    if rc != 0 and botcheck(out) and not ck:
        return video_detail(vid, True)
    if rc != 0:
        return None
    try:
        return json.loads(out)
    except Exception:
        return None


def strip_subs(raw):
    out = []
    for ln in raw.splitlines():
        s = ln.strip()
        if not s:
            continue
        if s.startswith('WEBVTT') or s.startswith('Kind:') or s.startswith('Language:'):
            continue
        if '-->' in s:
            continue
        t = s.replace(chr(38) + 'nbsp;', ' ').replace(chr(38) + 'amp;', chr(38))
        t = t.replace(chr(38) + 'gt;', chr(62)).replace(chr(38) + 'lt;', chr(60))
        t = re.sub('<[^>]+>', '', t)
        t = t.strip()
        if not t or t.isdigit() or len(t) < 2:
            continue
        if out and out[-1] == t:
            continue
        out.append(t)
    txt = ' '.join(out)
    return re.sub(' {2,}', ' ', txt).strip()


def grab_subs(vid, tmp_dir, cookies):
    url = 'https://www.youtube.com/watch?v=' + vid
    ck = cookies or (BASE / 'yt_cookies.txt').exists()
    args = ytdlp_cmd(ck) + ['--skip-download', '--write-subs', '--write-auto-subs',
                            '--sub-langs', 'en.*', '--sub-format', 'vtt/srt/best',
                            '-o', str(tmp_dir / ('stmp_' + vid + '.%(ext)s')), url]
    rc, out = sh(args, 180)
    if rc != 0 and ('429' in out or 'Too Many Requests' in out):
        log('   字幕被限流(429), 等45秒再试...')
        time.sleep(45)
        rc, out = sh(args, 180)
    if rc != 0 and botcheck(out) and not ck:
        return grab_subs(vid, tmp_dir, True)
    best = ''
    for p in tmp_dir.glob('stmp_' + vid + '*'):
        if p.suffix.lower() not in ('.vtt', '.srt'):
            continue
        try:
            txt = strip_subs(p.read_text(encoding='utf-8', errors='ignore'))
        except Exception:
            continue
        if len(txt) > len(best):
            best = txt
    return best


def grab_video(vid, base_name, day_dir, cookies):
    url = 'https://www.youtube.com/watch?v=' + vid
    fmt720 = ['-f', 'bv*[height<=720]+ba/b[height<=720]/b', '--max-filesize', '500M']
    fmtany = ['-f', 'b/bv*+ba/b', '--max-filesize', '800M']
    common = ['--no-playlist', '--retries', '3', '--fragment-retries', '3',
              '--merge-output-format', 'mp4', '-o', str(day_dir / (base_name + '.%(ext)s'))]
    ladder = [(False, fmt720), (True, fmt720), (False, fmtany), (True, fmtany)]
    for ck, t in ladder:
        rc, out = sh(ytdlp_cmd(ck or cookies) + common + t + [url], 900)
        for p in sorted(day_dir.glob(base_name + '.*')):
            if p.suffix.lower() in ('.mp4', '.mkv', '.webm') and p.stat().st_size > 10000:
                return p.name
        low = (out or '').lower()
        if '429' in low or 'too many requests' in low:
            log('   限流(429), 等40秒再换下一档...')
            time.sleep(40)
            continue
        if 'sign in to confirm' in low or 'not a bot' in low:
            log('   要人机验证, 换带cookies的方式再试...')
        time.sleep(4)
    return ''


def safe_title(t):
    t = re.sub(BAD_CHARS, '', t).strip()
    return t[:60] if t else 'untitled'


def next_num(day_dir):
    mx = 0
    for p in day_dir.iterdir():
        m = re.match('([0-9]{1,3})_', p.name)
        if m:
            mx = max(mx, int(m.group(1)))
    return mx + 1


def one_round():
    cfg = dict(DEFAULTS)
    cfg.update(load_json(BASE / 'vid_config.json', {}) or {})
    out_root = Path(cfg.get('out_root') or 'D:/视频简报')
    day_dir = out_root / '素材' / date.today().isoformat()
    day_dir.mkdir(parents=True, exist_ok=True)
    index = out_root / '素材记录.txt'
    stp = BASE / 'vid_grab_state.json'
    st = load_json(stp, {'done': {}})
    done = st.get('done') if isinstance(st.get('done'), dict) else {}
    nosub = st.get('nosub') if isinstance(st.get('nosub'), dict) else {}
    fresh = float(cfg.get('fresh_hours') or 6)
    cap = int(cfg.get('max_stories') or 5)
    pool = []
    for ch in cfg['channels']:
        rows = list_channel(ch, False)
        log('频道 ' + ch.rsplit('/', 2)[-2] + ' 抓到 ' + str(len(rows)) + ' 条')
        for r in rows:
            if r['id'] in done:
                continue
            if not (45 <= r['dur'] <= 900):
                continue
            r['channel'] = ch
            pool.append(r)
    pool.sort(key=lambda r: str(r.get('ts') or r['id']), reverse=True)
    picked = []
    reserve = []
    per_ch = {}
    n_old = 0
    attempts = 0
    limit = cap * 8 + 8
    for r in pool:
        if len(picked) >= cap or attempts >= limit:
            break
        if per_ch.get(r['channel'], 0) >= 2:
            continue
        old_try = nosub.get(r['id'])
        if old_try:
            try:
                if (datetime.now() - datetime.strptime(old_try.get('at', ''), '%Y-%m-%d %H:%M')).total_seconds() < 6 * 3600:
                    continue
            except Exception:
                pass
        attempts += 1
        j = video_detail(r['id'], False)
        if not j:
            continue
        ts = str(j.get('timestamp') or r.get('ts') or '')
        if ts.replace('.', '').isdigit():
            age = (time.time() - float(ts)) / 3600.0
            if age < 0 or age > fresh:
                n_old += 1
                continue
            r['age'] = age
            r['pub'] = datetime.fromtimestamp(float(ts)).strftime('%Y-%m-%d %H:%M')
        else:
            ud = str(j.get('upload_date') or '')
            if ud != date.today().strftime('%Y%m%d'):
                n_old += 1
                continue
            r['age'] = 0
            r['pub'] = ud
        r['title'] = j.get('title') or r['title']
        r['desc'] = (j.get('description') or '').strip()[:600]
        has_en = bool((j.get('subtitles') or {}).get('en'))
        if not has_en:
            for k in (j.get('automatic_captions') or {}):
                if k == 'en' or k.startswith('en-'):
                    has_en = True
                    break
        r['has_en'] = has_en
        per_ch[r['channel']] = per_ch.get(r['channel'], 0) + 1
        (picked if has_en else reserve).append(r)
        if has_en:
            log('候选(带英文字幕): ' + r['title'][:45])
        else:
            log('候选(无英文字幕, 排后面): ' + r['title'][:45])
    for r in reserve:
        if len(picked) >= cap:
            break
        picked.append(r)
    log('限' + str(fresh) + '小时内: 选中 ' + str(len(picked)) + ' 条新的, 太旧的 ' + str(n_old) + ' 条, 之前已存 ' + str(len(done)) + ' 条')
    if not picked:
        return 0
    now = datetime.now().strftime('%Y-%m-%d %H:%M')
    got = 0
    for r in picked:
        name = r['channel'].rsplit('/', 2)[-2]
        num = next_num(day_dir)
        base = '%02d_' % num + safe_title(r['title'])
        log('下载视频: ' + r['title'][:50])
        vname = grab_video(r['id'], base, day_dir, False)
        if vname:
            log('   视频已存: ' + vname)
        else:
            log('   视频下载失败, 这条下轮再试')
            continue
        txt = grab_subs(r['id'], day_dir, False)
        if txt:
            (day_dir / (base + '_字幕.txt')).write_text(txt, encoding='utf-8')
            log('   字幕已存: ' + base + '_字幕.txt (' + str(len(txt)) + '字符)')
        else:
            log('   没抓到英文字幕(短片常没有), 6小时后自动重试一次')
            (day_dir / (base + '_字幕.txt')).write_text('(暂无英文字幕, 后续可能补上)' + chr(10), encoding='utf-8')
        with open(index, 'a', encoding='utf-8') as f:
            f.write('[采集 ' + now + '] [' + name + '] ' + r['title'] + chr(10))
            f.write('  视频: ' + vname + (' | 字幕: ' + str(len(txt)) + '字符' if txt else ' | 字幕: 暂无') + chr(10))
            f.write('  链接: https://www.youtube.com/watch?v=' + r['id'] + '  (发布 ' + str(r['pub']) + ')' + chr(10))
        rec = {'title': r['title'], 'at': now, 'video': vname, 'subs': len(txt)}
        if txt:
            done[r['id']] = rec
        else:
            nosub[r['id']] = rec
        got += 1
    st['done'] = done
    st['nosub'] = nosub
    stp.write_text(json.dumps(st, ensure_ascii=False), encoding='utf-8')
    log('本轮完成: 新存 ' + str(got) + ' 条, 素材在 ' + str(day_dir))
    return got


def main():
    log('素材采集机启动: 每条新闻 = 视频mp4 + 单独字幕txt')
    one_round()
    if len(sys.argv) > 1 and sys.argv[1] == 'loop':
        log('loop模式: 每小时自动再来一轮, 停止请按 Ctrl+C')
        while True:
            for left in range(3600, 0, -300):
                time.sleep(min(300, left))
            log('--- 新的一轮 ---')
            one_round()


if __name__ == '__main__':
    main()
