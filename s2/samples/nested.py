def count_groups(groups):
    def count(group):
        return len([x for x in group if x])
    return sum(count(group) for group in groups)
