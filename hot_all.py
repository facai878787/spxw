# -*- coding: utf-8 -*-
# hot_all.py - 头条热榜个人爆文 一键两连跑
#   第1步 跑 hot_grab.py   抓当前热榜   -> D:/文章/热榜/热榜最新.txt
#   第2步 跑 viral_watch.py 按热榜搜"普通人写的爆文", 过滤掉新华网等大媒体
#                          -> D:/文章/热榜/爆款参考.txt
# 用法(在 D:/autotrade 下):
#   python hot_all.py          跑一轮就退出(先热榜后爆文)
#   python hot_all.py loop     常驻循环, 每小时自动一轮(停止按 Ctrl+C)
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent
LOOP_MINUTES = 60


def log(s):
    print("[" + datetime.now().strftime("%H:%M:%S") + "] " + str(s), flush=True)


def run_step(script, args):
    """跑子脚本, 转发它的全部输出; 失败返回False但不中断下一步"""
    log("")
    log("====== 第" + ("一二"[0 if script.startswith("hot") else 1]) + "步: "
        + script + " ======")
    try:
        r = subprocess.run(
            [sys.executable, str(BASE / script)] + args,
            cwd=str(BASE))
        return r.returncode == 0
    except KeyboardInterrupt:
        raise
    except Exception as e:
        log("!! " + script + " 启动失败: " + str(e)[:80])
        return False


def one_round():
    ok1 = run_step("hot_grab.py", [])
    ok2 = run_step("viral_watch.py", [])
    log("")
    if ok1 and ok2:
        log("✔ 本轮完成: 热榜最新.txt + 爆款参考.txt 都在 D:/文章/热榜/ 里, 记事本打开看")
    elif ok2:
        log("△ 热榜抓取没成功, 爆款参考用的是上一次的热榜话题")
    else:
        log("△ 本轮有一步没跑成, 看上面的报错; 网络正常的话下一轮自动恢复")
    return ok1 and ok2


def main():
    print("=" * 58)
    print(" 头条热榜 个人爆文 一键两连跑 (热榜采集 + 普通人爆文筛选)")
    print(" 结果: D:/文章/热榜/热榜最新.txt 和 爆款参考.txt")
    print("=" * 58)
    if "loop" in sys.argv:
        print("循环模式: 每 " + str(LOOP_MINUTES) + " 分钟一轮, Ctrl+C 退出")
        while True:
            try:
                one_round()
            except KeyboardInterrupt:
                print("已手动停止")
                return
            except Exception:
                import traceback
                traceback.print_exc()
            try:
                time.sleep(LOOP_MINUTES * 60)
            except KeyboardInterrupt:
                print("已手动停止")
                return
    else:
        one_round()


if __name__ == "__main__":
    main()
