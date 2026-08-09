"""Hash table implementations used to gather evidence for Assignment 7.

Three tables share one interface (insert / search / delete) and one probe
counter, so their cost can be compared directly:

    ChainedHashTable          - separate chaining with per-slot lists
    OpenAddressingTable       - linear probing
    OpenAddressingTable       - double hashing

A "probe" is one slot inspection. For chaining, walking one node of a chain
counts as one probe, so the same unit is used everywhere and the measured
numbers can be checked against the textbook formulas (Cormen et al., 2022).

Run this file directly to execute the correctness tests.
"""

import random

# Knuth's multiplicative constant: 2^64 / phi, odd, used to mix the low bits
# of a key into the high bits before the table index is taken.
GOLDEN = 0x9E3779B97F4A7C15
MASK64 = (1 << 64) - 1

DELETED = object()   # tombstone marker for open addressing


def good_hash(key, m):
    """Fibonacci hashing: multiply, then take the high bits.

    Multiplying by an odd constant makes every input bit influence the high
    bits of the product, so keys that differ only in a low-order bit land far
    apart. Requires m to be a power of two.
    """
    shift = 64 - m.bit_length() + 1
    return ((key * GOLDEN) & MASK64) >> shift


def poor_hash(key, m):
    """Division by a power of two: h(k) = k mod m.

    Keeps only the low bits of the key and throws away everything else, so any
    structure in the low bits of the key survives into the table index.
    """
    return key & (m - 1)


def string_sum_hash(key, m):
    """Sum of character codes. Collides on every anagram and every
    permutation of the same characters, and spreads short keys over a tiny
    range of the table."""
    return sum(ord(c) for c in key) % m


def string_poly_hash(key, m):
    """Polynomial rolling hash with base 31 - position-sensitive, so anagrams
    no longer collide."""
    h = 0
    for c in key:
        h = (h * 31 + ord(c)) & MASK64
    return h % m


# --------------------------------------------------------------- chaining

class ChainedHashTable:
    """Separate chaining. Each slot holds a Python list of (key, value)."""

    def __init__(self, capacity=1024, hash_fn=good_hash):
        self.m = capacity
        self.hash_fn = hash_fn
        self.slots = [[] for _ in range(capacity)]
        self.n = 0
        self.probes = 0          # probes charged to the last operation

    @property
    def load_factor(self):
        return self.n / self.m

    def insert(self, key, value=None):
        self.probes = 0
        chain = self.slots[self.hash_fn(key, self.m)]
        for i, (k, _) in enumerate(chain):
            self.probes += 1
            if k == key:
                chain[i] = (key, value)
                return
        self.probes += 1          # charge the slot inspection itself
        chain.append((key, value))
        self.n += 1

    def search(self, key):
        self.probes = 0
        chain = self.slots[self.hash_fn(key, self.m)]
        for k, v in chain:
            self.probes += 1
            if k == key:
                return v
        self.probes += 1          # inspecting an empty/exhausted chain
        return None

    def delete(self, key):
        self.probes = 0
        chain = self.slots[self.hash_fn(key, self.m)]
        for i, (k, _) in enumerate(chain):
            self.probes += 1
            if k == key:
                chain.pop(i)
                self.n -= 1
                return True
        return False

    def chain_lengths(self):
        return [len(c) for c in self.slots]


# -------------------------------------------------------- open addressing

