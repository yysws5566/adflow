# -*- coding: utf-8 -*-
"""
TTS 静音裁剪 — 消除段间"静音叠加"导致的长间隔

核心: 用 FFmpeg silenceremove 裁掉每段 TTS 音频首尾的"真静音"
(数字 padding)，让段间停顿值 = 真实听感间隔。

设计要点(不误伤语音表达):
  - 阈值默认 -50dB: 只裁准数字静音(<-60dB)，轻声尾音("吗/了")最低
    约 -45dB，绝不会被误判。
  - 头部保留 20ms、尾部保留 50ms: 双重余量，保护开头送气音和句末轻声余韵。
"""
import logging
import os
import subprocess

from adflow.utils.ffmpeg_finder import get_ffmpeg_cmd, get_ffprobe_cmd

logger = logging.getLogger("adflow.audio_trim")


def _probe_duration_ms(audio_path: str) -> int:
    """FFprobe 精确读取音频时长(ms)，失败返回 0"""
    try:
        result = subprocess.run(
            [get_ffprobe_cmd(), "-v", "quiet",
             "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1",
             audio_path],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10,
        )
        return int(float(result.stdout.strip()) * 1000)
    except (ValueError, subprocess.TimeoutExpired, OSError):
        return 0


def _decoded_duration_ms(audio_path: str) -> int:
    """实际解码出来的时长(ms)，失败返回 0。

    裁剪后重新编码的 mp3，文件登记的时长比解码出来的多 60 多毫秒（编码器在头尾预留的位置），
    拼接时解码器会把预留部分去掉。字幕和镜头的时间按这里返回的时长排，
    用登记值的话一句差几十毫秒，越往后越不准
    """
    try:
        rate_out = subprocess.run(
            [get_ffprobe_cmd(), "-v", "quiet", "-select_streams", "a:0",
             "-show_entries", "stream=sample_rate",
             "-of", "default=noprint_wrappers=1:nokey=1",
             audio_path],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10,
        )
        pcm = subprocess.run(
            [get_ffmpeg_cmd(), "-v", "error", "-i", audio_path, "-map", "0:a:0",
             "-ac", "1", "-f", "s16le", "-"],
            capture_output=True, timeout=30,
        )
        # 每个采样 2 字节
        return int(len(pcm.stdout) / 2 / int(rate_out.stdout.strip()) * 1000)
    except (ValueError, ZeroDivisionError, subprocess.TimeoutExpired, OSError):
        return 0


def trim_edge_silence(
    audio_path: str,
    output_path: str = "",
    threshold_db: float = -50.0,
    keep_head_ms: int = 20,
    keep_tail_ms: int = 50,
    min_keep_ms: int = 150,
) -> tuple[str, int]:
    """裁掉音频首尾的准数字静音，返回 (输出路径, 裁剪后真实时长ms)。

    Args:
        audio_path: 输入音频路径
        output_path: 输出路径，空则自动生成 *_trimmed 后缀
        threshold_db: 静音阈值(dB)，-50 只裁真静音，不碰轻声
        keep_head_ms: 开头保留静音(ms)，保护首字送气音
        keep_tail_ms: 结尾保留静音(ms)，保护句末轻声余韵
        min_keep_ms: 裁剪后低于此时长则放弃裁剪(极短文本)

    Returns:
        (输出路径, 裁剪后真实时长ms)；裁剪失败时返回原路径和原时长
    """
    src_ms = _probe_duration_ms(audio_path)
    if src_ms <= 0:
        return audio_path, 0
    if not output_path:
        base, ext = os.path.splitext(audio_path)
        output_path = f"{base}_trimmed{ext}"

    # 只裁头尾，分两刀，用的都是「裁开头」：
    #   第一刀裁掉开头的静音；第二刀把声音倒过来，原来的结尾就成了开头，再裁一次，最后倒回去。
    # 不能图省事用 stop_periods=-1 一次裁结尾：那个写法连句子中间的停顿（逗号、字和字之间的气口）
    # 也会压到 50 毫秒，一句话听着像抢拍。start_silence 是「保留」的静音量，避免切到语音边界
    af = (
        f"silenceremove=start_periods=1:start_threshold={threshold_db}dB:"
        f"start_silence={keep_head_ms / 1000:.3f},"
        f"areverse,"
        f"silenceremove=start_periods=1:start_threshold={threshold_db}dB:"
        f"start_silence={keep_tail_ms / 1000:.3f},"
        f"areverse"
    )
    result = subprocess.run(
        [get_ffmpeg_cmd(), "-y", "-i", audio_path,
         "-af", af, "-c:a", "libmp3lame", "-q:a", "2",
         output_path],
        capture_output=True, timeout=30,
    )
    if result.returncode != 0 or not os.path.exists(output_path):
        logger.warning("静音裁剪失败，保留原文件: %s", audio_path)
        return audio_path, _decoded_duration_ms(audio_path) or src_ms

    trimmed_ms = _decoded_duration_ms(output_path) or _probe_duration_ms(output_path)
    if trimmed_ms < min_keep_ms:
        # 极短文本裁剪后过短，放弃裁剪，保留原音频
        return audio_path, _decoded_duration_ms(audio_path) or src_ms

    logger.debug(
        "静音裁剪: %s %dms → %dms",
        os.path.basename(audio_path), src_ms, trimmed_ms,
    )
    return output_path, trimmed_ms
