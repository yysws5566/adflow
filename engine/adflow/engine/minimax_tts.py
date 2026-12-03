# -*- coding: utf-8 -*-
"""
MiniMax TTS 引擎 — speech-2.8-hd 超自然语音合成

API 文档（国内站）: https://platform.minimaxi.com/docs/api-reference/speech-t2a-http

MiniMax 中文音色自然度极高，比火山引擎标准音色更自然。

前置条件（一步步的配置教程见 references/tts-setup.md）:
  1. 在国内站开放平台注册: https://platform.minimax.cn/ （platform.minimaxi.com 是同一个站的另一个域名）
  2. 账户管理 → 接口密钥：新建 API Key；账户管理 → 账户信息：复制 Group ID
  3. 写进 engine/.env: MINIMAX_API_KEY / MINIMAX_GROUP_ID

配置方式（二选一）:
  - config.yaml → tts.minimax
  - 环境变量 → MINIMAX_API_KEY / MINIMAX_GROUP_ID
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


# MiniMax 中文音色。ID 和名称照官方「系统音色列表」里中文（普通话）的前几条抄的
# （https://platform.minimaxi.com/docs/faq/system-voice-id ，2026-12 核对）。
# 以前表里的 Chinese_Warm_Woman 等 4 个已经不在官方列表里，按旧教程配好也会找不到音色
MINIMAX_VOICES: dict[str, MiniMaxVoice] = {
    "female-chengshu": MiniMaxVoice(
        "female-chengshu", "成熟女性音色", "female", "成熟"),
    "female-yujie": MiniMaxVoice(
        "female-yujie", "御姐音色", "female", "大气"),
    "female-tianmei": MiniMaxVoice(
        "female-tianmei", "甜美女性音色", "female", "甜美"),
    "male-qn-qingse": MiniMaxVoice(
        "male-qn-qingse", "青涩青年音色", "male", "年轻"),
    "male-qn-jingying": MiniMaxVoice(
        "male-qn-jingying", "精英青年音色", "male", "干练"),
    "male-qn-badao": MiniMaxVoice(
        "male-qn-badao", "霸道青年音色", "male", "有力"),
}


class MiniMaxTTSEngine:
    """MiniMax TTS — speech-2.8-hd 超自然语音"""

    # 默认连国内站：文档和图形界面都让用户去 minimaxi.com 注册，国内站的 key 只有这个地址认；
    # 海外站地址 api.minimax.io 在大陆网络下连不上。用国际站账号的在 engine/.env 里写
    # MINIMAX_API_URL=https://api.minimax.io/v1/t2a_v2 换过去
    API_URL = "https://api.minimaxi.com/v1/t2a_v2"
    MODEL = "speech-2.8-hd"
    # 向接口要的采样率。句间静音也按它生成：采样率不一致的音频拼在一起会被按第一种采样率读
    SAMPLE_RATE = 32000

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
            self.voice = mm_cfg.get("voice", "female-chengshu")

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
                "sample_rate": self.SAMPLE_RATE,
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
        """分段合成+拼接：每段独立配音→裁头尾静音→FFmpeg拼接（句间插停顿）→精确时间戳

        Args:
            output_path: 不用，配音按内容存进缓存路径（同文案跨变体复用，付费接口不重复花钱）
            pause_ms: 句间停顿时长(ms)，None=用 config 的 segment_tts.pause_normal
            segment_roles: 每段的角色。MiniMax 的语速不分角色，这个参数不参与，留着是为了和别的引擎签名一致
            speech_rate: 语速倍率，0=原速

        Returns:
            (拼接后的MP3路径, [每段时长ms（含它后面那句间停顿）], [每段后面垫的停顿ms])
        """
        import shutil
        from adflow.utils.ffmpeg_finder import get_ffmpeg_cmd
        # 配音的重试、「失败要不要报错」、默认停顿的读法、静音生成，和 Edge / 火山共用一套，写在 tts_engine 里
        from adflow.engine.tts_engine import (
            SEGMENT_CACHE_VERSION, _generate_silence_mp3, _get_pause_normal_ms, _segment_failure,
            _silent_segments_allowed, _synthesize_with_retry)
        from adflow.engine.audio_trim import trim_edge_silence, _decoded_duration_ms

        if not segments:
            raise ValueError("segments 不能为空")

        # ── 句间停顿：四种配音统一读 segment_tts.pause_normal ──
        # 以前 MiniMax 一句挨一句不垫停顿，句间全靠每句自带的头尾静音，长短不一，也没法和别的配音对齐
        if pause_ms is None:
            pause_ms = _get_pause_normal_ms()

        # ── 静音裁剪配置（裁掉每句头尾自带的纯静音，垫进去的停顿才是真实的句间间隔）──
        seg_tts = config.get("segment_tts", {}) or {}
        trim_enabled = bool(seg_tts.get("trim_silence", True))
        trim_db = float(seg_tts.get("trim_threshold_db", -50.0))
        trim_keep_head = int(seg_tts.get("trim_keep_head_ms", 20))
        trim_keep_tail = int(seg_tts.get("trim_keep_tail_ms", 50))

        # ── 分段结果缓存（内容寻址）：同文案/音色/情绪/停顿/裁剪参数/语速命中就不再调接口 ──
        # 裁剪参数都要进编号：只记「裁不裁」的话，改了保留时长还会沿用旧配音，等于白改
        cache_key = (f"{SEGMENT_CACHE_VERSION}|{'|'.join(segments)}|{self.voice}|{emotion}|pause={pause_ms}|"
                     f"trim={trim_enabled}|{trim_db}|{trim_keep_head}|{trim_keep_tail}"
                     f"|{speech_rate}")
        cache_id = hashlib.md5(cache_key.encode("utf-8")).hexdigest()[:8]
        cache_path = os.path.join(self.output_dir, f"mm_seg_{cache_id}.mp3")
        meta_path = cache_path + ".meta.json"
        if os.path.exists(cache_path) and os.path.exists(meta_path):
            try:
                import json
                with open(meta_path, "r", encoding="utf-8") as f:
                    meta = json.load(f)
                if (meta.get("cache_id") == cache_id
                        and len(meta.get("seg_durations", [])) == len(segments)):
                    return cache_path, meta["seg_durations"], meta.get(
                        "pause_durations", [0] * len(segments))
            except Exception as e:
                logger.warning("MiniMax 分段缓存元数据损坏，重新合成: %s", e)

        tmp_dir = tempfile.mkdtemp(prefix="mm_seg_")
        seg_paths = []
        seg_durations = []
        failed_segments = []  # 没配出来、被静音顶上的段序号（只有允许缺段出片时才会非空）

        # ── 预生成句间静音 ──
        silence_path = ""
        if pause_ms > 0 and len(segments) > 1:
            silence_path = _generate_silence_mp3(
                pause_ms, tmp_dir, sample_rate=self.SAMPLE_RATE)

        for i, seg in enumerate(segments):
            seg_path = os.path.join(tmp_dir, f"seg_{i:03d}.mp3")
            try:
                _synthesize_with_retry(
                    lambda: self.synthesize(seg, seg_path,
                                            speech_rate=(speech_rate if speech_rate > 0 else 1.0)))
                dur_ms = 0
                if trim_enabled:
                    # 裁掉这句头尾的纯静音，时长按裁后的算（字幕和镜头跟着对齐）
                    seg_path, dur_ms = trim_edge_silence(
                        seg_path, threshold_db=trim_db,
                        keep_head_ms=trim_keep_head,
                        keep_tail_ms=trim_keep_tail)
                if dur_ms <= 0:
                    # 没开裁剪，或裁剪失败退回了原文件：按解码出来的采样数算时长
                    # （mp3 里登记的时长比实际解码出来的长几十毫秒，按登记值排字幕会越往后越早）
                    dur_ms = _decoded_duration_ms(seg_path)
                    if dur_ms <= 0:
                        from moviepy import AudioFileClip
                        ac = AudioFileClip(seg_path)
                        dur_ms = int(ac.duration * 1000)
                        ac.close()
                seg_paths.append(seg_path)
                seg_durations.append(max(dur_ms, 200))
            except Exception as e:
                # 配不出来的段不能悄悄换成静音：那会出一句人声没有的片，还报成功。
                # 默认让这条片失败（重跑会重试）；设了 ADFLOW_TTS_ALLOW_SILENT=1 才用静音顶上
                if not _silent_segments_allowed():
                    raise _segment_failure("MiniMax 配音", i, len(segments), e, MINIMAX_FAIL_HINT) from e
                failed_segments.append(i)
                logger.error(f"MiniMax 分段{i}合成失败，改用静音占位: {e}")
                fallback = max(len(seg) * 250, 500)
                seg_durations.append(fallback)
                # 与 CosyVoice/Volcano 对齐：失败段插静音占位，避免总时长与 seg_durations 错位
                seg_paths.append(_generate_silence_mp3(
                    fallback, tmp_dir, sample_rate=self.SAMPLE_RATE))

        valid_indices = [i for i, sp in enumerate(seg_paths) if sp]
        if not valid_indices:
            raise RuntimeError("MiniMax 全部分段合成失败")

        # ── FFmpeg concat 拼接：每两句之间垫一段静音 ──
        concat_list = os.path.join(tmp_dir, "concat.txt")
        with open(concat_list, "w", encoding="utf-8") as f:
            for idx, vi in enumerate(valid_indices):
                f.write(f"file '{seg_paths[vi]}'\n")
                if silence_path and idx < len(valid_indices) - 1:
                    f.write(f"file '{silence_path}'\n")

        # ── 调整 seg_durations：句间停顿记在前一句的时长里（同时记下停顿，供字幕对齐）──
        pause_durations = [0] * len(seg_durations)
        if silence_path and pause_ms > 0:
            valid_set = set(valid_indices)
            for i in range(len(seg_durations) - 1):
                if i in valid_set and (i + 1) in valid_set:
                    seg_durations[i] += pause_ms
                    pause_durations[i] = pause_ms

        # 输出落到内容寻址路径（忽略调用方传入的 output_path）
        output_path = cache_path

        # 只做淡入，不做淡出，原因见 tts_engine.py 里 Edge 拼接处的注释（淡出会把最后一句拉成静音）
        afade_filter = "afade=t=in:st=0:d=0.03"
        result = subprocess.run(
            [get_ffmpeg_cmd(), "-y", "-f", "concat", "-safe", "0",
             "-i", concat_list, "-c:a", "libmp3lame", "-q:a", "2",
             "-af", afade_filter, output_path],
            capture_output=True, timeout=60,
        )
        if result.returncode != 0:
            first = valid_indices[0]
            shutil.copy2(seg_paths[first], output_path)
            logger.warning("MiniMax 分段拼接失败，降级为单段: %s", result.stderr.decode()[-200:])
            # 降级为单段：只留下这一段的真实时长（不含句间停顿），避免下游按全量时长对齐错位
            seg_durations = [seg_durations[first]]
            pause_durations = [0]

        shutil.rmtree(tmp_dir, ignore_errors=True)

        # 有静音顶上的结果不进缓存：不然下次重跑直接命中，缺的那几段永远补不回来
        if failed_segments:
            logger.warning("MiniMax 有 %d/%d 段没配出来，这几段是静音: 第 %s 段",
                           len(failed_segments), len(segments),
                           "、".join(str(i + 1) for i in failed_segments))
            return output_path, seg_durations, pause_durations

        # 写缓存元数据（供下次命中时还原 seg_durations/pause_durations）
        try:
            import json
            with open(meta_path, "w", encoding="utf-8") as f:
                json.dump({"cache_id": cache_id,
                           "seg_durations": seg_durations,
                           "pause_durations": pause_durations},
                          f, ensure_ascii=False)
        except OSError as e:
            logger.warning("MiniMax 写缓存元数据失败: %s", e)

        return output_path, seg_durations, pause_durations
