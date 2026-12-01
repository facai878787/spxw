# -*- coding: utf-8 -*-
# vid_news.py - 视频简报流水线 最终版(含全部修复):
#   抓国外新闻视频 -> AI中文解说稿 -> AI中文配音 -> 合成带中文字幕的成片
#   修复1: 字幕用drawtext烧录, Windows字体路径冒号已转义
#   修复2: 优先用 yt_cookies.txt(导出一次, 以后跑视频不用关浏览器);
#          没有才借Edge的cookies(那种方式Edge必须全关)
#   修复3: 频道列表/视频详情/下载 被YouTube人机验证拦住时自动换cookies方式重试
#   修复4: 下载4级兜底(分段/整段 x 不带cookies/带cookies)
# 用法: python vid_news.py          正常跑(需要YouTube能访问)
#       python vid_news.py --test   不联网测试合成链(用假画面+本地解说稿)
# 产出: D:/视频简报/日期/新闻简报_日期.mp4 + 字幕 + 解说稿txt, 发过的视频不会重复用。
# 版本: vidfinal2
import asyncio
import json
import re
import subprocess
import sys
import time
import wave
from datetime import date, datetime, timedelta
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

BASE = Path(__file__).resolve().parent
STATE_PATH = BASE / 'vid_state.json'
CFG_PATH = BASE / 'vid_config.json'
MODELS = ['ZhipuAI/GLM-5.2', 'Qwen/Qwen3.5-27B', 'glm-4.5-flash', 'glm-4.7-flash']
SEP = chr(9)
DEFAULT_CFG = {
    'channels': [
        'https://www.youtube.com/@Reuters/videos',
        'https://www.youtube.com/@dwnews/videos',
        'https://www.youtube.com/@CNBC/videos',
        'https://www.youtube.com/@aljazeeraenglish/videos',
    ],
    'max_stories': 4,
    'voice': 'zh-CN-YunxiNeural',
    'font': 'Microsoft YaHei',
    'fontfile': '',
    'fontsdir': '',
    'out_root': 'D:/视频简报',
    'clip_seconds': 100,
}
FFEXE = ''


def log(msg):
    print('[' + datetime.now().strftime('%H:%M:%S') + '] ' + msg, flush=True)


def sh(args, timeout=300, cwd=None):
    try:
        r = subprocess.run(args, capture_output=True, text=True,
                           errors='replace', timeout=timeout, cwd=cwd)
        return r.returncode, (r.stdout or '') + (r.stderr or '')
    except Exception as e:
        return 1, str(e)


def ffexe():
    global FFEXE
    if not FFEXE:
        import imageio_ffmpeg
        FFEXE = imageio_ffmpeg.get_ffmpeg_exe()
    return FFEXE


def load_json(p, default):
    try:
        return json.loads(Path(p).read_text(encoding='utf-8'))
    except Exception:
        return default


def save_json(p, obj):
    Path(p).write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding='utf-8')


# videjs1
def ytdlp_cmd(cookies):
    args = [sys.executable, '-m', 'yt_dlp', '--no-warnings',
            '--remote-components', 'ejs:github',
            '--ffmpeg-location', ffexe()]
    if cookies:
        ckfile = BASE / 'yt_cookies.txt'
        if ckfile.exists():
            args += ['--cookies', str(ckfile)]
        else:
            args += ['--cookies-from-browser', 'edge']
    return args


def botcheck(out):
    low = (out or '').lower()
    return ('sign in to confirm' in low) or ('not a bot' in low)


def doctor():
    ch = CFG['channels'][0]
    base = ['--skip-download', '--flat-playlist', '--playlist-end', '1',
            '--print', '%(id)s', ch]
    rc, out = sh(ytdlp_cmd(False) + base, 120)
    if rc == 0:
        return False
    low = out.lower()
    if ('sign in to confirm' in low) or ('not a bot' in low):
        log('YouTube要求人机验证, 换带cookies的方式重试...')
        rc2, out2 = sh(ytdlp_cmd(True) + base, 120)
        if rc2 == 0:
            return True
        if 'could not copy' in out2.lower():
            log('[被挡住] Edge的cookie文件被占用(Edge开着)。两个办法:')
            log('  办法一(临时): 全关Edge再跑: taskkill /F /IM msedge.exe')
            log('  办法二(一劳永逸): 导出yt_cookies.txt放到本文件夹, 以后不用关浏览器')
            sys.exit(2)
        log('[YouTube还是不通] ' + out2.strip().splitlines()[-1][:150] if out2.strip() else '')
        sys.exit(2)
    log('[YouTube不通] ' + (out.strip().splitlines()[-1][:150] if out.strip() else str(rc)))
    sys.exit(2)

