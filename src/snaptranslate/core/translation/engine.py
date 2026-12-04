"""Provider-neutral translation engine contract."""

from __future__ import annotations

from typing import Protocol, TypeAlias, runtime_checkable


TranslationDirection: TypeAlias = tuple[str, str]


@runtime_checkable
class TranslationEngine(Protocol):
    """Minimal contract consumed by application services and Qt workers.

    Providers must translate only an installed direct language direction.
    They must never silently route text through an intermediate language.
    """

    def translate(self, text: str, source: str, target: str) -> str:
        """Translate text from source to target without network access."""

    def available_directions(self) -> set[TranslationDirection]:
        """Return installed direct language directions."""
