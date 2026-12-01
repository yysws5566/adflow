# -*- coding: utf-8 -*-
"""
MiniMax TTS 引擎 — speech-2.8-hd 超自然语音合成

API 文档（国内站）: https://platform.minimaxi.com/document/T2A%20V2

MiniMax 中文音色自然度极高，比火山引擎标准音色更自然。
"""
import hashlib
import logging
import os
import subprocess
import tempfile
from dataclasses import dataclass

import requests

from adflow.config_loader import config

logger = logging.getLogger("adflow.tts.minimax")

# 这一段配不出来时，报错里附上的「下一步怎么办」
MINIMAX_FAIL_HINT = ("检查 engine/.env 里的 MINIMAX_API_KEY / MINIMAX_GROUP_ID（两行都要有），"
                     "配法见 references/tts-setup.md；急用可先把 tts.backend 改回 edge（免费）")


def _minimax_error_hint(status_code, status_msg) -> str:
    """把接口的报错原话翻成「下一步做什么」。"""
    # MiniMax 出错时 HTTP 状态也可能是 200，只看 base_resp：1004 鉴权失败，1008 余额不足
    msg = (status_msg or "").lower()
    if status_code == 1004 or "auth" in msg or "api key" in msg or "login fail" in msg:
        return ("（鉴权失败：确认 key 是在 platform.minimaxi.com 注册的国内站 key；"
                "国际站账号要在 engine/.env 里加一行 MINIMAX_API_URL=https://api.minimax.io/v1/t2a_v2）")
    if status_code == 1008 or "balance" in msg:
        return "（余额不足：去 MiniMax 控制台充值，或先把 tts.backend 改回 edge 用免费配音）"
    return "（对照 references/tts-setup.md 检查 engine/.env 里的两行配置）"


@dataclass
class MiniMaxVoice:
    voice_id: str
    name: str
    gender: str
    style: str


# MiniMax 中文音色
MINIMAX_VOICES: dict[str, MiniMaxVoice] = {
    "Chinese_Warm_Woman": MiniMaxVoice(
        "Chinese_Warm_Woman", "温暖女声", "female", "温暖自然"),
    "Chinese_Gentle_Man": MiniMaxVoice(
        "Chinese_Gentle_Man", "温和男声", "male", "温和磁性"),
    "Calm_Woman": MiniMaxVoice(
        "Calm_Woman", "沉稳女声", "female", "沉稳大气"),
    "male-qn-qingse": MiniMaxVoice(
        "male-qn-qingse", "青涩男声", "male", "年轻活力"),
    "tiger_li_voice": MiniMaxVoice(
        "tiger_li_voice", "虎哥", "male", "激情带货"),
}


