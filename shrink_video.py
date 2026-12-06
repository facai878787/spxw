# -*- coding: utf-8 -*-
"""
成品视频压缩小工具 (把超过22MB的成品视频压到22MB以内, 方便上传GitHub仓库)
用法: python shrink_video.py
自动扫描今天生成的: D:/视频简报/新闻解说/日期/ 和 D:/视频简报/猎奇视频/日期/
超过22MB的自动压缩(画质基本无感, 抖音 anyway 会再压一遍), 小于22MB的不动
"""

import subprocess
import sys
import time
from pathlib import Path


def find_ff():
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def shrink_one(ff, out, limit_bytes):
    size = out.stat().st_size
    print("  发现大文件: " + out.name + "  " + str(round(size / 1048576, 1)) + "MB")
    tmp = out.with_suffix(".small.mp4")
    combos = [(None, "23"), (None, "26"), ("scale=810:1440", "26"),
              ("scale=810:1440", "29")]
    for vf, crf in combos:
        try:
            args = [ff, "-y", "-loglevel", "error", "-i", str(out)]
            if vf:
                args += ["-vf", vf]
            args += ["-c:v", "libx264", "-preset", "veryfast", "-crf", crf,
                     "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart",
                     str(tmp)]
            subprocess.run(args, check=True)
        except Exception as e:
            print("    压缩出错(" + str(e)[:50] + "), 换下一档")
            continue
        if tmp.exists() and tmp.stat().st_size <= limit_bytes:
            old = out.stat().st_size
            out.unlink()
            tmp.replace(out)
            print("    OK: " + str(round(old / 1048576, 1)) + "MB -> "
                  + str(round(out.stat().st_size / 1048576, 1)) + "MB")
            return True
    # 实在压不到22MB以内, 也用最小的一档
    if tmp.exists():
        old = out.stat().st_size
        out.unlink()
        tmp.replace(out)
        print("    已压到最小: " + str(round(old / 1048576, 1)) + "MB -> "
              + str(round(out.stat().st_size / 1048576, 1)) + "MB")
        return True
    return False


def main():
    limit = 22 * 1024 * 1024
    roots = [Path("D:/视频简报/新闻解说"), Path("D:/视频简报/猎奇视频")]
    ff = find_ff()
    n = 0
    for root in roots:
        if not root.is_dir():
            continue
        for day_dir in sorted(root.iterdir()):
            if not day_dir.is_dir():
                continue
            for out in sorted(day_dir.glob("*.mp4")):
                if out.name.startswith("base") or out.name.startswith("seg_"):
                    continue
                if out.stat().st_size > limit:
                    if shrink_one(ff, out, limit):
                        n += 1
                else:
                    print("  不用压: " + out.name + "  "
                          + str(round(out.stat().st_size / 1048576, 1)) + "MB")
    print("")
    if n:
        print("压缩完成 " + str(n) + " 个, 现在可以传GitHub仓库了 (网页上传, 单文件25MB内)")
    else:
        print("今天没有超过22MB的成品, 不用压缩")
    print("窗口马上关闭..." if "--pause" not in sys.argv else "")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
    if "--pause" in sys.argv:
        time.sleep(30)