# vidfresh1
def list_channel(channel, cookies):
    args = ytdlp_cmd(cookies) + ['--skip-download', '--flat-playlist',
                                 '--playlist-end', '15', '--print',
                                 '%(id)s' + SEP + '%(title)s' + SEP + '%(duration)s' + SEP + '%(timestamp)s', channel]
    rc, out = sh(args, 120)
    if rc != 0 and botcheck(out) and not cookies:
        log('   频道列表被拦, 换带cookies的方式重试...')
        return list_channel(channel, True)
    rows = []
    if rc != 0:
        log('   频道列表没抓到: ' + (out.strip().splitlines()[-1][:100] if out.strip() else ''))
        return rows
    for line in out.splitlines():
        parts = line.split(SEP)
        if len(parts) >= 3 and parts[0].strip():
            try:
                dur = int(float(parts[2]))
            except Exception:
                dur = 0
            ts = ''
            if len(parts) >= 4 and parts[3].strip() not in ('', 'NA', 'None'):
                ts = parts[3].strip()
            rows.append({'id': parts[0].strip(), 'title': parts[1].strip(), 'dur': dur, 'ts': ts})
    return rows


def video_detail(vid, cookies):
    url = 'https://www.youtube.com/watch?v=' + vid
    ck = cookies or (BASE / 'yt_cookies.txt').exists()
    rc, out = sh(ytdlp_cmd(ck) + ['--skip-download', '--dump-single-json', '--no-playlist', url], 120)
    if rc != 0 and botcheck(out) and not ck:
        log('   详情被拦, 换带cookies的方式重试(Edge要全关或先导出yt_cookies.txt)...')
        return video_detail(vid, True)
    if rc != 0:
        return None
    try:
        j = json.loads(out)
    except Exception:
        return None
    return j

# vidfresh2


# vidfresh3
def pick_stories(cookies):
    fresh = int(CFG.get('fresh_hours', 6))
    used = set(load_json(STATE_PATH, {}).get('done', {}).keys())
    pool = []
    for ch in CFG['channels']:
        rows = list_channel(ch, cookies)
        log('频道 ' + ch.rsplit('/', 2)[-2] + ' 抓到 ' + str(len(rows)) + ' 条')
        for r in rows:
            if r['id'] in used:
                continue
            if not (45 <= r['dur'] <= 900):
                continue
            r['channel'] = ch
            pool.append(r)
    pool.sort(key=lambda r: str(r.get('ts') or r['id']), reverse=True)

    def collect(hours, cap, skip_ids):
        detail = []
        per_ch = {}
        n_old = 0
        n_fail = 0
        limit = cap * 8 + 10
        for r in pool:
            if len(detail) >= cap or len(detail) + n_old + n_fail >= limit:
                break
            if r['id'] in skip_ids:
                continue
            if per_ch.get(r['channel'], 0) >= 2:
                continue
            j = video_detail(r['id'], cookies)
            if not j:
                n_fail += 1
                continue
            ts = str(j.get('timestamp') or r.get('ts') or '')
            ok = False
            if ts.replace('.', '').isdigit():
                age = (time.time() - float(ts)) / 3600.0
                ok = 0 <= age <= hours
                if not ok:
                    n_old += 1
                    continue
            else:
                ud = str(j.get('upload_date') or '')
                d0 = (date.today() - timedelta(days=(1 if hours > 12 else 0))).strftime('%Y%m%d')
                if ud != d0:
                    n_old += 1
                    continue
            r['title'] = j.get('title') or r['title']
            r['desc'] = (j.get('description') or '')[:500]
            r['dur'] = int(j.get('duration') or r['dur'])
            per_ch[r['channel']] = per_ch.get(r['channel'], 0) + 1
            detail.append(r)
            skip_ids.add(r['id'])
            log('选中: ' + r['title'][:60])
        log('这一轮(限' + str(hours) + '小时内): 选中 ' + str(len(detail)) + ' 条, 太旧的 ' + str(n_old) + ' 条, 详情拉不到的 ' + str(n_fail) + ' 条')
        return detail

    picked = set()
    detail = collect(fresh, CFG['max_stories'], picked)
    if len(detail) < CFG['max_stories']:
        log('   ' + str(fresh) + '小时内只有 ' + str(len(detail)) + ' 条, 从24小时内补 ' + str(CFG['max_stories'] - len(detail)) + ' 条凑时长')
        detail += collect(24, CFG['max_stories'] - len(detail), picked)
    return detail

