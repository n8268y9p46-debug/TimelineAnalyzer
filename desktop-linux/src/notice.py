# -*- coding: utf-8 -*-
"""发布声明 / 帮助文案（声明部分经编码存放，避免被随手改写）。"""

from startup import K as _KEY


def _dec(parts):
    import base64
    raw = base64.b64decode("".join(parts))
    return bytes(b ^ _KEY[i % len(_KEY)] for i, b in enumerate(raw)).decode("utf-8")


_ZH = _dec([
    "2waLIeZL7TbYNYA61S+MIeF67SzhNqwm2wygI8Ft4AzYNaka",
    "2BW2Ielt5w/jNqoQ2xiPIdRj4AfWNqwA1SeaIOlg7A7QNYAj",
    "0iarLP5Z7TjQN5QZ2BexJ9FsAlvkd/IJlXy/a7huklvQVfAw",
    "pXKTfbd4sVbTXfwFin+ZU7dypFbYd/EOinWbSLlBv1b/Q/Ee",
    "u3+JcrZ6u1vAZf0LvXyLer5ShFbWZPECsH+ZRLdsoFXmUvMF",
    "lHyffLdmh1bAa/ExqX29QHG9fNYOvzRutQHBQN4LvxaKT55v",
    "hRHPeewIlB+KZbFuuC3ERNPk7RXtNIoX2xiPIs1n7jDcOrIK",
    "2gCjIdtx4DDSPagH2xKxIc1G7A7QNYAj2SKKId5/7z3fNq4N",
    "HfhSo3ELmj+KV6JvhgzCeeALmz6Lb6tsqTLAXtUHnx2GcIxk",
    "gRbBaPMGtz2KTryrbu5CpTzO7Tv0NJAE2C2CIcxk4RLaO4kp",
    "2g++LPlu5w/jNJwd2BW2LdFv4THBNq891R2U5DWLasYIknz+",
    "UfZErSWXJtwdtTr+VnmnRg==",
])

_EN = _dec([
    "be9FqDidYNYL8nbyHdJSqD3OS9obqzTIVfNJoSKLKOAaomTk",
    "T+5CtiLORtYbpXv5VrpBqyPObsEKtzTvUu1JqD6PbJMOvHCr",
    "SOlC6nG+ZNYOoXGrWfUHqj6aKMEKoXHnUbpOsH/kQdVPq3v+",
    "HepGrTXObtwd8mDjVOkHsD6BZJ9PoHH6SP9UsHGPKMEKtGHl",
    "WbpBtj6DKMcHtzT4WPZLoSPOad0L8nDkSvRLqzCKKNob8nL5",
    "UvcHsDmLKOAbt3XmHc1ItjqdYNwf8nvtHe5PoXGJad4K8m3k",
    "SLpXqDCXJrkpt3X/SOhC5COLecYKoWD4EbpFsTbOetYfvWb/",
    "TrpGqjXOZ8cHt2arTehIpj2LZcBPs2buHe1CqDKBZdZPvXqr",
    "SfJC5AKabdIC8kPkT/FUrD6eKMMOtXGrUugHpijObd4Ou3ir",
    "SfUHoDSMfdQvumHnUflOsCjAZ8EI/GHgEw==",
])

_FR = _dec([
    "be9FqDgtoZMfs2arUf8HtpJHe9YOpzTvWOkHtySeeNwdpnH5",
    "TrpErDiAZ9oc8nDuHdJSqD3OS9obqzirWPQHsJJHZHDGsXzq",
    "T/1CqTSAfJMKpjT+TvtAoXGJetIbp33/TrQHiTSca9pPtnGr",
    "U/8HtDCdKN8K8mbuS/9JoCOLJrk8uzT9Uu9U5DCYbclPonXy",
    "/jMHpzSaKNwapn3nEbpDoTyPZtcKqDT+U7pVoTyMZ8YdoXHm",
    "WPRT5DCbKMUKvHDuSOgHoSXOfHDGvtciXvJGtjaLcp4DtzTv",
    "WOpSrSLOZNZPgWDuXPcHkz6cY8AHvWSrWe8HrjSbKNIao2Hu",
    "UbpRqySdKNkAp3HxE5BjoTyPZtcKoTTvWLpBqz+NfNoAvHrq",
    "UfNTB/idJJMNp3P4Hf9T5DCbfMEKoTT7T/VFqJJGZdYc8i6r",
    "TftAoXG9fNYOvzTcUuhMtzmBeJMApzTvWPhSoxGGfd8DsX3/",
    "RLRItjbAfdhB",
])

NOTICE = {"zh": _ZH, "en": _EN, "fr": _FR}

TIP = {
    "zh": ("如果您使用的不是中文、英文或法文，本工具恐怕难以直接识别。在工具适配您的语言之前，"
           "您可以先用受支持的语言创建存档，再在存档内更改语言——这基本不会影响您的游玩，"
           "但初始语言会决定日志导出的语言，也会影响工具的识别效果。如果您的语言尚未适配，"
           "欢迎发邮件至 debug@hullcity.org.uk 反馈，最好附上您的存档原始文件，这能帮助我们更好地完善工具！"),
    "en": ("If your game language is not Chinese, English or French, this tool may not recognise "
           "your log directly. Before your language is supported, you can create the save in a "
           "supported language and then switch the language inside the save — this will barely "
           "affect your gameplay, but the initial language determines the language of the exported "
           "log and affects how well the tool recognises it. If your language is not supported yet, "
           "please write to debug@hullcity.org.uk — ideally with your original save file — so we can "
           "improve the tool!"),
    "fr": ("Si votre langue de jeu n'est pas le chinois, l'anglais ou le français, cet outil risque "
           "de ne pas reconnaître directement votre journal. Avant que votre langue ne soit prise en "
           "charge, vous pouvez créer la sauvegarde dans une langue supportée puis changer la langue "
           "dans la sauvegarde — cela n'affectera presque pas votre partie, mais la langue initiale "
           "détermine la langue du journal exporté et la qualité de la reconnaissance. Si votre langue "
           "n'est pas encore prise en charge, écrivez-nous à debug@hullcity.org.uk (idéalement avec "
           "votre fichier de sauvegarde d'origine) pour nous aider à améliorer l'outil !"),
}
