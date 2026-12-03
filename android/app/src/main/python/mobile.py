"""Android bridge. All calls run on one worker thread."""

from contextlib import nullcontext
import csv
import json
from pathlib import Path

import app
import bannerlord_mode
import export_guard
import fast_engine  # installs the desktop fast parser
import i18n
import notice
import startup
from analysis_cache import Cache
import script_rules


UNKNOWN = "未识别"
TRANSLATION_NOTICE = "AI 翻译，如有不准请您反馈；如因翻译问题导致冒犯，绝非作者本意，提前向您致歉。"


class Presentation(app.App):
    def __init__(self, analysis, filename, lang):
        self.an = analysis
        self.filename = filename
        self.lang = lang

    def tr(self, value):
        translated = i18n.get(self.lang, value)
        return (translated.replace("双击任意行", "轻触任意行")
                .replace("双击可看年表", "轻触可看年表")
                .replace("double-click", "tap").replace("double-cliquez", "touchez la ligne"))


def _json(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def info(lang):
    disclaimer = notice.NOTICE.get(lang, notice.NOTICE["zh"])
    if lang != "zh":
        disclaimer += "\n\n" + TRANSLATION_NOTICE + "\n" + i18n.get(lang, TRANSLATION_NOTICE)
    translations = dict((key, i18n.get(lang, key)) for key in i18n._TR)
    translations.update(script_rules.ui_strings(lang))
    if lang != "zh":
        translations.update({
            "轻触行查看该国存亡年表": "Tap a row to see the timeline" if lang == "en" else "Touchez une ligne pour voir la chronologie",
            "轻触某行 → 查看该条事件的原文": "Tap a row to read its source" if lang == "en" else "Touchez une ligne pour voir le texte original",
            "轻触任意类别 → 查看该类别下的全部事件原文": "Tap a category to read its events" if lang == "en" else "Touchez une catégorie pour lire ses événements",
            "取消": "Cancel" if lang == "en" else "Annuler",
            "正在读取文件…": "Reading file…" if lang == "en" else "Lecture du fichier…",
            "上一页": "Previous" if lang == "en" else "Précédente",
            "下一页": "Next" if lang == "en" else "Suivante",
            "自检通过": "Self-check passed" if lang == "en" else "Autocontrôle réussi",
            "请选择 HistoryEvents 日志（.txt）。": "Choose a HistoryEvents log (.txt)." if lang == "en" else "Sélectionnez un journal HistoryEvents (.txt).",
            "文件内容不是纯文本日志。请重新选择游戏导出的 HistoryEvents.txt 文件。": "This file is not a plain-text log. Choose the HistoryEvents.txt file exported by the game." if lang == "en" else "Ce fichier n’est pas un journal en texte brut. Sélectionnez le fichier HistoryEvents.txt exporté par le jeu.",
            "无法按 UTF-8 读取这个日志。请将 TXT 文件另存为 UTF-8 后重试。": "This log could not be read as UTF-8. Save the TXT file as UTF-8 and try again." if lang == "en" else "Ce journal ne peut pas être lu en UTF-8. Enregistrez le fichier TXT en UTF-8, puis réessayez.",
        })
    return _json({
        "tr": translations, "warning": startup.txt(lang), "warningLabel": startup.label(lang),
        "checks": startup.check(app),
        "headers": [app.COLS_ENT, app.COLS_REST, app.COLS_DEAD, app.COLS_CAT],
        "notice": disclaimer + "\n\n" + app.APP_TITLE,
        "help": notice.TIP.get(lang, notice.TIP["zh"]),
        "scriptHelp": script_rules.HELP, "scriptExample": script_rules.EXAMPLE,
    })


analysis = None
bl_analysis = None
filename = ""
cache = None
js_directory = None


def _is_bannerlord_prefix(prefix):
    try:
        text = prefix.decode("utf-8-sig", errors="ignore")
    except Exception:
        return False
    for raw in text.splitlines()[:8]:
        s = raw.strip()
        if not s:
            continue
        return s.startswith("#!BLCHRONICLE")
    return False


def _bl_category_lines(an):
    groups = {}
    for ev in an.events:
        cat = ev.get("cat") or ""
        lbl = bannerlord_mode.EVENT_CAT_LABELS.get(cat, cat)
        txt = ev.get("text") or f"{ev.get('a', '')} {lbl} {ev.get('b', '')} {ev.get('place', '')}".strip()
        groups.setdefault(lbl, []).append(f"[{ev.get('date', '')}] 【{lbl}】 {txt}")
    return groups


def configure(cache_directory, library_directory):
    global cache, analysis, filename, js_directory
    cache = Cache(cache_directory)
    js_directory = library_directory
    saved = cache.restore()
    if saved is not None:
        analysis, filename = saved


def script_action(source, sample):
    try:
        if not source.strip():
            return _json({"output": ""})
        if sample is None:
            with script_rules.Recognizer(source, js_directory):
                return _json({"output": ""})
        return _json({"output": script_rules.test(source, sample, js_directory)})
    except script_rules.ScriptError as exc:
        return _json({"error": str(exc)})


def third_party():
    return script_rules.license_text()


def run(path, name, source, callback):
    global analysis, bl_analysis, filename
    with open(path, "rb") as stream:
        prefix = stream.read(8192)
    if prefix.startswith((b"PK\x03\x04", b"PK\x05\x06", b"\xd0\xcf\x11\xe0")):
        return "binary"
    if prefix.startswith((b"\xff\xfe", b"\xfe\xff", b"\x00\x00\xfe\xff")):
        return "encoding"
    if b"\x00" in prefix:
        return "binary"
    if _is_bannerlord_prefix(prefix):
        bl = bannerlord_mode.BannerlordAnalysis()
        bl.load(path, progress=lambda n: callback.update(n))
        if analysis is not None:
            analysis.events.close()
            analysis = None
        bl_analysis, filename = bl, name
        return "ok"
    candidate = cache.new()
    try:
        engine = script_rules.Recognizer(source, js_directory) if source.strip() else nullcontext()
        with engine as recognize:
            if not candidate.run(path, lambda n: callback.update(n), lambda: callback.cancelled(),
                                 recognizer=recognize):
                candidate.events.close(delete=True)
                return "cancelled"
        candidate.events.save(candidate, name)
    except UnicodeDecodeError:
        candidate.events.close(delete=True)
        return "encoding"
    except BaseException:
        candidate.events.close(delete=True)
        raise
    if analysis is not None:
        analysis.events.close()
    bl_analysis = None
    analysis, filename = candidate, name
    return "ok"


def result(lang):
    if bl_analysis is not None:
        groups = _bl_category_lines(bl_analysis)
        cats = sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0]))
        total = len(bl_analysis.events)
        cat_rows = [
            [lbl, len(ls), "%.2f%%" % (100 * len(ls) / max(1, total)), ls[0] if ls else "", lbl]
            for lbl, ls in cats
        ]
        return _json({
            "game": "bannerlord",
            "summary": bl_analysis.build_summary_report(),
            "name": filename,
            "tabs": ["战史总览", "王国势力", "战争账本", "英雄英烈录", "事件分类", "未识别原文"],
            "headers": [
                list(bannerlord_mode.COLS_BL_KINGDOM),
                list(bannerlord_mode.COLS_BL_WAR),
                list(bannerlord_mode.COLS_BL_FALLEN),
                list(app.COLS_CAT),
            ],
            "tables": [
                bl_analysis.kingdom_rows,
                bl_analysis.war_rows,
                bl_analysis.fallen_rows,
                cat_rows,
            ],
            "total": total,
            "unknown": bl_analysis.bad_lines,
        })
    if analysis is None:
        return _json({})
    model = Presentation(analysis, filename, lang)
    analysis.ui_lang = lang
    cats = [(cat, n) for cat, n in analysis.cat_count.items() if cat != UNKNOWN]
    cats.sort(key=lambda pair: -pair[1])
    if analysis.unknown:
        cats.append((UNKNOWN, analysis.unknown))
    return _json({
        "summary": model.summary(),
        "name": filename,
        "headers": [app.COLS_ENT, app.COLS_REST, app.COLS_DEAD, app.COLS_CAT],
        "tables": [
            analysis.entity_rows(), analysis.restoration_rows(), analysis.death_rows(),
            [[model.tr(cat), n, "%.2f%%" % (100 * n / max(1, analysis.total)),
              analysis.samples.get(cat, ""), cat] for cat, n in cats],
        ],
        "total": analysis.total,
        "unknown": analysis.unknown,
    })


