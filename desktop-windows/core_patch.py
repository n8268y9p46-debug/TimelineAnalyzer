# -*- coding: utf-8 -*-
"""统一补丁：app.py 与 app_fast.py 共用，保证两个入口口径一致。"""
import app
import tkinter as tk
from tkinter import ttk

app.APP_TITLE = "Timeline Analyzer V1.0"


# ====================================================================
# 残缺行修复（游戏偶尔把国名写成「王国」「State0」这类占位词）
# ====================================================================
PLACE = r"(?:王国|帝国|联邦|共和国|神权国|联盟|State\d+|Unknown)"

P_DIE_VICTIM = app.re.compile("^(" + app.ENT + ")被" + PLACE + "灭亡$")
P_DIE_KILLER = app.re.compile("^" + PLACE + "被(" + app.ENT + ")灭亡$")
P_ALLI_A = app.re.compile("^(" + app.ENT + ")与" + PLACE + "结成联盟$")
P_ALLI_B = app.re.compile("^" + PLACE + "与(" + app.ENT + ")结成联盟$")
P_UNION_A = app.re.compile(r"^([\u4e00-\u9fff·]+-[\u4e00-\u9fff·]*联盟)被(" + app.ENT + r")解散$")
P_UNION_B = app.re.compile(r"^([\u4e00-\u9fff·]+-[\u4e00-\u9fff·]*联盟)被" + PLACE + r"解散$")
# 占领者/宗主被写成占位词（王国、State0…），而受害者/家族名是「裸名」
P_BARE_DIE = app.re.compile("^(" + app.BASE + ")被" + PLACE + r"(占领|灭亡|吞并|攻陷|征服)$")
P_FAM_SWEAR = app.re.compile(
    "^(" + app.FAM + r")家族放弃抵抗向" + PLACE + r"宣誓效忠，影响力下降(\d+)%$")

# 英/法日志里被截断的占位词（"Kingdom of" / "Royaume de" 后面没有名字）
POL_EN_RE = (r"(?:Grand Duchy|Tribal Alliance|Duchy|Empire|Kingdom|Federation|"
             r"Republic|Theocracy|Alliance|Union|Khanate|Caliphate|Commonwealth)")
POL_FR_RE = (r"(?:Grand-Duché|Alliance Tribale|Duché|Empire|Royaume|Fédération|"
             r"République|Théocratie|Alliance|Union|Khanat|Califat|Commonwealth)")
P_EN_CITY = app.re.compile(r"^(.+?) was conquered by " + POL_EN_RE + r" of$")
P_EN_DIE = app.re.compile(r"^(" + app.langpacks.ENT_EN + r") was destroyed by " + POL_EN_RE + r" of$")
P_EN_ALLY = app.re.compile(r"^(" + app.langpacks.ENT_EN + r") formed an alliance with " + POL_EN_RE + r" of$")
P_FR_CITY = app.re.compile(r"^(.+?) a été conquis par " + POL_FR_RE + r" d[eu]$")
P_FR_DIE = app.re.compile(r"^(" + app.langpacks.ENT_FR + r") a été détruit par " + POL_FR_RE + r" d[eu]$")
P_FR_ALLY = app.re.compile(r"^(" + app.langpacks.ENT_FR + r") a formé une alliance avec " + POL_FR_RE + r" d[eu]$")

P_FOUND_FUZZY = app.re.compile(
    "^(" + app.ENT + r")\s*成立于\s*公元\s*(\d+)\s*年\s*[-－—–]\s*(\d+)\s*[-－—–]\s*(\d+)\s*[。.]?$")
P_REST_FUZZY = app.re.compile(
    "^(" + app.ENT + r")\s*于?\s*公元\s*(\d+)\s*年\s*[-－—–]\s*(\d+)\s*[-－—–]\s*(\d+)\s*复国\s*[。.]?$")

