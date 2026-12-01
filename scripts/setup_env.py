# -*- coding: utf-8 -*-
"""AdFlow skill 一键装环境。

用法:
    python setup_env.py --deps     装 Python 依赖（走清华镜像，国内快）
    python setup_env.py --ffmpeg   下载安装 ffmpeg（约 60MB，一次性，只支持 Windows）
    python setup_env.py --all      上面两样都装

装完跑 python check_env.py 复查。
"""
import gzip
import hashlib
import os
import platform
import shutil
import subprocess
import sys
import urllib.error
import urllib.request

# 输出统一 UTF-8：Windows 下输出走管道时默认是 GBK，agent 读到的中文提示是乱码；编不了的字用替换符顶替，不崩
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SKILL_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENGINE = os.path.join(SKILL_ROOT, "engine")

PIP_MIRROR = "https://pypi.tuna.tsinghua.edu.cn/simple"

# ffmpeg / ffprobe 用 gyan.dev 出的 6.1.1 essentials 构建（GPL v3）。
# 同一个文件有两个下载地址，内容逐字节相同；下完按 SHA-256 校验，对不上就不装。
FFMPEG_SOURCES = (
    "https://cdn.npmmirror.com/binaries/ffmpeg-static/b6.1.1/",  # 国内镜像，快
    "https://github.com/eugeneware/ffmpeg-static/releases/download/b6.1.1/",  # 官方原件
)
FFMPEG_FILES = (
    ("ffmpeg-win32-x64.gz", "ffmpeg.exe",
     "8883a3dffbd0a16cf4ef95206ea05283f78908dbfb118f73c83f4951dcc06d77"),
    ("ffprobe-win32-x64.gz", "ffprobe.exe",
     "f309e6223ad89d2fe54bccd420a7709b66fd27540674e92309578ed491a43c8d"),
)
FFMPEG_DIR = os.path.join(ENGINE, "ffmpeg", "ffmpeg-6.1.1-essentials_build")
DOWNLOAD_DIR = os.path.join(ENGINE, "ffmpeg_download")
MAX_DOWNLOAD_TRIES = 6


def install_deps():
    print("第 1 步: 安装 Python 依赖（走清华镜像，几分钟）...")
    req = os.path.join(ENGINE, "requirements.txt")
    if not os.path.isfile(req):
        print("[X] 找不到 " + req)
        sys.exit(1)
    cmd = [sys.executable, "-m", "pip", "install", "-r", req,
           "-i", PIP_MIRROR, "--disable-pip-version-check"]
    r = subprocess.call(cmd)
    if r != 0:
        print("\n镜像装失败，换官方源再试一次...")
        r = subprocess.call(
            [sys.executable, "-m", "pip", "install", "-r", req,
             "--disable-pip-version-check"])
    if r != 0:
        print("[X] 依赖安装失败。把上面报错那段截图发给 Claude 看原因")
        sys.exit(1)
    print("[OK] Python 依赖装好了")


def _installed_pair():
    """引擎实际能用上的一对 ffmpeg + ffprobe：先看系统 PATH，再看 engine/ffmpeg/*/bin。
    两个都在才算装好——只装了一半时接着装，不能当成已就绪"""
    ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if not (ffmpeg and ffprobe):
        root = os.path.join(ENGINE, "ffmpeg")
        if os.path.isdir(root):
            for sub in sorted(os.listdir(root)):
                bin_dir = os.path.join(root, sub, "bin")
                pair = (os.path.join(bin_dir, "ffmpeg.exe"),
                        os.path.join(bin_dir, "ffprobe.exe"))
                if all(os.path.isfile(p) for p in pair):
                    ffmpeg, ffprobe = pair
                    break
    return (ffmpeg, ffprobe) if ffmpeg and ffprobe else ("", "")


