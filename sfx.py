"""
Silicon Breach — Non-blocking Procedural Hardware SFX Engine (Zero Dependencies)
Synthesizes crisp in-memory PCM WAV sound effects and plays them asynchronously
via Windows winsound (independent of MCI background music).
"""
import io
import math
import random
import struct
import wave

try:
    import winsound
except ImportError:
    winsound = None

SR = 22050
TWO_PI = 2.0 * math.pi
_CACHE = {}
SFX_ENABLED = True


def _build_wav(samples):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        frames = bytearray()
        for s in samples:
            v = int(max(-32767, min(32767, math.tanh(s) * 26000)))
            frames.extend(struct.pack("<h", v))
        wf.writeframes(frames)
    return buf.getvalue()


def _osc(f1, f2, dur, wave_type="sine", gain=0.45):
    n = max(1, int(SR * dur))
    out = [0.0] * n
    phase = 0.0
    for i in range(n):
        frac = i / n
        hz = f1 * ((f2 / max(20.0, f1)) ** frac) if f2 != f1 else f1
        phase += TWO_PI * hz / SR
        p = phase % TWO_PI
        if wave_type == "tri":
            val = 2.0 * abs(2.0 * (p / TWO_PI) - 1.0) - 1.0
        elif wave_type == "saw":
            val = (math.sin(p) + 0.5 * math.sin(2 * p) + 0.3 * math.sin(3 * p)) * 0.65
        elif wave_type == "square":
            val = (math.sin(p) + 0.33 * math.sin(3 * p) + 0.16 * math.sin(5 * p)) * 0.80
        else:
            val = math.sin(p)
        env = min(1.0, i / max(1, int(SR * 0.006))) * math.exp(-frac * 4.2)
        out[i] = val * gain * env
    return out


def _noise(dur, gain=0.35):
    n = max(1, int(SR * dur))
    rng = random.Random(42)
    prev = 0.0
    out = [0.0] * n
    for i in range(n):
        frac = i / n
        raw = rng.uniform(-1.0, 1.0)
        alpha = 0.45 - 0.35 * frac
        prev = prev + alpha * (raw - prev)
        out[i] = prev * gain * math.exp(-frac * 3.8)
    return out


def _mix(parts):
    """parts: list of (offset_sec, sample_list)"""
    total = 1
    for off, seg in parts:
        total = max(total, int(off * SR) + len(seg))
    out = [0.0] * total
    for off, seg in parts:
        start = int(off * SR)
        for i, v in enumerate(seg):
            out[start + i] += v
    return out


