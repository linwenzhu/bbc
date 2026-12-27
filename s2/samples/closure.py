def make_filter(limit):
    def matches(value):
        return value >= limit
    return matches
