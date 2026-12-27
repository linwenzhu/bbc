def choose(values, limit=3):
    return [v for v in values if v >= limit]

class Counter:
    def add(self, value):
        try:
            return int(value) + 1
        except ValueError:
            return 0
