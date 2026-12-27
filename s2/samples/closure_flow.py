def make_counter(limit):
    total = 0

    def add(items):
        nonlocal total
        for item in items:
            if item < 0:
                continue
            total += item
            if total >= limit:
                break
        return total

    return add