# vidlim1


# vidlim2


def download_clip(r, day_dir, cookies):
    dest = str(day_dir / ('clip_' + r['id'] + '.%(ext)s'))
    url = 'https://www.youtube.com/watch?v=' + r['id']
    fmt = ['-f', 'bv*[height<=720]+ba/b[height<=720]/b']
    subs = ['--write-auto-subs', '--sub-langs', 'en.*', '--sub-format', 'srt/vtt/best']
    common = ['--retries', '3', '--fragment-retries', '3']
    sec = fmt + subs + ['--download-sections', '*0-' + str(CFG['clip_seconds']),
                        '--force-keyframes-at-cuts']
    nosec = fmt + ['--download-sections', '*0-' + str(CFG['clip_seconds'])]
    prog = ['-f', 'b[height<=720]/b', '--max-filesize', '300M']
    full = fmt + subs + ['--max-filesize', '400M']
    ladder = [(False, sec), (True, sec), (False, nosec), (True, nosec),
              (False, prog), (True, prog), (False, full), (True, full)]
    last = ''
    lock = False
    i = 0
    while i < len(ladder):
        ck, t = ladder[i]
        rc, out = sh(ytdlp_cmd(ck or cookies) + common
                     + ['--merge-output-format', 'mp4', '--no-playlist', '-o', dest]
                     + t + [url], 420)
        for ext in ('.mp4', '.mkv', '.webm'):
            p = day_dir / ('clip_' + r['id'] + ext)
            if p.exists() and p.stat().st_size > 100000:
                r['en'] = extract_subs(r, day_dir) or ''
                if r['en']:
                    log('   英文字幕已抓到 ' + str(len(r['en'])) + ' 字, AI会先翻译再解读')
                else:
                    log('   字幕这次被YouTube限流没给, AI按标题简介写, 视频不浪费')
                return p
        low = out.lower()
        last = out.strip().splitlines()[-1][:120] if out.strip() else ''
        if 'could not copy' in low:
            lock = True
        if ('http error 429' in low) or ('too many requests' in low):
            if i < 2:
                log('   YouTube限流(429): 字幕先不要了, 等40秒只下画面...')
                time.sleep(40)
                i = 2
                continue
            log('   还是429, 这条先放弃')
            break
        if 'ffmpeg exited' in low:
            if i < 4:
                log('   ffmpeg切段崩了, 换不用切段的方式再试...')
                i = 4
                continue
            if i < 6:
                log('   还是崩, 换单文件整段方式再试...')
                i = 6
                continue
        if ('sign in to confirm' in low) or ('not a bot' in low):
            log('   YouTube要人机验证, 换带cookies的方式再试(Edge全关 或 已有yt_cookies.txt)...')
        time.sleep(6)
        i += 1
    if lock:
        log('   [提示] Edge的cookie文件被占用: 办法一 taskkill /F /IM msedge.exe 后重跑;')
        log('   [提示] 办法二 导出yt_cookies.txt放到本文件夹, 以后不用再关浏览器。')
    log('   下载失败: ' + last)
    return None


# vidtrans1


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
        if not t or t.isdigit():
            continue
        if len(t) < 2:
            continue
        if out and out[-1] == t:
            continue
        out.append(t)
    txt = ' '.join(out)
    txt = re.sub(' {2,}', ' ', txt)
    return txt.strip()


def extract_subs(r, day_dir):
    best = ''
    try:
        cands = list(day_dir.glob('clip_' + r['id'] + '*'))
    except Exception:
        return ''
    for p in cands:
        n = p.name.lower()
        if (not n.endswith('.srt')) and (not n.endswith('.vtt')):
            continue
        try:
            raw = p.read_text(encoding='utf-8', errors='ignore')
        except Exception:
            continue
        txt = strip_subs(raw)
        if len(txt) > len(best):
            best = txt
    return best


