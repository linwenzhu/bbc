def callbacks(items):
    return (lambda: [item.set(True) for item in items],
            lambda: [item.set(not item.get()) for item in items])
