"""Records the app's own alert voice into cockpit/voice (not needed to run it).

    pip install piper-tts==1.9.2
    python tools/make_voice.py en_US-ljspeech-high.onnx

Only what is missing is recorded; delete a file to record it anew.

The voice is "ljspeech (high)" from huggingface.co/rhasspy/piper-voices, made
from public domain recordings. It gets a light cockpit radio sound here.
"""
import json
import sys
import wave
from pathlib import Path

import numpy as np
from piper import PiperVoice, SynthesisConfig

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from cockpit.alerts import ALERTS, ORES, VOICE  # noqa: E402

# Names the voice gets wrong, in sounds instead of letters.
SOUNDS = {"Ouratite": "[[ˈaʊɹətˌaɪt]]", "Riccite": "[[ɹˈɪkaɪt]]",
          "Bexalite": "[[bˈɛksəlˌaɪt]]", "Aslarite": "[[ˈæzləɹˌaɪt]]",
          "Hephaestanite": "[[hɪfˈɛstənˌaɪt]]"}
PACE = 0.92                         # below 1 is quicker


def record(voice, text: str) -> np.ndarray:
    rate = voice.config.sample_rate
    settings = SynthesisConfig(length_scale=PACE, noise_scale=0.45,
                               noise_w_scale=0.35)
    x = np.concatenate([part.audio_float_array
                        for part in voice.synthesize(text, settings)])
    loud = np.flatnonzero(np.abs(x) > 0.02 * np.abs(x).max())
    x = x[max(0, loud[0] - 400):loud[-1] + 1200]
    # A light cockpit radio: less bass and treble, more of what carries words.
    size = len(x) + 2048
    pitch = np.maximum(np.fft.rfftfreq(size, 1 / rate), 1)
    x = np.fft.irfft(np.fft.rfft(x, size) / (1 + (260 / pitch) ** 6)
                     / (1 + (pitch / 5200) ** 8)
                     * (1 + 0.7 * np.exp(-((pitch - 2300) / 1100) ** 2)),
                     size)[:len(x)]
    x /= np.abs(x).max()
    level = np.sqrt(np.convolve(x * x, np.ones(700) / 700, "same")) + 0.05
    x = x / level ** 0.45               # evens out the loudness
    x = np.tanh(1.7 * x / np.abs(x).max())
    echo = int(0.011 * rate)
    x[echo:] += 0.16 * x[:-echo].copy()
    return 0.8 * x / np.abs(x).max()


def main() -> None:
    voice = PiperVoice.load(sys.argv[1])
    lines = {VOICE / f"{key}.wav": spoken
             + ("!" if key in ("missile", "pullup") else ".")
             for key, _banner, spoken, *_rest in ALERTS}
    ores = json.loads((ROOT / "cockpit" / "data" / "signatures.json")
                      .read_text(encoding="utf-8"))["ship_ores"]
    for name in (*(ore["name"] for ore in ores), "Debris", "ROC deposit",
                 "FPS deposit", "or"):
        lines[ORES / f"{name.lower()}.wav"] = SOUNDS.get(name, name) + "."
    ORES.mkdir(parents=True, exist_ok=True)
    for path, text in lines.items():
        if path.exists():
            continue
        x = record(voice, text)
        with wave.open(str(path), "wb") as file:
            file.setnchannels(1)
            file.setsampwidth(2)
            file.setframerate(voice.config.sample_rate)
            file.writeframes((x * 32000).astype("<i2").tobytes())
        print(f"{path.stem:14} {len(x) / voice.config.sample_rate:.2f} s")


if __name__ == "__main__":
    main()
