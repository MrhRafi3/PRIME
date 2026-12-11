"""Approved local wake-word and VAD model registry with SHA-256 verification."""

from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass
from pathlib import Path


class WakeModelSecurityError(ValueError):
    """Raised when a wake-word or VAD model path/slug violates security policy."""


@dataclass(frozen=True, slots=True)
class ApprovedWakePackage:
    slug: str
    display_name: str
    subpath: str
    repo_id: str
    license_name: str
    file_hashes: dict[str, str]


APPROVED_WAKE_MODELS: dict[str, ApprovedWakePackage] = {
    "silero-vad-v4": ApprovedWakePackage(
        slug="silero-vad-v4",
        display_name="Silero VAD v4 (ONNX)",
        subpath="",
        repo_id="snakers4/silero-vad",
        license_name="MIT",
        file_hashes={
            "silero_vad_v4.onnx": (
                "a35ebf52fd3ce5f1469b2a36158dba761bc47b973ea3382b3186ca15b1f5af28"
            ),
        },
    ),
    "sherpa-kws-gigaspeech-3.3m": ApprovedWakePackage(
        slug="sherpa-kws-gigaspeech-3.3m",
        display_name="Sherpa-ONNX Zipformer GigaSpeech 3.3M (int8)",
        subpath="sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01",
        repo_id="k2-fsa/sherpa-onnx",
        license_name="Apache-2.0",
        file_hashes={
            "encoder-epoch-12-avg-2-chunk-16-left-64.int8.onnx": (
                "1e721676515bcd42a186979733981213c66c80db680e1cc582dfedf3be76e678"
            ),
            "decoder-epoch-12-avg-2-chunk-16-left-64.int8.onnx": (
                "e40ff43297abe815e8898494c17e71bba2152d9d40fa3eb803f75d0f7533329a"
            ),
            "joiner-epoch-12-avg-2-chunk-16-left-64.int8.onnx": (
                "eae9da0c7e1e6c6a3f4cc42d167899c388f6c6701b94cb96320e4f55df79624c"
            ),
            "bpe.model": "c8a2a0129c4ab8e463164c142f82d25649661b122c8cd0b7aab5c9e80b90ad24",
            "tokens.txt": "fd2ded4050a55d2b1578870ba8697d02371980217806b7558bd0a5cc60f3ba53",
        },
    ),
}


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().lower()


class WakeModelRegistry:
    """Manages approved offline wake-word & VAD assets strictly inside wake_dir."""

    def __init__(
        self,
        wake_dir: Path,
        *,
        catalog: dict[str, ApprovedWakePackage] | None = None,
    ) -> None:
        self._wake_dir = wake_dir
        self._catalog = dict(catalog if catalog is not None else APPROVED_WAKE_MODELS)

    @property
    def wake_dir(self) -> Path:
        return self._wake_dir

    def get_spec(self, slug: str) -> ApprovedWakePackage:
        clean = slug.strip()
        if clean not in self._catalog:
            raise WakeModelSecurityError(f"Unknown or unapproved wake package slug: {slug!r}")
        return self._catalog[clean]

    def resolve_file(self, slug: str, filename: str) -> Path:
        spec = self.get_spec(slug)
        if (
            "/" in filename
            or "\\" in filename
            or ".." in filename
            or filename not in spec.file_hashes
        ):
            raise WakeModelSecurityError(f"Unapproved wake model file: {filename!r}")
        base = self._wake_dir.resolve()
        sub = (base / spec.subpath).resolve() if spec.subpath else base
        if sub != base and not sub.is_relative_to(base):
            raise WakeModelSecurityError("Wake model directory escapes approved root.")
        candidate = (sub / filename).resolve()
        if candidate == base or not candidate.is_relative_to(base):
            raise WakeModelSecurityError("Wake model path escapes approved root.")
        return candidate

    def is_installed(self, slug: str) -> bool:
        try:
            spec = self.get_spec(slug)
        except WakeModelSecurityError:
            return False
        for fname in spec.file_hashes:
            path = self.resolve_file(slug, fname)
            if not path.is_file() or path.stat().st_size == 0:
                return False
        return True

    def verify_checksums(self, slug: str) -> bool:
        spec = self.get_spec(slug)
        for fname, expected_sha in spec.file_hashes.items():
            path = self.resolve_file(slug, fname)
            if not path.is_file():
                return False
            if not hmac.compare_digest(_sha256_file(path), expected_sha.lower()):
                return False
        return True

    def is_ready(self) -> bool:
        return self.is_installed("sherpa-kws-gigaspeech-3.3m") and self.is_installed(
            "silero-vad-v4"
        )

    def build_keywords_line(
        self,
        phrase: str,
        *,
        boost_score: float = 2.0,
        trigger_threshold: float = 0.20,
        kws_slug: str = "sherpa-kws-gigaspeech-3.3m",
    ) -> str:
        """Encode a custom wake phrase using the package's SentencePiece BPE tokenizer."""
        normalized = " ".join(phrase.strip().upper().split())
        if not normalized:
            raise WakeModelSecurityError("Wake phrase cannot be empty.")

        bpe_path = self.resolve_file(kws_slug, "bpe.model")
        if not bpe_path.is_file():
            raise FileNotFoundError(f"Missing BPE tokenizer at {bpe_path!s}")

        import sentencepiece as spm

        sp = spm.SentencePieceProcessor()
        sp.load(str(bpe_path))
        pieces = sp.encode_as_pieces(normalized)
        if not pieces:
            raise WakeModelSecurityError(f"Failed to tokenize wake phrase: {phrase!r}")
        tokenized = " ".join(pieces)
        return f"{tokenized} :{boost_score:.2f} #{trigger_threshold:.2f}\n"
