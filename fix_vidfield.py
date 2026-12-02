# -*- coding: utf-8 -*-
# fix_vidfield.py - 频道大换血: 主播播报 -> 现场实拍
#   保留: Daily Dose of Internet(生活趣事实拍)
#   新增: AFP(法新社现场新闻) / AP Archive(AP实拍) / Newsflare(网友实拍突发) / ViralHog(实拍趣事)
#   主播频道只留 Reuters 压轴, 删掉 dwnews/CNBC/SkyNews/France24 4个主播台
# 用法: python fix_vidfield.py   (可重复运行, 已换过自动跳过)
import json
import time
from pathlib import Path

TARGET = [
    'https://www.youtube.com/@AFP/videos',
    'https://www.youtube.com/@APArchive/videos',
    'https://www.youtube.com/@newsflare/videos',
    'https://www.youtube.com/@ViralHog/videos',
    'https://www.youtube.com/@DailyDoseOfInternet/videos',
    'https://www.youtube.com/@Reuters/videos',
]


def main():
    here = Path(__file__).resolve().parent
    cfgp = here / 'vid_config.json'
    try:
        cfg = json.loads(cfgp.read_text(encoding='utf-8'))
    except Exception:
        cfg = {}
    if not isinstance(cfg, dict):
        cfg = {}
    chs = cfg.get('channels') or []
    if chs == TARGET:
        print('[OK] 频道已经是现场实拍组合, 跳过')
        return
    if cfgp.exists():
        bak = cfgp.with_name(cfgp.name + '.bak_vidfield' + str(int(time.time())))
        bak.write_text(cfgp.read_text(encoding='utf-8'), encoding='utf-8')
        print('[备份] 原配置存为', bak.name)
    cfg['channels'] = TARGET
    cfgp.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding='utf-8')
    old = [c.rsplit('/', 2)[-2] for c in chs]
    print('[补丁] 频道已换血:')
    print('       删掉主播台: ' + ', '.join(old) if old else '       (原配置为空)')
    print('       现在的6个频道(前5个全是现场实拍):')
    for c in TARGET:
        print('       - ' + c.rsplit('/', 2)[-2])
    print('[完成] 直接重跑 python ./vid_news.py')


if __name__ == '__main__':
    main()
