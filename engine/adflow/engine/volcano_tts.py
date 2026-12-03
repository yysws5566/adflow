# -*- coding: utf-8 -*-
"""
火山引擎 TTS 引擎 — 剪映同源配音

前置条件:
  1. 注册火山引擎账号并实名认证: https://www.volcengine.com/
  2. 进豆包语音的旧版控制台创建应用，勾选语音合成
     （新版控制台发的是 API Key，走另一套接口，这里用的接口不认）
  3. 在应用列表里拿到 APP_ID 和 ACCESS_TOKEN

配置方式（二选一）:
  - config.yaml → tts.volcano
  - 环境变量 → VOLCANO_TTS_APP_ID / VOLCANO_TTS_TOKEN

一步步的配置教程: references/tts-setup.md

音色与剪映对应:
  灿灿 ← zh_female_zhaolaosa_moon_bigtts
  擎苍 ← zh_male_qingcang_moon_bigtts
  丁丁 ← zh_female_dingdang_mars_bigtts
  懂懂 ← zh_male_dongdong_mars_bigtts
  炀炀 ← zh_female_yangyang_mars_bigtts
  朝辞 ← zh_female_chaohao_mars_bigtts
  暮迟 ← zh_male_mood_happy_mars_bigtts
"""
import base64
import logging
import os
import uuid
from dataclasses import dataclass

import requests

from adflow.config_loader import config

logger = logging.getLogger("adflow.tts.volcano")

# 这一段配不出来时，报错里附上的「下一步怎么办」
VOLCANO_FAIL_HINT = ("检查 engine/.env 里的 VOLCANO_TTS_APP_ID / VOLCANO_TTS_TOKEN，"
                     "配法见 references/tts-setup.md；急用可先把 tts.backend 改回 edge（免费）")


# ── 音色定义 ──
@dataclass
class VolcanoVoiceProfile:
    voice_id: str
    name: str
    gender: str
    style: str


# 火山引擎 TTS 音色库。名称照官方音色列表（https://www.volcengine.com/docs/6561/97465）
VOLCANO_VOICES: dict[str, VolcanoVoiceProfile] = {
    # ── 通用音色（官方列为免费音色；试用版就能直接用）──
    "BV001_streaming": VolcanoVoiceProfile(
        "BV001_streaming", "通用女声", "female", "标准"),
    "BV002_streaming": VolcanoVoiceProfile(
        "BV002_streaming", "通用男声", "male", "标准"),
    "BV700_streaming": VolcanoVoiceProfile(
        "BV700_streaming", "灿灿", "female", "标准"),
    "BV701_streaming": VolcanoVoiceProfile(
        "BV701_streaming", "擎苍", "male", "标准"),
    # ── bigtts 大模型音色（需要企业认证，剪映同款）──
    "zh_female_zhaolaosa_moon_bigtts": VolcanoVoiceProfile(
        "zh_female_zhaolaosa_moon_bigtts", "灿灿", "female", "活泼"),
    "zh_male_qingcang_moon_bigtts": VolcanoVoiceProfile(
        "zh_male_qingcang_moon_bigtts", "擎苍", "male", "沉稳"),
    "zh_female_dingdang_mars_bigtts": VolcanoVoiceProfile(
        "zh_female_dingdang_mars_bigtts", "丁丁", "female", "温柔"),
    "zh_male_dongdong_mars_bigtts": VolcanoVoiceProfile(
        "zh_male_dongdong_mars_bigtts", "懂懂", "male", "年轻"),
    "zh_female_yangyang_mars_bigtts": VolcanoVoiceProfile(
        "zh_female_yangyang_mars_bigtts", "炀炀", "female", "激情"),
}