P_FAM = app.re.compile(r"^([\u4e00-\u9fff·]{2,9})家族被" + PLACE + r"剥夺全部封地，沦为无地贵族$")

_orig_init = app.Analysis.__init__


def _init(self):
    _orig_init(self)
    self.partial = {}     # 宗主/灭亡者已知、另一方残缺的记录：实体 -> [(year, raw)]
    self.inferred = {}    # 按「基础国名 + 年代」推断归类的记录：实体 -> [(year, raw, 依据)]
    self.repaired = set()  # 已修复的原文行


def repair_unmatched(self):
    """重新检查「未识别」里的残缺句：只要有一侧能识别，就把该侧的状态补上。"""
    key = "未识别"
    lines = self.events.get(key, [])
    if not lines:
        return {}
    stats = {}
    kept = []
    for raw in lines:
        m = app.re.match(r"^(\d+)年 (\d+)\.(\d+) (.*)$", raw)
        if not m:
            kept.append(raw)
            continue
        y, mo, da, body = int(m.group(1)), int(m.group(2)), int(m.group(3)), m.group(4)
        cat = self._repair_one(y, mo, da, body, raw)
        if cat:
            stats[cat] = stats.get(cat, 0) + 1
            self.events.setdefault(cat, []).append(raw)
        else:
            kept.append(raw)

    repaired_n = len(lines) - len(kept)
    self.events[key] = kept
    self.cat_count[key] = len(kept)
    # 概览页的「已归类 / 未识别 / 百分比」都读 self.unknown，必须一起同步扣减
    self.unknown = max(0, self.unknown - repaired_n) if hasattr(self, "unknown") else len(kept)
    for c, n in stats.items():
        self.cat_count[c] = self.cat_count.get(c, 0) + n
    # 清掉派生缓存，避免用到修复前的旧值
    for a in ("_suz", "_ten", "_ups"):
        if hasattr(self, a):
            delattr(self, a)
    return stats


def _alive_at(self, e, y):
    try:
        L = self.lifecycle(e)
    except Exception:
        return False
    return any(c["start"] <= y <= c["end"] for c in L["cycles"])


def _resolve_bare(self, name, y):
    """裸名（没有政体后缀/序号）→ 去实体表按基础国名找，按年代挑最合理的那个。"""
    cands = [e for e in self.ents.values() if e.base == name]
    if not cands:
        return None
    alive = [e for e in cands if self._alive_at(e, y)]
    if alive:
        if len(alive) == 1:
            return alive[0]
        # 多个都在存续：取当前周期开始得最晚的（最近一次建国）
        def _cur(e):
            L = self.lifecycle(e)
            cur = [c for c in L["cycles"] if c["start"] <= y <= c["end"]]
            return cur[-1]["start"] if cur else -1
        return max(alive, key=_cur)
    # 都不在存续：取离该年最近的
    def _dist(e):
        L = self.lifecycle(e)
        return min(min(abs(y - c["start"]), abs(y - c["end"])) for c in L["cycles"]) if L["cycles"] else 10 ** 9
    return min(cands, key=_dist)