class OpenAddressingTable:
    """Open addressing with either linear probing or double hashing.

    Capacity must be a power of two. For double hashing the step is forced
    odd, which makes it coprime with a power-of-two table size and therefore
    guarantees the probe sequence visits every slot.
    """

    def __init__(self, capacity=1024, probe="linear", hash_fn=good_hash):
        assert capacity & (capacity - 1) == 0, "capacity must be a power of two"
        assert probe in ("linear", "double")
        self.m = capacity
        self.probe_kind = probe
        self.hash_fn = hash_fn
        self.keys = [None] * capacity
        self.values = [None] * capacity
        self.n = 0
        self.probes = 0

    @property
    def load_factor(self):
        return self.n / self.m

    def _step(self, key):
        if self.probe_kind == "linear":
            return 1
        # Second hash: mix again, then force odd so gcd(step, m) == 1.
        return (((key * 0xBF58476D1CE4E5B9) & MASK64) >> 33) | 1

    def _sequence(self, key):
        i = self.hash_fn(key, self.m)
        step = self._step(key)
        for _ in range(self.m):
            yield i
            i = (i + step) & (self.m - 1)

    def insert(self, key, value=None):
        self.probes = 0
        first_tombstone = None
        for i in self._sequence(key):
            self.probes += 1
            slot = self.keys[i]
            if slot is None:
                target = first_tombstone if first_tombstone is not None else i
                self.keys[target] = key
                self.values[target] = value
                self.n += 1
                return
            if slot is DELETED:
                if first_tombstone is None:
                    first_tombstone = i
            elif slot == key:
                self.values[i] = value
                return
        raise RuntimeError("table full")

    def search(self, key):
        self.probes = 0
        for i in self._sequence(key):
            self.probes += 1
            slot = self.keys[i]
            if slot is None:
                return None
            if slot is not DELETED and slot == key:
                return self.values[i]
        return None

    def delete(self, key):
        self.probes = 0
        for i in self._sequence(key):
            self.probes += 1
            slot = self.keys[i]
            if slot is None:
                return False
            if slot is not DELETED and slot == key:
                self.keys[i] = DELETED
                self.values[i] = None
                self.n -= 1
                return True
        return False


# ------------------------------------------------------------------ tests

def _test_table(table, label):
    keys = random.sample(range(1, 10 ** 9), 400)
    for k in keys:
        table.insert(k, k * 2)
    assert table.n == 400, label
    for k in keys:
        assert table.search(k) == k * 2, label

    # updates must not grow the table
    table.insert(keys[0], -1)
    assert table.search(keys[0]) == -1 and table.n == 400, label

    # deletion, then search past the tombstone
    assert table.delete(keys[10]) is True, label
    assert table.search(keys[10]) is None, label
    assert table.delete(keys[10]) is False, label
    assert table.search(keys[11]) == keys[11] * 2, label
    assert table.n == 399, label

    # reinsertion after deletion reuses the slot
    table.insert(keys[10], 7)
    assert table.search(keys[10]) == 7 and table.n == 400, label

    # a key that was never inserted
    assert table.search(-12345) is None, label
    print(f"  {label}: OK")


def main():
    random.seed(20260808)
    print("Correctness tests")
    _test_table(ChainedHashTable(1024), "separate chaining")
    _test_table(OpenAddressingTable(1024, probe="linear"), "linear probing")
    _test_table(OpenAddressingTable(1024, probe="double"), "double hashing")

    print("\nHash function sanity check (1,000 keys into 1,024 slots)")
    strided = [i * 1024 for i in range(1, 1001)]     # keys share their low bits
    for name, fn in (("good_hash (multiply-shift)", good_hash),
                     ("poor_hash (k mod m)", poor_hash)):
        t = ChainedHashTable(1024, hash_fn=fn)
        for k in strided:
            t.insert(k)
        lengths = t.chain_lengths()
        used = sum(1 for x in lengths if x)
        print(f"  {name:30s} slots used {used:4d}/1024  "
              f"longest chain {max(lengths):4d}")

    print("\nString hashing (anagram collisions)")
    words = ["listen", "silent", "enlist", "tinsel", "inlets"]
    for name, fn in (("string_sum_hash", string_sum_hash),
                     ("string_poly_hash", string_poly_hash)):
        buckets = {fn(w, 1024) for w in words}
        print(f"  {name:20s} {len(words)} anagrams -> {len(buckets)} bucket(s)")

    print("\nAll tests passed.")


if __name__ == "__main__":
    main()