# 各音色支持的情感/风格，照官方音色列表抄的（https://www.volcengine.com/docs/6561/97465）。
# 没列进来的音色不传 emotion：接口对「音色不支持这个情感」怎么处理没有文档，不能赌它不报错
VOICE_EMOTIONS: dict[str, set[str]] = {
    "BV001_streaming": {
        "customer_service", "happy", "sad", "angry", "scare", "hate",
        "surprise", "comfort", "storytelling", "advertising", "assistant"},
    "BV700_streaming": {
        "pleased", "sorry", "annoyed", "customer_service", "professional",
        "serious", "happy", "sad", "angry", "scare", "hate", "surprise",
        "tear", "conniving", "comfort", "radio", "lovey-dovey", "tsundere",
        "charming", "yoga", "storytelling"},
}
# 文案情绪 → 接口的情感/风格参数，只用官方列表里有的值
# （以前写的 excited / gentle / neutral / surprised 都不在官方取值里）
EMOTION_TO_API: dict[str, str] = {
    "激昂": "happy",
    "紧迫": "advertising",
    "温和": "comfort",
    "悲伤": "sad",
    "愤怒": "angry",
    "惊讶": "surprise",
    "恐惧": "scare",
}


def _volcano_error_hint(message) -> str:
    """把接口的报错原话翻成「下一步做什么」。原话对照官方文档的「常见错误返回说明」。"""
    msg = (message or "").lower()
    if "quota exceeded" in msg and "concurrency" not in msg:
        return "（额度用完了：试用版的免费次数用尽后要在控制台转正式版才能接着用；急用先把 tts.backend 改回 edge）"
    if "concurrency" in msg:
        return "（同时出片的条数太多，超出了并发上限：少开几个再跑）"
    if "init engine instance" in msg:
        return "（音色或服务不对：确认应用勾选了「语音合成」，音色 ID 照官方列表原样抄）"
    if "grant not found" in msg or "authenticate" in msg:
        return "（鉴权失败：检查 engine/.env 里的 App ID 和 Access Token，要用旧版控制台「API 服务中心」里的那两个值）"
    if "access denied" in msg:
        return "（这个音色没授权：转正式版后，除 BV001_streaming、BV002_streaming 外的免费音色要先在控制台下一个 0 元的单才能用）"
    return ""


