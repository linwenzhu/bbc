def tally(rows):
    total = 0
    for row in rows:
        try:
            value = int(row)
            if value < 0:
                continue
            if value == 0:
                break
            total += value
        except ValueError:
            continue
        finally:
            total += 1
    else:
        return -1
    return total
