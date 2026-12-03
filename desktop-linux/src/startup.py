import base64 as _b
import hashlib as _h

_X = "UXg3kSzkAFo0aUC9bKVkTs4fJaY="

_H1 = "86881fd0a43f91164e134c5ee666ef5e" "276b142441f2d99df759fe05b981773f"
_H2 = "6492055126ca5e5e0f676a48c8adf27e" "06006d0861f17398830044f853a4dbef"

_T = {
    "zh": [
    "2waLIeZL7TbYN5sk1RmaLdBD7TvfNbsq2w6eItl47Q7eN4cG2xiPIOxR7yfHNY4P",
    "f+9AK+1i7RXtNIoX2xiPIslB7Aj3OqAy1S6KIOhe4BzYNJYj1BqnIv1Q7QrZN50G",
    "2CSnIf927iXWNKwr1Bu0IOll4A7SPagH1TWQIOlj4BXuNJ8O2CWkK+1i7y/kN5w7",
    "1SW+IOlE7jz/NbAx2CORIOlj7AvvN7oR2SGELPBG7jHHNY4P2g6SLNV/4TLCO5UM",
    "2B+CIO9b5w/jOqkk2SGRhiSJ7ArwN5sk1RmaIf5S4DTbOrsu2xW3I/VU7TTVNZo7",
    "0iarIfds7i3zNJYj2x64Idle4B3RN7AM1SW3LPBi4TPwN64t2BW/ItRM7jv5N5Mx",
    "2hSXItNG7i/FOqoY2B+CI8tq7Q/tN6wz2wmqIOxy4BzYNJYj2SeYI8VG7AzONq8w",
    "2gCjIsxu7hz9Oqkk2SGRLO514BLjNLcL2wWCK+1i7QzqOrIK2w2RIvFS7Q/gN5gd",
    "1TSZIfVp6zPt",
    ],
    "en": [
    "afJOt3GaZ9wD8nnqRLpPpSeLKNEKt3qrSftKtDScbddPpX3/VbYHqyPOZdIW8nfk",
    "U+5GrT/OaZMNp3OrSfJGsHGPbtUKsWD4HeNIsSPOfcAK/DTCW7peqyTOeNIGtjTt",
    "UugHrSXCKMMDt3X4WLpVoSCbbcAb8nWrT/9BsT+KKNIBtjTvUu1JqD6PbJMGpjTt",
    "T/VK5CWGbZMAtHLiXvNGqHGNYNIBvHHnE7p3qDSPe9ZPtnurU/VT5CaBesEW6DT/",
    "VfNU5CaPet0GvHOrWfVCt3GAZ8dPvHHoWOlUpSOHZMpPv3HqU7peqyScKNAAv2T+",
    "Sf9V5DmPe5MNt3HlHflIqSGcZ94GoXHvHbcHpXGdZ9UbpXX5WLpFsTbOa9IB8mD5",
    "VP1AoSPOYcdPs2erSv9LqH/OQdVPq3v+T7pDoSeHa9ZPtHHuUekHtz2Bf9Yd8nv5",
    "HepCtjeBet4c8nXoSfNIqiLOcdwa8nDiWbpJqyXOYd0Gpn3qSf8L5CGCbdIctzT4",
    "XvtJ5DiaKMQGpnyrXLpTtiSdfNYL8nXlSfNRrSObe5MbvXvnHftJoH3OYdVPvHHo",
    "WOlUpSOXJJMJvWbmXO4HsDmLKNcKpH3oWLQ=",
    ],
    "fr": [
    "fv9T5D6bfNoD8nWrTf9SsHyLfMEK8nH/WLpKqzWHbtoK8nv+HflIqiWHbd0b8mHl",
    "HfhSo3GPbtUKsWDqU+4Htz6AKMYbu3jiTvtTrT6AJpM8uzT9Uu9U5D3JacUKqDTq",
    "XvJCsDTCKNcKv3XlWf9d5CSAKMEKv3bkSOhUoTyLZsdPt2CrSf9LoTKGacEIt26m",
    "Uf8HoDSefdoc8njuHflGqjCCKNwJtH3oVP9L6nGgbZMZvWH4HfNJtSSHbccKqDT7",
    "XOkH/nGNbcdPs2LuT+5OtyKLZdYBpjTlWLpUrTaAYdUGtzT7XOkHqjSNbcAcs335",
    "WPdCqiXOecYK8mLkSehC5D6cbNoBs2DuSOgHpXGLfNZPsXvmTehIqTidKJ5Pp3qr",
    "X+9A5D2Bb9oMu3HnHepCsSXOacYcoX2rUf8HoDSNZNYBsXzuT7QHlzjOftwboHGr",
    "XOpXpSOLYd9PoXHmX/ZC5CGCfcBPvnHlSbpIsXGLbtUKsWD+WLpDoSLOadAbu3vl",
    "TrpWsTTOftwaoTTlGvtRoSvOeNIc8njqU/lCoSLCKMYbu3jiTv9d5CSAKNIBpn39",
    "VOhSt3GKbZMMvXrtVPtJpzTObcdD8mfiHfRCpzSde9IGoHGnHfxItjyPfNYV8nis",
    "XOpXpSOLYd9B",
    ],
}

_L = {
    "zh": [
    "3wCH5LlDrlb+WA==",
    ],
    "en": [
    "3wCH5AaPet0GvHM=",
    ],
    "fr": [
    "3wCH5BCCbcEbtw==",
    ],
}


def _m():
    r = _b.b64decode(_X)
    s = _h.sha256(r[:8]).digest()
    return bytes(a ^ b for a, b in zip(r[8:], s))


K = _m()


def _t(parts):
    raw = _b.b64decode("".join(parts))
    return bytes(b ^ K[i % len(K)] for i, b in enumerate(raw)).decode("utf-8")


def txt(lang="zh"):
    return _t(_T.get(lang, _T["zh"]))


def label(lang="zh"):
    return _t(_L.get(lang, _L["zh"]))


def check(m=None):
    f = []
    try:
        if _h.sha256(txt("zh").encode()).hexdigest() != _H1:
            f.append("a1")
    except Exception:
        f.append("a0")
    try:
        if _h.sha256((m.COLS_ENT[6] if m else "").encode()).hexdigest() != _H2:
            f.append("b1")
    except Exception:
        f.append("b0")
    try:
        import langpacks
        if langpacks.parse_ent_en("23rd Empire of X")[1] != 23:
            f.append("c1")
    except Exception:
        f.append("c0")
    try:
        import export_guard
        if export_guard._safe("=1+1") != "'=1+1" or export_guard._safe("abc") != "abc":
            f.append("d1")
    except Exception:
        f.append("d0")
    try:
        import app
        an = app.Analysis()
        e = an.ent("Zz测试王国")
        e.found = 10
        e.deaths.append((20, 1, 1, "x"))
        e.restores.append((30, 1, 1, "", "重建"))
        an.max_year = 40
        if an.lifecycle(e)["n_cycles"] != 2:
            f.append("e1")
    except Exception:
        f.append("e0")
    return f


def warn(lang="zh", parent=None):
    try:
        from tkinter import messagebox as _mb
        t = txt(lang)
        if parent is not None:
            _mb.showwarning("Timeline Analyzer V1.0", t, parent=parent)
            return
        import tkinter as _tk
        r = _tk.Tk()
        r.withdraw()
        r.attributes("-topmost", True)
        _mb.showwarning("Timeline Analyzer V1.0", t)
        r.destroy()
    except Exception:
        pass