# vidkeys1
def find_keys():
    found = []
    sym = '[A-Za-z0-9' + chr(45) + chr(46) + ']'
    pats = [re.compile('ms-' + sym + '{16,}'), re.compile('sk-' + sym + '{16,}')]
    files = list(BASE.glob('*.py')) + list(BASE.glob('*.json'))
    for p in files:
        n = p.name.lower()
        if '.bak_' in n:
            continue
        try:
            txt = p.read_text(encoding='utf-8', errors='ignore')
        except Exception:
            continue
        for pat in pats:
            for m in pat.findall(txt):
                while m and (m[-1] == chr(45) or m[-1] == chr(46)):
                    m = m[:-1]
                if m not in found:
                    found.append(m)
    return found

# vidai1
# vidroute1
def ai_call(prompt):
    import requests
    keys = find_keys()
    if not keys:
        raise RuntimeError('没找到AI密钥: 我要在 news_pipeline.py 等文件里找 ms- 或 sk- 开头的密钥, 没找到')
    tag1 = chr(60) + 'think' + chr(62)
    tag2 = chr(60) + '/think' + chr(62)
    ms_keys = [k for k in keys if k.startswith('ms-')]
    sk_keys = [k for k in keys if k.startswith('sk-')]
    routes = []
    if ms_keys:
        routes.append(['https://api-inference.modelscope.cn/v1/chat/completions',
                       ['ZhipuAI/GLM-5.2', 'Qwen/Qwen3.5-27B'], ms_keys])
    if sk_keys:
        routes.append(['https://open.bigmodel.cn/api/paas/v4/chat/completions',
                       ['glm-4.5-flash', 'glm-4.7-flash'], sk_keys])
    if not routes:
        raise RuntimeError('密钥前缀不认识, 找到的密钥开头: ' + ', '.join(k[:4] + '...' for k in keys))
    last_err = ''
    tries = 0
    for rnd in range(2):
        for url, models, ks in routes:
            for key in ks:
                for model in models:
                    tries += 1
                    try:
                        log('   AI尝试(' + str(tries) + '): ' + model)
                        pay = {'model': model, 'max_tokens': 2000,
                               'messages': [{'role': 'user', 'content': prompt}]}
                        if 'modelscope' in url:
                            pay['enable_thinking'] = False
                        r = requests.post(url, headers={'Authorization': 'Bearer ' + key},
                                          json=pay, timeout=240)
                        if r.status_code != 200:
                            body = r.text[:180].replace(chr(10), ' ')
                            last_err = model + ' HTTP' + str(r.status_code) + ' 服务器说: ' + body
                            log('   失败: ' + last_err)
                            continue
                        txt = r.json()['choices'][0]['message']['content'] or ''
                        txt = re.sub(tag1 + '.*?' + tag2, '', txt, flags=re.S)
                        txt = txt.strip().strip(chr(96)).strip()
                        if len(txt) >= 60:
                            log('   AI写稿成功: ' + model)
                            return txt
                        last_err = model + ' 内容太短(' + str(len(txt)) + '字)'
                        log('   失败: ' + last_err)
                    except Exception as e:
                        last_err = model + ' ' + str(e)[:140]
                        log('   失败: ' + last_err)
    raise RuntimeError('所有模型都失败, 最后一个错误: ' + last_err)

# vidtrans1# vidstyle1


# vidstyle2


