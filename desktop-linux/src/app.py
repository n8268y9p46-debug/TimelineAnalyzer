# -*- coding: utf-8 -*-
"""
模拟历史事件文件分析器 (SimHistoryAnalyzer)
把《HistoryEvents_*.txt》这类模拟器日志解析成：国家实体表 / 复国表 / 灭亡表 / 分类统计。
纯标准库 + tkinter，无第三方依赖。
"""
import os
import re
import sys
import csv
from itertools import islice
import threading
import traceback
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from tkinter import font as tkfont
from filename_tools import export_name, middle_ellipsis

try:
    import i18n
except Exception:          # 兜底：i18n.py 缺失时退化为纯中文
    i18n = None
try:
    import notice
except Exception:
    notice = None
try:
    import langpacks
except Exception:          # 兜底：语言包缺失时只解析中文
    langpacks = None

APP_TITLE = "模拟历史事件文件分析器 V1.0"
UI_FONT = os.environ.get("TIMELINE_UI_FONT", "Microsoft YaHei")
MONO_FONT = os.environ.get("TIMELINE_MONO_FONT", "Consolas")
APP_VER = "1.0"

# ---------------------------------------------------------------- 解析规则
ORD = r"第[一二三四五六七八九十百零〇]{1,4}"
TYPES = r"(?:帝国|王国|联邦|共和国|神权国|联盟)"
ENT = r"[\u4e00-\u9fff·]{2,12}?(?:" + ORD + r")?" + TYPES
BASE = r"[\u4e00-\u9fff·]{2,12}?"
PERSON = (r"(?:[\w\u00C0-\u024F\u0400-\u04FF·'’\-]{1,16}(?:\s[\w\u00C0-\u024F\u0400-\u04FF·'’\-]{1,16})?"
          r"|Leader\d+|Candidate\d+|Unknown)")
FAM = r"[\u4e00-\u9fff·]{2,9}"

RULES = []          # (keyword, category, compiled)
CATS = []           # 显示顺序


def rule(cat, kw, pat):
    RULES.append((kw, cat, re.compile(pat)))
    if cat not in CATS:
        CATS.append(cat)


def _c(*parts):
    return "".join(parts)


rule("复国·家族武装", "复国", "^(" + FAM + ")家族成功复国！恢复了(" + ENT + ")的统治，夺回(\\d+)个省份$")
rule("复国·独立战争", "复国", "^(" + FAM + ")家族通过独立战争复国，恢复(" + ENT + ")的统治$")
rule("复国·正式宣告", "复国", "^(" + ENT + ")于公元(\\d+)年-(\\d+)-(\\d+)复国$")
rule("建国·家族夺权", "建国", "^(" + FAM + ")家族成功建国(" + BASE + ")，推翻(" + BASE + ")，控制(\\d+)个省份，历时(\\d+)个月$")
rule("建国·叛乱推翻", "推翻战争", "^(" + ENT + ")爆发推翻战争，势力强大的(" + FAM + ")家族不甘屈居人下叛军成立(" + ENT + ")$")
rule("建国·叛乱推翻", "推翻战争", "^(" + ENT + ")爆发推翻战争，(" + FAM + ")家族不堪[\u4e00-\u9fff·]+家族的压迫而起兵叛军成立(" + ENT + ")$")
rule("建国·分离叛乱", "成立", "^(" + ENT + ")爆发分离主义叛乱，(?:边远地区的)?(" + FAM + ")家族(?:不再服从中央统治|因宗教分歧而要求独立|以文化差异为由寻求独立)叛军成立(" + ENT + ")$")
rule("建国·排挤独立", "独立建国", "^(" + FAM + ")家族因文化差异受到排挤，决意独立建国成立(" + ENT + ")$")
rule("建国·边境军阀", "边境军阀", "^边境军阀(" + FAM + ")家族拥兵自重，控制(\\d+)个省份不再听命中央成立(" + ENT + ")$")
rule("建国·正式成立", "成立于", "^(" + ENT + ")\\s+成立于\\s+公元(\\d+)年-(\\d+)-(\\d+)$")
rule("灭亡", "灭亡", "^(" + ENT + ")被(" + ENT + ")灭亡$")
rule("傀儡化", "傀儡国", "^(" + ENT + ")成为(" + ENT + ")的傀儡国$")
rule("独立", "成功独立", "^(" + ENT + ")成功独立，脱离了(" + ENT + ")的统治$")
rule("独立·势力成长", "决定脱离", "^(" + BASE + ")经过(\\d+)年的发展，已经有实力对抗(" + BASE + ")，决定脱离其控制$")
rule("独立·宣布", "宣布独立", "^(" + BASE + ")国运昌盛，不甘居于(" + BASE + ")之下，宣布独立$")
rule("独立·臣服中止", "不再愿意臣服", "^由于实力增长迅猛，(" + BASE + ")不再愿意臣服于(" + BASE + ")$")
rule("脱离傀儡", "脱离傀儡关系", "^趁([\u4e00-\u9fff·]+)战事不利之际，([\u4e00-\u9fff·]+)宣布脱离傀儡关系$")
rule("建国·趁机自立", "趁机自立", "^趁([\u4e00-\u9fff·]+)动荡之际，(" + FAM + ")家族趁机自立成立(" + ENT + ")$")
rule("建国·起兵自立", "起兵成立", "^(" + FAM + ")家族不堪([\u4e00-\u9fff·]+)的压迫而起兵成立(" + ENT + ")$")
rule("建国·势力膨胀", "势力膨胀", "^势力膨胀的(" + FAM + ")家族不愿再臣服于弱小的(" + ENT + ")成立(" + ENT + ")$")
rule("建国·宣布自治", "宣布自治", "^远离中央的(" + FAM + ")家族宣布自治成立(" + ENT + ")$")
rule("建国·家族叛乱", "家族叛乱", "^(" + FAM + ")家族叛乱成立(" + ENT + ")$")
rule("统治者更替", "的统治者", "^(" + PERSON + ")成为(" + ENT + ")的统治者，前任领导人(" + PERSON + ")卸任$")
rule("镇压叛乱", "镇压", "^(" + ENT + ")成功镇压了(" + ENT + ")的分离主义叛乱，维护了国家统一$")
rule("镇压叛军", "叛军", "^叛军(" + ENT + ")被(" + ENT + ")成功镇压$")
rule("镇压改革派", "改革派", "^(" + ENT + ")成功镇压了改革派叛乱，维持了现有体制$")
rule("镇压推翻", "推翻叛乱", "^(" + ENT + ")成功镇压了推翻叛乱，巩固了统治地位$")
rule("邦联解散", "解散", "^([\u4e00-\u9fff·]+-[\u4e00-\u9fff·]+联盟)被(" + ENT + ")解散$")
rule("结成联盟", "结成联盟", "^(" + ENT + ")与(" + ENT + ")结成联盟$")
rule("宣战", "宣战", "^(" + ENT + ")对(" + ENT + ")宣战$")
rule("停战", "停战", "^(" + ENT + ")与([\u4e00-\u9fff· ]+)停战$")
rule("战役", "攻势", "^(" + ENT + ")以(\\d+)个军团发起([\u4e00-\u9fff· ]+)攻势$")
rule("城市沦陷", "攻占", "^攻占([\u4e00-\u9fff· ]+)$")
rule("城镇占领", "占领", "^([\u4e00-\u9fff· ]+)被(" + ENT + ")占领$")
rule("选举", "选举", "^(" + ENT + ")举行选举，(" + PERSON + ")以([\\d.,]+)%得票率当选（(\\d+)名候选人）$")
rule("教宗选举", "教宗", "^(" + PERSON + ")被选为(" + ENT + ")的教宗，前教宗(" + PERSON + ")去世$")
rule("建国·改革战争", "改革战争", "^(" + ENT + ")爆发改革战争，(" + FAM + ")家族要求进行彻底的政治改革叛军成立(" + ENT + ")$")
rule("建国·改革战争·联盟", "改革战争", "^(" + ENT + ")爆发改革战争，(" + FAM + ")等(\\d+)个家族结成联盟推翻现政权叛军成立(" + ENT + ")$")
rule("建国·改革战争·联合", "改革战争", "^(" + ENT + ")爆发改革战争，(" + FAM + ")等家族联合起来反对腐败的[\u4e00-\u9fff·]+政权叛军成立(" + ENT + ")$")
rule("建国·举兵自立", "举兵自立", "^(" + FAM + ")家族认为时机已到，举兵自立成立(" + ENT + ")$")
rule("建国·异教独立", "异教统治", "^信仰不同的(" + FAM + ")家族不愿服从(" + ENT + ")的异教统治成立(" + ENT + ")$")
rule("政权颠覆·腐败", "腐败政权", "^(" + ENT + ")成功推翻了腐败政权，建立了新秩序$")
rule("加入联盟", "加入", "^(" + ENT + ")加入([\u4e00-\u9fff·]+-[\u4e00-\u9fff·]+联盟)$")
rule("反抗宣言", "奋起反抗", "^([\u4e00-\u9fff·]+)不甘受制于([\u4e00-\u9fff·]+)，决定奋起反抗$")
rule("领导人就任", "当选为", "^(" + PERSON + ")在选举中当选为(" + ENT + ")的领导人，前任(" + PERSON + ")卸任$")
rule("王位继承", "继承", "^(" + PERSON + ")继承(" + ENT + ")的(?:王位|帝位|酋长之位)，前(?:国王|皇帝|酋长)(" + PERSON + ")(?:去世|驾崩)$")
rule("首任统治者", "首任统治者", "^(" + PERSON + ")成为(" + ENT + ")的首任统治者$")
rule("酋长就任", "酋长", "^(" + PERSON + ")成为(" + ENT + ")的(?:酋长|统治者)，前(?:酋长|统治者)(" + PERSON + ")(?:去世|驾崩|逝世)$")
rule("改革成功", "改革", "^(" + PERSON + ")成功改革了(" + ENT + ")！腐败等级从([\u4e00-\u9fff]+)(?:降低|恶化)到([\u4e00-\u9fff]+)$")
rule("改革失败", "改革", "^(" + PERSON + ")尝试改革(" + ENT + ")但失败了。腐败等级从([\u4e00-\u9fff]+)(?:恶化|降低)到([\u4e00-\u9fff]+)$")
rule("领土重分配", "领土重新分配", "^(" + ENT + ")进行领土重新分配，(" + FAM + ")家族战功最高，(" + FAM + ")家族战功最低$")
rule("领土重分配·省份", "领土重新分配", "^(" + ENT + ")进行领土重新分配，涉及(\\d+)个省份$")
rule("家族失地", "剥夺全部封地", "^(" + FAM + ")家族被(" + BASE + ")剥夺全部封地，沦为无地贵族$")
rule("家族复地", "历史领地", "^(" + FAM + ")家族在被(" + BASE + ")征服后获准恢复(\\d+)块历史领地（共(\\d+)块）$")
rule("家族清洗", "彻底清洗", "^(" + FAM + ")家族被(" + BASE + ")彻底清洗，(\\d+)名成员全部被处决$")
rule("家族流亡", "流亡至", "^(" + FAM + ")家族被(" + BASE + ")击败后流亡至(" + BASE + ")$")
rule("家族投降", "宣誓效忠", "^(" + FAM + ")家族放弃抵抗向(" + BASE + ")宣誓效忠，影响力下降(\\d+)%$")
rule("家族崛起", "崛起", "^(" + FAM + ")家族崛起$")
rule("家族野心", "野心勃勃", "^控制(\\d+)个省份的(" + FAM + ")家族野心勃勃，欲取而代之成立(" + ENT + ")$")
rule("贡金", "贡金", "^(" + ENT + ")向(" + ENT + ")支付贡金(\\d+)$")
rule("贵族推翻", "推翻了", "^(" + PERSON + ")成功推翻了(" + ENT + ")的统治$")
rule("家族推翻统治", "推翻了", "^(" + BASE + ")推翻了(" + BASE + ")的统治，控制了(\\d+)个省份，历时(\\d+)个月$")
rule("出生", "出生", "^(" + PERSON + ")出生$")
rule("逝世", "逝世", "^(" + PERSON + ")(?:逝世|去世|驾崩)$")
rule("逝世·国名", "逝世", "^(" + ENT + ")(" + PERSON + ")逝世$")
rule("结婚", "结婚", "^(" + FAM + ")家族的(" + PERSON + ")与(" + FAM + ")家族的(" + PERSON + ")结婚（(?:从夫居|从妻居)）$")
rule("城镇叛乱", "发生叛乱", "^([\u4e00-\u9fff· ]+)发生叛乱$")
# —— 战争目标 / 结局 / 首都陷落（20261018 版新增句式）——
rule("宣战", "为由对", "^(" + ENT + ")以(.+?)为由对(" + ENT + ")宣战，目标：(.+?)(?:（.+）)?$")
rule("吞并", "击灭并吞并", "^(" + ENT + ")击灭并吞并(" + ENT + ")，(?:对方崩溃|首都沦陷|战局已定|达成目标：(.+?))，历时(.+)$")
rule("战争结局", "战胜", "^(" + ENT + ")战胜(" + ENT + ")，(.+?)，历时(.+)$")
rule("战争结局", "击退", "^(" + ENT + ")击退(" + ENT + ")，(?:久战厌兵|对方崩溃|战局已定|首都沦陷)，历时(.+)$")
rule("停战", "停战", "^(" + ENT + ")与(" + ENT + ")停战，(.+?)，历时(.+)$")
rule("建国·继承内战", "继承权内战", "^(" + ENT + ")爆发继承权内战，(.+?)家族旁支对王位继承权提出异议叛军成立(" + ENT + ")$")
rule("攻陷首都", "的首都", "^(" + ENT + ")的首都(.+?)被(" + ENT + ")攻陷，朝廷被迫迁都$")
rule("内战", "内战爆发", "^首都沦陷动摇了(" + ENT + ")的统治，(.+?)家族拥兵自立，内战爆发$")