def _repair_one(self, y, mo, da, body, raw):
    # —— 句式边缘：空格/破折号不规范（成立于 与 公元 之间少空格等）——
    m = P_FOUND_FUZZY.match(body)
    if m:
        e = self.ent(m.group(1))
        _record_founding(e, (y, mo, da), raw)
        e.touch(y)
        self.repaired.add(raw)
        return "建国·正式成立"

    m = P_REST_FUZZY.match(body)
    if m:
        e = self.ent(m.group(1))
        e.restores.append((y, mo, da, "国家", "正式宣告"))
        self.raw_by_key[("rest", e.name, y, mo, da)] = raw
        e.touch(y)
        self.repaired.add(raw)
        return "复国·正式宣告"

    # —— 英/法：占位词被截断（Kingdom of / Royaume de 后面没名字）——
    m = P_EN_DIE.match(body) or P_FR_DIE.match(body)
    if m:
        e = self._resolve_bare(m.group(1), y)   # 先按国名找实体
        if e is None:
            e = None
        if e is not None:
            e.deaths.append((y, mo, da, "【原文残缺】"))
            if not e.killer:
                e.killer = "【原文残缺】"
            e.touch(y)
            self.raw_by_key[("die", e.name, y, mo, da)] = raw
            self.inferred.setdefault(e.name, []).append((y, raw, "占位词截断"))
            self.repaired.add(raw)
            return "灭亡"
        ent_ = self.ents.get(m.group(1))
        if ent_ is not None:
            ent_.deaths.append((y, mo, da, "【原文残缺】"))
            if not ent_.killer:
                ent_.killer = "【原文残缺】"
            ent_.touch(y)
            self.raw_by_key[("die", m.group(1), y, mo, da)] = raw
            self.repaired.add(raw)
            return "灭亡"

    m = P_EN_CITY.match(body) or P_FR_CITY.match(body)
    if m:
        self.repaired.add(raw)
        return "城市沦陷"

    m = P_EN_ALLY.match(body) or P_FR_ALLY.match(body)
    if m:
        nm = m.group(1)
        if self.ents.get(nm) is not None:
            self.ents[nm].touch(y)
        self.repaired.add(raw)
        return "结成联盟"

    m = P_BARE_DIE.match(body)
    if m:
        e = self._resolve_bare(m.group(1), y)
        if e is not None:
            e.deaths.append((y, mo, da, "【原文残缺】"))
            if not e.killer:
                e.killer = "【原文残缺】"
            e.touch(y)
            self.raw_by_key[("die", e.name, y, mo, da)] = raw
            self.inferred.setdefault(e.name, []).append(
                (y, raw, "按基础国名「%s」匹配" % m.group(1)))
            self.repaired.add(raw)
            return "灭亡"
        if m.group(2) == "占领":
            # 裸名不在实体表里：只能按「城市沦陷」归类，双方都不可归属
            self.repaired.add(raw)
            return "城市沦陷"
        # 其余动词（灭亡/吞并…）交给后面的规则继续匹配

    m = P_FAM_SWEAR.match(body)
    if m:
        self.repaired.add(raw)
        return "家族投降"

    m = P_DIE_VICTIM.match(body)
    if m:
        v = m.group(1)
        e = self.ent(v)
        e.deaths.append((y, mo, da, "【原文残缺】"))
        if not e.killer:
            e.killer = "【原文残缺】"
        e.touch(y)
        self.raw_by_key[("die", v, y, mo, da)] = raw
        self.repaired.add(raw)
        return "灭亡"

    m = P_DIE_KILLER.match(body)
    if m:
        k = m.group(1)
        self.ent(k).touch(y)
        self.partial.setdefault(k, []).append((y, raw))
        self.repaired.add(raw)
        return "残缺记录"

    m = P_ALLI_A.match(body) or P_ALLI_B.match(body)
    if m:
        self.ent(m.group(1)).touch(y)
        self.repaired.add(raw)
        return "结成联盟"

    m = P_UNION_A.match(body)
    if m:
        self.ent(m.group(2)).touch(y)
        self.repaired.add(raw)
        return "邦联解散"

    if P_UNION_B.match(body) or P_FAM.match(body):
        self.repaired.add(raw)
        return "残缺记录"
    return None


# --------------------------------------------------------------------
# 二次建国 = 一次「重建」
# Keep founding dates and source lines so repairs can be folded back into the
# timeline even when their dates precede events parsed on the first pass.
_orig_apply = app.Analysis._apply


def _record_founding(entity, date, raw):
    if not entity.type:
        return
    entity.foundings.append((date, raw))
    year = date[0]
    entity.found = year if entity.found is None else min(entity.found, year)


