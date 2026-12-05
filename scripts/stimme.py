"""Gemeinsame Helfer: Piper-Stimme laden (bei Bedarf herunterladen) und Text als MP3 einsprechen."""
import json
import os
import subprocess
import sys
import tempfile
import wave

try:
    from piper_tts import PiperVoice
    from piper_tts.config import SynthesisConfig
except ImportError:
    from piper import PiperVoice
    from piper.config import SynthesisConfig

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODELS = os.path.join(ROOT, "models")
_cache = {}


def load(voice_name):
    if voice_name in _cache:
        return _cache[voice_name]
    os.makedirs(MODELS, exist_ok=True)
    onnx = os.path.join(MODELS, voice_name + ".onnx")
    if not os.path.exists(onnx):
        subprocess.run([sys.executable, "-m", "piper.download_voices", "--download-dir", MODELS, voice_name], check=True)
    v = PiperVoice.load(onnx)
    _cache[voice_name] = v
    return v


def config_for(voice, cfg):
    speaker = cfg.get("speaker")
    sid = None
    if speaker is not None:
        if isinstance(speaker, int):
            sid = speaker
        else:
            with open(os.path.join(MODELS, cfg["voice"] + ".onnx.json"), encoding="utf-8") as f:
                sid = json.load(f).get("speaker_id_map", {}).get(speaker)
            if sid is None:
                raise ValueError(f"Sprecher {speaker!r} gibt es in {cfg['voice']} nicht")
    return SynthesisConfig(
        speaker_id=sid,
        length_scale=cfg.get("length_scale"),
        noise_scale=cfg.get("noise_scale"),
        noise_w_scale=cfg.get("noise_w_scale"),
        sentence_silence=cfg.get("sentence_silence", 0.15),
    )


def to_mp3(wav_path, dest):
    try:
        import lameenc
    except ImportError:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav_path, "-ac", "1",
                        "-codec:a", "libmp3lame", "-b:a", "56k", dest], check=True)
        return
    with wave.open(wav_path, "rb") as wf:
        rate, ch, frames = wf.getframerate(), wf.getnchannels(), wf.readframes(wf.getnframes())
    enc = lameenc.Encoder()
    enc.set_bit_rate(56)
    enc.set_in_sample_rate(rate)
    enc.set_channels(ch)
    enc.set_quality(2)
    with open(dest, "wb") as f:
        f.write(enc.encode(frames) + enc.flush())


def speak(cfg, text, dest):
    voice = load(cfg["voice"])
    syn = config_for(voice, cfg)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        wav_path = tmp.name
    try:
        with wave.open(wav_path, "wb") as wf:
            voice.synthesize_wav(text, wf, syn_config=syn)
        to_mp3(wav_path, dest)
    finally:
        os.unlink(wav_path)