KEYWORDS = []
for kw, cat, rx in RULES:
    if kw not in KEYWORDS:
        KEYWORDS.append(kw)

HDR_RE = re.compile(r"^=+\s*(\d+)年\s*=+$")
DATE_RE = re.compile(r"^(\d+)\.(\d+)\s")
ORD_RE = re.compile(r"^(.*?)(" + ORD + r")(" + TYPES + r")$")
NOORD_RE = re.compile(r"^(.*?)(" + TYPES + r")$")

CN = {"零": 0, "〇": 0, "一": 1, "二": 2, "三": 3, "四": 4,
      "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


def cn2int(s):
    s = s[1:]
    if s == "十":
        return 10
    if "十" in s:
        a, _, b = s.partition("十")
        return (CN.get(a, 1) if a else 1) * 10 + (CN.get(b, 0) if b else 0)
    return CN.get(s, 0)


def parse_entity(name):
    """返回 (基础国名, 序号int|None, 序号中文, 政体|'')"""
    m = ORD_RE.match(name)
    if m:
        return m.group(1), cn2int(m.group(2)), m.group(2), m.group(3)
    m = NOORD_RE.match(name)
    if m:
        return m.group(1), None, "", m.group(2)
    return name, None, "", ""


# ---------------------------------------------------------------- 分析核心
class Entity:
    __slots__ = ("name", "base", "ord", "ordcn", "type", "found", "found_via", "foundings",
                 "deaths", "restores", "puppet", "indep", "first", "last",
                 "killer", "mentions")

    def __init__(self, name, parser=None):
        self.name = name
        self.base, self.ord, self.ordcn, self.type = (parser or parse_entity)(name)
        self.found = None
        self.foundings = []
        self.found_via = ""
        self.deaths = []      # (year, month, day, killer)
        self.restores = []    # (year, month, day, who, mode)
        self.puppet = []      # (year, suzerain)
        self.indep = []       # (year, former)
        self.first = None
        self.last = None
        self.killer = ""
        self.mentions = 0

    def touch(self, y):
        if self.first is None or y < self.first:
            self.first = y
        if self.last is None or y > self.last:
            self.last = y


def death_precedes(death, event):
    """Date tuples use zero for unknown month/day; compare only known parts."""
    if death[0] != event[0]:
        return death[0] < event[0]
    return all(death[1:]) and all(event[1:]) and death < event


class Analysis:
    def __init__(self):
        self.ents = {}
        self.cat_count = {}
        self.samples = {}
        self.events = {}      # 类别 -> [原文行]，供双击查看
        self.raw_by_key = {}  # (die/rest, 实体, 年…) -> 原文行，供灭亡/复国表双击查看
        self.unknown = 0
        self.total = 0
        self.headers = 0
        self.lines = 0
        self.min_year = None
        self.max_year = 0
        self.year_lines = {}
        self.cities = {}
        self.families = {}
        self._years = []
        self.log_lang = "zh"          # 日志本身的语言（与界面语言无关）
        self.rules = RULES
        self.ent_parser = parse_entity

    def _detect_lang(self, head):
        """看前若干行命中哪种语言的规则最多。"""
        score = {"zh": 0, "en": 0, "fr": 0}
        packs = {}
        if langpacks:
            packs = langpacks.PACKS
        for line in head:
            body = line.rstrip("\n")
            m = HDR_RE.match(body)
            if m:
                continue
            dm = DATE_RE.match(body)
            if dm:
                body = body[dm.end():]
            if not body.strip():
                continue
            for kw, cat, rx in RULES:
                if kw in body and rx.match(body):
                    score["zh"] += 1
                    break
            for code, pk in packs.items():
                for kw, cat, rx in pk["rules"]:
                    if kw in body and rx.match(body):
                        score[code] += 1
                        break
        best = max(score, key=lambda k: score[k])
        if score[best] < 5:
            return "zh"
        return best

    def use_lang(self, code):
        self.log_lang = code
        if code in ("en", "fr") and langpacks:
            pk = langpacks.PACKS[code]
            # 本地化日志里偶尔会残留未翻译的中文句子，所以中文规则作为兜底追加在后面
            self.rules = list(pk["rules"]) + list(RULES)
            _base_parse = pk["parse"]

            def _parser(name, _bp=_base_parse):
                r = _bp(name)
                if not r[3]:            # 本地化语法没解析出政体 → 试中文语法
                    r = parse_entity(name)
                return r
            self.ent_parser = _parser
        else:
            self.rules = RULES
            self.ent_parser = parse_entity

    # --- 生命周期 ---
    def lifecycle(self, e):
        start = e.found if e.found is not None else (e.first or 0)
        evs = []
        for y, m, d, k in e.deaths:
            if y >= start:
                evs.append((y, 0, "D", k))
        for y, m, d, who, mode in e.restores:
            if y >= start:
                evs.append((y, 1, "R", who))
        evs.sort(key=lambda t: (t[0], t[1]))
        alive, cur = True, start
        spans, gaps, last_death = [], [], None
        deaths_eff = restores_eff = 0
        for y, _o, kind, why in evs:
            if kind == "D":
                if alive:
                    spans.append((cur, max(y, cur)))
                    alive = False
                    last_death = y
                    deaths_eff += 1
            else:
                if not alive:
                    cur = y
                    alive = True
                    restores_eff += 1
                    if last_death is not None:
                        gaps.append((last_death, y, y - last_death))
        if alive:
            spans.append((cur, self.max_year or start))
        dur = sum(b - a for a, b in spans)
        return dict(start=start, end=(spans[-1][1] if spans else start), alive=alive,
                    spans=spans, gaps=gaps, dur=dur, deaths=deaths_eff,
                    restores=restores_eff, last_death=last_death)

    def run(self, path, progress=None, cancel=None):
        with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
            head = []
            for line in f:
                head.append(line)
                if len(head) >= 3000:
                    break
            self.use_lang(self._detect_lang(head))
            y = 0
            import itertools
            for line in itertools.chain(head, f):
                self.lines += 1
                if progress and self.lines % 40000 == 0:
                    progress(self.lines)
                if cancel and cancel():
                    return False
                line = line.rstrip("\n")
                if not line.strip():
                    continue
                m = HDR_RE.match(line)
                if m:
                    y = int(m.group(1))
                    self.headers += 1
                    if self.min_year is None:
                        self.min_year = y
                    if y > self.max_year:
                        self.max_year = y
                    continue
                dm = DATE_RE.match(line)
                if dm:
                    mo, da = int(dm.group(1)), int(dm.group(2))
                    body = line[dm.end():]
                else:
                    mo, da = 0, 0
                    body = line
                self.total += 1
                self.year_lines[y] = self.year_lines.get(y, 0) + 1
                hit = None
                cands = [r for r in self.rules if r[0] in body] if body else []
                for kw, cat, rx in cands:
                    mm = rx.match(body)
                    if mm:
                        hit = (cat, mm)
                        break
                if not hit:
                    self.unknown += 1
                    self.cat_count["未识别"] = self.cat_count.get("未识别", 0) + 1
                    self.events.setdefault("未识别", []).append("%d年 %s" % (y, line))
                    continue
                cat, mm = hit
                self.cat_count[cat] = self.cat_count.get(cat, 0) + 1
                self.events.setdefault(cat, []).append("%d年 %s" % (y, line))
                self.samples.setdefault(cat, "%d.%d %s" % (y, mo, body))
                _g = mm.groups()
                if cat == "灭亡" and _g:
                    self.raw_by_key[("die", _g[0], y, mo, da)] = "%d年 %s" % (y, line)
                elif cat.startswith("复国") and _g:
                    _nm = _g[0] if cat == "复国·正式宣告" else (_g[1] if len(_g) > 1 else _g[0])
                    self.raw_by_key[("rest", _nm, y, mo, da)] = "%d年 %s" % (y, line)
                self._apply(cat, mm.groups(), y, mo, da, body)
        return True

    def ent(self, name):
        name = re.sub(r"['\u2019]s$", "", name)   # 英语所有格（Empire of X's）归一
        e = self.ents.get(name)
        if e is not None:
            return e
        e = Entity(name, self.ent_parser)
        # 只把带政体后缀（帝国/王国/联邦/共和国/神权国/联盟）的字符串当国家实体，
        # 家族名、纯基础国名、人名一律不入表（避免把 "莱奥斯" 与人名当成国家）
        if e.type:
            self.ents[name] = e
        return e

    def alive_at(self, e, y):
        """该实体在 y 年是否处于在位状态（用于按年份消歧）。"""
        start = e.found if e.found is not None else e.first
        if start is None or y < start:
            return False
        evs = [(d[0], 0) for d in e.deaths if d[0] <= y]
        evs += [(r[0], 1) for r in e.restores if r[0] <= y]
        evs += [(date[0], 1) for date, _ in e.foundings if date[0] <= y]
        evs.sort()
        alive = True
        for _, k in evs:
            alive = (k == 1)
        return alive

    def resolve_base(self, base, y):
        """原文只写了基础国名（如「桑特拉耶」）时，按年份找出当时在位的那个实体。

        同名国家可能有很多个世代（第五王国 / 第二十二王国 …），如果不做时间检查，
        就会把事件算到别的世代头上。
        """
        if not base:
            return None
        cands = [e for e in self.ents.values() if e.base == base]
        if not cands:
            return None
        alive = [e for e in cands if self.alive_at(e, y)]
        pool = alive if alive else cands
        if len(pool) == 1:
            return pool[0]

        def score(e):
            active_pup = 0
            if e.puppet and not any(i[0] >= e.puppet[-1][0] for i in e.indep):
                active_pup = 1
            return (active_pup, e.last or 0)
        return max(pool, key=score)

    def _apply(self, cat, g, y, mo, da, body):
        E = self.ent
        if cat == "灭亡":
            a, b = g[0], g[1]
            e = E(a); e.deaths.append((y, mo, da, b)); e.killer = b; e.touch(y)
            E(b).touch(y)
        elif cat.startswith("复国"):
            a = g[0] if cat == "复国·正式宣告" else g[1]
            who = "国家" if cat == "复国·正式宣告" else g[0]
            e = E(a); e.restores.append((y, mo, da, who, cat.split("·")[1])); e.touch(y)
        elif cat == "建国·正式成立":
            e = E(g[0]); e.found = y; e.found_via = "正式成立"; e.touch(y)
        elif cat in ("建国·叛乱推翻", "建国·分离叛乱", "建国·继承内战"):
            cands = [x for x in g if isinstance(x, str) and x]
            if not cands:
                return
            if len(cands) > 1:
                E(cands[0]).touch(y)
            e = E(cands[-1]); e.found = y; e.found_via = "叛乱建国"; e.touch(y)
        elif cat in ("建国·排挤独立", "建国·边境军阀"):
            e = E(g[-1]); e.found = e.found if e.found is not None else y
            e.found_via = "独立建国"; e.touch(y)
        elif cat in ("建国·改革战争", "建国·改革战争·联盟", "建国·改革战争·联合"):
            E(g[0]).touch(y)
            e = E(g[-1]); e.found = e.found if e.found is not None else y
            e.found_via = "改革战争"; e.touch(y)
        elif cat == "建国·举兵自立":
            e = E(g[1]); e.found = e.found if e.found is not None else y
            e.found_via = "举兵自立"; e.touch(y)
        elif cat == "建国·家族叛乱":
            e = E(g[1]); e.found = e.found if e.found is not None else y
            e.found_via = "家族叛乱"; e.touch(y)
        elif cat in ("建国·趁机自立", "建国·起兵自立", "建国·势力膨胀"):
            cands = [x for x in g if isinstance(x, str) and x]
            if not cands:
                return
            if len(cands) > 1:
                E(cands[0]).touch(y)
            e = E(cands[-1]); e.found = e.found if e.found is not None else y
            e.found_via = cat.split("·")[1]; e.touch(y)
        elif cat == "建国·宣布自治":
            e = E(g[1]); e.found = e.found if e.found is not None else y
            e.found_via = "宣布自治"; e.touch(y)
        elif cat == "统治者更替":
            E(g[1]).touch(y)
        elif cat == "建国·异教独立":
            cands = [x for x in g if isinstance(x, str) and x]
            if not cands:
                return
            E(cands[0]).touch(y)
            e = E(cands[-1]); e.found = e.found if e.found is not None else y
            e.found_via = "异教独立"; e.touch(y)
        elif cat == "政权颠覆·腐败":
            E(g[0]).touch(y)
        elif cat == "加入联盟":
            E(g[0]).touch(y)
        elif cat in ("吞并", "战争结局", "攻陷首都", "内战"):
            for x in g[:3]:
                if isinstance(x, str) and x:
                    self.ent(x).touch(y)
        elif cat == "教宗选举":
            E(g[1]).touch(y)
        elif cat in ("独立·势力成长", "独立·宣布", "反抗宣言", "独立·臣服中止", "脱离傀儡"):
            # 这些句子只写「基础国名」，按事发年份解析到当时在位的那个世代
            if cat == "独立·势力成长":
                subj, master = g[0], g[2]
            elif cat == "脱离傀儡":
                subj, master = g[1], g[0]
            else:
                subj, master = g[0], g[1]
            e = self.resolve_base(subj, y)
            m = self.resolve_base(master, y)
            mname = m.name if m else master
            if e:
                e.indep.append((y, mname))
                e.touch(y)
        elif cat == "傀儡化":
            e = E(g[0]); e.puppet.append((y, g[1])); e.touch(y); E(g[1]).touch(y)
        elif cat == "独立":
            e = E(g[0]); e.indep.append((y, g[1])); e.touch(y); E(g[1]).touch(y)
        elif cat in ("宣战", "结成联盟", "贡金"):
            E(g[0]).touch(y)
            if len(g) > 1:
                E(g[1]).touch(y)
        elif cat == "战役":
            E(g[0]).touch(y)
        elif cat == "城镇占领":
            self.cities[g[0]] = self.cities.get(g[0], 0) + 1
            E(g[1]).touch(y)
        elif cat == "城市沦陷":
            self.cities[g[0]] = self.cities.get(g[0], 0) + 1
        elif cat == "城镇叛乱":
            self.cities[g[0]] = self.cities.get(g[0], 0) + 1
        elif cat in ("镇压叛乱", "镇压叛军", "镇压改革派", "镇压推翻"):
            for x in g[:2]:
                if isinstance(x, str) and x:
                    E(x).touch(y)
        elif cat in ("选举", "首任统治者", "酋长就任"):
            E(g[1] if cat != "选举" else g[0]).touch(y)
        elif cat == "领导人就任":
            E(g[1]).touch(y)
        elif cat == "王位继承":
            E(g[1]).touch(y)
        elif cat in ("改革成功", "改革失败"):
            E(g[1]).touch(y)
        elif cat == "领土重分配":
            E(g[0]).touch(y)
        elif cat == "领土重分配·省份":
            E(g[0]).touch(y)
        elif cat in ("家族失地", "家族复地", "家族清洗", "家族流亡", "家族投降",
                     "家族崛起", "家族野心"):
            fam = g[0] if cat != "家族野心" else g[1]
            self.families[fam] = self.families.get(fam, 0) + 1
        elif cat in ("贵族推翻", "家族推翻统治"):
            for x in g[:2]:
                if isinstance(x, str):
                    self.ent(x).touch(y)
        elif cat == "邦联解散":
            # "A-B联盟" 是临时共主邦联，不当作国家实体入表
            self.ent(g[1]).touch(y)

    # --- 结果表 ---
    # ---------- 傀儡统计（作为宗主国） ----------
    def puppet_tenures(self):
        """把每条「X 成为 Y 的傀儡国」补出起止年，得到 (傀儡, 宗主, 起, 止)。"""
        if hasattr(self, "_ten"):
            return self._ten
        out = []
        for v, e in self.ents.items():
            ps = sorted(e.puppet)
            for i, (y, s) in enumerate(ps):
                ind = min([x[0] for x in e.indep if x[0] >= y], default=None)
                nxt = ps[i + 1][0] if i + 1 < len(ps) else None
                vd = min([d[0] for d in e.deaths if d[0] >= y], default=None)
                suz = self.ents.get(s)
                sd = min([d[0] for d in suz.deaths if d[0] >= y], default=None) if suz else None
                ends = [t for t in (ind, nxt, vd, sd) if t is not None]
                out.append((v, s, y, min(ends) if ends else None))
        self._ten = out
        return out

    def suzerain_stats(self):
        """{宗主国: (傀儡他国计次, 同时傀儡最大值)}"""
        if hasattr(self, "_suz"):
            return self._suz
        cnt, ivs = {}, {}
        for v, s, y, end in self.puppet_tenures():
            cnt[s] = cnt.get(s, 0) + 1
            ivs.setdefault(s, []).append((y, end if end is not None else self.max_year + 1))
        peak = {}
        for s, lst in ivs.items():
            ev = []
            for a, b in lst:
                ev.append((a, 1))
                ev.append((max(b, a + 1), -1))
            ev.sort(key=lambda t: (t[0], t[1]))
            cur = mx = 0
            for _, d in ev:
                cur += d
                mx = max(mx, cur)
            peak[s] = mx
        self._suz = (cnt, peak)
        return self._suz

    def entity_rows(self):
        cnt, peak = self.suzerain_stats()
        rows = []
        for name, e in self.ents.items():
            L = self.lifecycle(e)
            gaps = L["gaps"]
            rows.append([
                name, e.base, e.ordcn or "—", e.type,
                L["start"], L["end"], L["dur"],
                len(gaps), sum(g[2] for g in gaps), max([g[2] for g in gaps], default=0),
                L["restores"], L["deaths"], len(e.puppet),
                cnt.get(name, 0), peak.get(name, 0),
                "存续至记载末" if L["alive"] else "已灭亡",
                "—" if L["alive"] else (e.killer or "—"),
                e.puppet[0][1] if e.puppet else "无",
                "倒挂" if self.is_upside(name) else "",
            ])
        rows.sort(key=lambda r: (-r[6], r[0]))
        return rows

    def is_upside(self, name):
        if not hasattr(self, "_ups"):
            self._ups = set()
            by_base = {}
            for n, e in self.ents.items():
                by_base.setdefault(e.base, []).append(n)
            for b, lst in by_base.items():
                lst.sort(key=lambda n: (self.ents[n].first or 0, self.ents[n].ord or 0))
                mx = -1
                for n in lst:
                    o = self.ents[n].ord
                    if o is None:
                        continue
                    if o < mx:
                        self._ups.add(n)
                    mx = max(mx, o)
        return name in self._ups

    def restoration_rows(self):
        rows = []
        for name, e in self.ents.items():
            deaths = sorted(e.deaths)
            for y, mo, da, who, mode in sorted(e.restores):
                prev = next((d for d in reversed(deaths) if death_precedes(d[:3], (y, mo, da))), None)
                gap = y - prev[0] if prev else None
                rows.append([y, mo, da, name, e.base, e.type,
                             ("%d年" % prev[0]) if prev else "无记载",
                             gap, mode, who,
                             self.raw_by_key.get(("rest", name, y, mo, da), "")])
        rows.sort(key=lambda r: (*r[:3], r[3]))
        return rows

    def death_rows(self):
        rows = []
        for name, e in self.ents.items():
            for y, mo, da, killer in sorted(e.deaths):
                rows.append([y, mo, da, name, e.base, e.type, killer,
                             self.raw_by_key.get(("die", name, y, mo, da), "")])
        rows.sort(key=lambda r: (*r[:3], r[3]))
        return rows


# ---------------------------------------------------------------- GUI
COLS_ENT = ("实体全名", "基础国名", "序号", "政体", "起始年", "终止年", "国祚年",
            "断档次", "断档年", "最长断档", "复国次", "灭亡次", "被傀儡次",
            "傀儡他国次", "同时傀儡最多", "状态", "末代灭亡者", "宗主国", "倒挂")
COLS_REST = ("复国年", "月", "日", "实体", "基础国名", "政体", "前身灭亡年", "断档年", "方式", "推动者", "原文")
COLS_DEAD = ("年", "月", "日", "被灭国", "基础国名", "政体", "灭亡者", "原文")
COLS_CAT = ("事件类别", "事件数", "占比", "示例")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.lang = self._load_lang()
        self.cur_path = ""
        self.title(self.tr(APP_TITLE))
        try:
            _base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
            _ico = os.path.join(_base, "assets", "icon.ico")
            if not os.path.exists(_ico):
                _ico = os.path.join(_base, "icon.ico")
            if os.path.exists(_ico):
                self.iconbitmap(_ico)
        except Exception:
            pass
        try:
            scale = float(self.tk.call("tk", "scaling")) or 1.0
        except Exception:
            scale = 1.0
        sw = int(self.winfo_screenwidth() / scale)
        sh = int(self.winfo_screenheight() / scale)
        w, h = min(1180, sw - 60), min(720, sh - 60)
        w, h = max(880, w), max(540, h)
        x, y = max(0, (sw - w) // 2), max(0, (sh - h) // 3)
        self.geometry("%dx%d+%d+%d" % (w, h, x, y))
        self.minsize(min(900, w), min(560, h))
        self.an = None
        self.rows_ent = []
        self.rows_rest = []
        self.rows_dead = []
        self.rows_cat = []
        self._sort = {}
        self._cancel = False
        self._build()

    # ---------- 语言 ----------
    def tr(self, s):
        return i18n.get(self.lang, s) if i18n else s

    @staticmethod
    def _lang_path():
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        return os.path.join(base, "SimHistoryAnalyzer.lang")

    def _load_lang(self):
        try:
            with open(self._lang_path(), encoding="utf-8") as f:
                v = f.read().strip()
            if v in ("zh", "en", "fr"):
                return v
        except Exception:
            pass
        return "zh"

    def _save_lang(self):
        try:
            with open(self._lang_path(), "w", encoding="utf-8") as f:
                f.write(self.lang)
        except Exception:
            pass

    def set_lang(self, _evt=None):
        code = dict((label, code) for code, label in i18n.LANGS)[self.lang_var.get()] \
            if i18n else "zh"
        if code == self.lang:
            return
        self.lang = code
        self._save_lang()
        path = self.cur_path
        for w in self.winfo_children():
            w.destroy()
        self._build()
        if path:
            self.cur_path = path
            self.path_var.set(path)
            self.btn_run.configure(state="normal")
        if self.an:
            self.render_all()

    # ---------- 布局 ----------
    def _build(self):
        st = ttk.Style(self)
        try:
            st.theme_use("vista")
        except Exception:
            pass
        st.configure("Treeview", rowheight=22)

        top = ttk.Frame(self, padding=(8, 6))
        top.pack(fill="x")
        ttk.Button(top, text=self.tr("选择文件…"), command=self.pick).pack(side="left")
        self.path_var = tk.StringVar(
            value=self.cur_path or self.tr("尚未选择文件"))
        self.btn_run = ttk.Button(top, text=self.tr("开始分析"), command=self.start,
                                  state="disabled")
        self.btn_run.pack(side="right")
        ttk.Button(top, text=self.tr("导出当前表 CSV"), command=self.export).pack(side="right", padx=6)
        slot = ttk.Frame(top)
        slot.pack(side="left", fill="both", expand=True, padx=10)
        filename = ttk.Label(slot, foreground="#333")
        filename.place(x=0, rely=0.5, relwidth=1, anchor="w")
        measure = tkfont.nametofont("TkDefaultFont").measure

        def fit_filename(*_):
            full = os.path.basename(self.path_var.get())
            filename.configure(text=middle_ellipsis(full, max(0, slot.winfo_width() - 2), measure))

        slot.bind("<Configure>", fit_filename)
        self.path_var.trace_add("write", fit_filename)

        bar = ttk.Frame(self, padding=(8, 0))
        bar.pack(fill="x")
        self.pb = ttk.Progressbar(bar, mode="determinate", maximum=100)
        self.pb.pack(side="left", fill="x", expand=True)
        self.status = tk.StringVar(value=self.tr("就绪：请选择一个历史事件 txt 文件"))
        ttk.Label(bar, textvariable=self.status, width=52).pack(side="left", padx=8)

        # 页脚：左侧语言切换，右侧版权感叹号
        foot = ttk.Frame(self, padding=(8, 2))
        foot.pack(side="bottom", fill="x")
        ttk.Label(foot, text=self.tr("语言") + ":").pack(side="left")
        labels = [lab for _c, lab in i18n.LANGS] if i18n else ["中文"]
        cur = dict((c, lab) for c, lab in i18n.LANGS).get(self.lang, "中文") if i18n else "中文"
        self.lang_var = tk.StringVar(value=cur)
        self.lang_box = ttk.Combobox(foot, textvariable=self.lang_var, values=labels,
                                     width=9, state="readonly")
        self.lang_box.pack(side="left", padx=(4, 10))
        self.lang_box.bind("<<ComboboxSelected>>", self.set_lang)
        ttk.Label(foot, text="AI translation", foreground="#999").pack(side="left")
        self.btn_about = ttk.Button(foot, text="!", width=3, command=self.show_notice)
        self.btn_about.pack(side="right")
        self.btn_help = ttk.Button(foot, text="?", width=3, command=self.show_help)
        self.btn_help.pack(side="right", padx=(0, 4))
        self.lbl_ver = ttk.Label(foot, text=APP_TITLE.split(" ")[-1], foreground="#999")
        self.lbl_ver.pack(side="right", padx=6)

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=8, pady=6)
        self.nb = nb

        # 概览
        f0 = ttk.Frame(nb)
        nb.add(f0, text=self.tr("概览 / 体检"))
        self.txt = tk.Text(f0, wrap="word", font=(UI_FONT, 10), padx=10, pady=10)
        sb = ttk.Scrollbar(f0, command=self.txt.yview)
        self.txt.configure(yscrollcommand=sb.set)
        self.txt.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        # 实体
        f1 = ttk.Frame(nb)
        nb.add(f1, text=self.tr("国家实体"))
        bar1 = ttk.Frame(f1)
        bar1.pack(fill="x", pady=2)
        ttk.Label(bar1, text=self.tr("筛选（名称/基础国名）:")).pack(side="left")
        self.q = tk.StringVar()
        ent = ttk.Entry(bar1, textvariable=self.q, width=30)
        ent.pack(side="left", padx=6)
        ent.bind("<KeyRelease>", lambda e: self.fill_ent())
        ttk.Label(bar1, text=self.tr("双击行查看该国存亡年表"), foreground="#666").pack(side="left", padx=10)
        self.tv_ent = self._tree(f1, COLS_ENT, [210, 90, 60, 60, 60, 60, 70, 60, 70, 70, 60, 60,
                                                70, 80, 90, 110, 180, 170, 50])
        self.tv_ent.bind("<Double-1>", self.detail)

        # 复国
        f2 = ttk.Frame(nb)
        nb.add(f2, text=self.tr("复国事件"))
        bar2 = ttk.Frame(f2)
        bar2.pack(fill="x", pady=2)
        ttk.Label(bar2, text=self.tr("双击某行 → 查看该条事件的原文"),
                  foreground="#666").pack(side="left")
        self.tv_rest = self._tree(f2, COLS_REST, [70, 45, 45, 230, 90, 60, 90, 70, 110, 110, 0])
        self.tv_rest.bind("<Double-1>", lambda e: self.show_raw(self.tv_rest))

        # 灭亡
        f3 = ttk.Frame(nb)
        nb.add(f3, text=self.tr("灭亡事件"))
        bar3 = ttk.Frame(f3)
        bar3.pack(fill="x", pady=2)
        ttk.Label(bar3, text=self.tr("双击某行 → 查看该条事件的原文"),
                  foreground="#666").pack(side="left")
        self.tv_dead = self._tree(f3, COLS_DEAD, [60, 45, 45, 240, 90, 60, 230, 0])
        self.tv_dead.bind("<Double-1>", lambda e: self.show_raw(self.tv_dead))

        # 分类
        f4 = ttk.Frame(nb)
        nb.add(f4, text=self.tr("事件分类"))
        bar4 = ttk.Frame(f4)
        bar4.pack(fill="x", pady=2)
        ttk.Label(bar4, text=self.tr("双击任意类别 → 查看该类别下的全部事件原文"),
                  foreground="#666").pack(side="left")
        self.tv_cat = self._tree(f4, COLS_CAT, [180, 90, 80, 620])
        self.tv_cat.bind("<Double-1>", self.cat_detail)

        # 未识别原文
        f5 = ttk.Frame(nb)
        nb.add(f5, text=self.tr("未识别原文"))
        bar5 = ttk.Frame(f5)
        bar5.pack(fill="x", pady=2)
        ttk.Label(bar5, text=self.tr("规则未能归类的原始行（规则未覆盖，或原文本身残缺）"),
                  foreground="#666").pack(side="left")
        self.un_count = tk.StringVar(value="—")
        ttk.Label(bar5, textvariable=self.un_count).pack(side="left", padx=10)
        ttk.Button(bar5, text=self.tr("导出这些行"), command=self.export_unknown).pack(side="right")
        body5 = ttk.Frame(f5)
        body5.pack(fill="both", expand=True)
        self.txt_un = tk.Text(body5, wrap="none", font=(MONO_FONT, 9), padx=6, pady=4)
        sub = ttk.Scrollbar(body5, orient="vertical", command=self.txt_un.yview)
        shb = ttk.Scrollbar(body5, orient="horizontal", command=self.txt_un.xview)
        self.txt_un.configure(yscrollcommand=sub.set, xscrollcommand=shb.set)
        self.txt_un.grid(row=0, column=0, sticky="nsew")
        sub.grid(row=0, column=1, sticky="ns")
        shb.grid(row=1, column=0, sticky="ew")
        body5.rowconfigure(0, weight=1)
        body5.columnconfigure(0, weight=1)

    def _tree(self, parent, cols, widths):
        wrap = ttk.Frame(parent)
        wrap.pack(fill="both", expand=True)
        tv = ttk.Treeview(wrap, columns=cols, show="headings")
        for c, w in zip(cols, widths):
            tv.heading(c, text=self.tr(c), command=lambda cc=c, t=tv: self.sort_tree(t, cc))
            tv.column(c, width=w, minwidth=(0 if w == 0 else 20), anchor="w", stretch=False)
        vs = ttk.Scrollbar(wrap, orient="vertical", command=tv.yview)
        hs = ttk.Scrollbar(wrap, orient="horizontal", command=tv.xview)
        tv.configure(yscrollcommand=vs.set, xscrollcommand=hs.set)
        tv.grid(row=0, column=0, sticky="nsew")
        vs.grid(row=0, column=1, sticky="ns")
        hs.grid(row=1, column=0, sticky="ew")
        wrap.rowconfigure(0, weight=1)
        wrap.columnconfigure(0, weight=1)
        return tv

    # ---------- 交互 ----------
    def pick(self):
        p = filedialog.askopenfilename(
            title=self.tr("选择模拟历史事件文件"),
            filetypes=[(self.tr("文本文件"), "*.txt"), (self.tr("所有文件"), "*.*")])
        if p:
            self.cur_path = p
            self.path_var.set(p)
            self.btn_run.configure(state="normal")
            self.status.set(self.tr("已选择文件，点击「开始分析」"))

    def start(self):
        p = self.path_var.get()
        if not os.path.isfile(p):
            messagebox.showwarning(self.tr("提示"), self.tr("请先选择有效的 txt 文件"))
            return
        self.btn_run.configure(state="disabled")
        self._cancel = False
        self.an = Analysis()
        self.pb["value"] = 0
        self.status.set(self.tr("正在解析…"))
        t = threading.Thread(target=self._work, args=(p,), daemon=True)
        t.start()

    def _work(self, path):
        try:
            def prog(n):
                self.after(0, lambda: (self.pb.configure(value=min(95, n / 9000)),
                                       self.status.set(self.tr("已读 %s 行…") % format(n, ","))))
            ok = self.an.run(path, prog, lambda: self._cancel)
            self.after(0, lambda: self._done(ok))
        except Exception as exc:
            tb = traceback.format_exc()
            self.after(0, lambda: self._fail(exc, tb))

    def _fail(self, exc, tb):
        self.btn_run.configure(state="normal")
        self.status.set(self.tr("解析失败"))
        self.txt.delete("1.0", "end")
        self.txt.insert("end", self.tr("解析失败") + "：%s\n\n%s" % (exc, tb))

    def _done(self, ok):
        self.btn_run.configure(state="normal")
        if not ok:
            self.status.set(self.tr("已取消"))
            return
        self.pb["value"] = 100
        self.status.set(self.tr("完成：%s 条事件") % format(self.an.total, ","))
        self._analyzed_path = self.cur_path
        self.render_all()

    # ---------- 渲染 ----------
    def render_all(self):
        if self.an is not None:
            self.an.ui_lang = self.lang
        an = self.an
        self.rows_ent = an.entity_rows()
        self.rows_rest = an.restoration_rows()
        self.rows_dead = an.death_rows()
        tot = max(1, an.total)
        cats = [(c, n) for c, n in an.cat_count.items() if c != "未识别"]
        cats.sort(key=lambda kv: -kv[1])
        if an.cat_count.get("未识别"):
            cats.append(("未识别", an.cat_count["未识别"]))
        self.rows_cat = []
        self.cat_map = {}
        for c, n in cats:
            disp = self.tr(c)
            self.cat_map[disp] = c
            self.rows_cat.append([disp, n, "%.2f%%" % (n * 100.0 / tot), an.samples.get(c, "")])
        self.fill_ent()
        self._fill(self.tv_rest, self.rows_rest)
        self._fill(self.tv_dead, self.rows_dead)
        self._fill(self.tv_cat, self.rows_cat)
        self.fill_unknown()
        self.summary()

    def fill_unknown(self):
        items = self.an.events.get("未识别", [])
        self.un_count.set(self.tr("共 %d 条") % len(items))
        self.txt_un.configure(state="normal")
        self.txt_un.delete("1.0", "end")
        visible = islice(items, 20000) if hasattr(items, "selection") else items
        self.txt_un.insert("end", "\n".join(visible))
        self.txt_un.configure(state="disabled")

    def fill_ent(self):
        q = self.q.get().strip()
        rows = self.rows_ent
        if q:
            rows = [r for r in rows if q in r[0] or q in r[1]]
        self._fill(self.tv_ent, rows)


    @staticmethod
    def _fill(tv, rows):
        tv.delete(*tv.get_children())
        for r in rows:
            tv.insert("", "end", values=r)

    def sort_tree(self, tv, col):
        idx = tv["columns"].index(col)
        key = (id(tv), col)
        rev = not self._sort.get(key, False)
        self._sort[key] = rev

        def num(v):
            try:
                return (0, float(str(v).replace(",", "")))
            except Exception:
                return (1, str(v))
        items = [(tv.set(i, col), i) for i in tv.get_children()]
        items.sort(key=lambda t: num(t[0]), reverse=rev)
        for k, (_, i) in enumerate(items):
            tv.move(i, "", k)

    # ---------- 类别明细 ----------
    def cat_detail(self, _evt=None):
        if not self.an:
            return
        sel = self.tv_cat.selection()
        if not sel:
            return
        cat = self.tv_cat.item(sel[0], "values")[0]
        key = getattr(self, "cat_map", {}).get(cat, cat)
        items = self.an.events.get(key, [])
        title = self.tr("事件明细 · %s（%d 条）") % (cat, len(items))
        self._show_lines(title, items, key)

    def _show_lines(self, title, items, key="事件明细", cap=20000):
        w = tk.Toplevel(self)
        w._timeline_raw_view = True
        w.title(title)
        w.geometry("960x600")
        head = ttk.Frame(w, padding=(8, 6))
        head.pack(fill="x")
        ttk.Label(head, text=self.tr("筛选:")).pack(side="left")
        qv = tk.StringVar()
        ent = ttk.Entry(head, textvariable=qv, width=26)
        ent.pack(side="left", padx=6)
        info = tk.StringVar()
        ttk.Label(head, textvariable=info, foreground="#555").pack(side="left", padx=8)
        state = {"rows": items}
        ttk.Button(head, text=self.tr("导出这些行"),
                   command=lambda: self._save_lines(title, state["rows"], key)).pack(side="right")
        body = ttk.Frame(w)
        body.pack(fill="both", expand=True)
        tx = tk.Text(body, wrap="none", font=(MONO_FONT, 9), padx=6, pady=4)
        sb = ttk.Scrollbar(body, orient="vertical", command=tx.yview)
        hb = ttk.Scrollbar(body, orient="horizontal", command=tx.xview)
        tx.configure(yscrollcommand=sb.set, xscrollcommand=hb.set)
        tx.grid(row=0, column=0, sticky="nsew")
        sb.grid(row=0, column=1, sticky="ns")
        hb.grid(row=1, column=0, sticky="ew")
        body.rowconfigure(0, weight=1)
        body.columnconfigure(0, weight=1)

        def refresh(*_):
            kw = qv.get().strip()
            rows = items.selection(kw) if hasattr(items, "selection") else (
                items if not kw else [x for x in items if kw in x])
            state["rows"] = rows
            note = self.tr("共 %d 条") % len(rows)
            if len(rows) > cap:
                note += "  [%d / %d]" % (cap, len(rows))
            info.set(note)
            tx.configure(state="normal")
            tx.delete("1.0", "end")
            tx.insert("end", "\n".join(islice(rows, cap)))
            tx.configure(state="disabled")

        ent.bind("<KeyRelease>", refresh)
        refresh()

    def _save_lines(self, title, rows, key="事件明细"):
        if not rows:
            messagebox.showinfo(self.tr("提示"), self.tr("没有可导出的行"))
            return
        category = key if key in ("未识别原文", "未识别") else "事件分类" + key
        if key == "未识别":
            category = "未识别原文"
        p = filedialog.asksaveasfilename(
            defaultextension=".txt", filetypes=[(self.tr("文本文件"), "*.txt")],
            initialfile=export_name(self._export_source(), category, ".txt"))
        if not p:
            return
        try:
            with open(p, "w", encoding="utf-8-sig") as f:
                for index, line in enumerate(rows):
                    if index:
                        f.write("\n")
                    f.write(line)
            messagebox.showinfo(self.tr("完成"), self.tr("已导出 %d 行：\n%s") % (len(rows), p))
        except Exception as exc:
            messagebox.showerror(self.tr("导出失败"), str(exc))

    def export_unknown(self):
        rows = self.an.events.get("未识别", []) if self.an else []
        if not rows:
            messagebox.showinfo(self.tr("提示"), self.tr("没有未识别行"))
            return
        self._save_lines(self.tr("未识别原文"), rows, "未识别原文")

    def detail(self, _evt=None):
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
        t = tk.Text(w, wrap="none", font=(MONO_FONT, 10), padx=8, pady=8)
        sb = ttk.Scrollbar(w, command=t.yview)
        t.configure(yscrollcommand=sb.set)
        t.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        lines = [
            t_("实体全名") + " : " + name,
            t_("基础国名") + " : %s    %s : %s    %s : %s" % (
                e.base, t_("世代序号"), e.ordcn or "—", t_("政体"), e.type or "—"),
            t_("起始年") + " : %d (%s)    " % (
                L["start"], t_("正式建国记载") if e.found is not None else t_("最早事件记载"))
            + t_("终止年") + " : %d   %s" % (
                L["end"], t_("存续至记载末") if L["alive"] else t_("已灭亡")),
            t_("国祚年数") + " : %d" % L["dur"],
            t_("断档情况") + " : %d " % len(L["gaps"]) + t_("次，共 %d 年，最长一次 %d 年") % (
                sum(g[2] for g in L["gaps"]), max([g[2] for g in L["gaps"]], default=0)),
            t_("复国次数") + " : %d    " % L["restores"]
            + t_("灭亡次数") + " : %d    " % L["deaths"]
            + t_("被傀儡次数") + " : %d" % len(e.puppet),
            t_("傀儡他国") + " : %d " % cnt.get(name, 0) + t_("次，最多同时 %d 个") % peak.get(name, 0),
            t_("末代灭亡") + " : %s" % (("—" if L["alive"] else (e.killer or "—"))),
            t_("傀儡宗主") + " : %s" % (e.puppet[0][1] if e.puppet else t_("无")),
            t_("倒挂标记") + " : %s" % (t_("是") + " (" + t_("倒挂") + ")" if self.an.is_upside(name) else t_("否")),
            "",
            "—— " + t_("年表（按时间）") + " ——",
        ]
        evs = []
        for y, mo, da, k in e.deaths:
            evs.append((y, mo, da, t_("灭亡") + "   " + k))
        for y, mo, da, who, mode in e.restores:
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
        evs.sort(key=lambda x: (x[0], x[1], x[2]))
        if not evs:
            lines.append(t_("（该实体仅有战争/外交提及，无存亡事件记载）"))
        for y, mo, da, txt in evs:
            lines.append("%5d  %2d-%2d  %s" % (y, mo, da, txt))
        t.insert("end", "\n".join(lines))
        t.configure(state="disabled")

    def summary(self):
        an = self.an
        t_ = self.tr
        tot = max(1, an.total)
        ents = list(an.ents.values())
        alive = sum(1 for e in ents if an.lifecycle(e)["alive"])
        unknown_pct = an.unknown * 100.0 / tot
        cnt, peak = an.suzerain_stats()
        lines = []
        lines.append(t_("文件：") + self.path_var.get())
        lines.append("")
        lines.append(t_("一、识别情况"))
        _ln = {"zh": t_("中文"), "en": t_("英语"), "fr": t_("法语")}
        lines.append("  %-16s: %s" % (t_("日志语言"), _ln.get(an.log_lang, an.log_lang)))
        lines.append("  %-16s: %s" % (t_("总行数"), format(an.lines, ",")))
        lines.append("  %-16s: %s (%s - %s)" % (t_("年份区块"), format(an.headers, ","),
                                                an.min_year, an.max_year))
        lines.append("  %-16s: %s" % (t_("事件总数"), format(an.total, ",")))
        lines.append("  %-16s: %s (%.2f%%)" % (t_("已归类"), format(an.total - an.unknown, ","),
                                               100 - unknown_pct))
        lines.append("  %-16s: %s (%.2f%%)" % (t_("未识别"), format(an.unknown, ","), unknown_pct))
        lines.append("  %-16s: %d" % (t_("事件类别数"), len([c for c in an.cat_count if c != "未识别"])))
        lines.append("")
        lines.append(t_("二、国家实体"))
        lines.append("  %-16s: %d" % (t_("实体总数"), len(ents)))
        lines.append("  %-16s: %d" % (t_("基础国名数"), len({e.base for e in ents})))
        lines.append("  %-16s: %d" % (t_("存续至末"), alive))
        lines.append("  %-16s: %d" % (t_("至少灭亡一次"), sum(1 for e in ents if e.deaths)))
        lines.append("  %-16s: %s" % (t_("灭亡事件数"), format(sum(len(e.deaths) for e in ents), ",")))
        lines.append("  %-16s: %s" % (t_("复国事件数"), format(len(self.rows_rest), ",")))
        lines.append("  %-16s: %d" % (t_("傀儡关系数"), sum(len(e.puppet) for e in ents)))
        lines.append("  %-16s: %d" % (t_("倒挂实体"), sum(1 for e in ents if an.is_upside(e.name))))
        lines.append("")
        lines.append(t_("三、字段体检"))
        bad = 0
        for e in ents:
            L = an.lifecycle(e)
            if L["end"] < L["start"] or L["dur"] < 0:
                bad += 1
        lines.append("  %-16s: %d" % (t_("起止年/国祚异常"), bad))
        lines.append("  %-16s: %.1f%%" % (t_("实体字段完整率"),
                                        100.0 * sum(1 for e in ents if e.base and e.type) / max(1, len(ents))))
        lines.append("  %-16s: %s" % (t_("说明"), t_("同名不同政体视为不同实体；同名同政体但序号不同，也算不同实体。")))
        lines.append("  %-16s  %s" % ("", t_("国祚为累计在位年数（扣除断档），断档 = 灭亡年到下次复国年之差。")))
        lines.append("")
        lines.append(t_("四、用法"))
        lines.append("  " + t_("· 切到「国家实体」页，输入国名筛选；双击任意行查看该国完整存亡年表。"))
        lines.append("  " + t_("· 「复国事件」「灭亡事件」「事件分类」页可点击表头排序。"))
        lines.append("  " + t_("· 右上「导出当前表 CSV」可导出实体表，Excel 可直接打开。"))
        lines.append("")
        top = sorted(an.entities_dur(), key=lambda x: -x[1])[:8] if hasattr(an, "entities_dur") else []
        if top:
            lines.append(t_("五、国祚最长（累计在位年）"))
            for n, d in top:
                lines.append("  %-28s %5d" % (n, d))
        # 作为宗主国：傀儡他国最多
        top2 = sorted(cnt.items(), key=lambda kv: -kv[1])[:8]
        if top2:
            lines.append("")
            lines.append(t_("六、傀儡他国最多"))
            for n, c in top2:
                lines.append("  %-28s %3d  (max %d)" % (n, c, peak.get(n, 0)))
        # 英文/法文下显示翻译声明（中文 + 所选语言）
        # 倒挂说明（放在概览最后，用户第一次看就能明白这一列是什么意思）
        n_ups = sum(1 for n in an.ents if an.is_upside(n))
        lines.append("")
        lines.append(t_("七、倒挂（序号倒挂）是什么"))
        lines.append("  " + t_("同一个基础国名的多个世代，正常应当按序号先后出现（第二早于第三……）。"))
        lines.append("  " + t_("如果序号大的反而先出现、序号小的后来才出现，就叫倒挂："))
        lines.append("  " + t_("  例如「某国第十七」在公元 800 年就已灭亡，而「某国第十五」到 1500 年才出现。"))
        lines.append("  " + t_("国家实体表的「倒挂」列会标出这类实体，双击可看年表核对。"))
        lines.append("  %-16s: %d" % (t_("本日志倒挂实体"), n_ups))

        if self.lang != "zh":
            lines.append("")
            lines.append("")
            lines.append("—" * 60)
            lines.append(i18n.get("zh", "AI 翻译，如有不准请您反馈；如因翻译问题导致冒犯，绝非作者本意，提前向您致歉。"))
            lines.append(i18n.get(self.lang, "AI 翻译，如有不准请您反馈；如因翻译问题导致冒犯，绝非作者本意，提前向您致歉。"))
        self.txt.configure(state="normal")
        self.txt.delete("1.0", "end")
        self.txt.insert("end", "\n".join(lines))
        self.txt.configure(state="disabled")


    def export(self):
        if self.an:
            tab = self.nb.index(self.nb.select())
            if tab == 5:
                return self.export_unknown()
            other = {2: ("复国事件", COLS_REST, self.rows_rest),
                     3: ("灭亡事件", COLS_DEAD, self.rows_dead),
                     4: ("事件分类汇总", COLS_CAT, self.rows_cat)}
            if tab in other:
                return self._write_export(*other[tab])
        if not self.rows_ent:
            messagebox.showinfo(self.tr("提示"), self.tr("还没有可导出的数据"))
            return
        w = tk.Toplevel(self)
        w.title(self.tr("导出国家实体表"))
        w.geometry("560x250")
        w.transient(self)
        ttk.Label(w, text=self.tr("选择导出详细程度：")).pack(anchor="w", padx=16, pady=(14, 6))
        lv = tk.IntVar(value=getattr(self, "_exp_level", 1))
        opts = ("简洁（约 9 列：国名 / 政体 / 起止年 / 国祚 / 复国 / 灭亡 / 状态）",
                "标准（19 列：当前表格的全部字段）",
                "详细（标准字段 + 傀儡时长 / 独立年 / 年表摘要，最全）")
        for i, key in enumerate(opts):
            ttk.Radiobutton(w, text=self.tr(key), value=i, variable=lv).pack(anchor="w", padx=24, pady=2)
        bar = ttk.Frame(w)
        bar.pack(fill="x", pady=14)

        def go():
            self._exp_level = lv.get()
            w.destroy()
            self._do_export(lv.get())

        ttk.Button(bar, text=self.tr("导出"), command=go).pack(side="right", padx=16)
        ttk.Button(bar, text=self.tr("关闭"), command=w.destroy).pack(side="right")

    def _timeline_text(self, e):
        ev = []
        if e.found is not None:
            ev.append((e.found, 0, "%d建国" % e.found))
        for y, mo, da, k in e.deaths:
            ev.append((y, 1, "%d亡(%s)" % (y, k)))
        for y, mo, da, who, mode in e.restores:
            ev.append((y, 2, "%d复国" % y))
        for y, sname in e.puppet:
            ev.append((y, 3, "%d傀儡(%s)" % (y, sname)))
        for y, f in e.indep:
            ev.append((y, 4, "%d独立(%s)" % (y, f)))
        ev.sort(key=lambda t: (t[0], t[1]))
        return "；".join(t[2] for t in ev)

    def _export_table(self, level):
        an = self.an
        if level == 1:
            return list(COLS_ENT), [list(r) for r in self.rows_ent]
        if level == 0:
            idx = [0, 1, 2, 3, 4, 5, 6, 10, 11, 15]
            head = [COLS_ENT[i] for i in idx]
            return head, [[r[i] for i in idx] for r in self.rows_ent]
        # 详细
        head = list(COLS_ENT) + ["首见年", "末见年", "傀儡起始年", "傀儡时长",
                                 "傀儡结局", "独立年份", "年表摘要"]
        ten = an.puppet_tenures()
        rows = []
        for r in self.rows_ent:
            name = r[0]
            e = an.ents.get(name)
            mine = [t for t in ten if t[0] == name]
            if mine:
                p0 = mine[0]
                pstart = p0[2]
                pend = p0[3] if p0[3] is not None else an.max_year
                ptime = pend - pstart
                pnote = ("至%d年" % p0[3]) if p0[3] is not None else "未结束"
            else:
                pstart = ptime = pnote = ""
            ind = min([x[0] for x in e.indep], default="") if e.indep else ""
            rows.append(list(r) + [e.first, e.last, pstart, ptime, pnote, ind,
                                   self._timeline_text(e)])
        return head, rows

    def _do_export(self, level):
        head, rows = self._export_table(level)
        category = "国家实体" + ("简单", "标准", "详细")[level]
        self._write_export(category, head, rows)

    def _export_source(self):
        return getattr(self, "_report_path", "") or getattr(self, "_analyzed_path", "") or self.cur_path

    def _write_export(self, category, head, rows):
        p = filedialog.asksaveasfilename(
            defaultextension=".csv", filetypes=[(self.tr("CSV 文件"), "*.csv")],
            initialfile=export_name(self._export_source(), category, ".csv"))
        if not p:
            return
        try:
            with open(p, "w", encoding="utf-8-sig", newline="") as f:
                w = csv.writer(f)
                w.writerow([self.tr(h) for h in head])
                if category.startswith("国家实体"):
                    w.writerows(rows)
                else:
                    w.writerows([("'" + value) if isinstance(value, str) and
                                  value.startswith(("=", "+", "-", "@", "\t", "\r")) else value
                                  for value in row] for row in rows)
            messagebox.showinfo(self.tr("完成"),
                                self.tr("已导出 %d 行：\n%s") % (len(rows), p))
        except Exception as exc:
            messagebox.showerror(self.tr("导出失败"), str(exc))


    def show_raw(self, tv):
        """双击灭亡/复国表的一行，看这条事件的原文。"""
        sel = tv.selection()
        if not sel:
            return
        vals = tv.item(sel[0], "values")
        raw = vals[-1] if vals else ""
        w = tk.Toplevel(self)
        w.title(self.tr("事件原文"))
        w.geometry("840x200")
        w.transient(self)
        t = tk.Text(w, wrap="word", font=(UI_FONT, 10), padx=10, pady=10)
        t.pack(fill="both", expand=True, padx=10, pady=(10, 4))
        t.insert("end", raw or self.tr("（无原文）"))
        t.configure(state="disabled")
        bar = ttk.Frame(w)
        bar.pack(fill="x", pady=(0, 8))

        def copy():
            w.clipboard_clear()
            w.clipboard_append(raw)
            self.status.set(self.tr("已复制到剪贴板"))

        ttk.Button(bar, text=self.tr("复制"), command=copy).pack(side="right", padx=10)
        ttk.Button(bar, text=self.tr("关闭"), command=w.destroy).pack(side="right")

    def show_notice(self):
        w = tk.Toplevel(self)
        w.title(self.tr("关于本工具"))
        w.geometry("680x430")
        w.transient(self)
        body = ttk.Frame(w, padding=12)
        body.pack(fill="both", expand=True)
        t = tk.Text(body, wrap="word", font=(UI_FONT, 10), padx=8, pady=8,
                    relief="flat", background="#fbfbfb")
        t.pack(fill="both", expand=True)
        txt = notice.NOTICE.get(self.lang) or notice.NOTICE["zh"]
        t.insert("end", txt)
        NOTE = "AI 翻译，如有不准请您反馈；如因翻译问题导致冒犯，绝非作者本意，提前向您致歉。"
        if self.lang != "zh":
            t.insert("end", "\n\n" + NOTE + "\n" + i18n.get(self.lang, NOTE))
        t.insert("end", "\n\n" + APP_TITLE)
        t.configure(state="disabled")
        ttk.Button(w, text=self.tr("关闭"), command=w.destroy).pack(pady=(0, 10))
        return w

    def show_help(self):
        w = tk.Toplevel(self)
        w.title(self.tr("语言支持说明"))
        w.geometry("620x330")
        w.transient(self)
        body = ttk.Frame(w, padding=12)
        body.pack(fill="both", expand=True)
        t = tk.Text(body, wrap="word", font=(UI_FONT, 10), padx=8, pady=8,
                    relief="flat", background="#fbfbfb")
        t.pack(fill="both", expand=True)
        t.insert("end", notice.TIP.get(self.lang) or notice.TIP["zh"])
        t.configure(state="disabled")
        ttk.Button(w, text=self.tr("关闭"), command=w.destroy).pack(pady=(0, 10))


def entities_dur(self):
    out = []
    for name, e in self.ents.items():
        out.append((name, self.lifecycle(e)["dur"]))
    return out


Analysis.entities_dur = entities_dur


def selftest(path, out=None):
    if not os.path.isfile(path):
        msg = "找不到日志文件：%s\n" % path
        sys.stderr.write(msg)
        if out:
            with open(out, "w", encoding="utf-8") as f:
                f.write(msg)
        return
    an = Analysis()
    ok = an.run(path)
    ents = an.entity_rows()
    msg = ("ok=%s lines=%d headers=%d events=%d unknown=%d entities=%d deaths=%d restores=%d\n"
           "top=%s\n") % (
        ok, an.lines, an.headers, an.total, an.unknown, len(an.ents),
        sum(len(e.deaths) for e in an.ents.values()),
        len(an.restoration_rows()),
        ents[0][0] if ents else "-")
    sys.stdout.write(msg)
    if out:
        with open(out, "w", encoding="utf-8") as f:
            f.write(msg)


# 统一两个入口的判定逻辑（实体/周期/残缺修复/导出列）
# 注意：直接 `python app.py` 时本模块名是 __main__，core_patch 里 `import app`
# 会再加载一份副本，补丁就打到副本上了；先把 __main__ 注册成 app 再导入。
if __name__ == "__main__":
    sys.modules.setdefault("app", sys.modules["__main__"])
try:
    import core_patch  # noqa: F401
except Exception:
    pass


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--selftest":
        selftest(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
    else:
        app = App()
        if len(sys.argv) > 1 and os.path.isfile(sys.argv[1]):
            app.path_var.set(sys.argv[1])
            app.btn_run.configure(state="normal")
        app.mainloop()







