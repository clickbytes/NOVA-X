"""Nondominated filtering. All objectives are minimized; negate those to maximize."""


def dominates(a, b):
    """True if a is no worse than b everywhere and strictly better somewhere."""
    return all(x <= y for x, y in zip(a, b)) and any(x < y for x, y in zip(a, b))


def nondominated(points):
    """Indices of nondominated points, ascending; equal vectors are all kept.

    Points are visited in lexicographic order. A dominator is lexicographically
    smaller, and by transitivity every dominated point is dominated by some earlier
    nondominated point, so comparing against the current front suffices.
    """
    front = []
    for i in sorted(range(len(points)), key=points.__getitem__):
        if not any(dominates(points[j], points[i]) for j in front):
            front.append(i)
    return sorted(front)
