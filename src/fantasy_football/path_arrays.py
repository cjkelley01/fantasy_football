"""Immutable dense player arrays shared only by the default-off path kernel."""

from dataclasses import dataclass, field
from typing import Generic, TypeVar

T = TypeVar("T")
PATH_ARRAY_FIELDS = (
    "owner_by_player", "slot_by_player", "raw_owner_by_player", "availability_by_player",
)


@dataclass(frozen=True, slots=True)
class PathArray(Generic[T]):
    values: tuple[T, ...]
    _hash: int = field(init=False, compare=False, repr=False)

    def __post_init__(self):
        object.__setattr__(self, "_hash", hash(self.values))

    def __hash__(self):
        return self._hash

    def __getitem__(self, index):
        return self.values[index]

    def __len__(self):
        return len(self.values)

    def __iter__(self):
        return iter(self.values)

    def with_changes(self, changes):
        if not changes:
            return self
        values = list(self.values)
        for index, value in changes.items():
            values[index] = value
        return PathArray(tuple(values))