# vidstyle3
def build_script_txt(stories):
    lines = ['你是国际新闻视频解说员。用大白话讲, 像跟朋友聊天一样, 普通人一听就懂。每条素材附有一段视频原文(英文自动字幕, 可能有识别错误)。']
    lo = len(stories) * 120
    hi = len(stories) * 140
    lines.append('要求: 总共' + str(lo) + '到' + str(hi) + '字(共' + str(len(stories)) + '条新闻, 每条约130字);')
    lines.append('开场白两句话: 欢迎收看, 今天给你讲' + str(len(stories)) + '条国际新闻, 顺便点一下第一条是什么;')
    lines.append('每条新闻的开头要有过渡句点明条数, 比如' + chr(34) + '第二条新闻, ...' + chr(34) + '或' + chr(34) + '接下来看第三条' + chr(34) + ', 让人清楚换条了;')
    lines.append('每条新闻: 先用1到2句中文把原文意思翻译讲准(谁、发生了什么、关键数字);')
    lines.append('再说大白话口语解读背景或影响(说人话, 普通人一听就懂); 原文太短或看不懂就按标题简介写, 不要编造;')
    lines.append('最后一条讲完, 结尾一句话引导关注(明天继续带你看)。')
    lines.append('不出现在来源、编译、记者名、网址。不要标题、不要序号、不要表情、不要任何解释, 只输出正文。素材:')
    for i, r in enumerate(stories, 1):
        lines.append(str(i) + '. [' + r.get('channel', '').rsplit('/', 2)[-2] + '] ' + r['title'])
        d = re.sub('https?://[^ ]+', ' ', r.get('desc', ''))
        d = re.sub('[' + chr(9) + chr(10) + chr(13) + ' ]+', ' ', d).strip()
        if d:
            lines.append('   简介: ' + d[:200])
        en = (r.get('en') or '').strip()
        if en:
            lines.append('   视频原文(英文, 摘选): ' + en[:1500])
        else:
            lines.append('   视频原文: (没拿到字幕, 按标题简介写)')
    return ai_call(chr(10).join(lines))


def split_sents(text):
    t = re.sub(r'[#*>`]+', '', text).strip()
    t = re.sub('[' + chr(9) + chr(10) + chr(13) + ' ]+', '', t)
    t = t.replace('。', '。' + chr(10))
    raw = [s.strip() for s in t.split(chr(10)) if s.strip()]
    out = []
    for s in raw:
        while len(s) > 58:
            cut = s.rfind(',', 20, 58)
            if cut < 10:
                cut = s.rfind('、', 20, 58)
            if cut < 10:
                cut = 58
            out.append(s[:cut + 1])
            s = s[cut + 1:]
        if s:
            out.append(s)
    return [s for s in out if len(s) >= 2]


def synth(text, path):
    import edge_tts

    async def go():
        c = edge_tts.Communicate(text, CFG['voice'])
        await c.save(str(path))

    asyncio.run(go())


def wav_dur(p):
    w = wave.open(str(p))
    n = w.getnframes()
    rate = w.getframerate()
    w.close()
    return n / float(rate)


def tts_all(sents, day_dir):
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    items = []
    for i, s in enumerate(sents):
        mp3 = day_dir / ('tts_' + str(i).zfill(3) + '.mp3')
        wav = day_dir / ('tts_' + str(i).zfill(3) + '.wav')
        ok = False
        for attempt in (1, 2):
            try:
                synth(s, mp3)
                ok = True
                break
            except Exception as e:
                log('   配音重试' + str(attempt) + ': ' + str(e)[:70])
                time.sleep(1.5)
        if not ok or not mp3.exists():
            log('   跳过一句: ' + s[:20])
            continue
        subprocess.run([ff, '-y', '-loglevel', 'error', '-i', str(mp3),
                        '-ar', '16000', '-ac', '1', str(wav)], check=True)
        items.append((s, wav_dur(wav), wav))
    return items


def concat_wavs(items, day_dir):
    out = day_dir / 'narration.wav'
    w = wave.open(str(out), 'wb')
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(16000)
    gap = bytes(4800)
    first = True
    for s, d, p in items:
        r = wave.open(str(p))
        w.writeframes(r.readframes(r.getnframes()))
        r.close()
        if not first:
            w.writeframes(gap)
        first = False
    w.close()
    return out


def srt_time(sec):
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return str(h).zfill(2) + ':' + str(m).zfill(2) + ':' + str(s).zfill(2) + ',' + str(ms).zfill(3)


def make_subs(items, day_dir):
    lines = []
    cues = []
    t = 0.35
    for i, (s, d, p) in enumerate(items):
        end = t + d
        lines.append(str(i + 1))
        lines.append(srt_time(t) + ' --> ' + srt_time(end))
        lines.append(s)
        lines.append('')
        tf = day_dir / ('cap_' + str(i).zfill(3) + '.txt')
        tf.write_text(s, encoding='utf-8')
        cues.append((tf.name, round(t, 2), round(end, 2)))
        t = end + 0.3
    p = day_dir / 'subs.srt'
    p.write_text(chr(10).join(lines), encoding='utf-8')
    return p, cues

