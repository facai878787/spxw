# -*- coding: utf-8 -*-
# vid_grab.py - 字幕采集机: 只扫6小时内的新视频 + 抓英文字幕存进一个文档
#   不碰AI, 不配音, 不合成视频, 跑得快
# 用法:
#   python vid_grab.py          跑一轮就退出
#   python vid_grab.py loop     每小时自动再来一轮(窗口开着就行, 停止按 Ctrl+C)
# 字幕都进这个文档: D:/视频简报/字幕库.txt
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


def ytdlp_cmd(cookies):
    args = [sys.executable, '-m', 'yt_dlp', '--no-warnings',
            '--remote-components', 'ejs:github']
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


def grab_subs(vid, day_dir, cookies):
    url = 'https://www.youtube.com/watch?v=' + vid
    ck = cookies or (BASE / 'yt_cookies.txt').exists()
    args = ytdlp_cmd(ck) + ['--skip-download', '--write-subs', '--write-auto-subs',
                            '--sub-langs', 'en.*', '--sub-format', 'vtt/srt/best',
                            '-o', str(day_dir / ('clip_' + vid + '.%(ext)s')), url]
    rc, out = sh(args, 180)
    if rc != 0 and ('429' in out or 'Too Many Requests' in out):
        log('   字幕被限流(429), 等45秒再试...')
        time.sleep(45)
        rc, out = sh(args, 180)
    if rc != 0 and botcheck(out) and not ck:
        return grab_subs(vid, day_dir, True)
    best = ''
    for p in day_dir.glob('clip_' + vid + '*'):
        if p.suffix.lower() not in ('.vtt', '.srt'):
            continue
        try:
            txt = strip_subs(p.read_text(encoding='utf-8', errors='ignore'))
        except Exception:
            continue
        if len(txt) > len(best):
            best = txt
    return best


def one_round():
    cfg = dict(DEFAULTS)
    cfg.update(load_json(BASE / 'vid_config.json', {}) or {})
    out_root = Path(cfg.get('out_root') or 'D:/视频简报')
    day_dir = out_root / date.today().isoformat()
    day_dir.mkdir(parents=True, exist_ok=True)
    doc = out_root / '字幕库.txt'
    stp = BASE / 'vid_grab_state.json'
    st = load_json(stp, {'done': {}})
    done = st.get('done') if isinstance(st.get('done'), dict) else {}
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
    nosub = st.get('nosub') if isinstance(st.get('nosub'), dict) else {}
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
    log('限' + str(fresh) + '小时内: 选中 ' + str(len(picked)) + ' 条新的(其中带英文字幕 ' + str(len(picked) - len(reserve[:max(0, len(picked) - (cap - len(reserve))) ])) + '条), 太旧的 ' + str(n_old) + ' 条, 之前已存 ' + str(len(done)) + ' 条')
    if not picked:
        return 0
    now = datetime.now().strftime('%Y-%m-%d %H:%M')
    with open(doc, 'a', encoding='utf-8') as f:
        for r in picked:
            txt = grab_subs(r['id'], day_dir, False)
            name = r['channel'].rsplit('/', 2)[-2]
            f.write('')
            f.write('=' * 60 + chr(10))
            f.write('[抓取 ' + now + '] [' + name + '] ' + r['title'] + chr(10))
            f.write('链接: https://www.youtube.com/watch?v=' + r['id'] + '  (发布 ' + str(r['pub']) + ', 约' + str(int(r['dur'] // 60)) + '分' + str(int(r['dur'] % 60)) + '秒)' + chr(10))
            if txt:
                f.write('[英文字幕原文 ' + str(len(txt)) + '字符]' + chr(10))
                f.write(txt + chr(10))
            else:
                f.write('[没抓到英文字幕(短片常没有), 附视频简介]' + chr(10))
                f.write((r.get('desc') or '(无简介)') + chr(10))
            f.write('=' * 60 + chr(10))
            if txt:
                done[r['id']] = {'title': r['title'], 'at': now, 'subs': len(txt)}
            else:
                nosub[r['id']] = {'title': r['title'], 'at': now}
                log('(无字幕, 6小时后会自动重试一次)')
            log('已存字幕: ' + r['title'][:50] + ' (' + (str(len(txt)) + '字符' if txt else '无字幕') + ')')
    st['done'] = done
    st['nosub'] = nosub
    stp.write_text(json.dumps(st, ensure_ascii=False), encoding='utf-8')
    log('文档位置: ' + str(doc))
    return len(picked)


def main():
    log('字幕采集机启动 (只抓字幕, 不碰AI)')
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