def _download(url, dest):
    """下载一个文件；中途断了从已下的位置接着下，最多试 MAX_DOWNLOAD_TRIES 次"""
    for attempt in range(1, MAX_DOWNLOAD_TRIES + 1):
        done = os.path.getsize(dest) if os.path.exists(dest) else 0
        headers = {"User-Agent": "adflow-skill-setup"}
        if done:
            headers["Range"] = "bytes=%d-" % done
        try:
            request = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(request, timeout=30) as response:
                if done and response.status != 206:
                    done = 0  # 服务器不认续传，只能从头下
                total = done + int(response.getheader("Content-Length") or 0)
                shown = -1
                with open(dest, "ab" if done else "wb") as file:
                    while True:
                        chunk = response.read(256 * 1024)
                        if not chunk:
                            break
                        file.write(chunk)
                        done += len(chunk)
                        percent = done * 100 // total if total else 0
                        if percent != shown:
                            shown = percent
                            print("\r下载中 %d%%（%d / %d MB）" % (
                                percent, done // 1048576, total // 1048576), end="")
            if total and done < total:
                # 连接被掐时 read() 不报错、只是提前返回空，不查这一下会把半截文件当成下完
                raise OSError("连接中途断了：下到 %d / %d 字节" % (done, total))
            print()
            return
        except urllib.error.HTTPError as e:
            # 416 = 本地残留的半截文件比网上的整个文件还长，删掉从头来
            if e.code == 416 and os.path.exists(dest):
                os.remove(dest)
            # 404 这类重试多少次都一样的错，不耗次数，直接换下一个地址
            # （416 除外：半截文件删掉后重下就能成）
            if 400 <= e.code < 500 and e.code not in (408, 416, 429):
                raise OSError("服务器返回 %d: %s" % (e.code, url))
            print("\n第 %d 次没下完（%s）%s" % (
                attempt, e, "，接着上次的进度重试..." if attempt < MAX_DOWNLOAD_TRIES else ""))
        except Exception as e:
            print("\n第 %d 次没下完（%s）%s" % (
                attempt, e, "，接着上次的进度重试..." if attempt < MAX_DOWNLOAD_TRIES else ""))
    raise OSError("下载失败: " + url)


def _sha256_of(path):
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        for chunk in iter(lambda: file.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _fetch_packed(name, digest):
    """下载一个压缩包并校验指纹；第一个地址不行换第二个。
    成功返回本地路径，都不行返回空串"""
    dest = os.path.join(DOWNLOAD_DIR, name)
    for base in FFMPEG_SOURCES:
        try:
            _download(base + name, dest)
        except OSError as e:
            print("[X] " + str(e))
            continue
        if _sha256_of(dest) == digest:
            return dest
        print("[X] %s 校验不过：下到的内容和登记的指纹不一致，不装" % name)
        os.remove(dest)
    return ""


def install_ffmpeg():
    ffmpeg, ffprobe = _installed_pair()
    if ffmpeg:
        print("[OK] ffmpeg 已就绪，不用重复安装: " + ffmpeg)
        return
    if platform.system() != "Windows":
        system = platform.system()
        print("[X] 自动装 ffmpeg 只支持 Windows，这台电脑是 " + system)
        if system == "Darwin":
            print("   装法: 先装 Homebrew（https://brew.sh，照官网那行命令装），"
                  "再在终端运行 brew install ffmpeg")
        else:
            print("   装法: Ubuntu/Debian 运行 sudo apt install ffmpeg，"
                  "别的 Linux 用各自的包管理器装 ffmpeg")
        print("   装完重跑 python check_env.py")
        sys.exit(1)

    print("第 2 步: 下载 ffmpeg（约 60MB，走国内镜像，一般十几秒）...")
    os.makedirs(DOWNLOAD_DIR, exist_ok=True)
    for packed_name, exe_name, digest in FFMPEG_FILES:
        packed = _fetch_packed(packed_name, digest)
        if not packed:
            print("[X] ffmpeg 没下成。手动装法看 references/beginner-guide.md 的 ffmpeg 一节")
            sys.exit(1)
        target = os.path.join(FFMPEG_DIR, "bin", exe_name)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with gzip.open(packed, "rb") as src, open(target, "wb") as dst:
            shutil.copyfileobj(src, dst)
        print("[OK] %s 装好了" % exe_name)
    try:
        shutil.rmtree(DOWNLOAD_DIR)
    except OSError as e:
        print("[!] 临时下载文件夹没清掉（不影响使用）: %s" % e)

    with open(os.path.join(FFMPEG_DIR, "来源与许可.txt"), "w", encoding="utf-8") as file:
        file.write(
            "bin/ffmpeg.exe 和 bin/ffprobe.exe\n"
            "来源: gyan.dev 出的 FFmpeg 6.1.1 essentials 构建，"
            "取自 ffmpeg-static 6.1.1 的官方发布件（国内镜像与官方原件逐字节相同）\n"
            "许可: GNU GPL v3，全文见 https://www.gnu.org/licenses/gpl-3.0.html\n"
            "由本 skill 的 scripts/setup_env.py 下载并校验；"
            "FFmpeg 项目、gyan.dev 与本 skill 没有关联。\n")
    print("[OK] ffmpeg 装好了，位置: " + FFMPEG_DIR)


def main():
    args = sys.argv[1:]
    if not args or args == ["--all"]:
        install_deps()
        install_ffmpeg()
    elif "--deps" in args:
        install_deps()
    elif "--ffmpeg" in args:
        install_ffmpeg()
    else:
        print(__doc__)
        sys.exit(1)
    print("\n最后一步: 跑 python check_env.py 复查，全 [OK] 就能出片了")


if __name__ == "__main__":
    main()