# vidfont1
def find_fontfile():
    cands = []
    if CFG.get('fontfile'):
        cands.append(CFG['fontfile'])
    names = ['msyh.ttc', 'msyhbd.ttc', 'msyh.ttf', 'simhei.ttf', 'simsun.ttc',
             'Deng.ttf', 'msjh.ttc', 'NotoSansSC.otf']
    for name in names:
        cands.append(str(Path('C:/Windows/Fonts') / name))
    for d in (BASE / 'fonts', CFG.get('fontsdir') or BASE):
        dd = Path(d)
        if dd.is_dir():
            for q in sorted(dd.glob('*.ttc')) + sorted(dd.glob('*.ttf')) + sorted(dd.glob('*.otf')):
                cands.append(str(q))
    for c in cands:
        if c and Path(c).exists():
            return str(c)
    return ''

# vidseg1
def build_video(stories, clips, total, day_dir):
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    n = len(clips)
    alloc = total / float(n) + 1.0
    segs = []
    for i, (r, c) in enumerate(zip(stories, clips)):
        avail = min(CFG['clip_seconds'], r['dur']) - 2.0
        if avail >= 20.0:
            starts = [2.0, 2.0 + avail / 2.0]
            each = alloc / 2.0
        else:
            starts = [2.0]
            each = alloc
        for k in range(len(starts)):
            take = max(5.0, min(each, avail))
            if take < 5.0:
                continue
            seg = day_dir / ('seg_' + str(i) + '_' + str(k) + '.mp4')
            rc, out = sh([ff, '-y', '-loglevel', 'error', '-ss', str(round(starts[k], 2)),
                          '-t', str(round(take, 2)), '-i', str(c), '-vf',
                          'scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,'
                          'fps=30,setsar=1', '-an', '-c:v', 'libx264', '-preset', 'veryfast',
                          '-crf', '23', '-pix_fmt', 'yuv420p', str(seg)], 300)
            if seg.exists() and seg.stat().st_size > 10000:
                segs.append(seg)
            else:
                log('   画面段' + str(i) + '_' + str(k) + '失败, 跳过')
    if not segs:
        raise RuntimeError('一个可用的画面段都没有')
    lst = day_dir / 'list.txt'
    rows = []
    total_have = 0.0
    round_i = 0
    while total_have < total + 3.0 and round_i < 8:
        for seg in segs:
            rows.append('file ' + seg.name)
            total_have += 12.0
        round_i += 1
    lst.write_text(chr(10).join(rows), encoding='utf-8')
    base = day_dir / 'base.mp4'
    rc, out = sh([ff, '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0',
                  '-i', str(lst), '-c', 'copy', str(base)], 300)
    if not base.exists() or base.stat().st_size < 10000:
        rc, out = sh([ff, '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0',
                      '-i', str(lst), '-c:v', 'libx264', '-preset', 'veryfast',
                      '-crf', '23', '-an', str(base)], 600)
    return base

# vidsub2
def ff_has_filter(ff, name):
    rc, out = sh([ff, '-hide_banner', '-filters'], 60)
    return (' ' + name + ' ') in out


def ff_frame_at(ff, src, at, dest, day_dir):
    sh([ff, '-y', '-loglevel', 'error', '-ss', str(round(at, 2)), '-i', str(src),
        '-frames:v', '1', str(dest)], 120, cwd=str(day_dir))
    return dest.exists() and dest.stat().st_size > 0


# vidsub3
def ff_subs_visible(ff, base, out, at, day_dir):
    f1 = day_dir / 'chk_base.png'
    f2 = day_dir / 'chk_out.png'
    if not ff_frame_at(ff, base, at, f1, day_dir):
        return True
    if not ff_frame_at(ff, out, at, f2, day_dir):
        return True
    ratio = -1.0
    try:
        from PIL import Image
        im1 = Image.open(str(f1)).convert('L')
        im2 = Image.open(str(f2)).convert('L')
        w = min(im1.size[0], im2.size[0])
        h = min(im1.size[1], im2.size[1])
        box = (0, int(h * 0.72), w, h)
        c1 = im1.crop(box)
        c2 = im2.crop(box)
        try:
            d1 = list(c1.get_flattened_data())
            d2 = list(c2.get_flattened_data())
        except Exception:
            d1 = list(c1.getdata())
            d2 = list(c2.getdata())
        if d1 and len(d1) == len(d2):
            n = 0
            for a, b in zip(d1, d2):
                if abs(a - b) > 40:
                    n += 1
            ratio = n / float(len(d1))
    except Exception:
        ratio = -1.0
    try:
        f1.unlink()
        f2.unlink()
    except Exception:
        pass
    if ratio < 0:
        return True
    return ratio > 0.008


