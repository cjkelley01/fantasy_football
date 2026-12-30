"""Verify an external authority's signed, unique pre-cutoff commitment.

No key is trusted by default. The operator must independently pin the authority
and verifier binaries before admission; local clocks and caller timestamps do
not establish prospective evidence.
"""

from __future__ import annotations

import base64
import hashlib
import subprocess
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory


@dataclass(frozen=True)
class TrustedAuthority:
    authority_id: str
    public_key: Path
    public_key_sha256: str
    openssl: Path
    openssl_sha256: str

    series_id: str
    selection_policy: str
    registered_at_utc: str
    registration_sha256: str

    def verify(self, raw: bytes, signature: str):
        def digest(path):
            with path.open("rb") as stream:
                return hashlib.file_digest(stream, "sha256").hexdigest()

        key_bytes = self.public_key.read_bytes()
        if (
            not self.authority_id
            or not self.public_key.is_absolute()
            or not self.openssl.is_absolute()
            or hashlib.sha256(key_bytes).hexdigest() != self.public_key_sha256
            or digest(self.openssl) != self.openssl_sha256
        ):
            raise ValueError("Trusted authority or verifier identity changed")
        try:
            signed = base64.b64decode(signature, validate=True)
        except (ValueError, TypeError) as error:
            raise ValueError("Invalid commitment signature encoding") from error
        if not signed or len(signed) > 8192:
            raise ValueError("Invalid commitment signature length")
        with TemporaryDirectory() as folder:
            root = Path(folder)
            key = root / "public-key"
            key.write_bytes(key_bytes)
            message = root / "message"
            sig = root / "signature"
            message.write_bytes(raw)
            sig.write_bytes(signed)
            result = subprocess.run(
                [
                    str(self.openssl),
                    "dgst",
                    "-sha256",
                    "-verify",
                    str(key),
                    "-signature",
                    str(sig),
                    str(message),
                ],
                capture_output=True,
                timeout=10,
                check=False,
            )
        if result.returncode != 0 or result.stdout.strip() != b"Verified OK":
            raise ValueError("Unverified authority signature")