class VolcanoTTSEngine:
    """火山引擎 TTS — 剪映同源配音引擎

    API 文档（一次性合成 HTTP 接口）: https://www.volcengine.com/docs/6561/79820
    可用音色: https://www.volcengine.com/docs/6561/97465
    """

    API_URL = "https://openspeech.bytedance.com/api/v1/tts"
    # 向接口要的采样率。句间静音也按它生成：采样率不一致的音频拼在一起会被按第一种采样率读
    SAMPLE_RATE = 24000

    def __init__(self, voice: str = "", voice_pool=None):
        tts_cfg = config.tts_config or {}
        vol_cfg = tts_cfg.get("volcano", {})

        self.app_id = vol_cfg.get("app_id") or os.environ.get("VOLCANO_TTS_APP_ID", "")
        self.access_token = vol_cfg.get("access_token") or os.environ.get("VOLCANO_TTS_TOKEN", "")
        self.cluster = vol_cfg.get("cluster", "volcano_tts")

        if not self.app_id or not self.access_token:
            raise RuntimeError(
                "火山引擎 TTS 未配置: 请设置环境变量 "
                "VOLCANO_TTS_APP_ID 和 VOLCANO_TTS_TOKEN，"
                "或配置 config.yaml → tts.volcano"
            )

        # 初始音色
        if voice:
            self.voice = voice
        elif voice_pool:
            self.voice = voice_pool.next()
        else:
            self.voice = vol_cfg.get("voice", "BV001_streaming")

        self._voice_pool = voice_pool
        self.output_dir = os.path.join(config.output_dir, "_narration")
        os.makedirs(self.output_dir, exist_ok=True)

    @property
    def current_voice_name(self) -> str:
        vp = VOLCANO_VOICES.get(self.voice)
        return vp.name if vp else self.voice

    @property
    def backend_name(self) -> str:
        return "VolcanoTTS"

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
            # 缓存 key 纳入文本+音色+情绪+语速，避免不同参数命中同一缓存；md5 跨进程稳定
            import hashlib
            cache_key = f"{text}|{self.voice}|{emotion}|{speech_rate:.2f}".encode("utf-8")
            output_path = os.path.join(
                self.output_dir,
                f"vol_{hashlib.md5(cache_key).hexdigest()[:8]}.mp3",
            )

        if os.path.exists(output_path):
            logger.info("火山TTS 缓存命中: %s", output_path)
            return output_path

        # 情绪控制
        emotion = emotion or _detect_emotion(text)
        speed_ratio = speech_rate

        request_body = {
            "app": {
                "appid": self.app_id,
                "token": self.access_token,
                "cluster": self.cluster,
            },
            "user": {"uid": "adflow"},
            "audio": {
                "voice_type": self.voice,
                "encoding": "mp3",
                "rate": self.SAMPLE_RATE,
                "speed_ratio": speed_ratio,
                "volume_ratio": volume / 50.0,
                "pitch_ratio": 1.0,
            },
            "request": {
                "reqid": str(uuid.uuid4()),
                "text": text,
                "text_type": "plain",
                "operation": "query",
            },
        }

        # 情感/风格只传官方列表里这个音色明确支持的值；其余不传，用音色默认的「通用」
        api_emotion = EMOTION_TO_API.get(emotion, "")
        if api_emotion and api_emotion in VOICE_EMOTIONS.get(self.voice, ()):
            request_body["audio"]["emotion"] = api_emotion

        logger.info(
            "火山TTS 合成: %s voice=%s emotion=%s speed=%.2f",
            text[:40], self.voice, emotion, speed_ratio)

        try:
            response = requests.post(
                self.API_URL,
                json=request_body,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer;{self.access_token}",
                },
                timeout=30,
            )
            data = response.json()
        except Exception as e:
            raise RuntimeError(f"火山TTS API 请求失败: {e}")

        code = data.get("code")
        if code != 3000:
            msg = data.get("message", "unknown error")
            # 接口原话多是英文，不说下一步该干什么，这里补上
            raise RuntimeError(f"火山TTS 错误 (code={code}): {msg}{_volcano_error_hint(msg)}")

        audio_data = base64.b64decode(data["data"])
        with open(output_path, "wb") as f:
            f.write(audio_data)

        logger.info("火山TTS 完成: %s (%d bytes)", output_path, len(audio_data))
        return output_path

    def synthesize_segments(self, segments: list[str],
                            output_path: str = "",
                            emotion: str = "",
                            pause_ms: int | None = None,
                            segment_roles: list[str] | None = None,
                            speech_rate: float = 0.0,
                            ) -> tuple[str, list[int], list[int]]:
        """分段合成+拼接：每段独立配音→FFmpeg拼接（句间插统一停顿）→精确时间戳

        Args:
            segments: 配音文本列表
            output_path: 不用，配音按内容存进缓存路径（同文案跨变体复用）
            emotion: 情绪标签
            pause_ms: 句间停顿时长(ms)，None=用 config 的 segment_tts.pause_normal
            segment_roles: 每段的角色（hook/problem/product_demo/cta/b_roll），只用来定每段语速
            speech_rate: 语速倍率，0=用 config tts.speech_rate（默认1.1），>0=强制倍率
        """
        import subprocess
        import tempfile
        from adflow.utils.ffmpeg_finder import get_ffmpeg_cmd
        # 配音的重试、「失败要不要报错」、默认停顿的读法、静音生成，和 Edge / MiniMax 共用一套，写在 tts_engine 里
        from adflow.engine.tts_engine import (
            SEGMENT_CACHE_VERSION, get_speech_rate_for_role, _generate_silence_mp3,
            _get_pause_normal_ms, _segment_failure, _silent_segments_allowed, _synthesize_with_retry)

        if not segments:
            raise ValueError("segments 不能为空")
        if segment_roles is None:
            segment_roles = ["default"] * len(segments)

        # ── 句间停顿：四种配音统一读 segment_tts.pause_normal ──
        # 以前火山按句子角色定停顿（钩子后 100、正文后 180、结尾引导前 400 毫秒），
        # 同一个配置在四种配音下节奏不一样，用户说「句间 0.3 秒」只改一个数四种都要跟得上
        if pause_ms is None:
            pause_ms = _get_pause_normal_ms()

        # ── 静音裁剪配置（裁掉 TTS 首尾真静音，让段间停顿=真实听感间隔）──
        from adflow.engine.audio_trim import trim_edge_silence
        _tts_cfg = config.get("segment_tts", {}) or {}
        _trim_enabled = bool(_tts_cfg.get("trim_silence", True))
        _trim_db = float(_tts_cfg.get("trim_threshold_db", -50.0))
        _trim_keep_head = int(_tts_cfg.get("trim_keep_head_ms", 20))
        _trim_keep_tail = int(_tts_cfg.get("trim_keep_tail_ms", 50))

        # ── 内容寻址缓存：同 segments/voice/emotion/pause/裁剪参数/speech_rate/roles 命中跳过合成 ──
        # 裁剪参数要进编号：一是不然改了裁剪还会沿用旧配音，等于白改；
        # 二是 1.4.8～1.4.11 关着裁静音时存进去的缓存本身就是静音，换个编号让它们自然失效
        import hashlib
        # 版号在前面（SEGMENT_CACHE_VERSION）：拼接方式一换，旧版存的配音就全部失效
        cache_key = (f"{SEGMENT_CACHE_VERSION}|{'|'.join(segments)}|{self.voice}|{emotion}|pause={pause_ms}|"
                     f"trim={_trim_enabled}|{_trim_db}|{_trim_keep_head}|{_trim_keep_tail}"
                     f"|{speech_rate}|{'|'.join(segment_roles)}")
        cache_id = hashlib.md5(cache_key.encode("utf-8")).hexdigest()[:8]
        cache_path = os.path.join(self.output_dir, f"vol_seg_{cache_id}.mp3")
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
                logger.warning("火山TTS 分段缓存元数据损坏，重新合成: %s", e)

        tmp_dir = tempfile.mkdtemp(prefix="vol_tts_seg_")
        seg_paths = []
        seg_durations = []
        failed_segments = []  # 没配出来、被静音顶上的段序号（只有允许缺段出片时才会非空）

        # ── 语速配置（角色语速 × 整体基准语速）──
        _base_rate = speech_rate if speech_rate > 0 else float(config.get("tts.speech_rate", 1.1))

        # ── 预生成句间静音 ──
        silence_path = ""
        if pause_ms > 0 and len(segments) > 1:
            silence_path = _generate_silence_mp3(
                pause_ms, tmp_dir, sample_rate=self.SAMPLE_RATE)

        for i, seg in enumerate(segments):
            seg_path = os.path.join(tmp_dir, f"seg_{i:03d}.mp3")
            _role = (segment_roles[i]
                     if segment_roles and i < len(segment_roles) else "default")
            _rate = get_speech_rate_for_role(_role, _base_rate)
            try:
                _synthesize_with_retry(
                    lambda: self.synthesize(seg, seg_path, emotion=emotion, speech_rate=_rate))
            except Exception as e:
                # 配不出来的段不能悄悄换成静音：那会出一句人声没有的片，还报成功。
                # 默认让这条片失败（重跑会重试）；设了 ADFLOW_TTS_ALLOW_SILENT=1 才用静音顶上
                if not _silent_segments_allowed():
                    raise _segment_failure("火山引擎配音", i, len(segments), e, VOLCANO_FAIL_HINT) from e
                failed_segments.append(i)
                logger.error(f"火山TTS 分段{i}合成失败，改用静音占位: {e}")
                # 与 CosyVoice/Edge 对齐：失败段插入等长静音占位，保证拼接总时长与
                # seg_durations 一致，否则下游字幕按 seg_durations 对齐会错位、尾部黑屏
                fallback = max(len(seg) * 250, 500)
                seg_durations.append(fallback)
                seg_paths.append(_generate_silence_mp3(
                    fallback, tmp_dir, sample_rate=self.SAMPLE_RATE))
                continue
            # 走到这里说明这一段配出来了（配不出来的在上面就处理完了）。
            # 以前这里多套了一层「裁不裁」的判断：关着裁静音时，配好的这段会被换成静音
            if _trim_enabled:
                # 裁掉首尾真静音，seg_durations 存真实语音时长（裁剪量不出时长时按 200ms 兜底，不让这句时长记成 0）
                seg_path, dur_ms = trim_edge_silence(
                    seg_path, threshold_db=_trim_db,
                    keep_head_ms=_trim_keep_head,
                    keep_tail_ms=_trim_keep_tail)
                seg_durations.append(max(dur_ms, 200))
            else:
                # 不裁的时候按解码出来的采样数算时长：mp3 里登记的时长比实际解码出来的长几十毫秒，
                # 按登记值排字幕会越往后越早
                from adflow.engine.audio_trim import _decoded_duration_ms
                dur_ms = _decoded_duration_ms(seg_path)
                if dur_ms <= 0:
                    from moviepy import AudioFileClip
                    ac = AudioFileClip(seg_path)
                    dur_ms = int(ac.duration * 1000)
                    ac.close()
                seg_durations.append(max(dur_ms, 200))
            seg_paths.append(seg_path)

        valid_indices = [i for i, sp in enumerate(seg_paths) if sp]
        if not valid_indices:
            raise RuntimeError("火山TTS 全部分段合成失败")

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

        # 输出落到内容寻址路径（忽略调用方传入的 output_path，实现跨变体复用配音）
        output_path = cache_path

        result = subprocess.run(
            [get_ffmpeg_cmd(), "-y", "-f", "concat", "-safe", "0",
             "-i", concat_list, "-c:a", "libmp3lame", "-q:a", "2",
             output_path],
            capture_output=True, timeout=60,
        )
        if result.returncode != 0:
            import shutil
            first = valid_indices[0]
            shutil.copy2(seg_paths[first], output_path)
            logger.warning("火山TTS 分段拼接失败，降级为单段: %s", result.stderr.decode()[-200:])
            # 降级为单段：只留下这一段的真实时长（不含句间停顿），避免下游按全量时长对齐错位
            seg_durations = [seg_durations[first]]
            pause_durations = [0]

        try:
            import shutil
            shutil.rmtree(tmp_dir, ignore_errors=True)
        except Exception:
            pass

        # 有静音顶上的结果不进缓存：不然下次重跑直接命中，缺的那几段永远补不回来
        if failed_segments:
            logger.warning("火山TTS 有 %d/%d 段没配出来，这几段是静音: 第 %s 段",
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
        except Exception as e:
            logger.warning("火山TTS 写缓存元数据失败: %s", e)

        return output_path, seg_durations, pause_durations


def _detect_emotion(text: str) -> str:
    """简单的情绪检测（避免循环导入 tts_engine）"""
    keywords = {
        "激昂": ["震撼", "重磅", "疯抢", "爆款", "绝了", "冲", "抢", "限时"],
        "紧迫": ["最后", "马上", "立刻", "仅剩", "倒计时", "手慢无", "快", "赶紧"],
        "温和": ["推荐", "分享", "好用", "喜欢", "温暖", "日常", "实用"],
    }
    for emotion, kws in keywords.items():
        if sum(1 for kw in kws if kw in text) >= 2:
            return emotion
    return "中性"
