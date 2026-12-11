def dupes_by_pairs(keys: list[str]) -> int:
    found = 0
    for i in range(len(keys)):
        for j in range(i):
            if keys[i] == keys[j]:
                found += 1
                break
    return found

def dupes_by_set(keys: list[str]) -> int:
    seen: set[str] = set()
    found = 0
    for key in keys:
        if key in seen:
            found += 1
        else:
            seen.add(key)
    return found

import time

def ms(fn, keys: list[str]) -> float:
    t = time.perf_counter()
    fn(keys)
    return (time.perf_counter() - t) * 1000

for n in (2_000, 4_000, 8_000):
    keys = [f"t{i}" for i in range(n)]
    print(f"{n:>6} keys   pairs: {ms(dupes_by_pairs, keys):8.1f} ms   set: {ms(dupes_by_set, keys):6.2f} ms")