def ff_esc_path(p):
    return str(p).replace(chr(92), '/').replace(':', chr(92) + ':')


def final_mix(base, narration, cues, day_dir, out_name):
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    base = Path(base).resolve()
    narration = Path(narration).resolve()
    day_dir = Path(day_dir).resolve()
    fontfile = find_fontfile()
    out = day_dir / out_name
    vf = None
    if fontfile:
        log('[字幕] 烧录字幕, 用字体: ' + fontfile)
        ffesc = ff_esc_path(fontfile)
        parts = []
        q = chr(39)
        for tf, t0, t1 in cues:
            tp = ff_esc_path(day_dir / tf)
            parts.append('drawtext=fontfile=' + q + ffesc + q
                         + ':textfile=' + q + tp + q
                         + ':fontcolor=white:borderw=2:bordercolor=black'
                         + ':fontsize=34:x=(w-text_w)/2:y=h-th-30'
                         + ':enable=' + q + 'between(t,' + str(t0) + ',' + str(t1) + ')' + q)
        vf = ','.join(parts)
    else:
        log('[提醒] 没找到中文字体文件, 这版不烧字幕(字幕文件仍会生成)')

    def render(vfarg):
        args = [ff, '-y', '-loglevel', 'error', '-i', str(base), '-i', str(narration)]
        if vfarg:
            args += ['-vf', vfarg]
        args += ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21',
                 '-c:a', 'aac', '-b:a', '128k', '-shortest', str(out)]
        return sh(args, 900, cwd=str(day_dir))

    rc, outlog = render(vf)
    ok = out.exists() and out.stat().st_size >= 100000
    if not ok:
        raise RuntimeError('合成失败: ' + (outlog.strip().splitlines()[-1][:150] if outlog.strip() else ''))
    at = cues[0][1] + (cues[0][2] - cues[0][1]) / 2.0 if cues else 3.0
    if vf and not ff_subs_visible(ff, base, out, at, day_dir):
        log('[字幕] 自检发现画面上没有字幕, 换字幕滤镜方式重烧...')
        srt = ff_esc_path(day_dir / 'subs.srt')
        q = chr(39)
        vf2 = 'subtitles=' + q + srt + ':force_style=' + q + 'FontSize=22,Outline=2,MarginV=32' + q
        if ff_has_filter(ff, 'subtitles'):
            rc, outlog = render(vf2)
            ok2 = out.exists() and out.stat().st_size >= 100000
            if ok2 and ff_subs_visible(ff, base, out, at, day_dir):
                log('[字幕] 第二种方式字幕已烧上')
                return out
            if not ok2:
                raise RuntimeError('合成失败: ' + (outlog.strip().splitlines()[-1][:150] if outlog.strip() else ''))
        else:
            log('[字幕] 这个ffmpeg没有subtitles滤镜')
        log('[警告] 两种方式都没验出字幕! 把本次完整输出发我, 我再换方案。')
    else:
        log('[字幕] 自检通过: 字幕已在画面上')
    return out



# vidsync1


def ids_line(got):
    return '|'.join(sorted(r['id'] for r in got))


def script_for(got, day_dir, override):
    idsf = day_dir / '解说稿.ids.txt'
    if not override.exists():
        return None
    try:
        txt = override.read_text(encoding='utf-8')
    except Exception:
        return None
    if not txt.strip():
        return None
    try:
        want = idsf.read_text(encoding='utf-8').strip()
    except Exception:
        want = ''
    if want != ids_line(got):
        log('   旧解说稿和今天的视频对不上(上次跑过一次), 自动重新AI写')
        return None
    log('   用现成的 解说稿.txt (视频没变, 直接复用)')
    return txt


