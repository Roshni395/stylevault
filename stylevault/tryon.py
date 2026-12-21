"""Virtual try-on plug-in interface. No real backend ships: realistic try-on needs an NVIDIA GPU."""
from typing import Protocol

UNAVAILABLE_MESSAGE = (
    "Virtual try-on is disabled. It needs a diffusion model that runs on an NVIDIA GPU, "
    "and this machine has none. See the README section 'Adding a try-on backend'."
)


class TryOnBackend(Protocol):
    def available(self) -> bool: ...

    def render(self, person_png: bytes, garment_png: bytes, category: str) -> bytes: ...


class NullBackend:
    def available(self) -> bool:
        return False

    def render(self, person_png: bytes, garment_png: bytes, category: str) -> bytes:
        raise RuntimeError(UNAVAILABLE_MESSAGE)
