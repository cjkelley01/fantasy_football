"""Experimental batch backend for the unlimited exact lineup assignment DP."""

from dataclasses import dataclass

import numpy as np
from numba import njit

from fantasy_football.lineup_optimizer import _State, _native_unlimited_assignment


@njit(nogil=True, fastmath=False)
def solve_batch(offsets, slot_counts, widths, values, masks):
    totals = np.empty(len(slot_counts), dtype=np.int64)
    assignments = np.empty(len(slot_counts), dtype=np.int64)
    unreachable = np.iinfo(np.int64).min
    for job in range(len(slot_counts)):
        slots = slot_counts[job]
        width = widths[job]
        first, stop = offsets[job], offsets[job + 1]
        vacancy = stop - first
        size = 1 << slots
        scores = np.full(size, unreachable, dtype=np.int64)
        digits = np.zeros(size, dtype=np.int64)
        scores[0] = 0
        for slot in range(slots):
            digits[0] |= vacancy << (slot * width)
        for index in range(first, stop):
            rank = index - first
            for used in range(size - 1, -1, -1):
                if scores[used] == unreachable:
                    continue
                available = masks[index] & ~used
                proposed = scores[used] + values[index]
                while available:
                    bit = available & -available
                    available ^= bit
                    slot = 0
                    cursor = bit
                    while cursor > 1:
                        cursor >>= 1
                        slot += 1
                    target = used | bit
                    order = digits[used] + ((rank - vacancy) << ((slots - slot - 1) * width))
                    if proposed > scores[target] or (proposed == scores[target] and order < digits[target]):
                        scores[target] = proposed
                        digits[target] = order
        best = 0
        best_filled = 0
        for used in range(1, size):
            if scores[used] < scores[best]:
                continue
            filled = 0
            cursor = used
            while cursor:
                cursor &= cursor - 1
                filled += 1
            if scores[used] > scores[best] or (
                filled > best_filled or (filled == best_filled and digits[used] < digits[best])
            ):
                best = used
                best_filled = filled
        totals[job] = scores[best]
        assignments[job] = digits[best]
    return totals, assignments


@dataclass(frozen=True)
class Decode:
    index: int
    players: tuple
    slots: int
    width: int
    shift: int


def pack(jobs):
    offsets, slots, widths, values, masks = [0], [], [], [], []
    metadata, fallback = [], []
    for index, (candidates, count) in enumerate(jobs):
        if not 0 <= count <= 12:
            fallback.append(index)
            continue
        ranked = sorted(candidates, key=lambda row: row.player_id)
        width = max(1, len(ranked).bit_length())
        if len(ranked) > 64 or width * count > 63 or len({c.player_id for c in ranked}) != len(ranked):
            fallback.append(index)
            continue
        if any(not 0 <= slot < count for row in ranked for slot in row.eligible_slot_indices):
            raise ValueError("candidate slot outside batch job")
        scores = [row.exact_projection for row in ranked]
        shift = min(((abs(x) & -abs(x)).bit_length() - 1 for x in scores if x), default=0)
        normalized = [x >> shift for x in scores]
        if sum(map(abs, normalized)) >= 1 << 63:
            fallback.append(index)
            continue
        slots.append(count)
        widths.append(width)
        values.extend(normalized)
        masks.extend(sum(1 << slot for slot in set(row.eligible_slot_indices)) for row in ranked)
        offsets.append(len(values))
        metadata.append(Decode(index, tuple(row.player_id for row in ranked) + (None,), count, width, shift))
    vectors = tuple(np.asarray(v, dtype=np.int64) for v in (offsets, slots, widths, values, masks))
    return vectors, metadata, fallback


def unpack(job_count, metadata, native):
    results = [None] * job_count
    for m, total, digits in zip(metadata, *native, strict=True):
        mask = (1 << m.width) - 1
        assignment = tuple(
            m.players[(int(digits) >> (m.width * (m.slots - slot - 1))) & mask]
            for slot in range(m.slots)
        )
        results[m.index] = _State(int(total) << m.shift, assignment)
    return results


def complete_fallbacks(jobs, fallback, results):
    for index in fallback:
        results[index] = _native_unlimited_assignment(*jobs[index])
    return tuple(results)
