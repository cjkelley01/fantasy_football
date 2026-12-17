"""Private, job-scoped transfer for the Windows spawn bootstrap experiment."""

from dataclasses import dataclass
import hashlib
from pathlib import Path
import pickle

from fantasy_football.monte_carlo import MonteCarloCancelled


@dataclass(frozen=True, slots=True)
class SpawnPreparation:
    path: Path
    size: int
    sha256: str

    @classmethod
    def write(cls, directory: Path, payload: bytes):
        path = directory / "preparation.pickle"
        path.write_bytes(payload)
        return cls(path, len(payload), hashlib.sha256(payload).hexdigest())

    def read(self, stop):
        def check_cancelled():
            if stop is not None and stop.is_set():
                raise MonteCarloCancelled

        check_cancelled()
        contents = bytearray()
        digest = hashlib.sha256()
        with self.path.open("rb") as stream:
            remaining = self.size
            while remaining:
                check_cancelled()
                block = stream.read(min(remaining, 64 * 1024))
                if not block:
                    raise ValueError("incomplete Windows spawn preparation")
                contents.extend(block)
                digest.update(block)
                remaining -= len(block)
            if stream.read(1) or digest.hexdigest() != self.sha256:
                raise ValueError("Windows spawn preparation identity mismatch")
        check_cancelled()
        # Only deserialize the exact bytes produced in the private job directory.
        return pickle.loads(contents)
