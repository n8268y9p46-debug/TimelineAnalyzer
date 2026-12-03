"""QuickJS-ng recognition rules shared by the Windows and Android apps."""

import ctypes
import json
import os
from pathlib import Path
import sys


MAX_SOURCE = 128 * 1024
EXAMPLE = """function recognize(text, context) {
    if (text.startsWith("自定义：")) return {category: "自定义事件"};
    return null;
}"""
HELP = ("仅处理内置规则未识别的事件。recognize(text, context) 接收不带日期前缀的原文，"
        "context 含 year、month、day、language。返回 null 跳过，返回 {category: '…'} 添加分类，"
        "返回字符串则用内置规则重新匹配。分类保留原文，只有重新匹配内置规则才会更新国家统计。清空并保存可停用脚本。")
NOTICE_INTRO = ("本应用包含第三方开源组件 QuickJS-ng 0.18.0，用于执行用户编写的 JavaScript 识别脚本。"
                "QuickJS-ng 按 MIT 许可分发，随附的 Unicode 数据适用 Unicode License V3。"
                "以下为上游版权与许可原文。用户编写的脚本保留其作者自行选择的许可。")

_UI = {
    "JavaScript 识别脚本": ("JavaScript recognition script", "Script de reconnaissance JavaScript"),
    "试运行原文": ("Sample event text", "Texte d’événement pour le test"),
    "试运行": ("Test script", "Tester le script"),
    "填入示例": ("Insert example", "Insérer l’exemple"),
    "用示例替换编辑器中的内容？": ("Replace the editor contents with the example ?", "Remplacer le contenu par l’exemple ?"),
    "保存": ("Save", "Enregistrer"),
    "取消": ("Cancel", "Annuler"),
    "退出": ("Exit", "Quitter"),
    "清理并退出": ("Clear and exit", "Effacer et quitter"),
    "保留并退出": ("Keep and exit", "Conserver et quitter"),
    "已恢复上次分析": ("Last report restored", "Dernière analyse restaurée"),
    "正在处理，请稍候。": ("Processing. Please wait.", "Traitement en cours. Veuillez patienter."),
    "清理缓存后，下次打开需要重新分析才能查看结果和原文。":
        ("Clearing the cache removes saved reports and event text. Analyze the log again to view them.",
         "Effacer le cache supprime les analyses et le texte des événements. Analysez à nouveau le journal pour les consulter."),
    "无法完整清理缓存": ("Could not clear the entire cache", "Impossible de vider entièrement le cache"),
    "第三方许可": ("Third-party licenses", "Licences tierces"),
    HELP: (
        "Receives only unmatched events. recognize(text, context) gets text without the date prefix and "
        "context.year, month, day, and language. Return null to skip, {category: '…'} to group, or a string "
        "to retry the built-in rules. Only a match with a built-in rule updates state statistics. Clear and save to disable.",
        "Traite les événements non reconnus. recognize(text, context) reçoit le texte sans sa date et "
        "context.year, month, day et language. Renvoyez null pour ignorer, {category: '…'} pour classer "
        "ou du texte pour réessayer les règles intégrées. Seules ces règles modifient les statistiques des États. "
        "Videz l’éditeur puis enregistrez pour désactiver le script."),
}


def ui_strings(lang):
    return {key: value[0 if lang == "en" else 1] for key, value in _UI.items()} if lang in ("en", "fr") else {}


def ui_text(lang, value, default):
    if lang in ("en", "fr") and value in _UI:
        return _UI[value][0 if lang == "en" else 1]
    return default


class ScriptError(ValueError):
    pass


def license_text():
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return NOTICE_INTRO + "\n\n" + (base / "assets" / "QUICKJS-LICENSE.txt").read_text(encoding="utf-8")


def _library(directory):
    base = Path(directory or getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    name = "timeline_js.dll" if os.name == "nt" else "libtimeline_js.so"
    path = base / name
    if os.name == "nt" and directory is None and not getattr(sys, "frozen", False):
        path = base / "build" / "native" / "Release" / name
    try:
        api = ctypes.CDLL(str(path))
    except OSError as exc:
        raise ScriptError("QuickJS-ng could not be loaded.") from exc
    ptr = ctypes.c_void_p
    text = ctypes.c_char_p
    size = ctypes.c_size_t
    api.timeline_js_open.argtypes = [text, size, ctypes.POINTER(ptr)]
    api.timeline_js_open.restype = ptr
    api.timeline_js_call.argtypes = [ptr, text, size, text, size, ctypes.POINTER(ptr)]
    api.timeline_js_call.restype = ptr
    for name in ("timeline_js_free", "timeline_js_close"):
        function = getattr(api, name)
        function.argtypes = [ptr]
        function.restype = None
    return api


class Recognizer:
    def __init__(self, source, directory=None):
        encoded = source.encode("utf-8")
        if len(encoded) > MAX_SOURCE:
            raise ScriptError("JavaScript source exceeds 128 KiB.")
        self.api = _library(directory)
        error = ctypes.c_void_p()
        self.handle = self.api.timeline_js_open(encoded, len(encoded), ctypes.byref(error))
        if not self.handle:
            raise ScriptError(self._take(error.value) or "Could not start QuickJS-ng.")

    def _take(self, pointer):
        if pointer:
            try:
                return ctypes.string_at(pointer).decode("utf-8", errors="replace")
            finally:
                self.api.timeline_js_free(pointer)
        return ""

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.api.timeline_js_close(self.handle)

    def __call__(self, body, year, month, day, language):
        line = body.encode("utf-8")
        if len(line) > 256 * 1024:
            return None
        metadata = json.dumps(dict(year=year, month=month, day=day, language=language)).encode()
        error = ctypes.c_void_p()
        pointer = self.api.timeline_js_call(self.handle, line, len(line),
                                            metadata, len(metadata), ctypes.byref(error))
        if not pointer:
            raise ScriptError(self._take(error.value) or "JavaScript execution failed.")
        result = json.loads(self._take(pointer))
        if result is None:
            return None
        if isinstance(result, str) and result.strip() and "\n" not in result and "\r" not in result:
            return result
        if isinstance(result, dict) and result.keys() == {"category"}:
            category = result["category"]
            if isinstance(category, str) and 0 < len(category.strip()) <= 80 and category.isprintable():
                return {"category": category.strip()}
        raise ScriptError("Return null, one line of normalized text, or {category: '…'} (1–80 characters).")


def test(source, sample, directory=None):
    with Recognizer(source, directory) as recognize:
        return json.dumps(recognize(sample, 1, 1, 1, "zh"), ensure_ascii=False)