def _apply2(self, cat, g, y, mo, da, body):
    if not cat.startswith("建国") or not g or cat == "建国·家族夺权":
        return _orig_apply(self, cat, g, y, mo, da, body)
    target = g[0] if cat == "建国·正式成立" else next((x for x in reversed(g) if x), "")
    entity = self.ent(target)
    earlier = entity.found
    _orig_apply(self, cat, g, y, mo, da, body)
    entity.found = earlier
    _record_founding(entity, (y, mo, da), "%d年 %d.%d %s" % (y, mo, da, body))


def _lifecycle(self, entity):
    # Same-day events have no reliable intra-day order. Do not use a death
    # on that date as evidence of a preceding extinction.
    founding = getattr(entity, "foundings", ())
    events = [(date, "B", raw) for date, raw in founding]
    if not founding and entity.found is not None:
        events.append(((entity.found, 0, 0), "B", ""))
    events.extend(((y, m, d), "R", "") for y, m, d, _, _ in entity.restores)
    events.extend(((y, m, d), "D", "") for y, m, d, _ in entity.deaths)
    events.sort(key=lambda event: (event[0], event[1] == "D"))

    cycles, rebuilds = [], []
    open_start = previous_death = None
    for date, kind, raw in events:
        year = date[0]
        if kind == "D":
            if open_start is None:
                if previous_death is not None and not app.death_precedes(previous_death, date):
                    continue
                start = previous_death[0] if previous_death else min(entity.first or year, year)
                cycles.append(dict(start=start, end=year, inferred=True,
                                   previous_death=previous_death, evidence=date))
            else:
                cycles.append(dict(start=open_start, end=year, inferred=False))
            open_start = None
            previous_death = date
        elif kind == "B":
            if open_start is not None:
                continue
            if previous_death and not app.death_precedes(previous_death, date):
                continue
            if previous_death:
                rebuilds.append((date, previous_death, raw))
            open_start = year
        else:
            if open_start is not None:
                cycles.append(dict(start=open_start, end=year, inferred=False))
            open_start = year

    if open_start is not None:
        cycles.append(dict(start=open_start, end=max(open_start, self.max_year), inferred=False))
    if not cycles and entity.first is not None:
        cycles.append(dict(start=entity.first, end=max(entity.first, self.max_year), inferred=True))

    gaps = [(a["end"], b["start"], b["start"] - a["end"])
            for a, b in zip(cycles, cycles[1:])
            if not b["inferred"] and b["start"] > a["end"]]
    durations = [c["end"] - c["start"] for c in cycles]
    start = cycles[0]["start"] if cycles else (entity.found or entity.first or 0)
    inferred_restores = sum(c.get("previous_death") is not None for c in cycles)
    return dict(start=start, end=cycles[-1]["end"] if cycles else start,
                alive=open_start is not None or not events, cycles=cycles, gaps=gaps,
                dur=sum(durations), dur_max=max(durations, default=0),
                gap_total=sum(g[2] for g in gaps), n_cycles=len(cycles),
                n_inferred=sum(c["inferred"] for c in cycles),
                deaths=len(entity.deaths),
                restores=len(entity.restores) + len(rebuilds) + inferred_restores,
                last_death=previous_death[0] if previous_death else None,
                rebuilds=rebuilds)


app.Analysis.lifecycle = _lifecycle

app.Analysis._apply = _apply2

app.Analysis.repair_unmatched = repair_unmatched
app.Analysis._repair_one = _repair_one
app.Analysis._resolve_bare = _resolve_bare
app.Analysis._alive_at = _alive_at
app.Analysis.__init__ = _init


app.COLS_ENT = ("实体全名", "基础国名", "序号", "政体", "起始年", "终止年",
                "周期数", "单次最长", "总存续", "断档总年", "复国次", "灭亡次",
                "被傀儡次", "傀儡他国次", "同时傀儡最多", "状态", "末代灭亡者",
                "宗主国", "倒挂")


