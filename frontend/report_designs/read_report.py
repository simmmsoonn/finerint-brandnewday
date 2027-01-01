"""Shared parts: reads a table cell."""




def one(ps):
    """The paragraphs of a cell as one list of runs."""
    out = []
    for p in ps:
        if p['runs']: out += ([('\n', False)] if out else []) + p['runs']
    return out


