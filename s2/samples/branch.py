def choose(items, predicate):
    for item in items:
        if predicate(item) and (item > 0 or item == -1):
            return item
    return None