def _entity_rows(self):
    cnt, peak = self.suzerain_stats()
    rows = []
    for name, e in self.ents.items():
        L = self.lifecycle(e)
        rows.append([
            name, e.base, e.ordcn or "—", e.type,
            L["start"], L["end"], L["n_cycles"], L["dur_max"], L["dur"], L["gap_total"],
            L["restores"], L["deaths"], len(e.puppet),
            cnt.get(name, 0), peak.get(name, 0),
            "存续至记载末" if L["alive"] else "已灭亡",
            "—" if L["alive"] else (e.killer or "—"),
            e.puppet[0][1] if e.puppet else "无",
            "倒挂" if self.is_upside(name) else "",
        ])
    rows.sort(key=lambda r: (-r[8], r[0]))
    return rows


app.Analysis.entity_rows = _entity_rows

_orig_export_table = app.App._export_table


def _export_table(self, level):
    if level != 0:
        return _orig_export_table(self, level)
    idx = [0, 1, 2, 3, 4, 5, 6, 7, 8, 15]
    head = [app.COLS_ENT[i] for i in idx]
    return head, [[r[i] for i in idx] for r in self.rows_ent]


app.App._export_table = _export_table


def _detail(self, _evt=None):
    sel = self.tv_ent.selection()
    if not sel:
        return
    name = self.tv_ent.item(sel[0], "values")[0]
    e = self.an.ents.get(name)
    if not e:
        return
    L = self.an.lifecycle(e)
    t_ = self.tr
    cnt, peak = self.an.suzerain_stats()
    w = tk.Toplevel(self)
    w.title(t_("存亡年表 · ") + name)
    w.geometry("760x540")
    t = tk.Text(w, wrap="none", font=("Consolas", 10), padx=8, pady=8)
    sb = ttk.Scrollbar(w, command=t.yview)
    t.configure(yscrollcommand=sb.set)
    t.pack(side="left", fill="both", expand=True)
    sb.pack(side="right", fill="y")
    lines = [
        t_("实体全名") + " : " + name,
        t_("基础国名") + " : %s    %s : %s    %s : %s" % (
            e.base, t_("世代序号"), e.ordcn or "—", t_("政体"), e.type or "—"),
        t_("起始年") + " : %d    " % L["start"]
        + t_("终止年") + " : %d   %s" % (
            L["end"], t_("存续至记载末") if L["alive"] else t_("已灭亡")),
        t_("周期数") + " : %d    " % L["n_cycles"]
        + t_("单次最长") + " : %d    " % L["dur_max"]
        + t_("总存续") + " : %d    " % L["dur"]
        + t_("断档总年") + " : %d" % L["gap_total"],
        t_("复国次数") + " : %d    " % L["restores"]
        + t_("灭亡次数") + " : %d    " % L["deaths"]
        + t_("被傀儡次数") + " : %d" % len(e.puppet),
        t_("傀儡他国") + " : %d " % cnt.get(name, 0) + t_("次，最多同时 %d 个") % peak.get(name, 0),
        t_("末代灭亡") + " : %s" % (("—" if L["alive"] else (e.killer or "—"))),
        t_("傀儡宗主") + " : %s" % (e.puppet[0][1] if e.puppet else t_("无")),
        t_("倒挂标记") + " : %s" % (t_("是") + " (" + t_("倒挂") + ")" if self.an.is_upside(name) else t_("否")),
        "",
        "—— " + t_("周期与断档") + " ——",
    ]
    _prev = None
    for _i, _c in enumerate(L["cycles"], 1):
        if _prev is not None and not _c["inferred"] and _c["start"] > _prev:
            lines.append("  " + t_("断档") + "  %d → %d   （%d）" % (
                _prev, _c["start"], _c["start"] - _prev))
        _tag = ("   ※ " + t_("无建国记载，按推测补记")) if _c["inferred"] else ""
        lines.append("  " + t_("周期") + " %d  %d → %d   （%d）%s" % (
            _i, _c["start"], _c["end"], _c["end"] - _c["start"], _tag))
        _prev = _c["end"]
    lines += [
        "",
        "—— " + t_("年表（按时间）") + " ——",
    ]
    evs = []
    for y, mo, da, k in e.deaths:
        evs.append((y, mo, da, t_("灭亡") + "   " + k))
    for y, mo, da, who, mode in [*e.restores, *[(*date, "", "重建") for date, _, _ in L["rebuilds"]]]:
        if mode == "重建":
            evs.append((y, mo, da, t_("重建") + "   " + t_("建国事件再次出现")))
        else:
            evs.append((y, mo, da, t_("复国") + "   %s (%s)" % (mode, who)))
    for i, (y, s) in enumerate(e.puppet):
        nxt_ind = next((x[0] for x in e.indep if x[0] >= y), None)
        nxt_pup = e.puppet[i + 1][0] if i + 1 < len(e.puppet) else None
        ends = [x for x in (nxt_ind, nxt_pup) if x is not None]
        if ends:
            end = min(ends)
            txt = t_("傀儡") + "   %s (%d → %d, %d)" % (s, y, end, end - y)
        else:
            txt = t_("傀儡") + "   %s (%d →)" % (s, y)
        evs.append((y, 0, 0, txt))
    for y, f in e.indep:
        evs.append((y, 0, 0, t_("独立") + "   " + f))
    if e.found is not None:
        evs.append((e.found, 0, 0, t_("建国")))
    for _y, _raw, _why in sorted(self.an.inferred.get(name, [])):
        evs.append((_y, 5, 0, t_("推断") + "   " + _why))
    for _y, _raw in sorted(self.an.partial.get(name, [])):
        evs.append((_y, 5, 0, t_("残缺") + "   " + t_("曾灭亡某国（原文国名缺失）")))
    evs.sort(key=lambda x: (x[0], x[1], x[2]))
    if not evs:
        lines.append(t_("（该实体仅有战争/外交提及，无存亡事件记载）"))
    for y, mo, da, txt in evs:
        lines.append("%5d  %2d-%2d  %s" % (y, mo, da, txt))
    t.insert("end", "\n".join(lines))
    t.configure(state="disabled")