def repair():
    if bl_analysis is not None:
        return _json({})
    stats = analysis.repair_unmatched()
    analysis.events.save(analysis, filename)
    return _json(stats)


def entity_detail(lang, name):
    if bl_analysis is not None:
        tl = bl_analysis.get_kingdom_timeline(name) or bl_analysis.get_settlement_timeline(name)
        return f"{name}\n\n" + ("\n".join(tl) if tl else "（暂无关联的详细编年史记录）")
    return Presentation(analysis, filename, lang).detail(name) or ""


def lines(category, query, offset, limit):
    if bl_analysis is not None:
        rows = _bl_category_lines(bl_analysis).get(category, [])
        if query:
            rows = [r for r in rows if query in r]
        return _json({"total": len(rows), "lines": rows[offset:offset + limit]})
    count, rows = analysis.events.page(category, query, offset, limit)
    return _json({"total": count, "lines": rows})


def export_csv(path, lang, level, kind):
    if bl_analysis is not None:
        mapping = {
            "entities": (bannerlord_mode.COLS_BL_KINGDOM, bl_analysis.kingdom_rows),
            "restores": (bannerlord_mode.COLS_BL_WAR, bl_analysis.war_rows),
            "deaths": (bannerlord_mode.COLS_BL_FALLEN, bl_analysis.fallen_rows),
        }
        if kind == "categories":
            header = app.COLS_CAT
            rows = [row[:4] for row in json.loads(result(lang))["tables"][3]]
        else:
            header, rows = mapping.get(kind, mapping["entities"])
        safe_rows = [[export_guard._safe(cell) for cell in row] for row in rows]
        with open(path, "w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(list(header))
            writer.writerows(safe_rows)
        return len(safe_rows)
    model = Presentation(analysis, filename, lang)
    model.rows_ent = analysis.entity_rows()
    if kind == "entities":
        header, rows = model._export_table(level)
    elif kind == "categories":
        header = app.COLS_CAT
        rows = [row[:4] for row in json.loads(result(lang))["tables"][3]]
    else:
        header, factory = {
            "restores": (app.COLS_REST, analysis.restoration_rows),
            "deaths": (app.COLS_DEAD, analysis.death_rows),
        }[kind]
        rows = factory()
    if kind != "entities":
        rows = [[export_guard._safe(cell) for cell in row] for row in rows]
    with open(path, "w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow([model.tr(title) for title in header])
        writer.writerows(rows)
    return len(rows)


def export_lines(path, category, query):
    count = 0
    src_lines = _bl_category_lines(bl_analysis).get(category, []) if bl_analysis is not None else analysis.events.get(category, [])
    with open(path, "w", encoding="utf-8-sig", newline="\n") as stream:
        for line in src_lines:
            if query in line:
                stream.write(line + "\n")
                count += 1
    return count


def close():
    global analysis, bl_analysis
    bl_analysis = None
    if analysis is not None:
        analysis.events.close()
        analysis = None


def has_reports():
    return cache.has_reports()


def exit_cleanup(remove_reports):
    close()
    cache.cleanup(remove_reports)
