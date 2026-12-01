# -*- coding: utf-8 -*-
# fix_vidcfg.py - 把视频简报每期条数从4条提到6条(vidcfg1)
# 目的: 80秒偏短, 头条视频收益看播放时长, 6条约2分半最划算
# 用法: python ./fix_vidcfg.py   (和 vid_news.py 同一目录)
# 可重复运行; 会自动备份 vid_config.json
import json
import time
from pathlib import Path


def main():
    base = Path(__file__).resolve().parent
    cfg = base / 'vid_config.json'
    if not cfg.exists():
        print('[失败] 没找到 vid_config.json (先跑一次 vid_news.py 会自动生成)')
        return
    src = cfg.read_text(encoding='utf-8')
    try:
        d = json.loads(src)
    except Exception as e:
        print('[失败] vid_config.json 内容不是合法JSON, 别手改, 把文件内容发我: ' + str(e)[:100])
        return
    old = d.get('max_stories')
    if old == 6:
        print('[OK] 已经是6条, 不用重复运行')
        return
    d['max_stories'] = 6
    out = json.dumps(d, ensure_ascii=False, indent=2)
    stamp = str(int(time.time()))
    bak = cfg.with_name(cfg.name + '.bak_' + stamp)
    bak.write_text(src, encoding='utf-8')
    cfg.write_text(out, encoding='utf-8')
    print('[备份] 原配置存为 ' + bak.name)
    print('[补丁] 每期新闻条数: ' + str(old) + ' -> 6 (成片约2分半, 解说稿约500-600字)')
    print('[完成] 下次跑 python ./vid_news.py 生效')


main()