_orig_rest_rows = app.Analysis.restoration_rows


def _T(self, s):
    """按当前界面语言取文案（界面没设置时退回中文）。"""
    try:
        import i18n
        return i18n.get(getattr(self, "ui_lang", "zh"), s)
    except Exception:
        return s


def _restoration_rows(self):
    rows = _orig_rest_rows(self)

    for name, entity in self.ents.items():
        lifecycle = self.lifecycle(entity)
        for date, previous, raw in lifecycle["rebuilds"]:
            rows.append([*date, name, entity.base, entity.type,
                         "%d年" % previous[0], date[0] - previous[0], "重建", "",
                         raw + "\n\n" + _T(self, "灭亡后有新的建国记载，按重建计入复国。")])
        for cycle in lifecycle["cycles"]:
            previous = cycle.get("previous_death")
            if previous is None:
                continue
            evidence = cycle["evidence"]
            raw = self.raw_by_key.get(("die", name, *evidence), "")
            detail = _T(self, "推断依据：该实体在 %d 年仍有灭亡记载 ——\n%s") % (evidence[0], raw)
            rows.append([previous[0], 0, 0, name, entity.base, entity.type,
                         "%d年" % previous[0], None, "推断", _T(self, "（无建国记载）"),
                         detail + "\n\n" + _T(self, "两次灭亡之间有存续迹象，具体复国日期无记载。")])
    rows.sort(key=lambda row: (*row[:3], row[3]))
    return rows


app.Analysis.restoration_rows = _restoration_rows

app.App.detail = _detail
