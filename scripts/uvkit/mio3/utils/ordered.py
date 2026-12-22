# SPDX-License-Identifier: GPL-3.0-or-later
"""The original walks Python sets of mesh elements. Their order follows memory addresses, so ties (two mirrored
islands at the same height, say) could come out differently on each run. This set always walks in the same order."""


class Ordered(set):
    __slots__ = ("_seq",)

    def __init__(self, items=(), key=None):
        seq = list(dict.fromkeys(items))
        if key:
            seq.sort(key=key)
        super().__init__(seq)
        self._seq = seq

    def __iter__(self):
        return iter(self._seq)

    __hash__ = None


def by_index(items):
    return Ordered(items, key=lambda e: e.index)
