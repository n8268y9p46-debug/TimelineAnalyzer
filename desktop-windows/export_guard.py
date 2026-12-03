import app

_D = ("=", "+", "-", "@", "\t", "\r")


def _safe(v):
    return "'" + v if isinstance(v, str) and v[:1] in _D else v


_orig = app.App._export_table


def _export_table(self, level):
    head, rows = _orig(self, level)
    return head, [[_safe(c) for c in r] for r in rows]


app.App._export_table = _export_table
