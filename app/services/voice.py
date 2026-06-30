"""
Voice fingerprinting service.
Uses MFCC-based feature extraction (scipy + numpy) — no external ML models needed.
Works offline, no GPU required.
"""
import numpy as np
import json
import io
import wave
import struct
from typing import Optional, Tuple
from app.core.config import settings


TRIGGER_KEYWORDS_FR = [
    "au secours", "à l'aide", "aidez moi", "appelez la police",
    "au voleur", "laissez moi", "je suis en danger", "sauvez moi",
    "sos", "urgence", "appelez le samu"
]
TRIGGER_KEYWORDS_EN = [
    "help me", "help", "call the police", "i'm in danger",
    "emergency", "sos", "stop", "let me go", "save me"
]
ALL_TRIGGERS = TRIGGER_KEYWORDS_FR + TRIGGER_KEYWORDS_EN


def detect_keyword(transcript: str) -> Optional[str]:
    """Return the first matching keyword in the transcript, or None."""
    t = transcript.lower().strip()
    for kw in ALL_TRIGGERS:
        if kw in t:
            return kw
    return None


def _frames_to_array(raw_bytes: bytes, sampwidth: int) -> np.ndarray:
    """Convert raw PCM bytes to float64 numpy array."""
    if sampwidth == 1:
        samples = np.frombuffer(raw_bytes, dtype=np.uint8).astype(np.float64) - 128
    elif sampwidth == 2:
        samples = np.frombuffer(raw_bytes, dtype=np.int16).astype(np.float64)
    else:
        n = len(raw_bytes) // sampwidth
        samples = np.array([
            struct.unpack_from('<i', raw_bytes, i * sampwidth)[0]
            for i in range(n)
        ], dtype=np.float64)
    # Normalize
    max_val = np.max(np.abs(samples)) or 1.0
    return samples / max_val


def _compute_mfcc_simple(signal: np.ndarray, sr: int, n_mfcc: int = 20) -> np.ndarray:
    """
    Minimal MFCC computation (no librosa needed).
    Returns mean of MFCC coefficients as a 1-D feature vector.
    """
    # Pre-emphasis
    signal = np.append(signal[0], signal[1:] - 0.97 * signal[:-1])

    # Frame signal
    frame_len = int(0.025 * sr)  # 25ms
    hop_len = int(0.010 * sr)    # 10ms
    n_frames = 1 + (len(signal) - frame_len) // hop_len
    if n_frames < 1:
        return np.zeros(n_mfcc)

    frames = np.stack([
        signal[i * hop_len: i * hop_len + frame_len]
        for i in range(n_frames)
        if i * hop_len + frame_len <= len(signal)
    ])

    # Hamming window
    frames *= np.hamming(frame_len)

    # Power spectrum
    NFFT = 512
    mag = np.abs(np.fft.rfft(frames, NFFT)) ** 2

    # Mel filter bank (26 filters)
    n_filters = 26
    low_freq_mel = 0
    high_freq_mel = 2595 * np.log10(1 + (sr / 2) / 700)
    mel_points = np.linspace(low_freq_mel, high_freq_mel, n_filters + 2)
    hz_points = 700 * (10 ** (mel_points / 2595) - 1)
    bin_points = np.floor((NFFT + 1) * hz_points / sr).astype(int)

    fbank = np.zeros((n_filters, NFFT // 2 + 1))
    for m in range(1, n_filters + 1):
        f_m_minus = bin_points[m - 1]
        f_m = bin_points[m]
        f_m_plus = bin_points[m + 1]
        for k in range(f_m_minus, f_m):
            if f_m != f_m_minus:
                fbank[m - 1, k] = (k - f_m_minus) / (f_m - f_m_minus)
        for k in range(f_m, f_m_plus):
            if f_m_plus != f_m:
                fbank[m - 1, k] = (f_m_plus - k) / (f_m_plus - f_m)

    filter_banks = np.dot(mag, fbank.T)
    filter_banks = np.where(filter_banks == 0, np.finfo(float).eps, filter_banks)
    filter_banks = 20 * np.log10(filter_banks)

    # DCT to get MFCCs
    num_ceps = min(n_mfcc, n_filters)
    mfcc = np.zeros((frames.shape[0], num_ceps))
    for n in range(num_ceps):
        mfcc[:, n] = np.sum(
            filter_banks * np.cos(np.pi * n / n_filters * (np.arange(n_filters) + 0.5)),
            axis=1
        )

    return np.mean(mfcc, axis=0)


def extract_fingerprint_from_wav(wav_bytes: bytes) -> Optional[np.ndarray]:
    """Extract voice fingerprint from WAV file bytes."""
    try:
        with wave.open(io.BytesIO(wav_bytes), 'rb') as wf:
            sr = wf.getframerate()
            sw = wf.getsampwidth()
            raw = wf.readframes(wf.getnframes())
        signal = _frames_to_array(raw, sw)
        return _compute_mfcc_simple(signal, sr)
    except Exception:
        return None


def fingerprint_to_json(fp: np.ndarray) -> str:
    return json.dumps(fp.tolist())


def fingerprint_from_json(s: str) -> np.ndarray:
    return np.array(json.loads(s))


def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    if np.linalg.norm(a) == 0 or np.linalg.norm(b) == 0:
        return 0.0
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))


def voices_match(fp1: np.ndarray, fp2: np.ndarray, threshold: float = None) -> Tuple[bool, float]:
    threshold = threshold or settings.VOICE_SIMILARITY_THRESHOLD
    sim = cosine_similarity(fp1, fp2)
    return sim >= threshold, sim