def _generate(kind):
    if kind == "click":
        return _build_wav(_osc(880, 520, 0.04, "tri", 0.32))
    if kind == "cell":
        return _build_wav(_osc(660, 940, 0.05, "sine", 0.34))
    if kind == "locked":
        return _build_wav(_mix([(0.0, _osc(190, 145, 0.08, "saw", 0.38)), (0.09, _osc(155, 120, 0.10, "saw", 0.38))]))
    if kind == "error":
        return _build_wav(_mix([(0.0, _osc(310, 210, 0.12, "saw", 0.42)), (0.11, _osc(210, 130, 0.18, "saw", 0.42))]))
    if kind == "success":
        return _build_wav(_mix([
            (0.00, _osc(523.25, 523.25, 0.11, "tri", 0.42)),
            (0.09, _osc(659.25, 659.25, 0.11, "tri", 0.42)),
            (0.18, _osc(783.99, 783.99, 0.14, "tri", 0.45)),
            (0.27, _osc(1046.5, 1046.5, 0.25, "sine", 0.48)),
        ]))
    if kind == "victory":
        notes = [523.25, 659.25, 783.99, 987.77, 1046.5]
        return _build_wav(_mix([(i * 0.09, _osc(f, f, 0.42 if i == 4 else 0.12, "tri", 0.45)) for i, f in enumerate(notes)]))
    if kind == "flush":
        return _build_wav(_mix([(0.0, _noise(0.22, 0.38)), (0.0, _osc(980, 220, 0.20, "sine", 0.38))]))
    if kind == "victim":
        return _build_wav(_mix([
            (0.00, _osc(420, 640, 0.06, "square", 0.28)),
            (0.06, _osc(640, 860, 0.06, "square", 0.28)),
            (0.12, _osc(560, 760, 0.08, "tri", 0.32)),
        ]))
    if kind == "hit":
        return _build_wav(_mix([(0.0, _osc(1180, 1580, 0.09, "sine", 0.48)), (0.05, _osc(1580, 1760, 0.12, "tri", 0.34))]))
    if kind == "miss":
        return _build_wav(_osc(220, 110, 0.22, "saw", 0.45))
    if kind == "lock":
        return _build_wav(_mix([(0.0, _osc(480, 720, 0.06, "square", 0.34)), (0.06, _osc(720, 960, 0.09, "tri", 0.40))]))
    if kind == "step_l1":
        return _build_wav(_osc(940, 1240, 0.08, "sine", 0.42))
    if kind == "step_l2":
        return _build_wav(_osc(520, 430, 0.13, "tri", 0.42))
    if kind == "step_dram":
        return _build_wav(_mix([(0.0, _osc(180, 105, 0.24, "saw", 0.45)), (0.08, _osc(140, 92, 0.20, "square", 0.30))]))
    if kind == "step":
        return _build_wav(_osc(760, 620, 0.05, "tri", 0.34))
    if kind == "interrupt":
        return _build_wav(_mix([(0.0, _osc(740, 980, 0.09, "square", 0.38)), (0.10, _osc(980, 1320, 0.14, "square", 0.38))]))
    if kind == "hammer_cold":
        return _build_wav(_osc(260, 145, 0.07, "tri", 0.38))
    if kind == "hammer_flank":
        return _build_wav(_mix([(0.0, _noise(0.10, 0.36)), (0.0, _osc(540, 880, 0.12, "saw", 0.38))]))
    if kind == "hammer_double":
        return _build_wav(_mix([(0.0, _osc(165, 80, 0.18, "saw", 0.50)), (0.02, _noise(0.14, 0.42)), (0.05, _osc(620, 920, 0.14, "square", 0.34))]))
    if kind == "bitflip":
        return _build_wav(_mix([(0.0, _noise(0.26, 0.48)), (0.0, _osc(240, 1320, 0.22, "saw", 0.46)), (0.14, _osc(880, 1760, 0.28, "tri", 0.44))]))
    if kind == "train":
        return _build_wav(_osc(560, 740, 0.09, "tri", 0.40))
    if kind == "speculate":
        return _build_wav(_mix([(0.0, _osc(360, 1480, 0.14, "sine", 0.45)), (0.13, _osc(1480, 290, 0.20, "tri", 0.40)), (0.12, _noise(0.10, 0.30))]))
    if kind == "sweep":
        return _build_wav(_mix([
            (0.00, _osc(520, 560, 0.04, "sine", 0.26)),
            (0.04, _osc(680, 720, 0.04, "sine", 0.26)),
            (0.08, _osc(880, 940, 0.04, "sine", 0.26)),
            (0.12, _osc(1320, 1760, 0.16, "tri", 0.46)),
        ]))
    return _build_wav(_osc(780, 520, 0.04, "tri", 0.30))


def play_sfx(kind="click"):
    if not SFX_ENABLED or winsound is None:
        return
    try:
        data = _CACHE.get(kind)
        if data is None:
            data = _generate(kind)
            _CACHE[kind] = data
        winsound.PlaySound(data, winsound.SND_MEMORY | winsound.SND_ASYNC)
    except Exception:
        pass


def bind_button_clicks(root):
    """Attach a crisp micro-click sound to every enabled Tkinter Button automatically."""
    def _on_btn_click(event):
        try:
            if str(event.widget.cget("state")) != "disabled":
                play_sfx("click")
        except Exception:
            pass

    try:
        root.bind_class("Button", "<Button-1>", _on_btn_click, add="+")
    except Exception:
        pass
