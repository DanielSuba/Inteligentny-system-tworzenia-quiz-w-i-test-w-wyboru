from collections import Counter


# kappa Cohena; weights="quadratic" dla skal 1-5 (jak sklearn.cohen_kappa_score), None = zwykla.
# Zwraca None, gdy nie da sie policzyc (brak par albo obie oceny stale i identyczne)
def kappa(a: list, b: list, labels: list, weights: str | None = None) -> float | None:
    n = len(a)
    if n == 0:
        return None
    index = {v: i for i, v in enumerate(labels)}
    span = max(1, len(labels) - 1)

    def w(i: int, j: int) -> float:
        return ((i - j) / span) ** 2 if weights == "quadratic" else float(i != j)

    pairs = Counter((index[x], index[y]) for x, y in zip(a, b, strict=True))
    left, right = Counter(index[x] for x in a), Counter(index[y] for y in b)
    observed = sum(w(i, j) * c for (i, j), c in pairs.items()) / n
    expected = sum(w(i, j) * left[i] * right[j] for i in left for j in right) / n**2
    return None if expected == 0 else round(1 - observed / expected, 4)


def mean(values) -> float | None:
    xs = [float(v) for v in values if v is not None]
    return round(sum(xs) / len(xs), 4) if xs else None
