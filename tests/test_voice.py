"""Tests for the voice fingerprinting engine (no network, no external deps)."""
import numpy as np
import struct
import wave
import io
import pytest
from app.services.voice import (
    detect_keyword, extract_fingerprint_from_wav,
    cosine_similarity, voices_match, fingerprint_to_json, fingerprint_from_json
)


def make_wav(frequency: float = 440.0, duration: float = 1.0, sr: int = 16000) -> bytes:
    """Generate a synthetic sine-wave WAV."""
    n_samples = int(sr * duration)
    t = np.linspace(0, duration, n_samples, endpoint=False)
    samples = (np.sin(2 * np.pi * frequency * t) * 32767).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(samples.tobytes())
    return buf.getvalue()


class TestKeywordDetection:
    def test_french_keyword(self):
        assert detect_keyword("au secours je suis perdu") == "au secours"

    def test_english_keyword(self):
        assert detect_keyword("please help me now") == "help me"

    def test_sos(self):
        assert detect_keyword("SOS SOS") == "sos"

    def test_no_keyword(self):
        assert detect_keyword("bonjour comment vas tu") is None

    def test_case_insensitive(self):
        assert detect_keyword("AU SECOURS") == "au secours"


class TestVoiceFingerprint:
    def test_extract_returns_array(self):
        wav = make_wav(440.0)
        fp = extract_fingerprint_from_wav(wav)
        assert fp is not None
        assert isinstance(fp, np.ndarray)
        assert fp.shape[0] > 0

    def test_same_voice_high_similarity(self):
        wav = make_wav(440.0, duration=2.0)
        fp1 = extract_fingerprint_from_wav(wav)
        fp2 = extract_fingerprint_from_wav(wav)
        sim = cosine_similarity(fp1, fp2)
        assert sim >= 0.99

    def test_different_voices_low_similarity(self):
        wav1 = make_wav(220.0, duration=2.0)
        wav2 = make_wav(880.0, duration=2.0)
        fp1 = extract_fingerprint_from_wav(wav1)
        fp2 = extract_fingerprint_from_wav(wav2)
        sim = cosine_similarity(fp1, fp2)
        assert sim < 0.95

    def test_json_roundtrip(self):
        wav = make_wav(440.0)
        fp = extract_fingerprint_from_wav(wav)
        serialized = fingerprint_to_json(fp)
        restored = fingerprint_from_json(serialized)
        assert np.allclose(fp, restored)

    def test_invalid_wav_returns_none(self):
        result = extract_fingerprint_from_wav(b"not a wav file")
        assert result is None
