# -*- coding: utf-8 -*-
# fix_vidvoice.py - 给视频简报换配音声音(vidvoice1, 可随时重复运行换着听)
# 用法: python ./fix_vidvoice.py   (和 vid_news.py 同一目录)
#       输入编号回车 = 换成那个声音, 并生成 声音试听.mp3 让你先听
import asyncio
import json
import time
from pathlib import Path

VOICES = [
    ('zh-CN-XiaoxiaoNeural', '女 晓晓 - 温柔亲和, 口播最常用, 最不容易腻(推荐)'),
    ('zh-CN-XiaoyiNeural', '女 晓伊 - 年轻清亮, 声线更亮一些'),
    ('zh-CN-XiaobeiNeural', '女 小贝 - 东北口音, 接地气聊天风'),
    ('zh-CN-YunxiNeural', '男 云希 - 年轻阳光(现在用的就是这个, 你嫌沉)'),
    ('zh-CN-YunyangNeural', '男 云扬 - 新闻播音腔, 字正腔圆, 偏正式'),
    ('zh-CN-YunjianNeural', '男 云健 - 浑厚磁性, 纪录片解说风(比云希更沉, 大概率不合适)'),
]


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
        print('[失败] vid_config.json 不是合法JSON: ' + str(e)[:100])
        return
    cur = d.get('voice', '(未设置)')
    print('==== 可选声音(中文, 免费微软AI) ====')
    for i, (v, desc) in enumerate(VOICES, 1):
        tag = '   <- 现在用的' if v == cur else ''
        print('  ' + str(i) + '. ' + desc + tag)
    pick = input('输入编号后回车(例如 1): ').strip()
    if not pick.isdigit() or int(pick) < 1 or int(pick) > len(VOICES):
        print('[失败] 编号不对, 重新运行再选一次, 什么都没改')
        return
    voice, desc = VOICES[int(pick) - 1]
    stamp = str(int(time.time()))
    bak = cfg.with_name(cfg.name + '.bak_' + stamp)
    bak.write_text(src, encoding='utf-8')
    d['voice'] = voice
    cfg.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding='utf-8')
    print('[备份] 原配置存为 ' + bak.name)
    print('[补丁] 配音声音已换成: ' + desc)

    # 生成试听文件
    samp = base / '声音试听.mp3'
    try:
        import edge_tts
        c = edge_tts.Communicate(
            '你好, 换声音成功了。这是试听效果, 我们马上开始今天的国际新闻简报。', voice)
        asyncio.run(c.save(str(samp)))
        print('[试听] 双击播放 ' + samp.name + ' 听效果, 不满意就再运行本脚本换')
    except Exception as e:
        print('[提示] 试听没生成(' + str(e)[:60] + '), 不影响, 下次出片自动用新声音')
    print('[完成] 下次跑 python ./vid_news.py 就用新声音')


main()
