"""Extract the shared desktop engine and text formatters for the Android build."""

import ast
import shutil
import sys
from pathlib import Path


def find(nodes, name):
    return next(node for node in nodes if getattr(node, "name", None) == name)


def source(directory, name):
    return (directory / name).read_text(encoding="utf-8-sig")


def before(text, marker):
    head, found, _ = text.partition(marker)
    if not found:
        raise ValueError(f"Desktop source marker missing: {marker}")
    return head


def between(text, first, last):
    _, found, tail = text.partition(first)
    if not found:
        raise ValueError(f"Desktop source marker missing: {first}")
    return first + before(tail, last)


def main(desktop, output):
    output.mkdir(parents=True, exist_ok=True)
    app = source(desktop, "app.py")
    nodes = ast.parse(app).body
    methods = find(nodes, "App").body
    core = before(app, "class App(tk.Tk):")
    core = "\n".join(line for line in core.splitlines()
                     if not line.startswith(("import tkinter", "from tkinter")))
    exporters = "\n\n".join("    " + ast.get_source_segment(app, find(methods, name))
                            for name in ("_timeline_text", "_export_table"))
    summary = ast.get_source_segment(app, find(methods, "summary"))
    summary = before(summary, '        self.txt.configure(state="normal")')
    summary = summary.replace("self.path_var.get()", "self.filename")
    (output / "app.py").write_text(
        core + "\n\nclass App:\n" + exporters + "\n\n    " + summary
        + '        return "\\n".join(lines)\n\n'
        + ast.get_source_segment(app, find(nodes, "entities_dur"))
        + "\n\nAnalysis.entities_dur = entities_dur\n\nimport core_patch\n",
        encoding="utf-8",
    )

    patch = source(desktop, "core_patch.py")
    detail = ast.get_source_segment(patch, find(ast.parse(patch).body, "_detail"))
    detail = ("def _detail(self, name):\n"
              + between(detail, "    e = self.an.ents.get(name)", "    w = tk.Toplevel")
              + between(detail, "    lines = [", '    t.insert("end"')
              + '    return "\\n".join(lines)\n')
    start = before(patch, "def _detail(")
    start = "\n".join(line for line in start.splitlines()
                      if not line.startswith(("import tkinter", "from tkinter")))
    (output / "core_patch.py").write_text(
        start + "\n\n" + detail + "\n" + between(patch, "_orig_rest_rows =", "app.App.detail")
        + "app.App.detail = _detail\n", encoding="utf-8",
    )
    fast = source(desktop, "app_fast.py")
    engine = between(fast, "_STRIP =", "def _config_path(")
    decoder = 'encoding="utf-8-sig", errors="replace"'
    if engine.count(decoder) != 1:
        raise ValueError("Desktop fast parser's log decoder changed")
    (output / "fast_engine.py").write_text(
        "import itertools\nimport app\n\n"
        + engine.replace(decoder, 'encoding="utf-8-sig", errors="strict"'), encoding="utf-8",
    )
    for name in ("export_guard.py", "filename_tools.py", "i18n.py", "langpacks.py", "notice.py", "startup.py",
                 "analysis_cache.py", "script_rules.py"):
        shutil.copyfile(desktop / name, output / name)

    # Extract headless BannerlordAnalysis core (strip tkinter UI panel)
    if (desktop / "bannerlord_mode.py").is_file():
        bl = source(desktop, "bannerlord_mode.py")
        bl_core = before(bl, "class BannerlordPanel(")
        bl_core = "\n".join(
            line for line in bl_core.splitlines()
            if not line.startswith(("import tkinter", "from tkinter"))
        )
        (output / "bannerlord_mode.py").write_text(bl_core + "\n", encoding="utf-8")

    # Extract cross-platform OpenAI-compatible AI API client (strip desktop tkinter dialog)
    if (desktop / "ai_api_client.py").is_file():
        ai_src = source(desktop, "ai_api_client.py")
        ai_core = before(ai_src, "def open_ai_api_dialog(")
        (output / "ai_api_client.py").write_text(ai_core + "\n", encoding="utf-8")

    (output / "assets").mkdir(exist_ok=True)
    shutil.copyfile(desktop / "assets" / "QUICKJS-LICENSE.txt", output / "assets" / "QUICKJS-LICENSE.txt")


if __name__ == "__main__":
    main(*(Path(value) for value in sys.argv[1:]))