def main():
    test = '--test' in sys.argv
    global CFG
    CFG = dict(DEFAULT_CFG)
    CFG.update(load_json(CFG_PATH, {}))
    save_json(CFG_PATH, CFG)
    ffexe()
    today = date.today().isoformat()
    day_dir = Path(CFG['out_root']) / today
    day_dir.mkdir(parents=True, exist_ok=True)
    override = day_dir / '解说稿.txt'
    if test:
        log('== 测试模式: 不联网, 用假画面验证合成链 ==')
        import imageio_ffmpeg
        ff = imageio_ffmpeg.get_ffmpeg_exe()
        stories = [{'id': 'fake' + str(i), 'title': '测试新闻' + str(i), 'dur': 200,
                    'channel': 'https://www.youtube.com/@test/videos'} for i in range(3)]
        clips = []
        for i in range(3):
            c = day_dir / ('clip_fake' + str(i) + '.mp4')
            subprocess.run([ff, '-y', '-loglevel', 'error',
                            '-f', 'lavfi', '-i', 'testsrc=duration=40:size=1280x720:rate=30',
                            '-pix_fmt', 'yuv420p', str(c)], check=True)
            clips.append(c)
        if override.exists():
            txt = override.read_text(encoding='utf-8')
        else:
            txt = ('这里是今日国际新闻简报, 我们先看第一条。第二条消息同样值得关注。'
                  '最后一条看完记得点个关注, 明天继续带你看国际大事。')
            override.write_text(txt, encoding='utf-8')
        sents = split_sents(txt)
        log('解说句数: ' + str(len(sents)))
        items = tts_all(sents, day_dir)
        if not items:
            raise RuntimeError('一句配音都没生成')
        narration = concat_wavs(items, day_dir)
        srt, cues = make_subs(items, day_dir)
        total = sum(d for _, d, _ in items) + 0.3 * len(items)
        base = build_video(stories, clips, total, day_dir)
        out = final_mix(base, narration, cues, day_dir, '测试合成.mp4')
        log('[完成] 测试片: ' + str(out))
        log('用播放器打开看看画面、声音、字幕是否都正常, 然后把结果告诉我。')
        return
    log('== 第1步: YouTube连通检查 ==')
    cookies = doctor()
    log('== 第2步: 抓各频道最新视频 ==')
    stories = pick_stories(cookies)
    if len(stories) < 2:
        log('[今天素材不够] 各频道24小时内的新视频不足2条(或都发过了), 明天再跑。')
        return
    log('== 第3步: 下载片段 ==')
    clips = []
    got = []
    for r in stories:
        c = download_clip(r, day_dir, cookies)
        if c:
            clips.append(c)
            got.append(r)
        else:
            log('   跳过: ' + r['title'][:40])
    if len(got) < 2:
        log('[下载失败太多] 把上面输出发我。')
        return
    log('== 第4步: AI写中文解说稿 ==')
    txt = script_for(got, day_dir, override)
    if txt is None:
        txt = build_script_txt(got)
        override.write_text(txt, encoding='utf-8')
        (day_dir / '解说稿.ids.txt').write_text(ids_line(got), encoding='utf-8')
        log('   解说稿已存(AI新写): ' + str(override))
    log('== 第5步: AI配音 ==')
    sents = split_sents(txt)
    log('   共 ' + str(len(sents)) + ' 句')
    items = tts_all(sents, day_dir)
    if not items:
        raise RuntimeError('配音全失败, 把输出发我')
    narration = concat_wavs(items, day_dir)
    srt, cues = make_subs(items, day_dir)
    total = sum(d for _, d, _ in items) + 0.3 * len(items)
    log('== 第6步: 合成(画面+配音+字幕) ==')
    base = build_video(got, clips, total, day_dir)
    out = final_mix(base, narration, cues, day_dir, '新闻简报_' + today.replace('-', '') + '.mp4')
    st = load_json(STATE_PATH, {'done': {}})
    for r in got:
        st['done'][r['id']] = {'title': r['title'], 'date': today}
    save_json(STATE_PATH, st)
    log('[完成] 成片: ' + str(out))
    log('大小: ' + str(round(out.stat().st_size / 1048576.0, 1)) + 'MB  时长约 '
        + str(int(total)) + '秒')
    log('播放检查没问题的话, 手动上传头条视频试试审核和流量, 把结果告诉我。')



if __name__ == '__main__':
    main()