class MiniMaxTTSEngine:
    """MiniMax TTS — speech-2.8-hd 超自然语音"""

    # 默认连国内站：文档和图形界面都让用户去 minimaxi.com 注册，国内站的 key 只有这个地址认；
    # 海外站地址 api.minimax.io 在大陆网络下连不上。用国际站账号的在 engine/.env 里写
    # MINIMAX_API_URL=https://api.minimax.io/v1/t2a_v2 换过去
    API_URL = "https://api.minimaxi.com/v1/t2a_v2"
    MODEL = "speech-2.8-hd"

    def __init__(self, voice: str = "", voice_pool=None):
        tts_cfg = config.tts_config or {}
        mm_cfg = tts_cfg.get("minimax", {})

        self.api_key = mm_cfg.get("api_key") or os.environ.get("MINIMAX_API_KEY", "")
        self.group_id = mm_cfg.get("group_id") or os.environ.get("MINIMAX_GROUP_ID", "")

        if not self.api_key:
            raise RuntimeError(
                "MiniMax TTS 未配置: 设置环境变量 MINIMAX_API_KEY"
            )

        if voice:
            self.voice = voice
        elif voice_pool:
            self.voice = voice_pool.next()
        else:
            self.voice = mm_cfg.get("voice", "Chinese_Warm_Woman")

        self._voice_pool = voice_pool
        self.output_dir = os.path.join(config.output_dir, "_narration")
        os.makedirs(self.output_dir, exist_ok=True)

    @property
    def current_voice_name(self) -> str:
        vp = MINIMAX_VOICES.get(self.voice)
        return vp.name if vp else self.voice

    @property
    def backend_name(self) -> str:
        return "MiniMax"

    def next_voice(self) -> str:
        if self._voice_pool:
            self.voice = self._voice_pool.next()
        return self.voice

    def synthesize(self, text: str, output_path: str | None = None,
                   speech_rate: float = 1.0, volume: int = 50,
                   emotion: str = "") -> str:
        """合成语音"""
        text = text.strip()
        if not text:
            raise ValueError("合成文本不能为空")

        if output_path is None:
            output_path = os.path.join(
                self.output_dir,
                f"mm_{hashlib.md5(text.encode('utf-8')).hexdigest()[:8]}.mp3",
            )

        if os.path.exists(output_path):
            logger.info("MiniMax TTS 缓存命中: %s", output_path)
            return output_path

        body = {
            "model": self.MODEL,
            "text": text,
            "stream": False,
            "output_format": "hex",
            "language_boost": "auto",
            "voice_setting": {
                "voice_id": self.voice,
                "speed": speech_rate,
                "vol": volume / 50.0,
                "pitch": 0,
            },
            "audio_setting": {
                "sample_rate": 32000,
                "bitrate": 128000,
                "format": "mp3",
                "channel": 1,
            },
        }

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        logger.info("MiniMax TTS: %s voice=%s", text[:40], self.voice)

        # .env 是启动时才读进环境变量的，所以每次请求时取地址，不在类定义时定死
        api_url = os.environ.get("MINIMAX_API_URL") or self.API_URL
        try:
            r = requests.post(api_url, json=body, headers=headers, timeout=30)
            data = r.json()
        except Exception as e:
            raise RuntimeError(f"MiniMax API 请求失败（地址 {api_url}）: {e}")

        if "data" not in data or "audio" not in data["data"]:
            base_resp = data.get("base_resp", {}) or {}
            err = base_resp.get("status_msg", "unknown")
            # 接口原话多是英文（login fail / insufficient balance），不说下一步该干什么，这里补上
            hint = _minimax_error_hint(base_resp.get("status_code"), err)
            raise RuntimeError(f"MiniMax TTS 错误: {err}{hint}")

        audio_bytes = bytes.fromhex(data["data"]["audio"])
        with open(output_path, "wb") as f:
            f.write(audio_bytes)

        logger.info("MiniMax TTS 完成: %s (%d bytes)", output_path, len(audio_bytes))
        return output_path

    def synthesize_segments(self, segments: list[str],
                            output_path: str = "",
                            emotion: str = "",
                            pause_ms: int | None = None,
                            segment_roles: list[str] | None = None,
                            speech_rate: float = 0.0,
                            ) -> tuple[str, list[int], list[int]]:
        """分段合成"""
        if not segments:
            raise ValueError("segments 不能为空")

        # 配音的重试和「失败要不要报错」和 Edge / 火山共用一套，写在 tts_engine 里
        from adflow.engine.tts_engine import (
            _generate_silence_mp3, _segment_failure, _silent_segments_allowed,
            _synthesize_with_retry)

        tmp_dir = tempfile.mkdtemp(prefix="mm_seg_")
        seg_paths = []
        seg_durations = []

        for i, seg in enumerate(segments):
            seg_path = os.path.join(tmp_dir, f"seg_{i:03d}.mp3")
            try:
                _synthesize_with_retry(
                    lambda: self.synthesize(seg, seg_path,
                                            speech_rate=(speech_rate if speech_rate > 0 else 1.0)))
                from moviepy import AudioFileClip
                ac = AudioFileClip(seg_path)
                seg_durations.append(max(int(ac.duration * 1000), 200))
                ac.close()
                seg_paths.append(seg_path)
            except Exception as e:
                # 配不出来的段不能悄悄换成静音：那会出一句人声没有的片，还报成功。
                # 默认让这条片失败（重跑会重试）；设了 ADFLOW_TTS_ALLOW_SILENT=1 才用静音顶上
                if not _silent_segments_allowed():
                    raise _segment_failure("MiniMax 配音", i, len(segments), e, MINIMAX_FAIL_HINT) from e
                logger.error(f"MiniMax 分段{i}合成失败，改用静音占位: {e}")
                fallback = max(len(seg) * 250, 500)
                seg_durations.append(fallback)
                # 与 CosyVoice/Volcano 对齐：失败段插静音占位，避免总时长与 seg_durations 错位
                seg_paths.append(_generate_silence_mp3(
                    fallback, tmp_dir, sample_rate=32000))

        valid = [sp for sp in seg_paths if sp]
        if not valid:
            raise RuntimeError("MiniMax 全部分段合成失败")

        concat_list = os.path.join(tmp_dir, "concat.txt")
        with open(concat_list, "w", encoding="utf-8") as f:
            for sp in valid:
                f.write(f"file '{sp}'\n")

        if not output_path:
            output_path = os.path.join(
                self.output_dir,
                f"mm_seg_{hashlib.md5(''.join(segments).encode('utf-8')).hexdigest()[:8]}.mp3")

        from adflow.utils.ffmpeg_finder import get_ffmpeg_cmd
        total_sec = sum(seg_durations) / 1000.0
        afade_filter = (f"afade=t=in:st=0:d=0.03,"
                        f"afade=t=out:st={max(0, total_sec - 0.03):.4f}:d=0.03")
        subprocess.run(
            [get_ffmpeg_cmd(), "-y", "-f", "concat", "-safe", "0",
             "-i", concat_list, "-c:a", "libmp3lame", "-q:a", "2",
             "-af", afade_filter, output_path],
            capture_output=True, timeout=60,
        )

        import shutil
        shutil.rmtree(tmp_dir, ignore_errors=True)
        return output_path, seg_durations, [0] * len(seg_durations)
