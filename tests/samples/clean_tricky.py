"""Tricky but valid code: must produce no critical issue."""
import math
from functools import wraps

LIMIT = 10
_cache = {}


def memo(func):
    """Cache decorator."""
    @wraps(func)
    def inner(*args):
        if args not in _cache:
            _cache[args] = func(*args)
        return _cache[args]
    return inner


@memo
def square(n):
    """Square."""
    return n * n


def total(values, start=0):
    """Sum."""
    result = start
    for v in values:
        result += v
    return result


class Counter:
    """Counter."""
    step = 1

    def __init__(self):
        self.count = 0

    def bump(self):
        """Bump."""
        self.count += self.step
        return helper(self.count)


def helper(x):
    """Forward reference to a later module-level function is fine."""
    return math.floor(x) + LIMIT


def make():
    """Closure."""
    n = 0

    def inc():
        nonlocal n
        n += 1
        return n
    return inc


def gen(items):
    """Generator."""
    while True:
        item = items.pop() if items else None
        if item is None:
            break
        yield item


if __name__ == "__main__":
    data = [square(i) for i in range(5)]
    print(total(data), Counter().bump())
    try:
        value = int("3")
    except ValueError as err:
        print(err)
    else:
        print(value)
