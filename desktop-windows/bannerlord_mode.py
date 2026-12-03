# -*- coding: utf-8 -*-
"""Mount & Blade II: Bannerlord dedicated chronicle analyzer & UI panel.

Works in tandem with HullCityModPack's Encyclopedia Home button
("告诉我这里发生了什么"), reading the standardized `#!BLCHRONICLE v1`
JSONL-in-.txt export with zero regex ambiguity.
"""

from collections import Counter, defaultdict
import csv
import json
import os
from pathlib import Path
import re
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter import font as tkfont

import export_guard
from filename_tools import export_name, middle_ellipsis


_RE_LOC_PREFIX = re.compile(r"\{\=[A-Za-z0-9_\-\.]+\}")
_RE_LINK_TAG = re.compile(r"</?a(?:\s+[^>]*)?>", re.IGNORECASE)
_RE_MULTI_SPACE = re.compile(r"[ \t]{2,}")
_RE_CE_RENOWN_LOST = re.compile(r"拥有\s*lost\s*(\d+(?:\.\d+)?)\s*声望", re.IGNORECASE)
_RE_CE_RENOWN_GAIN = re.compile(r"拥有\s*gained\s*(\d+(?:\.\d+)?)\s*声望", re.IGNORECASE)
_RE_CE_SKILL_MIXED = re.compile(r"在\s*(.+?)\s*中具有\s*(lost|gained)\s*(\d+)\s*levels?", re.IGNORECASE)
_RE_CE_TRAIT_MIXED = re.compile(r"已成为\s*(more|less)\s*，对\s*(.+?)\.", re.IGNORECASE)
_RE_CE_REL_MIXED = re.compile(r"关系已\s*(increased|decreased?)\s*，由\s*(\d+)\s*增加到\s*(-?\d+)\s*，并有\s*(.+?)\.", re.IGNORECASE)
_RE_DUEL_RENOWN_INF = re.compile(r"You have gained\s+(\d+(?:\.\d+)?)\s+renown and influence\.?", re.IGNORECASE)
_RE_DUEL_RENOWN = re.compile(r"You have gained\s+(\d+(?:\.\d+)?)\s+renown\.?", re.IGNORECASE)
_RE_LWN_QUEST_FAIL = re.compile(r"You have failed the mission disgracefully\.?", re.IGNORECASE)


def normalize_chronicle_text(raw):
    """Strip engine markup and repair known mixed CN/EN third-party mod strings on load."""
    if not raw:
        return ""
    s = str(raw)
    if "{=" in s:
        s = _RE_LOC_PREFIX.sub("", s)
    if "{newline}" in s or "{NEWLINE}" in s:
        s = s.replace("{newline}", " ").replace("{NEWLINE}", " ")
    if "<a" in s or "</a" in s or "<A" in s or "</A" in s:
        s = _RE_LINK_TAG.sub("", s)
    s = s.replace("\r", " ").replace("\n", " ")

    low = s.lower()
    if "lost" in low or "gained" in low:
        s = _RE_CE_RENOWN_LOST.sub(r"损失了 \1 点声望", s)
        s = _RE_CE_RENOWN_GAIN.sub(r"获得了 \1 点声望", s)
        s = _RE_CE_SKILL_MIXED.sub(
            lambda m: f"的 {m.group(1).strip()} 技能{'降低了' if m.group(2).lower() == 'lost' else '提升了'} {m.group(3)} 级",
            s,
        )
        s = _RE_DUEL_RENOWN_INF.sub(r"获得了 \1 点声望与影响力", s)
        s = _RE_DUEL_RENOWN.sub(r"获得了 \1 点声望", s)
    if "more" in low or "less" in low:
        s = _RE_CE_TRAIT_MIXED.sub(
            lambda m: f"的 {m.group(2).strip()} 特质{'有所增强' if m.group(1).lower() == 'more' else '有所减弱'}。",
            s,
        )
    if "increase" in low or "decrease" in low:
        s = _RE_CE_REL_MIXED.sub(
            lambda m: f"与 {m.group(4).strip()} 的关系{'提升了' if m.group(1).lower().startswith('inc') else '降低了'} {m.group(2)}（当前：{m.group(3)}）。",
            s,
        )
    if "disgracefully" in low:
        s = _RE_LWN_QUEST_FAIL.sub("委托任务未能完成。", s)

    if "（" in s:
        for old_enum, cn_enum in (
            ("（Transfer）", "（押解入狱）"),
            ("（SettlementCapture）", "（破城被俘）"),
            ("（ByKingDecision）", "（君主分封）"),
            ("（BySiege）", "（攻城易主）"),
            ("（ByRebellion）", "（叛乱易主）"),
            ("（ByBarter）", "（交易易主）"),
            ("（ByClanDestroyed）", "（家族覆灭）"),
            ("（Lost）", "（失踪/离世）"),
            ("（DiedInBattle）", "（战死沙场）"),
            ("（DiedOfOldAge）", "（寿终正寝）"),
            ("（Executed）", "（被处决）"),
            ("（Murdered）", "（遇刺身亡）"),
            ("（DiedInLabor）", "（难产离世）"),
        ):
            if old_enum in s:
                s = s.replace(old_enum, cn_enum)

    return _RE_MULTI_SPACE.sub(" ", s).strip()


UI_FONT = os.environ.get("TIMELINE_UI_FONT") or "Microsoft YaHei UI"
MONO_FONT = os.environ.get("TIMELINE_MONO_FONT") or "Consolas"


BATTLE_TYPE_LABELS = {
    "field": "野战会战",
    "naval": "海战/舰队会战",
    "siege_assault": "攻城强攻",
    "siege_outside": "解围野战",
    "siege_ambush": "围城伏击",
    "sally_out": "守军突围",
    "raid": "村庄劫掠战",
    "hideout": "藏身处突袭",
}

EVENT_CAT_LABELS = {
    "WAR_DECLARE": "宣战",
    "PEACE_MAKE": "停战议和",
    "SIEGE_START": "发起围城",
    "FIEF_CAPTURE": "攻城夺地",
    "FIEF_TRANSFER": "领地易主",
    "SIEGE_AFTERMATH": "破城处置",
    "REBELLION": "城池叛乱",
    "HERO_EXECUTED": "处决斩首",
    "HERO_KILLED": "领主阵亡/去世",
    "HERO_CAPTURED": "俘虏领主",
    "HERO_RELEASED": "释放/脱困",
    "CLAN_DEFECT": "家族叛逃/变节",
    "MERC_CHANGE": "佣兵签约/解约",
    "KINGDOM_CREATE": "建立王国",
    "KINGDOM_DESTROY": "王国覆灭",
    "CLAN_DESTROY": "家族灭绝",
    "VILLAGE_RAID": "劫掠村庄",
    "ARMY_GATHER": "集结军团",
    "PLAYER_BATTLE": "主角战役",
    "PARTY_DESTROYED": "部队覆灭",
    "ALLIANCE": "结盟/解盟",
    "CALL_TO_WAR": "召唤参战协议",
    "TRADE_AGREEMENT": "王国贸易协定",
    "LEADER_CHANGED": "族长/王位更替",
    "PLAYER_SUCCESSION": "主角王朝换代",
    "PLAYER_RETIRED": "主角功成隐退",
    "ROYAL_OVERRULE": "君主强权否决",
    "FIEF_CLAIM": "宣称封地",
    "ARMY_DISPERSE": "军团解散/溃散",
    "HERO_FUGITIVE": "领主流亡逃匿",
    "HERO_MARRIED": "联姻成婚",
    "HERO_PREGNANT": "身怀有孕",
    "HERO_CHILDBIRTH": "分娩产子",
    "HERO_BORN": "新生命诞生",
    "TOURNAMENT": "竞技大会夺冠",
    "KINGDOM_DECISION": "王国决议",
    "PREBATTLE_SACRIFICE": "战前祭旗/反斩",
    "PREBATTLE_DUEL": "阵前单挑决斗",
    "PREBATTLE_SURRENDER": "阵前迫降/献城",
    "PUBLIC_EXECUTION": "城池公开处决",
    "CAMP_RIOT": "强征营啸兵变",
    "ENVOY_RAID": "钦差奇袭攻城",
    "DIPLO_PACT": "外交条约",
    "CIVIL_WAR": "王国内战",
    "BANDIT_KINGDOM": "强盗建国",
    "BANDIT_KINGDOM_JOIN": "加入强盗王国",
    "BANDIT_KINGDOM_LEAVE": "脱离强盗王国",
    "BANDIT_SUBFACTION_SWITCH": "强盗派系选择/切换",
    "BANDIT_TRUCE_SIGN": "缔结强盗休战",
    "BANDIT_TRUCE_BREAK": "撕毁强盗休战",
    "BANDIT_ELITE_RECRUIT": "招募强盗精锐",
    "BANDIT_SIEGE_BRIBE": "买通强盗围城",
    "PRISONER_REVOLT": "囚犯暴动",
    "BATTLEFIELD_DUEL": "战场单挑决斗",
    "WORLD_EVENT": "动态世界事件",
    "ROGUE_CONTRACT": "地下契约",
    "ASSASSINATION": "潜行/密谋暗杀",
    "CAPTIVITY_DEATH": "囚禁虐待/反杀致死",
    "MOD_DRAMA": "领主秘闻/俘虏事件",
    "THIRD_PARTY_LOG": "模组世界史录",
    # Schema v3 world, governance, dungeon & diplomacy events
    "DUNGEON_DETENTION": "领主下狱关押",
    "HERO_IMPRISONED": "领主押入地牢",
    "HERO_RANSOM_SOLD": "战俘赎买/发卖",
    "KINGDOM_RENAME": "王国改换国号",
    "CLAN_RENAME": "家族更名",
    "CLAN_TIER_UP": "家族升阶",
    "CLAN_CREATED": "新家族创立",
    "RULING_CLAN_CHANGED": "执政家族更替",
    "PRISONER_SOLD": "战俘赎买/发卖",
    "PRISONER_DONATED": "战俘移交地牢",
    "REBELLION_WARNING": "城池叛乱预警",
    "DIPLOMACY_CIVIL_WAR": "王国内战起义",
    "DIPLOMACY_NAP": "互不侵犯条约",
    "DIPLOMACY_FIEF_GRANT": "赏赐封地",
    # Fine-grained ruler-only events (Hero.MainHero ONLY)
    "RULER_CLAN_TIER": "主角家族升阶",
    "RULER_RENOWN": "主角声望变动",
    "RULER_PIT_FIGHT": "地下搏击赛",
    "RULER_DUEL": "主角单挑对决",
    "RULER_ASSET": "主角资产变动",
    "RULER_SPY": "主角发起间谍阴谋",
    "RULER_SPY_OUTCOME": "间谍阴谋结果",
    "RULER_SPY_VICTIM": "主角遭间谍暗算",
    "RULER_CAROUSING_SIMPLE": "酒馆寻欢（平稳）",
    "RULER_CAROUSING_DETAIL": "酒馆寻欢（特殊事件）",
    "RULER_PROSTITUTION_SIMPLE": "卖身接客（平稳）",
    "RULER_PROSTITUTION_DETAIL": "卖身接客（特殊事件）",
    "RULER_PERSONAL": "主角个人遭遇",
    "RULER_PERSONAL_DETAIL": "主角私事秘闻",
    "RULER_ARMY_MORALE": "犒军提振士气",
    "RULER_ARMY_MOD": "战地强征/军团异动",
    "RULER_BANDIT": "强盗收编/买路",
    "RULER_BANDIT_PAYOFF": "强盗买路/破财消灾",
    "RULER_BARTER": "重大易物协议",
    "RULER_QUEST": "主角委托任务",
    "RULER_TOURNAMENT": "主角竞技大会",
    "RULER_HIDEOUT": "清剿强盗藏身处",
    "RULER_ALLEY": "帮派街区经营",
    "RULER_FAMILY": "王室/家族成员",
    "RULER_COMPANION": "同伴入队/离队",
    "RULER_TRAIT": "主角特质变动",
    "RULER_CRIME": "犯罪度变动",
    "RULER_DESERTION": "战阵脱逃",
    "RULER_BATTLE_DESERT": "战阵临阵脱逃",
    "RULER_ARMY": "主角军团动向",
    "RULER_BOARDGAME": "酒馆棋局博弈",
    "RULER_WOUNDED": "主角负伤",
    "RULER_CAPTIVITY": "主角被俘/越狱",
    "RULER_DONATION": "赈济城池粮草",
    "RULER_CONSCRIPTION": "战地强征战俘",
    "HERO_FALLEN": "英雄陨落",
    "FILE_RECREATED": "史录流重建提示",
    "SL_ROLLBACK_ARCHIVE": "读档回溯记录",
}

EVENT_GROUP_MAP = {
    "全部事件": None,
    "统治者个人纪事": {
        "RULER_CLAN_TIER", "RULER_RENOWN", "RULER_PIT_FIGHT", "RULER_DUEL", "RULER_ASSET",
        "RULER_SPY", "RULER_SPY_OUTCOME", "RULER_SPY_VICTIM",
        "RULER_CAROUSING_SIMPLE", "RULER_CAROUSING_DETAIL",
        "RULER_PROSTITUTION_SIMPLE", "RULER_PROSTITUTION_DETAIL",
        "RULER_PERSONAL_DETAIL", "RULER_ARMY_MORALE", "RULER_ARMY_MOD", "RULER_BANDIT", "RULER_BANDIT_PAYOFF",
        "BANDIT_KINGDOM_JOIN", "BANDIT_KINGDOM_LEAVE", "BANDIT_SUBFACTION_SWITCH",
        "BANDIT_TRUCE_SIGN", "BANDIT_TRUCE_BREAK", "BANDIT_ELITE_RECRUIT", "BANDIT_SIEGE_BRIBE",
        "RULER_BARTER", "RULER_QUEST", "RULER_TOURNAMENT", "RULER_HIDEOUT",
        "RULER_ALLEY", "RULER_FAMILY", "RULER_COMPANION", "RULER_TRAIT",
        "RULER_CRIME", "RULER_DESERTION", "RULER_BATTLE_DESERT", "RULER_ARMY", "RULER_BOARDGAME",
        "RULER_WOUNDED", "RULER_CAPTIVITY", "RULER_DONATION", "RULER_CONSCRIPTION",
    },
    "战争外交": {
        "WAR_DECLARE", "PEACE_MAKE", "ALLIANCE", "CALL_TO_WAR", "TRADE_AGREEMENT",
        "DIPLO_PACT", "CIVIL_WAR", "KINGDOM_DECISION", "ROYAL_OVERRULE",
        "DIPLOMACY_CIVIL_WAR", "DIPLOMACY_NAP", "DIPLOMACY_FIEF_GRANT", "RULING_CLAN_CHANGED",
    },
    "攻城夺地": {"SIEGE_START", "FIEF_CAPTURE", "FIEF_TRANSFER", "FIEF_CLAIM", "SIEGE_AFTERMATH", "REBELLION", "REBELLION_WARNING", "PRISONER_REVOLT", "ENVOY_RAID"},
    "会战与军团": {"PLAYER_BATTLE", "PARTY_DESTROYED", "ARMY_GATHER", "ARMY_DISPERSE", "RULER_ARMY", "RULER_ARMY_MORALE", "RULER_ARMY_MOD", "RULER_CONSCRIPTION", "RULER_BATTLE_DESERT"},
    "阵前祭旗与单挑": {"PREBATTLE_SACRIFICE", "PREBATTLE_DUEL", "PREBATTLE_SURRENDER", "BATTLEFIELD_DUEL", "RULER_DUEL", "RULER_PIT_FIGHT"},
    "城防处决与兵变": {"PUBLIC_EXECUTION", "CAMP_RIOT", "PRISONER_REVOLT"},
    "领主生死与斩首": {"HERO_EXECUTED", "HERO_KILLED", "PUBLIC_EXECUTION", "CAPTIVITY_DEATH", "ASSASSINATION"},
    "俘虏与下狱": {"HERO_CAPTURED", "HERO_RELEASED", "HERO_FUGITIVE", "CAPTIVITY_DEATH", "MOD_DRAMA", "DUNGEON_DETENTION", "PRISONER_SOLD", "PRISONER_DONATED", "RULER_CAPTIVITY"},
    "间谍与暗算": {"RULER_SPY", "RULER_SPY_OUTCOME", "RULER_SPY_VICTIM", "ASSASSINATION", "ROGUE_CONTRACT"},
    "资产与政体沿革": {"RULER_ASSET", "RULER_ALLEY", "RULER_BARTER", "KINGDOM_RENAME", "CLAN_RENAME", "CLAN_TIER_UP", "CLAN_CREATED"},
    "家族叛逃与佣兵": {"CLAN_DEFECT", "MERC_CHANGE", "CLAN_DESTROY", "KINGDOM_CREATE", "KINGDOM_DESTROY", "BANDIT_KINGDOM", "BANDIT_KINGDOM_JOIN", "BANDIT_KINGDOM_LEAVE", "BANDIT_SUBFACTION_SWITCH", "CIVIL_WAR", "DIPLOMACY_CIVIL_WAR", "LEADER_CHANGED", "RULING_CLAN_CHANGED", "PLAYER_SUCCESSION", "PLAYER_RETIRED"},
    "强盗王国与绿林": {"BANDIT_KINGDOM", "BANDIT_KINGDOM_JOIN", "BANDIT_KINGDOM_LEAVE", "BANDIT_SUBFACTION_SWITCH", "BANDIT_TRUCE_SIGN", "BANDIT_TRUCE_BREAK", "BANDIT_ELITE_RECRUIT", "BANDIT_SIEGE_BRIBE", "RULER_BANDIT", "RULER_HIDEOUT", "ROGUE_CONTRACT"},
    "村庄劫掠": {"VILLAGE_RAID"},
    "世界模组事件": {"DIPLO_PACT", "CIVIL_WAR", "DIPLOMACY_CIVIL_WAR", "DIPLOMACY_NAP", "DIPLOMACY_FIEF_GRANT", "BANDIT_KINGDOM", "BANDIT_KINGDOM_JOIN", "BANDIT_KINGDOM_LEAVE", "BANDIT_SUBFACTION_SWITCH", "BANDIT_TRUCE_SIGN", "BANDIT_TRUCE_BREAK", "BANDIT_ELITE_RECRUIT", "BANDIT_SIEGE_BRIBE", "PRISONER_REVOLT", "BATTLEFIELD_DUEL", "WORLD_EVENT", "ROGUE_CONTRACT", "ASSASSINATION", "CAPTIVITY_DEATH", "MOD_DRAMA", "THIRD_PARTY_LOG"},
    "社会与大事": {"HERO_MARRIED", "HERO_PREGNANT", "HERO_CHILDBIRTH", "HERO_BORN", "TOURNAMENT", "RULER_TOURNAMENT", "RULER_RENOWN", "RULER_QUEST", "MOD_DRAMA", "WORLD_EVENT", "ROGUE_CONTRACT", "THIRD_PARTY_LOG"},
}

RULER_GROUP_MAP = {
    "全部主角记录": None,
    "参战战役": {"PLAYER_BATTLE_ROW"},
    "声望与单挑/搏击": {"RULER_CLAN_TIER", "RULER_RENOWN", "RULER_DUEL", "RULER_PIT_FIGHT", "PREBATTLE_DUEL", "BATTLEFIELD_DUEL", "TOURNAMENT", "RULER_TOURNAMENT", "CLAN_TIER_UP"},
    "资产与贸易": {"RULER_ASSET", "RULER_ALLEY", "RULER_BARTER", "RULER_DONATION"},
    "间谍与暗算": {"RULER_SPY", "RULER_SPY_OUTCOME", "RULER_SPY_VICTIM", "ASSASSINATION", "ROGUE_CONTRACT"},
    "寻欢/卖身/私事": {
        "RULER_CAROUSING_SIMPLE", "RULER_CAROUSING_DETAIL",
        "RULER_PROSTITUTION_SIMPLE", "RULER_PROSTITUTION_DETAIL",
        "RULER_PERSONAL_DETAIL", "RULER_ARMY_MORALE",
        "HERO_MARRIED", "HERO_PREGNANT", "HERO_CHILDBIRTH", "HERO_BORN", "RULER_FAMILY",
    },
    "被俘/脱困/处决": {
        "RULER_CAPTIVITY", "HERO_CAPTURED", "HERO_RELEASED", "HERO_EXECUTED",
        "PREBATTLE_SACRIFICE", "PREBATTLE_SURRENDER", "PUBLIC_EXECUTION",
        "DUNGEON_DETENTION", "CAPTIVITY_DEATH",
    },
    "任务/军团/江湖": {
        "RULER_QUEST", "RULER_BANDIT", "RULER_BANDIT_PAYOFF", "RULER_HIDEOUT", "RULER_ARMY", "RULER_ARMY_MOD",
        "BANDIT_KINGDOM_JOIN", "BANDIT_KINGDOM_LEAVE", "BANDIT_SUBFACTION_SWITCH",
        "BANDIT_TRUCE_SIGN", "BANDIT_TRUCE_BREAK", "BANDIT_ELITE_RECRUIT", "BANDIT_SIEGE_BRIBE",
        "RULER_COMPANION", "RULER_TRAIT", "RULER_CRIME", "RULER_WOUNDED",
        "RULER_DESERTION", "RULER_BATTLE_DESERT", "RULER_BOARDGAME", "RULER_CONSCRIPTION",
        "KINGDOM_CREATE", "KINGDOM_RENAME", "CLAN_RENAME", "CLAN_DEFECT", "MERC_CHANGE",
    },
}


def _ruler_section_label(cat):
    if cat == "PLAYER_BATTLE_ROW":
        return "参战战役"
    for grp_name, cats in RULER_GROUP_MAP.items():
        if cats and cat in cats:
            return grp_name
    return "主角相关"

DEATH_CAUSE_LABELS = {
    "execution": "被处决斩首",
    "battle": "战死沙场",
    "wounds": "重伤/营啸致死",
    "old_age": "自然老死",
    "labor": "难产去世",
    "murder": "遇刺身亡",
    "lost": "失踪/失陷",
    "other": "其他原因",
}


def find_default_export_dir():
    """Locate the standard directory where the Bannerlord mod saves chronicle files."""
    candidates = []
    home = Path.home()
    candidates.append(home / "Documents" / "Mount and Blade II Bannerlord" / "ChronicleExports")
    userprofile = os.environ.get("USERPROFILE")
    if userprofile:
        candidates.append(Path(userprofile) / "Documents" / "Mount and Blade II Bannerlord" / "ChronicleExports")
    localapp = os.environ.get("LOCALAPPDATA")
    if localapp:
        candidates.append(Path(localapp) / "TimelineAnalyzer" / "BannerlordExports")

    for d in candidates:
        if d.is_dir():
            return d
    return candidates[0]


def find_latest_export_file():
    """Return path to bannerlord_chronicle_latest.txt (or newest matching export) if present."""
    d = find_default_export_dir()
    latest = d / "bannerlord_chronicle_latest.txt"
    if latest.is_file():
        return str(latest)
    if d.is_dir():
        txts = sorted(d.glob("bannerlord_chronicle_*.txt"), key=lambda p: p.stat().st_mtime, reverse=True)
        if txts:
            return str(txts[0])
    return ""


def _pair_key(f1, f2):
    a, b = (f1 or "").strip(), (f2 or "").strip()
    return (a, b) if a <= b else (b, a)


def _war_intensity(total_cas, total_sieges, total_raids, duration_days):
    score = total_cas + total_sieges * 400 + total_raids * 60
    if total_sieges >= 5 or total_cas >= 8000 or score >= 10000:
        return "灭国级血战"
    if total_sieges >= 2 or total_cas >= 3000 or score >= 4000:
        return "全面大战"
    if total_sieges >= 1 or total_cas >= 1200 or total_raids >= 5:
        return "焦土拉锯"
    if total_cas >= 300 or total_raids >= 2 or duration_days >= 30:
        return "局部冲突"
    return "边境摩擦"


def _war_balance_label(f1, f2, cas1, cas2, sieges1, sieges2, raids1, raids2):
    # Positive advantage favors f1 (f1 inflicted more casualties on f2, captured more sieges)
    adv1 = (cas2 - cas1) + (sieges1 - sieges2) * 500 + (raids1 - raids2) * 80
    if adv1 >= 1500:
        return f"{f1} 压倒性优势"
    if adv1 >= 400:
        return f"{f1} 占优"
    if adv1 <= -1500:
        return f"{f2} 压倒性优势"
    if adv1 <= -400:
        return f"{f2} 占优"
    return "势均力敌"


class BannerlordAnalysis:
    """Dedicated structured analyzer for `#!BLCHRONICLE v1` Bannerlord exports."""

    def __init__(self):
        self.path = ""
        self.meta = {}
        self.meta_events = []
        self.kingdoms = []
        self.clans = []
        self.settlements = []
        self.stances = []
        self.fallen_heroes = []
        self.battles = []
        self.events = []
        self.total_lines = 0
        self.bad_lines = 0

        # Derived indices & tables
        self.war_rows = []
        self.battle_rows = []
        self.settlement_rows = []
        self.kingdom_rows = []
        self.clan_rows = []
        self.fallen_rows = []
        self.event_rows = []
        self.ruler_rows = []
        self.ruler_summary = {}

        self._war_meta = []
        self._settlement_stats = {}
        self._kingdom_stats = {}
        self._executioner_counts = Counter()
        self._battle_killer_counts = Counter()

    def load(self, path, progress=None):
        self.path = path
        has_header = False
        n = 0
        with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
            for raw in f:
                n += 1
                if progress and n % 5000 == 0:
                    progress(n)
                line = raw.strip()
                if not line:
                    continue
                if line.startswith("#!BLCHRONICLE"):
                    has_header = True
                    continue
                if line.startswith("#"):
                    continue
                try:
                    rec = json.loads(line)
                except Exception:
                    self.bad_lines += 1
                    continue
                if not isinstance(rec, dict):
                    self.bad_lines += 1
                    continue
                rtype = rec.get("t")
                if rtype == "META":
                    self.meta = rec
                    has_header = True
                elif rtype == "META_EVENT":
                    self.meta_events.append(rec)
                elif rtype == "KINGDOM":
                    self.kingdoms.append(rec)
                elif rtype == "CLAN":
                    self.clans.append(rec)
                elif rtype == "SETTLEMENT":
                    self.settlements.append(rec)
                elif rtype == "STANCE":
                    self.stances.append(rec)
                elif rtype == "HERO_FALLEN":
                    self.fallen_heroes.append(rec)
                elif rtype == "BATTLE":
                    self.battles.append(rec)
                elif rtype == "EVENT":
                    if rec.get("text"):
                        rec["text"] = normalize_chronicle_text(rec.get("text"))
                    self.events.append(rec)
                else:
                    self.bad_lines += 1

        self.total_lines = n
        if not has_header and not self.meta and not self.kingdoms and not self.events:
            raise ValueError(
                "这不是《骑马与砍杀二》标准化编年史文件（缺少 #!BLCHRONICLE 文件头）。\n"
                "请先在游戏内的「百科全书首页」点击「告诉我这里发生了什么」导出文件。"
            )
        self._dedup_bug_residue()
        self._build_analytics()
        return True

    def _dedup_bug_residue(self):
        """Auto-clean historical bug residue and duplicate records on load.
        1. Drops spurious ClanTier:0 ('晋升至 0 级') caused by third-party ResetClanRenown() tricks.
        2. Keeps only the earliest occurrence of each (clan, tier) for RULER_CLAN_TIER / CLAN_TIER_UP.
        3. Deduplicates exact same-day identical events left over from prior overlapping mod hooks.
        """
        cleaned = []
        seen_clan_tier = set()
        seen_same_day = set()
        last_forced_conception_day = {}
        self.deduped_events_count = 0

        for ev in self.events:
            cat = ev.get("cat") or ""
            det = ev.get("detail") or ""
            txt = ev.get("text") or ""
            day_i = int(ev.get("day") or 0)

            if cat in ("RULER_CLAN_TIER", "CLAN_TIER_UP"):
                if det.lower() == "clantier:0" or "晋升至 0 级" in txt:
                    self.deduped_events_count += 1
                    continue
                clan_key = (ev.get("b_id") or ev.get("b") or ev.get("hero_id") or ev.get("hero") or "").strip()
                tier_key = (clan_key, det or txt)
                if tier_key in seen_clan_tier:
                    self.deduped_events_count += 1
                    continue
                seen_clan_tier.add(tier_key)

            # Collapse daily repeated CaptivityEvents:ForcedConception spam for an already-pregnant hero
            if det == "CaptivityEvents:ForcedConception" or ("囚禁强迫后果" in txt and "羁押期间受孕" in txt):
                hkey = (ev.get("hero_id") or ev.get("hero") or "").strip() or txt
                prev_day = last_forced_conception_day.get(hkey)
                if prev_day is not None and 0 <= (day_i - prev_day) <= 22:
                    self.deduped_events_count += 1
                    continue
                last_forced_conception_day[hkey] = day_i

            sem_key = (
                day_i,
                cat,
                (ev.get("a_id") or ev.get("a") or "").strip(),
                (ev.get("b_id") or ev.get("b") or "").strip(),
                (ev.get("place_id") or ev.get("place") or "").strip(),
                (ev.get("hero_id") or ev.get("hero") or "").strip(),
                txt.strip(),
            )
            if sem_key in seen_same_day:
                self.deduped_events_count += 1
                continue
            seen_same_day.add(sem_key)
            cleaned.append(ev)

        self.events = cleaned

    def _build_analytics(self):
        cur_day = int(self.meta.get("campaign_day") or 0)
        player_name = self.meta.get("player_name") or ""

        # Schema v3 ID -> current display name maps (preserves continuity across mid-campaign renames)
        k_id_to_name = {}
        for k in self.kingdoms:
            kid = (k.get("id") or "").strip()
            knm = (k.get("name") or "").strip()
            if kid and knm:
                k_id_to_name[kid] = knm
        s_id_to_name = {}
        for s in self.settlements:
            sid = (s.get("id") or "").strip()
            snm = (s.get("name") or "").strip()
            if sid and snm:
                s_id_to_name[sid] = snm

        def _resolve_k(name_val, id_val):
            kid = (id_val or "").strip()
            if kid and kid in k_id_to_name:
                return k_id_to_name[kid]
            return (name_val or "").strip()

        def _resolve_s(name_val, id_val):
            sid = (id_val or "").strip()
            if sid and sid in s_id_to_name:
                return s_id_to_name[sid]
            return (name_val or "").strip()

        # 1. Settlement history stats from events & battles
        set_stats = defaultdict(lambda: {
            "captures": 0, "transfers": 0, "sieges": 0, "rebellions": 0,
            "battles": 0, "last_capture": "", "events": []
        })
        # Kingdom stats from events & stances
        k_stats = defaultdict(lambda: {
            "gained_fiefs": 0, "lost_fiefs": 0, "cas_inflicted": 0, "cas_taken": 0,
            "clans_in": 0, "clans_out": 0, "wars_declared": 0, "peaces": 0,
            "raids_done": 0, "raids_suffered": 0, "battles": 0, "battles_won": 0
        })

        # Also merge HERO_KILLED / HERO_EXECUTED events into fallen heroes if not present
        fallen_by_name = {}
        for h in self.fallen_heroes:
            nm = (h.get("name") or "").strip()
            if nm:
                fallen_by_name[nm] = dict(h)

        for ev in self.events:
            cat = ev.get("cat") or ""
            a = _resolve_k(ev.get("a"), ev.get("a_id"))
            b = _resolve_k(ev.get("b"), ev.get("b_id"))
            place = _resolve_s(ev.get("place"), ev.get("place_id"))
            hero = ev.get("hero") or ""
            hero2 = ev.get("hero2") or ""

            if place:
                st = set_stats[place]
                st["events"].append(ev)
                if cat == "FIEF_CAPTURE":
                    st["captures"] += 1
                    st["last_capture"] = f"{ev.get('date', '')} {a} 攻克（原属 {b}）"
                elif cat == "FIEF_TRANSFER":
                    st["transfers"] += 1
                elif cat == "SIEGE_START":
                    st["sieges"] += 1
                elif cat == "REBELLION":
                    st["rebellions"] += 1

            if cat == "FIEF_CAPTURE":
                if a:
                    k_stats[a]["gained_fiefs"] += 1
                if b:
                    k_stats[b]["lost_fiefs"] += 1
            elif cat == "WAR_DECLARE":
                if a:
                    k_stats[a]["wars_declared"] += 1
            elif cat == "PEACE_MAKE":
                if a:
                    k_stats[a]["peaces"] += 1
                if b:
                    k_stats[b]["peaces"] += 1
            elif cat == "CLAN_DEFECT":
                if a and a not in ("独立", "独立/无归属", "无归属"):
                    k_stats[a]["clans_in"] += 1
                if b and b not in ("独立", "独立/无归属", "无归属"):
                    k_stats[b]["clans_out"] += 1
            elif cat in ("HERO_EXECUTED", "HERO_KILLED") and hero:
                detail_str = ev.get("detail") or ""
                cause = "execution" if cat == "HERO_EXECUTED" else (
                    "wounds" if "Wounded" in detail_str else (
                        "battle" if "Battle" in detail_str else "other"
                    )
                )
                if hero not in fallen_by_name:
                    fallen_by_name[hero] = {
                        "name": hero,
                        "clan": "",
                        "faction": b,
                        "culture": "",
                        "age": 0,
                        "cause": cause,
                        "killer": hero2,
                        "killer_faction": a,
                        "death_day": ev.get("day", 0),
                        "death_date": ev.get("date", ""),
                        "text": ev.get("text", ""),
                    }
                else:
                    if ev.get("text") and not fallen_by_name[hero].get("text"):
                        fallen_by_name[hero]["text"] = ev.get("text")
                    if hero2 and not fallen_by_name[hero].get("killer"):
                        fallen_by_name[hero]["killer"] = hero2

        # Track battles per settlement & kingdom
        for b in self.battles:
            place = _resolve_s(b.get("settlement"), b.get("settlement_id"))
            if place:
                set_stats[place]["battles"] += 1
            af = _resolve_k(b.get("atk_faction"), b.get("atk_faction_id"))
            df = _resolve_k(b.get("def_faction"), b.get("def_faction_id"))
            w = b.get("winner") or ""
            if af:
                k_stats[af]["battles"] += 1
                if w == "atk":
                    k_stats[af]["battles_won"] += 1
            if df:
                k_stats[df]["battles"] += 1
                if w == "def":
                    k_stats[df]["battles_won"] += 1

        # Build fallen hero counters & rows
        self._executioner_counts.clear()
        self._battle_killer_counts.clear()
        self.fallen_rows = []
        sorted_fallen = sorted(
            fallen_by_name.values(),
            key=lambda x: (x.get("cause") != "execution", x.get("cause") != "battle", -(x.get("death_day") or 0))
        )
        for h in sorted_fallen:
            cause = h.get("cause") or "other"
            killer = (h.get("killer") or "").strip()
            if cause == "execution" and killer:
                self._executioner_counts[killer] += 1
            elif cause == "battle" and killer:
                self._battle_killer_counts[killer] += 1
            self.fallen_rows.append([
                h.get("name") or "",
                h.get("clan") or "—",
                h.get("faction") or "—",
                h.get("culture") or "—",
                ("%.1f" % h.get("age")) if h.get("age") else "—",
                DEATH_CAUSE_LABELS.get(cause, cause),
                killer or "—",
                h.get("killer_faction") or "—",
                h.get("death_date") or "—",
                h.get("text") or h.get("death_mark") or "",
            ])

        # 2. War Ledger rows (STANCE + battle/event backfill for Bandit Kingdom / non-vanilla stances)
        # Map bandit/vassal clan ids & names to their current kingdom so bandit-kingdom battles aggregate accurately
        clan_to_kingdom = {}
        for c in self.clans:
            ck = c.get("kingdom") or ""
            if not ck or ck in ("无归属", "独立家族"):
                continue
            cid = c.get("id") or ""
            cname = c.get("name") or ""
            if cid:
                clan_to_kingdom[cid] = ck
            if cname and cname not in clan_to_kingdom:
                clan_to_kingdom[cname] = ck

        def _resolve_war_faction(raw_name, raw_id=""):
            res = _resolve_k(raw_name, raw_id)
            if raw_id and raw_id in clan_to_kingdom:
                return clan_to_kingdom[raw_id]
            if res in clan_to_kingdom:
                return clan_to_kingdom[res]
            return res

        pair_battle_stats = defaultdict(lambda: {
            "cas": defaultdict(int),
            "sieges": defaultdict(int),
            "raids": defaultdict(int),
            "first_day": 0,
            "first_date": "",
        })
        for b in self.battles:
            btype = b.get("type") or ""
            # For field skirmishes, only use the battle's recorded faction (avoids counting years of
            # pre-kingdom wild looter skirmishes as Bandit Kingdom war casualties).
            # For siege_assault / raid, also resolve vassal bandit clans to their current kingdom.
            if btype in ("siege_assault", "raid"):
                af = _resolve_war_faction(b.get("atk_faction"), b.get("atk_faction_id"))
                df = _resolve_war_faction(b.get("def_faction"), b.get("def_faction_id"))
            else:
                af = _resolve_k(b.get("atk_faction"), b.get("atk_faction_id"))
                df = _resolve_k(b.get("def_faction"), b.get("def_faction_id"))
            if not af or not df or af == df:
                continue
            pk = _pair_key(af, df)
            ps = pair_battle_stats[pk]
            ac = int(b.get("atk_cas") or 0)
            dc = int(b.get("def_cas") or 0)
            ps["cas"][af] += ac
            ps["cas"][df] += dc
            winner = b.get("winner") or ""
            if btype == "siege_assault" and winner == "atk":
                ps["sieges"][af] += 1
            elif btype == "raid" and winner == "atk":
                ps["raids"][af] += 1
            bday = int(b.get("day") or 0)
            if bday > 0 and (ps["first_day"] == 0 or bday < ps["first_day"]):
                ps["first_day"] = bday
                ps["first_date"] = b.get("date") or ""

        for ev in self.events:
            cat = ev.get("cat") or ""
            if cat not in ("FIEF_CAPTURE", "VILLAGE_RAID"):
                continue
            ea = _resolve_war_faction(ev.get("a"), ev.get("a_id"))
            eb = _resolve_war_faction(ev.get("b"), ev.get("b_id"))
            if not ea or not eb or ea == eb:
                continue
            pk = _pair_key(ea, eb)
            ps = pair_battle_stats[pk]
            if cat == "FIEF_CAPTURE":
                ps["sieges"][ea] += 1
            elif cat == "VILLAGE_RAID":
                ps["raids"][ea] += 1

        self.war_rows = []
        self._war_meta = []
        seen_war_pairs = set()

        for st in self.stances:
            f1 = st.get("f1") or ""
            f2 = st.get("f2") or ""
            if not f1 or not f2:
                continue
            pk = _pair_key(f1, f2)
            seen_war_pairs.add(pk)
            ps = pair_battle_stats.get(pk)

            at_war = bool(st.get("at_war"))
            s_day = int(st.get("war_start_day") or 0)
            start_date_str = st.get("war_start_date") or ""
            if s_day == 0 and ps and ps["first_day"] > 0:
                s_day = ps["first_day"]
                start_date_str = ps["first_date"] or start_date_str
            p_day = int(st.get("peace_day") or 0)
            if at_war and s_day > 0 and cur_day >= s_day:
                dur = max(1, cur_day - s_day)
            elif (not at_war) and s_day > 0 and p_day >= s_day:
                dur = max(1, p_day - s_day)
            else:
                dur = 0

            cas1 = int(st.get("cas1") or 0)
            cas2 = int(st.get("cas2") or 0)
            if cas1 == 0 and cas2 == 0 and ps:
                cas1 = ps["cas"].get(f1, 0)
                cas2 = ps["cas"].get(f2, 0)
            tot_cas = cas1 + cas2
            s1 = int(st.get("sieges1") or 0)
            s2 = int(st.get("sieges2") or 0)
            r1 = int(st.get("raids1") or 0)
            r2 = int(st.get("raids2") or 0)
            if ps:
                s1 = max(s1, ps["sieges"].get(f1, 0))
                s2 = max(s2, ps["sieges"].get(f2, 0))
                r1 = max(r1, ps["raids"].get(f1, 0))
                r2 = max(r2, ps["raids"].get(f2, 0))
            t12 = int(st.get("tribute_1to2") or 0)
            t21 = int(st.get("tribute_2to1") or 0)
            daily = int(st.get("daily_tribute") or 0)

            k_stats[f1]["cas_taken"] += cas1
            k_stats[f1]["cas_inflicted"] += cas2
            k_stats[f1]["raids_done"] += r1
            k_stats[f1]["raids_suffered"] += r2

            k_stats[f2]["cas_taken"] += cas2
            k_stats[f2]["cas_inflicted"] += cas1
            k_stats[f2]["raids_done"] += r2
            k_stats[f2]["raids_suffered"] += r1

            if daily > 0:
                trib_txt = f"{f1}→{f2} {daily}/日"
            elif daily < 0:
                trib_txt = f"{f2}→{f1} {-daily}/日"
            elif t12 > 0:
                trib_txt = f"{f1}付 {t12:,}"
            elif t21 > 0:
                trib_txt = f"{f2}付 {t21:,}"
            else:
                trib_txt = "无"

            intensity = _war_intensity(tot_cas, s1 + s2, r1 + r2, dur)
            balance = _war_balance_label(f1, f2, cas1, cas2, s1, s2, r1, r2)

            meta_item = {
                "f1": f1, "f2": f2, "at_war": at_war, "dur": dur,
                "cas1": cas1, "cas2": cas2, "tot_cas": tot_cas,
                "s1": s1, "s2": s2, "r1": r1, "r2": r2,
                "tribute": trib_txt, "intensity": intensity, "balance": balance,
                "start_date": start_date_str or "—",
                "peace_date": st.get("peace_date") or ("交战中" if at_war else "—"),
            }
            self._war_meta.append(meta_item)

        # Sort wars: active wars first, then by total casualties + sieges descending
        self._war_meta.sort(key=lambda w: (not w["at_war"], -(w["tot_cas"] + (w["s1"] + w["s2"]) * 400)))
        for w in self._war_meta:
            self.war_rows.append([
                "交战中" if w["at_war"] else "已停战",
                w["f1"],
                w["f2"],
                w["start_date"],
                w["peace_date"],
                w["dur"] if w["dur"] > 0 else "—",
                w["cas1"],
                w["cas2"],
                w["tot_cas"],
                f"{w['s1']} : {w['s2']}",
                f"{w['r1']} : {w['r2']}",
                w["tribute"],
                w["intensity"],
                w["balance"],
            ])

        # 3. Battle rows (newest / deadliest)
        self.battle_rows = []
        sorted_battles = sorted(
            self.battles,
            key=lambda b: (-(b.get("day") or 0), -((b.get("atk_cas") or 0) + (b.get("def_cas") or 0)))
        )
        for b in sorted_battles:
            ac = int(b.get("atk_cas") or 0)
            dc = int(b.get("def_cas") or 0)
            tot_c = ac + dc
            at = int(b.get("atk_troops") or 0)
            dt = int(b.get("def_troops") or 0)
            btype = BATTLE_TYPE_LABELS.get(b.get("type") or "field", b.get("type") or "会战")
            w = b.get("winner") or "unknown"
            win_str = "攻方胜" if w == "atk" else ("守方胜" if w == "def" else ("平局" if w == "draw" else "未明"))
            pin = "是（胜）" if (b.get("player_in") and b.get("player_won")) else (
                "是（败）" if b.get("player_in") else "否"
            )
            b_text = b.get("text") or ""
            if not b_text:
                ak, aw, ar = int(b.get("atk_killed") or 0), int(b.get("atk_wounded") or 0), int(b.get("atk_routed") or 0)
                dk, dw, dr = int(b.get("def_killed") or 0), int(b.get("def_wounded") or 0), int(b.get("def_routed") or 0)
                if ak or aw or ar or dk or dw or dr:
                    b_text = f"{b.get('atk_faction', '')}（亡{ak}/伤{aw}/溃{ar}） vs {b.get('def_faction', '')}（亡{dk}/伤{dw}/溃{dr}）"
                else:
                    b_text = f"{b.get('atk_faction', '')} vs {b.get('def_faction', '')}"
            if b.get("against_odds") and "以少胜多" not in b_text:
                b_text = f"【以少胜多】{b_text}"
            self.battle_rows.append([
                b.get("date") or f"第{b.get('day', 0)}天",
                btype,
                b.get("settlement") or "野外",
                b.get("atk_faction") or "—",
                b.get("atk_leader") or "—",
                at if at > 0 else "—",
                ac,
                b.get("def_faction") or "—",
                b.get("def_leader") or "—",
                dt if dt > 0 else "—",
                dc,
                tot_c,
                win_str,
                pin,
                b_text,
            ])

        # 4. Settlement rows
        self._settlement_stats = set_stats
        self.settlement_rows = []
        sorted_sets = sorted(
            self.settlements,
            key=lambda s: (
                -set_stats[s.get("name", "")]["captures"],
                -set_stats[s.get("name", "")]["sieges"],
                -(s.get("prosperity") or 0),
            )
        )
        for s in sorted_sets:
            nm = s.get("name") or ""
            st = set_stats[nm]
            kind = "城镇" if s.get("kind") == "town" else "城堡"
            def_str = f"{int(s.get('garrison') or 0)}+{int(s.get('militia') or 0)}"
            self.settlement_rows.append([
                nm,
                kind,
                s.get("culture") or "—",
                s.get("owner_kingdom") or "—",
                s.get("owner_clan") or "—",
                int(s.get("prosperity") or 0),
                "%.1f" % float(s.get("security") or 0),
                "%.1f" % float(s.get("loyalty") or 0),
                def_str,
                st["captures"],
                st["sieges"],
                st["rebellions"],
                "被围攻！" if s.get("under_siege") else "平稳",
                st["last_capture"] or (f"曾遭围城 {st['sieges']} 次但未被攻破" if st["sieges"] > 0 else "开局迄今未易手"),
            ])

        # 5. Kingdom & Clan rows
        self._kingdom_stats = k_stats
        self.kingdom_rows = []
        sorted_k = sorted(
            self.kingdoms,
            key=lambda k: (bool(k.get("eliminated")), -(k.get("strength") or 0), -((k.get("towns") or 0) * 2 + (k.get("castles") or 0)))
        )
        for k in sorted_k:
            nm = k.get("name") or ""
            ks = k_stats[nm]
            wars = k.get("wars") or []
            kd_ratio = (ks["cas_inflicted"] / max(1, ks["cas_taken"])) if (ks["cas_inflicted"] or ks["cas_taken"]) else 0.0
            self.kingdom_rows.append([
                nm,
                "已覆灭" if k.get("eliminated") else "存续",
                k.get("leader") or "—",
                k.get("culture") or "—",
                int(k.get("strength") or 0),
                int(k.get("towns") or 0),
                int(k.get("castles") or 0),
                int(k.get("clans") or 0),
                len(wars),
                ks["gained_fiefs"],
                ks["lost_fiefs"],
                ks["cas_inflicted"],
                ks["cas_taken"],
                ("%.2f" % kd_ratio) if kd_ratio > 0 else "—",
                f"+{ks['clans_in']} / -{ks['clans_out']}",
                "、".join(wars) if wars else "和平",
            ])

        self.clan_rows = []
        sorted_c = sorted(
            self.clans,
            key=lambda c: (not bool(c.get("is_player")), bool(c.get("eliminated")), -(c.get("strength") or 0), -(c.get("renown") or 0))
        )
        for c in sorted_c:
            tag = "玩家家族" if c.get("is_player") else (
                "已灭绝" if c.get("eliminated") else (
                    "强盗派系" if c.get("is_bandit") else (
                        "叛军" if c.get("is_rebel") else ("佣兵/小家族" if c.get("is_merc") else "正规豪门")
                    )
                )
            )
            self.clan_rows.append([
                c.get("name") or "",
                tag,
                c.get("kingdom") or "无归属",
                c.get("leader") or "—",
                c.get("culture") or "—",
                int(c.get("tier") or 0),
                int(round(float(c.get("renown") or 0))),
                int(c.get("fiefs") or 0),
                int(c.get("strength") or 0),
            ])

        # 6. Build contextual pregnancy/conception labeler (distinguish forced/captivity/prostitution vs normal pregnancy)
        forced_days_by_hero = defaultdict(list)
        captive_days_by_hero = defaultdict(list)
        prost_days_by_hero = defaultdict(list)
        for ev in self.events:
            cat = ev.get("cat") or ""
            det = ev.get("detail") or ""
            txt = ev.get("text") or ""
            d = int(ev.get("day") or 0)
            h_key = (ev.get("hero_id") or ev.get("hero") or "").strip()
            if not h_key:
                continue
            if ("ForcedConception" in det) or ("囚禁强迫" in txt) or ("羁押期间受孕" in txt) or ("BanditSiege" in det and "受孕" in txt):
                forced_days_by_hero[h_key].append(d)
            if cat in ("HERO_CAPTURED", "RULER_CAPTIVITY", "DUNGEON_DETENTION") and "脱身" not in txt and "越狱" not in txt and "释放" not in txt:
                captive_days_by_hero[h_key].append(d)
            if cat in ("RULER_PROSTITUTION_SIMPLE", "RULER_PROSTITUTION_DETAIL") or "卖身" in txt or "妓院" in txt:
                prost_days_by_hero[h_key].append(d)

        def _latest_within(day_list, d, window_days):
            best = None
            for pd in day_list:
                if 0 <= (d - pd) <= window_days:
                    if best is None or pd > best:
                        best = pd
            return best

        def _event_label(ev):
            cat = ev.get("cat") or ""
            det = ev.get("detail") or ""
            txt = ev.get("text") or ""
            d = int(ev.get("day") or 0)
            h_key = (ev.get("hero_id") or ev.get("hero") or "").strip()

            if cat == "HERO_PREGNANT" or (cat in ("MOD_DRAMA", "RULER_PERSONAL_DETAIL") and ("受孕" in txt or "怀孕" in txt)):
                prost_d = _latest_within(prost_days_by_hero.get(h_key, ()), d, 7) if h_key else None
                cap_d = _latest_within(captive_days_by_hero.get(h_key, ()), d, 15) if h_key else None
                forced_d = _latest_within(forced_days_by_hero.get(h_key, ()), d, 15) if h_key else None

                # If recent voluntary prostitution is MORE recent than any enemy capture, classify as prostitution pregnancy
                if ("卖身" in txt) or ("妓院" in txt) or ("接客" in txt) or (prost_d is not None and (cap_d is None or prost_d >= cap_d)):
                    return "卖身意外受孕"
                if ("ForcedConception" in det) or ("强迫" in txt) or ("羁押期间受孕" in txt) or (forced_d is not None) or (cap_d is not None):
                    return "囚禁受孕"
                if ("OutOfWedlock" in det) or ("非婚" in txt) or ("私生" in txt):
                    return "非婚受孕"
                return "身怀有孕"
            return EVENT_CAT_LABELS.get(cat, cat)

        self._event_label_fn = _event_label

        # 6b. Full Event rows (newest first for quick browsing)
        self.event_rows = []
        for ev in reversed(self.events):
            cat = ev.get("cat") or ""
            lbl = _event_label(ev)
            self.event_rows.append([
                ev.get("date") or f"第{ev.get('day', 0)}天",
                lbl,
                ev.get("a") or "—",
                ev.get("b") or "—",
                ev.get("place") or "—",
                ev.get("hero") or "—",
                ev.get("text") or f"{ev.get('a', '')} {lbl} {ev.get('b', '')} {ev.get('place', '')}".strip(),
                cat,
            ])

        # 7. Dedicated Protagonist / Ruler chronicle rows (events + protagonist battles, newest first)
        p_id = (self.meta.get("player_id") or "").strip()
        p_name = (self.meta.get("player_name") or "").strip()
        p_clan_id = (self.meta.get("player_clan_id") or "").strip()
        p_clan = (self.meta.get("player_clan") or "").strip()
        clan_level_cats = {"CLAN_TIER_UP", "CLAN_RENAME", "CLAN_DEFECT", "MERC_CHANGE", "KINGDOM_CREATE", "KINGDOM_RENAME", "PLAYER_SUCCESSION", "PLAYER_RETIRED"}

        ruler_items = []
        p_event_count = 0
        for idx, ev in enumerate(self.events):
            cat = ev.get("cat") or ""
            src = ev.get("src") or ""
            h1 = (ev.get("hero") or "").strip()
            h2 = (ev.get("hero2") or "").strip()
            h1_id = (ev.get("hero_id") or "").strip()
            h2_id = (ev.get("hero2_id") or "").strip()
            a_id = (ev.get("a_id") or "").strip()
            b_id = (ev.get("b_id") or "").strip()
            a_nm = (ev.get("a") or "").strip()
            b_nm = (ev.get("b") or "").strip()

            is_ruler_ev = (
                src == "ruler"
                or cat.startswith("RULER_")
                or (p_id and (h1_id == p_id or h2_id == p_id))
                or (p_name and (h1 == p_name or h2 == p_name))
                or (cat in clan_level_cats and (
                    (p_clan_id and (a_id == p_clan_id or b_id == p_clan_id))
                    or (p_clan and (a_nm == p_clan or b_nm == p_clan or h1 == p_clan))
                ))
            )
            if not is_ruler_ev:
                continue

            p_event_count += 1
            other_hero = h2 if (h1 == p_name or (p_id and h1_id == p_id)) else (h1 if h1 != p_name else h2)
            rel_fac = b_nm if b_nm else a_nm
            if a_nm and b_nm and a_nm != b_nm:
                rel_fac = f"{a_nm} / {b_nm}"
            lbl = _event_label(ev)
            txt = ev.get("text") or f"{a_nm} {lbl} {b_nm} {ev.get('place', '')}".strip()
            ruler_items.append((
                int(ev.get("day") or 0),
                int(ev.get("ticks") or 0),
                idx,
                [
                    ev.get("date") or f"第{ev.get('day', 0)}天",
                    lbl,
                    _ruler_section_label(cat),
                    ev.get("place") or "—",
                    other_hero or "—",
                    rel_fac or "—",
                    txt,
                    cat,
                    False,
                ],
            ))

        p_battles = [b for b in self.battles if b.get("player_in")]
        p_wins = sum(1 for b in p_battles if b.get("player_won"))
        for idx, b in enumerate(p_battles):
            btype = BATTLE_TYPE_LABELS.get(b.get("type") or "field", b.get("type") or "会战")
            place = b.get("settlement") or "野外"
            af = b.get("atk_faction") or "—"
            df = b.get("def_faction") or "—"
            al = b.get("atk_leader") or "—"
            dl = b.get("def_leader") or "—"
            ac, dc = int(b.get("atk_cas") or 0), int(b.get("def_cas") or 0)
            res = "胜" if b.get("player_won") else "败"
            opp_leader = dl if al == p_name else (al if dl == p_name else f"{al} vs {dl}")
            odds_tag = "【以少胜多】" if b.get("against_odds") else ""
            b_txt = b.get("text") or f"{af} vs {df}"
            summary_txt = f"【主角参战·{res}】{odds_tag}{btype}：{af}({al}) vs {df}({dl}) | 伤亡 {ac}:{dc} | {b_txt}"
            ruler_items.append((
                int(b.get("day") or 0),
                int(b.get("ticks") or 0),
                1000000 + idx,
                [
                    b.get("date") or f"第{b.get('day', 0)}天",
                    f"{btype}（{res}）",
                    "参战战役",
                    place,
                    opp_leader or "—",
                    f"{af} vs {df}",
                    summary_txt,
                    "PLAYER_BATTLE_ROW",
                    True,
                ],
            ))

        ruler_items.sort(key=lambda x: (x[0], x[1], x[2]), reverse=True)
        self.ruler_rows = [x[3] for x in ruler_items]
        self.ruler_summary = {
            "player_name": p_name or "主角",
            "player_clan": p_clan or "—",
            "player_clan_tier": int(self.meta.get("player_clan_tier") or 0),
            "player_renown": self.meta.get("player_renown") or 0,
            "player_faction": self.meta.get("player_faction") or "—",
            "player_gold": int(self.meta.get("player_gold") or 0),
            "player_age": self.meta.get("player_age") or 0,
            "battles_total": len(p_battles),
            "battles_won": p_wins,
            "battles_lost": len(p_battles) - p_wins,
            "events_total": p_event_count,
            "execs": self._executioner_counts.get(p_name, 0) if p_name else 0,
            "battle_kills": self._battle_killer_counts.get(p_name, 0) if p_name else 0,
        }

    # ---------- Drill-down Timelines ----------
    def get_war_timeline(self, f1, f2):
        """Return chronological narrative lines for all events & battles between f1 and f2."""
        pair = {f1, f2}
        items = []

        for b in self.battles:
            bf = {b.get("atk_faction") or "", b.get("def_faction") or ""}
            if pair.issubset(bf):
                btype = BATTLE_TYPE_LABELS.get(b.get("type") or "field", "会战")
                ac, dc = int(b.get("atk_cas") or 0), int(b.get("def_cas") or 0)
                w = "攻方胜" if b.get("winner") == "atk" else ("守方胜" if b.get("winner") == "def" else "未明")
                place = b.get("settlement") or "野外"
                items.append((
                    int(b.get("day") or 0),
                    1,
                    f"[{b.get('date', '')}] 【{btype}·{place}】 {b.get('atk_faction')}({b.get('atk_leader') or '无名'}) "
                    f"vs {b.get('def_faction')}({b.get('def_leader') or '无名'}) | 伤亡 {ac}:{dc} | {w}"
                ))

        for ev in self.events:
            ea, eb = ev.get("a") or "", ev.get("b") or ""
            cat = ev.get("cat") or ""
            if {ea, eb} == pair or (cat in (
                "SIEGE_START", "FIEF_CAPTURE", "VILLAGE_RAID", "HERO_EXECUTED", "HERO_KILLED", "HERO_CAPTURED",
                "PREBATTLE_SACRIFICE", "PREBATTLE_DUEL", "PREBATTLE_SURRENDER", "PUBLIC_EXECUTION", "ENVOY_RAID",
                "DIPLO_PACT", "CIVIL_WAR", "BATTLEFIELD_DUEL", "PRISONER_REVOLT"
            ) and ea in pair and eb in pair):
                label = EVENT_CAT_LABELS.get(cat, cat)
                txt = ev.get("text") or f"{ea} -> {eb} {ev.get('place', '')} {ev.get('hero', '')}"
                items.append((int(ev.get("day") or 0), 0, f"[{ev.get('date', '')}] 【{label}】 {txt}"))

        items.sort(key=lambda x: (x[0], x[1]))
        return [x[2] for x in items]

    def get_settlement_timeline(self, name):
        items = []
        for ev in self.events:
            if ev.get("place") == name:
                label = EVENT_CAT_LABELS.get(ev.get("cat") or "", ev.get("cat") or "")
                txt = ev.get("text") or f"{ev.get('a', '')} / {ev.get('b', '')} {ev.get('hero', '')}"
                items.append((int(ev.get("day") or 0), 0, f"[{ev.get('date', '')}] 【{label}】 {txt}"))
        for b in self.battles:
            if b.get("settlement") == name:
                btype = BATTLE_TYPE_LABELS.get(b.get("type") or "field", "会战")
                items.append((
                    int(b.get("day") or 0),
                    1,
                    f"[{b.get('date', '')}] 【{btype}】 {b.get('atk_faction')} 攻打 {b.get('def_faction')} | 伤亡 {b.get('atk_cas', 0)}:{b.get('def_cas', 0)}"
                ))
        items.sort(key=lambda x: (x[0], x[1]))
        return [x[2] for x in items]

    def get_kingdom_timeline(self, name):
        items = []
        for ev in self.events:
            if ev.get("a") == name or ev.get("b") == name:
                cat = ev.get("cat") or ""
                if cat in ("TOURNAMENT", "HERO_BORN", "HERO_MARRIED"):
                    continue
                label = EVENT_CAT_LABELS.get(cat, cat)
                txt = ev.get("text") or f"{ev.get('a', '')} / {ev.get('b', '')} {ev.get('place', '')} {ev.get('hero', '')}"
                items.append((int(ev.get("day") or 0), f"[{ev.get('date', '')}] 【{label}】 {txt}"))
        items.sort(key=lambda x: x[0])
        return [x[1] for x in items]

    # ---------- Narrative Summary ("告诉我这里发生了什么") ----------
    def build_summary_report(self, detail_mode="compact"):
        is_detailed = (detail_mode == "detailed")
        mode_tag = "详细版" if is_detailed else "精简版"
        m = self.meta
        lines = []
        lines.append("=" * 72)
        lines.append(f"       卡拉迪亚战史与局势深度总览（骑马与砍杀二专属分析 · {mode_tag}）")
        lines.append("=" * 72)
        lines.append(f"数据文件：{os.path.basename(self.path)}    导出时间：{m.get('exported_at', '—')}")
        lines.append(
            f"当前游戏时间：{m.get('campaign_date', '—')}（第 {m.get('campaign_day', 0)} 天）    "
            f"生老病死：{'已开启' if m.get('life_death_enabled', True) else '已关闭'}"
        )
        lines.append(
            f"主角档案：{m.get('player_name', '—')} | 家族：{m.get('player_clan', '—')}（{m.get('player_clan_tier', 0)}级，声望 {m.get('player_renown', 0)}）"
            f" | 所属势力：{m.get('player_faction', '—')} | 财富：{int(m.get('player_gold', 0)):,} 第纳尔"
        )
        lines.append("")

        alive_k = [k for k in self.kingdoms if not k.get("eliminated")]
        dead_k = [k for k in self.kingdoms if k.get("eliminated")]
        active_wars = [w for w in self._war_meta if w["at_war"]]
        past_wars = [w for w in self._war_meta if not w["at_war"]]
        total_war_cas = sum(w["tot_cas"] for w in self._war_meta)
        exec_cnt = sum(1 for r in self.fallen_rows if r[5] == "被处决斩首")
        battle_dead_cnt = sum(1 for r in self.fallen_rows if r[5] == "战死沙场")

        lines.append("一、卡拉迪亚一句话全景")
        lines.append(f"  • 现存王国 {len(alive_k)} 个，已覆灭王国 {len(dead_k)} 个；共统计 {len(self.settlements)} 座城镇与城堡、{len(self.clans)} 个家族。")
        lines.append(f"  • 当前正在燃烧的战争：{len(active_wars)} 场；历史已停战记录：{len(past_wars)} 条；账本累计士兵伤亡：{total_war_cas:,} 人。")
        lines.append(f"  • 编年史已收录关键战役 {len(self.battles)} 场、结构化大事件 {len(self.events)} 条；已故领主 {len(self.fallen_rows)} 人（其中战死 {battle_dead_cnt} 人、被处决斩首 {exec_cnt} 人）。")
        if m.get("live_battles", 0) == 0:
            lines.append("  • 提示：本文件为刚安装 Mod 后首次导出的存量历史；继续游玩后的每一场大战，Mod 都会实时写入精确双方兵力、死伤与溃逃数据。")
        recreated = [e for e in self.meta_events if e.get("cat") == "FILE_RECREATED"]
        if recreated:
            last_rec = recreated[-1]
            lines.append(
                f"  • 【续录声明】检测到外部历史流曾被外部清理或移动（共 {len(recreated)} 次），"
                f"本史料自 {last_rec.get('date', '未知日期')} 起重新续录，并非程序异常丢数据。"
            )
        if m.get("sl_rollbacks", 0) > 0:
            lines.append(f"  • 【时间线净化】已自动拦截并回滚 {m.get('sl_rollbacks')} 次 S/L 读档产生的平行宇宙废案。")
        lines.append("")

        # Section 2: Active wars
        lines.append("二、正在燃烧的战火（当前交战局势逐场解析）")
        if not active_wars:
            lines.append("  当前卡拉迪亚大陆处于全面和平状态，各大王国均在休养生息。")
        else:
            for idx, w in enumerate(active_wars, 1):
                dur_txt = f"已激战 {w['dur']} 天（始于 {w['start_date']}）" if w["dur"] > 0 else "开战中"
                lines.append(
                    f"  {idx}. 【{w['intensity']}】{w['f1']}  vs  {w['f2']} —— {dur_txt}"
                )
                lines.append(
                    f"     伤亡对比：{w['f1']} 折损 {w['cas1']:,} 人 vs {w['f2']} 折损 {w['cas2']:,} 人（总计 {w['tot_cas']:,}）"
                    f" | 攻城 {w['s1']}:{w['s2']} | 劫掠 {w['r1']}:{w['r2']} | 战局：{w['balance']}"
                )
        lines.append("")

        # Section 3: Deadliest / Epic battles
        lines.append("三、史诗血战与关键战役（按伤亡与重要度排行 Top 10）")
        top_battles = sorted(
            self.battles,
            key=lambda b: (-((b.get("atk_cas") or 0) + (b.get("def_cas") or 0)), -(b.get("type") == "siege_assault"), -(b.get("day") or 0))
        )[:10]
        if not top_battles:
            lines.append("  暂无已记录的具体会战明细。")
        else:
            for idx, b in enumerate(top_battles, 1):
                ac, dc = int(b.get("atk_cas") or 0), int(b.get("def_cas") or 0)
                btype = BATTLE_TYPE_LABELS.get(b.get("type") or "field", "会战")
                place = b.get("settlement") or "野外"
                w = "攻方胜" if b.get("winner") == "atk" else ("守方胜" if b.get("winner") == "def" else "未明")
                ptag = " ★主角参战" if b.get("player_in") else ""
                troop_note = f"（兵力 {b.get('atk_troops')}:{b.get('def_troops')}）" if (b.get("atk_troops") or b.get("def_troops")) else ""
                lines.append(
                    f"  {idx}. [{b.get('date', '')}] {btype}·{place}：{b.get('atk_faction')}({b.get('atk_leader') or '—'}) "
                    f"vs {b.get('def_faction')}({b.get('def_leader') or '—'}){troop_note} | 伤亡 {ac:,}:{dc:,} | {w}{ptag}"
                )
        lines.append("")

        # Section 4: Meat-grinder cities & territory churn
        lines.append("四、绞肉机名城与领土洗牌")
        contested = [r for r in self.settlement_rows if r[9] > 0 or r[10] > 0 or r[11] > 0][:8]
        if not contested:
            lines.append("  目前尚无城池攻陷或易手记录。")
        else:
            for r in contested:
                lines.append(
                    f"  • {r[0]}（{r[1]}·原{r[2]}文化，现属 {r[3]}）：攻克易手 {r[9]} 次、遭围城 {r[10]} 次、叛乱 {r[11]} 次 —— {r[13]}"
                )
        lines.append("")

        # Section 5: Kingdom power ranking & fallen kingdoms
        lines.append("五、列强格局与兴衰速评")
        for r in self.kingdom_rows[:10]:
            status_tag = "【已覆灭】" if r[1] == "已覆灭" else ""
            lines.append(
                f"  • {r[0]}{status_tag}（君主 {r[2]}）：军力 {r[4]:,} | {r[5]}镇{r[6]}堡 | {r[7]}家族 | "
                f"攻城+{r[9]}/失城-{r[10]} | 杀敌 {r[11]:,} / 折损 {r[12]:,}（交换比 {r[13]}）| 战事：{r[15]}"
            )
        if dead_k:
            lines.append("  已覆灭王国：" + "、".join(k.get("name", "") for k in dead_k))
        lines.append("")

        # Section 6: Fallen lords & executioners
        lines.append("六、领主英烈与斩首清算")
        if self._executioner_counts:
            top_execs = "、".join(f"{nm}（斩首 {c} 人）" for nm, c in self._executioner_counts.most_common(6))
            lines.append(f"  • 斩首狂魔榜：{top_execs}")
        if self._battle_killer_counts:
            top_killers = "、".join(f"{nm}（阵斩 {c} 人）" for nm, c in self._battle_killer_counts.most_common(6))
            lines.append(f"  • 战场杀神榜：{top_killers}")
        recent_exec = [r for r in self.fallen_rows if r[5] == "被处决斩首"][:8]
        if recent_exec:
            lines.append("  • 近期/重要斩首记录：")
            for r in recent_exec:
                lines.append(f"      - [{r[8]}] {r[0]}（{r[2]}）被 {r[6]}（{r[7]}）处决斩首")
        if not self._executioner_counts and not self._battle_killer_counts:
            lines.append("  目前尚无领主战死或被处决记录。")
        lines.append("")

        # Section 7: Player personal chronicle
        p_name = m.get("player_name") or ""
        p_clan = m.get("player_clan") or ""
        p_battles = [b for b in self.battles if b.get("player_in")]
        p_wins = sum(1 for b in p_battles if b.get("player_won"))
        p_events = [
            ev for ev in self.events
            if (p_name and (ev.get("hero") == p_name or ev.get("hero2") == p_name))
            or (p_clan and (ev.get("hero") == p_clan or ev.get("a") == p_clan or ev.get("b") == p_clan))
        ]
        lines.append(f"七、主角与玩家家族编年史（{p_name} / {p_clan}）")
        if p_battles:
            lines.append(f"  • 已记录参战 {len(p_battles)} 场，胜 {p_wins} 场（胜率 {p_wins * 100.0 / len(p_battles):.1f}%）。")
        else:
            lines.append("  • 暂无已记录的主角大型战役。")
        mod_cats = (
            "PREBATTLE_DUEL", "PREBATTLE_SURRENDER", "PREBATTLE_SACRIFICE",
            "PUBLIC_EXECUTION", "ENVOY_RAID", "CAMP_RIOT",
            "DIPLO_PACT", "CIVIL_WAR", "BANDIT_KINGDOM", "PRISONER_REVOLT",
            "BATTLEFIELD_DUEL", "WORLD_EVENT", "ROGUE_CONTRACT",
            "ASSASSINATION", "CAPTIVITY_DEATH", "MOD_DRAMA", "THIRD_PARTY_LOG",
        )
        mod_counts = Counter(ev.get("cat") for ev in self.events if ev.get("cat") in mod_cats)
        if mod_counts:
            parts = [f"{EVENT_CAT_LABELS.get(c, c)} {mod_counts[c]} 次" for c in mod_cats if mod_counts.get(c)]
            lines.append("  • 特色战史与模组事件统计：" + " | ".join(parts))

        compact_skip_cats = {"HERO_PREGNANT", "HERO_CHILDBIRTH", "ARMY_DISPERSE", "HERO_FUGITIVE"}
        shown_p_events = [
            ev for ev in p_events
            if is_detailed or (
                ev.get("cat") not in compact_skip_cats
                and ev.get("detail") != "Dramalord:Conception"
            )
        ]
        for ev in shown_p_events[-(24 if is_detailed else 12):]:
            label = self._event_label_fn(ev) if hasattr(self, "_event_label_fn") else EVENT_CAT_LABELS.get(ev.get("cat") or "", ev.get("cat") or "")
            lines.append(f"  • [{ev.get('date', '')}] 【{label}】 {ev.get('text') or ''}")

        if is_detailed:
            lines.append("")
            lines.append("八、完整家谱生育与模组世界详细摘录（详细版专属）")
            fam_cats = {"HERO_MARRIED", "HERO_PREGNANT", "HERO_CHILDBIRTH", "HERO_BORN"}
            fam_events = [ev for ev in self.events if ev.get("cat") in fam_cats]
            if fam_events:
                fc = Counter(ev.get("cat") for ev in fam_events)
                lines.append(
                    f"  • 家谱生育统计：联姻 {fc.get('HERO_MARRIED', 0)} 次 | 怀孕 {fc.get('HERO_PREGNANT', 0)} 次 | "
                    f"分娩 {fc.get('HERO_CHILDBIRTH', 0)} 次 | 新生儿 {fc.get('HERO_BORN', 0)} 位"
                )
                for ev in fam_events[-25:]:
                    label = EVENT_CAT_LABELS.get(ev.get("cat") or "", ev.get("cat") or "")
                    lines.append(f"    - [{ev.get('date', '')}] 【{label}】 {ev.get('text') or ''}")
            else:
                lines.append("  • 暂无联姻/怀孕/生育记录。")

            tp_cats = {
                "DIPLO_PACT", "CIVIL_WAR", "BANDIT_KINGDOM", "PRISONER_REVOLT",
                "BATTLEFIELD_DUEL", "WORLD_EVENT", "ROGUE_CONTRACT",
                "ASSASSINATION", "CAPTIVITY_DEATH", "MOD_DRAMA", "THIRD_PARTY_LOG",
            }
            tp_events = [ev for ev in self.events if ev.get("cat") in tp_cats]
            if tp_events:
                lines.append(f"  • 第三方模组重大事件明细（共 {len(tp_events)} 条，摘录最近 40 条）：")
                for ev in tp_events[-40:]:
                    label = EVENT_CAT_LABELS.get(ev.get("cat") or "", ev.get("cat") or "")
                    lines.append(f"    - [{ev.get('date', '')}] 【{label}】 {ev.get('text') or ''}")

        lines.append("")
        lines.append("提示：双击「战争账本」任意一行可回看整场战争时间轴；双击「城池易手」可看名城历代易主史；双击「王国与家族」可看国史年表。")
        return "\n".join(lines)

    def to_ai_snapshot(self):
        """Build a clean, AI-friendly structured JSON-serializable snapshot dict."""
        active_wars = [w for w in self._war_meta if w["at_war"]]
        past_wars = [w for w in self._war_meta if not w["at_war"]]
        top_battles = sorted(
            self.battles,
            key=lambda b: (-((b.get("atk_cas") or 0) + (b.get("def_cas") or 0)), -(b.get("day") or 0))
        )[:30]
        mod_cats = {
            "PREBATTLE_SACRIFICE", "PREBATTLE_DUEL", "PREBATTLE_SURRENDER",
            "PUBLIC_EXECUTION", "CAMP_RIOT", "ENVOY_RAID",
            "DIPLO_PACT", "CIVIL_WAR", "BANDIT_KINGDOM", "PRISONER_REVOLT",
            "BATTLEFIELD_DUEL", "WORLD_EVENT", "ROGUE_CONTRACT",
            "ASSASSINATION", "CAPTIVITY_DEATH", "MOD_DRAMA", "THIRD_PARTY_LOG",
        }
        mod_highlights = [e for e in self.events if e.get("cat") in mod_cats][-60:]
        return {
            "game": "bannerlord",
            "source_file": os.path.basename(self.path),
            "meta": self.meta,
            "meta_events": self.meta_events,
            "file_recreated_notices": [e for e in self.meta_events if e.get("cat") == "FILE_RECREATED"],
            "counts": {
                "kingdoms": len(self.kingdoms),
                "alive_kingdoms": sum(1 for k in self.kingdoms if not k.get("eliminated")),
                "clans": len(self.clans),
                "settlements": len(self.settlements),
                "active_wars": len(active_wars),
                "past_wars": len(past_wars),
                "battles": len(self.battles),
                "events": len(self.events),
                "fallen_heroes": len(self.fallen_rows),
                "mod_highlights": len(mod_highlights),
            },
            "active_wars": active_wars,
            "past_wars": past_wars[:30],
            "top_battles": top_battles,
            "kingdoms": self.kingdoms,
            "top_executioners": [{"hero": k, "count": v} for k, v in self._executioner_counts.most_common(10)],
            "top_battle_killers": [{"hero": k, "count": v} for k, v in self._battle_killer_counts.most_common(10)],
            "contested_settlements": [
                {
                    "name": r[0], "kind": r[1], "culture": r[2],
                    "owner_kingdom": r[3], "owner_clan": r[4],
                    "captures": r[9], "sieges": r[10], "rebellions": r[11],
                    "status": r[12], "last_capture": r[13],
                }
                for r in self.settlement_rows[:20]
            ],
            "mod_highlights": mod_highlights,
            "ruler_summary": self.ruler_summary,
            "ruler_events": [
                {
                    "date": r[0], "category": r[1], "section": r[2],
                    "place": r[3], "target": r[4], "faction": r[5], "text": r[6],
                }
                for r in self.ruler_rows[:120]
            ],
            "recent_events": self.events[-80:],
        }


# =====================================================================
# Bannerlord Dedicated UI Panel (8 purpose-built tabs)
# =====================================================================
COLS_BL_RULER = (
    "日期", "事件/战役类别", "所属板块", "地点", "关联人物/对手", "相关势力", "主角纪事详述"
)
COLS_BL_WAR = (
    "状态", "一方势力", "另一方势力", "开战日期", "停战日期", "持续天数",
    "一方伤亡", "另一方伤亡", "总伤亡", "攻城比", "劫掠比", "战争赔款", "烈度评级", "战局判读"
)
COLS_BL_BATTLE = (
    "日期", "战役类型", "地点/城池", "进攻方", "攻方统帅", "攻方兵力", "攻方伤亡",
    "防守方", "守方统帅", "守方兵力", "守方伤亡", "总伤亡", "胜负", "主角参战", "战况简述"
)
COLS_BL_SETTLEMENT = (
    "定居点", "类型", "原文化", "当前王国", "当前家族", "繁荣度", "治安", "忠诚",
    "驻军+民兵", "攻克易手次", "遭围城次", "叛乱次", "当前状态", "最新易主经过"
)
COLS_BL_KINGDOM = (
    "王国名称", "状态", "君主", "文化", "总军力", "城镇", "城堡", "家族数",
    "交战国数", "攻城数", "失城数", "造成伤亡", "自身折损", "伤亡比", "家族进出", "当前敌国"
)
COLS_BL_CLAN = (
    "家族名称", "身份类型", "所属王国", "族长", "文化", "阶数", "声望", "封地数", "军力"
)
COLS_BL_FALLEN = (
    "英雄姓名", "所属家族", "所属王国", "文化", "终年", "死因分类",
    "击杀/处决者", "击杀方势力", "死亡日期", "备注/原文"
)
COLS_BL_EVENT = (
    "日期", "事件类别", "主动/新归属", "被动/原归属", "地点", "关键人物", "编年史详述"
)


class BannerlordPanel(ttk.Frame):
    """Self-contained Mount & Blade II: Bannerlord analysis workspace."""

    def __init__(self, master, on_analyzed=None):
        super().__init__(master)
        self.an = None
        self.cur_path = ""
        self._sort = {}
        self._running = False
        self._on_analyzed = on_analyzed
        self._kingdom_submode = tk.StringVar(value="kingdom")
        self._build()
        self._try_prefill_latest()

    def _build(self):
        # 1. Top action bar
        top = ttk.Frame(self, padding=(8, 6))
        top.pack(fill="x")

        ttk.Button(top, text="自动读取最新导出", command=self.load_latest).pack(side="left")
        ttk.Button(top, text="选择文件…", command=self.pick).pack(side="left", padx=(6, 0))
        ttk.Button(top, text="打开导出目录", command=self.open_export_dir).pack(side="left", padx=(6, 0))

        self.btn_run = ttk.Button(top, text="开始分析", command=self.start, state="disabled")
        self.btn_run.pack(side="right")
        ttk.Button(top, text="导出当前表 CSV", command=self.export_csv).pack(side="right", padx=6)
        ttk.Button(top, text="导出战史报告 TXT", command=self.export_report).pack(side="right")

        self.path_var = tk.StringVar(value="请点击「自动读取最新导出」或在游戏百科首页点击「告诉我这里发生了什么」")
        slot = ttk.Frame(top)
        slot.pack(side="left", fill="both", expand=True, padx=10)
        lbl_file = ttk.Label(slot, foreground="#2c3e50")
        lbl_file.place(x=0, rely=0.5, relwidth=1, anchor="w")
        measure = tkfont.nametofont("TkDefaultFont").measure

        def fit_name(*_):
            raw = self.path_var.get()
            disp = os.path.basename(raw) if os.path.sep in raw or "/" in raw else raw
            lbl_file.configure(text=middle_ellipsis(disp, max(0, slot.winfo_width() - 2), measure))

        slot.bind("<Configure>", fit_name)
        self.path_var.trace_add("write", fit_name)

        # 2. Progress & status bar
        bar = ttk.Frame(self, padding=(8, 0))
        bar.pack(fill="x")
        self.pb = ttk.Progressbar(bar, mode="determinate", maximum=100)
        self.pb.pack(side="left", fill="x", expand=True)
        self.status = tk.StringVar(value="骑马与砍杀二专属模式就绪")
        ttk.Label(bar, textvariable=self.status, width=54).pack(side="left", padx=8)

        # 3. Notebook with 7 Bannerlord-specific tabs
        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=8, pady=6)
        self.nb = nb

        # Tab 0: Summary Report
        f0 = ttk.Frame(nb)
        nb.add(f0, text="战史总览")
        self.txt_sum = tk.Text(f0, wrap="word", font=(UI_FONT, 10), padx=12, pady=10)
        sb0 = ttk.Scrollbar(f0, command=self.txt_sum.yview)
        self.txt_sum.configure(yscrollcommand=sb0.set)
        self.txt_sum.pack(side="left", fill="both", expand=True)
        sb0.pack(side="right", fill="y")
        self.txt_sum.insert("end",
            "【骑马与砍杀二 · 战史与局势分析模式】\n\n"
            "使用步骤：\n"
            "  1. 进入《骑马与砍杀2》存档，按 N 打开「百科全书首页」；\n"
            "  2. 点击顶部中央的【告诉我这里发生了什么】按钮，游戏会自动导出标准化文本文件；\n"
            "  3. 回到本工具点击左上角【自动读取最新导出】即可一键生成完整战史、战争账本、关键战役、名城易手与斩首榜！\n\n"
            f"默认协同导出目录：{find_default_export_dir()}\n")
        self.txt_sum.configure(state="disabled")

        # Tab 1: Dedicated Protagonist / Ruler Chronicle
        f_ruler = ttk.Frame(nb)
        nb.add(f_ruler, text="主角纪事")
        self.ruler_banner_var = tk.StringVar(value="主角档案：尚未加载编年史文件")
        lbl_ruler_banner = ttk.Label(
            f_ruler,
            textvariable=self.ruler_banner_var,
            foreground="#1f3a5f",
            font=(UI_FONT, 9, "bold"),
            justify="left",
            padding=(4, 4),
        )
        lbl_ruler_banner.pack(fill="x")
        b_ruler = ttk.Frame(f_ruler)
        b_ruler.pack(fill="x", pady=2)
        ttk.Label(b_ruler, text="板块:").pack(side="left")
        self.ruler_group = tk.StringVar(value="全部主角记录")
        cb_ruler = ttk.Combobox(b_ruler, textvariable=self.ruler_group, values=list(RULER_GROUP_MAP.keys()), width=15, state="readonly")
        cb_ruler.pack(side="left", padx=6)
        cb_ruler.bind("<<ComboboxSelected>>", lambda _e: self._refresh_ruler())
        ttk.Label(b_ruler, text="关键词:").pack(side="left", padx=(6, 2))
        self.q_ruler = tk.StringVar()
        e_ruler = ttk.Entry(b_ruler, textvariable=self.q_ruler, width=22)
        e_ruler.pack(side="left", padx=4)
        e_ruler.bind("<KeyRelease>", lambda _e: self._refresh_ruler())
        self.ruler_include_battles = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            b_ruler,
            text="包含主角参战战役",
            variable=self.ruler_include_battles,
            command=self._refresh_ruler,
        ).pack(side="left", padx=6)
        self.ruler_count_var = tk.StringVar(value="")
        ttk.Label(b_ruler, textvariable=self.ruler_count_var, foreground="#555").pack(side="left", padx=8)
        self.tv_ruler = self._make_tree(f_ruler, COLS_BL_RULER, [108, 120, 108, 110, 118, 140, 480])
        self.tv_ruler.bind("<Double-1>", lambda _e: self._show_row_detail(self.tv_ruler, COLS_BL_RULER, "主角纪事详情"))

        # Tab 2: War Ledger
        f1 = ttk.Frame(nb)
        nb.add(f1, text="战争账本")
        b1 = ttk.Frame(f1)
        b1.pack(fill="x", pady=2)
        ttk.Label(b1, text="筛选势力:").pack(side="left")
        self.q_war = tk.StringVar()
        e1 = ttk.Entry(b1, textvariable=self.q_war, width=22)
        e1.pack(side="left", padx=6)
        e1.bind("<KeyRelease>", lambda _e: self._refresh_wars())
        self.only_active_war = tk.BooleanVar(value=False)
        ttk.Checkbutton(b1, text="仅看正在交战", variable=self.only_active_war, command=self._refresh_wars).pack(side="left", padx=6)
        ttk.Label(b1, text="双击任意一场战争 → 查看从宣战到停战的完整战争时间轴", foreground="#666").pack(side="left", padx=10)
        self.tv_war = self._make_tree(f1, COLS_BL_WAR, [72, 130, 130, 110, 110, 72, 80, 80, 80, 75, 75, 130, 95, 145])
        self.tv_war.bind("<Double-1>", self._open_war_detail)

        # Tab 2: Key Battles
        f2 = ttk.Frame(nb)
        nb.add(f2, text="关键战役")
        b2 = ttk.Frame(f2)
        b2.pack(fill="x", pady=2)
        ttk.Label(b2, text="搜索(势力/统帅/地点):").pack(side="left")
        self.q_bat = tk.StringVar()
        e2 = ttk.Entry(b2, textvariable=self.q_bat, width=22)
        e2.pack(side="left", padx=6)
        e2.bind("<KeyRelease>", lambda _e: self._refresh_battles())
        self.bat_filter = tk.StringVar(value="全部战役")
        cb2 = ttk.Combobox(b2, textvariable=self.bat_filter, values=["全部战役", "仅攻城/围城战", "仅主角参战", "血战(伤亡≥200)"], width=15, state="readonly")
        cb2.pack(side="left", padx=6)
        cb2.bind("<<ComboboxSelected>>", lambda _e: self._refresh_battles())
        self.tv_bat = self._make_tree(f2, COLS_BL_BATTLE, [105, 85, 115, 120, 100, 70, 70, 120, 100, 70, 70, 70, 68, 76, 280])
        self.tv_bat.bind("<Double-1>", lambda _e: self._show_row_detail(self.tv_bat, COLS_BL_BATTLE, "战役详情"))

        # Tab 3: Settlements & Sieges
        f3 = ttk.Frame(nb)
        nb.add(f3, text="城池易手")
        b3 = ttk.Frame(f3)
        b3.pack(fill="x", pady=2)
        ttk.Label(b3, text="筛选城池/王国/文化:").pack(side="left")
        self.q_set = tk.StringVar()
        e3 = ttk.Entry(b3, textvariable=self.q_set, width=22)
        e3.pack(side="left", padx=6)
        e3.bind("<KeyRelease>", lambda _e: self._refresh_settlements())
        self.set_filter = tk.StringVar(value="全部定居点")
        cb3 = ttk.Combobox(b3, textvariable=self.set_filter, values=["全部定居点", "曾被攻克/围城", "正在被围攻", "仅城镇", "仅城堡"], width=14, state="readonly")
        cb3.pack(side="left", padx=6)
        cb3.bind("<<ComboboxSelected>>", lambda _e: self._refresh_settlements())
        ttk.Label(b3, text="双击城池 → 查看该城历代易主与围城史", foreground="#666").pack(side="left", padx=10)
        self.tv_set = self._make_tree(f3, COLS_BL_SETTLEMENT, [115, 58, 90, 125, 115, 70, 58, 58, 88, 78, 72, 60, 76, 260])
        self.tv_set.bind("<Double-1>", self._open_settlement_detail)

        # Tab 4: Kingdoms & Clans
        f4 = ttk.Frame(nb)
        nb.add(f4, text="王国与家族")
        b4 = ttk.Frame(f4)
        b4.pack(fill="x", pady=2)
        ttk.Radiobutton(b4, text="王国势力榜", value="kingdom", variable=self._kingdom_submode, command=self._switch_kc_view).pack(side="left", padx=4)
        ttk.Radiobutton(b4, text="家族豪门榜", value="clan", variable=self._kingdom_submode, command=self._switch_kc_view).pack(side="left", padx=4)
        ttk.Label(b4, text="筛选:").pack(side="left", padx=(12, 2))
        self.q_kc = tk.StringVar()
        e4 = ttk.Entry(b4, textvariable=self.q_kc, width=22)
        e4.pack(side="left", padx=4)
        e4.bind("<KeyRelease>", lambda _e: self._refresh_kc())
        ttk.Label(b4, text="双击王国 → 查看完整国史年表", foreground="#666").pack(side="left", padx=10)

        self.kc_holder = ttk.Frame(f4)
        self.kc_holder.pack(fill="both", expand=True)
        self.f4_k = ttk.Frame(self.kc_holder)
        self.f4_c = ttk.Frame(self.kc_holder)
        self.tv_kin = self._make_tree(self.f4_k, COLS_BL_KINGDOM, [130, 62, 105, 85, 75, 52, 52, 60, 66, 60, 60, 82, 82, 62, 76, 220])
        self.tv_kin.bind("<Double-1>", self._open_kingdom_detail)
        self.tv_clan = self._make_tree(self.f4_c, COLS_BL_CLAN, [145, 90, 130, 115, 90, 56, 76, 66, 78])
        self.tv_clan.bind("<Double-1>", lambda _e: self._show_row_detail(self.tv_clan, COLS_BL_CLAN, "家族详情"))
        self.f4_k.pack(fill="both", expand=True)

        # Tab 5: Fallen Heroes & Executions
        f5 = ttk.Frame(nb)
        nb.add(f5, text="英雄英烈录")
        b5 = ttk.Frame(f5)
        b5.pack(fill="x", pady=2)
        ttk.Label(b5, text="筛选(姓名/凶手/王国):").pack(side="left")
        self.q_fal = tk.StringVar()
        e5 = ttk.Entry(b5, textvariable=self.q_fal, width=22)
        e5.pack(side="left", padx=6)
        e5.bind("<KeyRelease>", lambda _e: self._refresh_fallen())
        self.fal_filter = tk.StringVar(value="全部死因")
        cb5 = ttk.Combobox(b5, textvariable=self.fal_filter, values=["全部死因", "被处决斩首", "战死沙场", "重伤/营啸致死", "自然老死"], width=14, state="readonly")
        cb5.pack(side="left", padx=6)
        cb5.bind("<<ComboboxSelected>>", lambda _e: self._refresh_fallen())
        self.tv_fal = self._make_tree(f5, COLS_BL_FALLEN, [120, 110, 125, 85, 58, 92, 115, 120, 110, 260])
        self.tv_fal.bind("<Double-1>", lambda _e: self._show_row_detail(self.tv_fal, COLS_BL_FALLEN, "领主英烈详情"))

        # Tab 6: Full Chronicle Stream
        f6 = ttk.Frame(nb)
        nb.add(f6, text="编年史事件流")
        b6 = ttk.Frame(f6)
        b6.pack(fill="x", pady=2)
        ttk.Label(b6, text="大类:").pack(side="left")
        self.ev_group = tk.StringVar(value="全部事件")
        cb6 = ttk.Combobox(b6, textvariable=self.ev_group, values=list(EVENT_GROUP_MAP.keys()), width=14, state="readonly")
        cb6.pack(side="left", padx=6)
        cb6.bind("<<ComboboxSelected>>", lambda _e: self._refresh_events())
        ttk.Label(b6, text="关键词:").pack(side="left", padx=(6, 2))
        self.q_ev = tk.StringVar()
        e6 = ttk.Entry(b6, textvariable=self.q_ev, width=24)
        e6.pack(side="left", padx=4)
        e6.bind("<KeyRelease>", lambda _e: self._refresh_events())
        self.ev_count_var = tk.StringVar(value="")
        ttk.Label(b6, textvariable=self.ev_count_var, foreground="#555").pack(side="left", padx=8)
        self.tv_ev = self._make_tree(f6, COLS_BL_EVENT, [108, 95, 125, 125, 110, 110, 480])
        self.tv_ev.bind("<Double-1>", lambda _e: self._show_row_detail(self.tv_ev, COLS_BL_EVENT, "编年史事件详情"))

    def _make_tree(self, parent, cols, widths):
        top_bar = ttk.Frame(parent)
        top_bar.pack(fill="x")
        wrap = ttk.Frame(parent)
        wrap.pack(fill="both", expand=True)

        tv = ttk.Treeview(wrap, columns=cols, show="headings")
        for c, w in zip(cols, widths):
            tv.heading(c, text=c, command=lambda cc=c, t=tv: self._sort_tree(t, cc))
            tv.column(c, width=w, minwidth=24, anchor="w", stretch=False)

        vs = ttk.Scrollbar(wrap, orient="vertical", command=tv.yview)
        hs_bot = ttk.Scrollbar(wrap, orient="horizontal", command=tv.xview)
        hs_top = ttk.Scrollbar(top_bar, orient="horizontal", command=tv.xview)
        hs_top.pack(fill="x")

        def _sync(a, b, _b=hs_bot, _t=hs_top):
            _b.set(a, b)
            _t.set(a, b)

        tv.configure(yscrollcommand=vs.set, xscrollcommand=_sync)
        tv.grid(row=0, column=0, sticky="nsew")
        vs.grid(row=0, column=1, sticky="ns")
        hs_bot.grid(row=1, column=0, sticky="ew")
        wrap.rowconfigure(0, weight=1)
        wrap.columnconfigure(0, weight=1)
        tv.bind("<Shift-MouseWheel>", lambda e, t=tv: (t.xview_scroll(-1 if e.delta > 0 else 1, "units"), "break")[1])
        return tv

    def _sort_tree(self, tv, col):
        key = (id(tv), col)
        rev = not self._sort.get(key, False)
        self._sort[key] = rev

        def _num(v):
            s = str(v).replace(",", "").strip()
            try:
                return (0, float(s))
            except Exception:
                return (1, s)

        items = [(tv.set(i, col), i) for i in tv.get_children()]
        items.sort(key=lambda t: _num(t[0]), reverse=rev)
        for k, (_, i) in enumerate(items):
            tv.move(i, "", k)

    @staticmethod
    def _fill(tv, rows):
        tv.delete(*tv.get_children())
        for r in rows:
            tv.insert("", "end", values=r)

    def _try_prefill_latest(self):
        latest = find_latest_export_file()
        if latest:
            self.cur_path = latest
            self.path_var.set(latest)
            self.btn_run.configure(state="normal")
            self.status.set("已检测到最新骑砍2导出文件，点击「开始分析」或「自动读取最新导出」")

    def open_export_dir(self):
        d = find_default_export_dir()
        d.mkdir(parents=True, exist_ok=True)
        try:
            if hasattr(os, "startfile"):
                os.startfile(str(d))
            else:
                import subprocess, sys as _sys
                subprocess.Popen(["open" if _sys.platform == "darwin" else "xdg-open", str(d)])
        except Exception as exc:
            messagebox.showinfo("导出目录", str(d) + f"\n（无法自动打开：{exc}）", parent=self)

    def load_latest(self):
        latest = find_latest_export_file()
        if not latest:
            messagebox.showinfo(
                "未找到导出文件",
                f"在默认目录中尚未找到骑砍2编年史文件：\n{find_default_export_dir()}\n\n"
                "请先在游戏内打开「百科全书首页」，点击「告诉我这里发生了什么」按钮导出，再点此按钮！",
                parent=self,
            )
            return
        self.cur_path = latest
        self.path_var.set(latest)
        self.btn_run.configure(state="normal")
        self.start()

    def pick(self):
        init_dir = str(find_default_export_dir()) if find_default_export_dir().is_dir() else ""
        p = filedialog.askopenfilename(
            title="选择《骑马与砍杀二》标准化编年史文件",
            initialdir=init_dir or None,
            filetypes=[("骑砍2编年史文本", "*.txt"), ("所有文件", "*.*")],
        )
        if p:
            self.cur_path = p
            self.path_var.set(p)
            self.btn_run.configure(state="normal")
            self.status.set("已选择文件，点击「开始分析」")

    def start(self):
        if self._running:
            return
        p = self.cur_path or self.path_var.get()
        if not os.path.isfile(p):
            messagebox.showwarning("提示", "请先选择有效的骑砍2导出 txt 文件", parent=self)
            return
        self._running = True
        self.btn_run.configure(state="disabled")
        self.pb["value"] = 10
        self.status.set("正在解析骑砍2编年史…")

        def worker():
            try:
                an = BannerlordAnalysis()
                an.load(p, progress=lambda n: self.after(0, lambda nn=n: self.status.set(f"已读取 {nn:,} 行…")))
                self.after(0, lambda: self._on_loaded(an))
            except Exception as exc:
                self.after(0, lambda e=exc: self._on_error(e))

        threading.Thread(target=worker, daemon=True).start()

    def _on_error(self, exc):
        self._running = False
        self.btn_run.configure(state="normal")
        self.pb["value"] = 0
        self.status.set("解析失败")
        messagebox.showerror("解析失败", str(exc), parent=self)

    def _on_loaded(self, an):
        self._running = False
        self.btn_run.configure(state="normal")
        self.an = an
        self.pb["value"] = 100
        self.status.set(
            f"完成：{len(an.kingdoms)} 王国 | {len(an.war_rows)} 战局 | {len(an.battles)} 战役 | {len(an.events)} 事件"
        )
        self.render_all()
        if callable(self._on_analyzed):
            try:
                self._on_analyzed(an)
            except Exception:
                pass

    def render_all(self):
        if not self.an:
            return
        report = self.an.build_summary_report()
        self.txt_sum.configure(state="normal")
        self.txt_sum.delete("1.0", "end")
        self.txt_sum.insert("end", report)
        self.txt_sum.configure(state="disabled")

        self._refresh_ruler()
        self._refresh_wars()
        self._refresh_battles()
        self._refresh_settlements()
        self._refresh_kc()
        self._refresh_fallen()
        self._refresh_events()

    def _refresh_ruler(self):
        if not self.an:
            return
        rs = self.an.ruler_summary or {}
        b_tot = int(rs.get("battles_total") or 0)
        b_win = int(rs.get("battles_won") or 0)
        b_loss = int(rs.get("battles_lost") or 0)
        wr = (b_win * 100.0 / b_tot) if b_tot > 0 else 0.0
        self.ruler_banner_var.set(
            f"主角：{rs.get('player_name', '—')}（{rs.get('player_age', 0)}岁） | 家族：{rs.get('player_clan', '—')}"
            f"（{rs.get('player_clan_tier', 0)}级 · 声望 {rs.get('player_renown', 0)}） | 势力：{rs.get('player_faction', '—')}"
            f" | 财富：{int(rs.get('player_gold') or 0):,} 第纳尔\n"
            f"参战：{b_win}胜 / {b_loss}败（共 {b_tot} 场，胜率 {wr:.1f}%） | 阵斩领主：{rs.get('battle_kills', 0)} 人"
            f" | 处决斩首：{rs.get('execs', 0)} 人 | 主角个人事件：{rs.get('events_total', 0)} 条"
        )
        grp_name = self.ruler_group.get()
        grp = RULER_GROUP_MAP.get(grp_name)
        inc_bat = self.ruler_include_battles.get()
        q = self.q_ruler.get().strip().lower()
        rows = []
        for r in self.an.ruler_rows:
            is_bat = bool(r[8])
            if is_bat and not inc_bat and grp_name != "参战战役":
                continue
            if grp is not None and r[7] not in grp:
                continue
            if q and q not in " ".join(str(x) for x in r[:7]).lower():
                continue
            rows.append(r[:7])
        self.ruler_count_var.set(f"显示 {len(rows):,} / {len(self.an.ruler_rows):,} 条")
        self._fill(self.tv_ruler, rows[:5000])

    def _refresh_wars(self):
        if not self.an:
            return
        q = self.q_war.get().strip().lower()
        only_act = self.only_active_war.get()
        rows = []
        for r in self.an.war_rows:
            if only_act and r[0] != "交战中":
                continue
            if q and q not in (r[1] + " " + r[2]).lower():
                continue
            rows.append(r)
        self._fill(self.tv_war, rows)

    def _refresh_battles(self):
        if not self.an:
            return
        q = self.q_bat.get().strip().lower()
        flt = self.bat_filter.get()
        rows = []
        for r in self.an.battle_rows:
            if flt == "仅攻城/围城战" and ("攻城" not in r[1] and "围城" not in r[1] and "突围" not in r[1]):
                continue
            if flt == "仅主角参战" and not str(r[13]).startswith("是"):
                continue
            if flt == "血战(伤亡≥200)" and int(r[11] or 0) < 200:
                continue
            if q and q not in " ".join(str(x) for x in r[:10]).lower():
                continue
            rows.append(r)
        self._fill(self.tv_bat, rows)

    def _refresh_settlements(self):
        if not self.an:
            return
        q = self.q_set.get().strip().lower()
        flt = self.set_filter.get()
        rows = []
        for r in self.an.settlement_rows:
            if flt == "曾被攻克/围城" and (r[9] <= 0 and r[10] <= 0):
                continue
            if flt == "正在被围攻" and "被围" not in r[12]:
                continue
            if flt == "仅城镇" and r[1] != "城镇":
                continue
            if flt == "仅城堡" and r[1] != "城堡":
                continue
            if q and q not in " ".join(str(x) for x in r[:5]).lower():
                continue
            rows.append(r)
        self._fill(self.tv_set, rows)

    def _switch_kc_view(self):
        if self._kingdom_submode.get() == "kingdom":
            self.f4_c.pack_forget()
            self.f4_k.pack(fill="both", expand=True)
        else:
            self.f4_k.pack_forget()
            self.f4_c.pack(fill="both", expand=True)
        self._refresh_kc()

    def _refresh_kc(self):
        if not self.an:
            return
        q = self.q_kc.get().strip().lower()
        if self._kingdom_submode.get() == "kingdom":
            rows = [r for r in self.an.kingdom_rows if not q or q in " ".join(str(x) for x in r[:4]).lower()]
            self._fill(self.tv_kin, rows)
        else:
            rows = [r for r in self.an.clan_rows if not q or q in " ".join(str(x) for x in r[:5]).lower()]
            self._fill(self.tv_clan, rows)

    def _refresh_fallen(self):
        if not self.an:
            return
        q = self.q_fal.get().strip().lower()
        flt = self.fal_filter.get()
        rows = []
        for r in self.an.fallen_rows:
            if flt != "全部死因" and r[5] != flt:
                continue
            if q and q not in " ".join(str(x) for x in r).lower():
                continue
            rows.append(r)
        self._fill(self.tv_fal, rows)

    def _refresh_events(self):
        if not self.an:
            return
        grp = EVENT_GROUP_MAP.get(self.ev_group.get())
        q = self.q_ev.get().strip().lower()
        rows = []
        for r in self.an.event_rows:
            if grp is not None and r[7] not in grp:
                continue
            if q and q not in " ".join(str(x) for x in r[:7]).lower():
                continue
            rows.append(r[:7])
        self.ev_count_var.set(f"显示 {len(rows):,} / {len(self.an.event_rows):,} 条")
        self._fill(self.tv_ev, rows[:5000])

    # ---------- Drill-down Dialogs ----------
    def _show_timeline_popup(self, title, header_lines, timeline_lines):
        w = tk.Toplevel(self)
        w.title(title)
        w.geometry("860x560")
        w.transient(self.winfo_toplevel())
        tx = tk.Text(w, wrap="word", font=(UI_FONT, 10), padx=12, pady=10)
        sb = ttk.Scrollbar(w, command=tx.yview)
        tx.configure(yscrollcommand=sb.set)
        tx.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        content = list(header_lines)
        content.append("")
        content.append("—— 编年史时间轴 ——")
        if timeline_lines:
            content.extend(timeline_lines)
        else:
            content.append("（暂无关联的详细编年史记录；继续游玩后 Mod 会实时补充每一场大战与攻城记录。）")
        tx.insert("end", "\n".join(content))
        tx.configure(state="disabled")

    def _open_war_detail(self, _evt=None):
        if not self.an:
            return
        sel = self.tv_war.selection()
        if not sel:
            return
        v = self.tv_war.item(sel[0], "values")
        f1, f2 = v[1], v[2]
        header = [
            f"战争双方：{f1}  vs  {f2}（{v[0]} · {v[12]}）",
            f"起止日期：{v[3]} → {v[4]}（持续 {v[5]} 天）",
            f"兵力伤亡：{f1} 折损 {v[6]} vs {f2} 折损 {v[7]}（总伤亡 {v[8]}）",
            f"攻城比：{v[9]}    劫掠比：{v[10]}    赔款：{v[11]}    局势：{v[13]}",
        ]
        self._show_timeline_popup(f"战争完整时间轴 · {f1} vs {f2}", header, self.an.get_war_timeline(f1, f2))

    def _open_settlement_detail(self, _evt=None):
        if not self.an:
            return
        sel = self.tv_set.selection()
        if not sel:
            return
        v = self.tv_set.item(sel[0], "values")
        nm = v[0]
        header = [
            f"定居点：{nm}（{v[1]} · 原 {v[2]} 文化）",
            f"当前归属：{v[3]} / {v[4]}    状态：{v[12]}",
            f"繁荣 {v[5]} | 治安 {v[6]} | 忠诚 {v[7]} | 防务（驻军+民兵）{v[8]}",
            f"历史攻克易手 {v[9]} 次 | 遭围城 {v[10]} 次 | 叛乱 {v[11]} 次",
        ]
        self._show_timeline_popup(f"城池易主与攻防史 · {nm}", header, self.an.get_settlement_timeline(nm))

    def _open_kingdom_detail(self, _evt=None):
        if not self.an:
            return
        sel = self.tv_kin.selection()
        if not sel:
            return
        v = self.tv_kin.item(sel[0], "values")
        nm = v[0]
        header = [
            f"王国：{nm}（{v[1]}） | 君主：{v[2]} | 文化：{v[3]}",
            f"总军力：{v[4]} | 领地：{v[5]} 城镇 {v[6]} 城堡 | 家族数：{v[7]}",
            f"攻城 +{v[9]} / 失城 -{v[10]} | 造成伤亡 {v[11]} / 自身折损 {v[12]}（比值 {v[13]}）",
            f"家族进出：{v[14]} | 当前敌国：{v[15]}",
        ]
        self._show_timeline_popup(f"王国编年史 · {nm}", header, self.an.get_kingdom_timeline(nm))

    def _show_row_detail(self, tv, cols, title):
        sel = tv.selection()
        if not sel:
            return
        vals = tv.item(sel[0], "values")
        lines = [f"{c}：{val}" for c, val in zip(cols, vals)]
        w = tk.Toplevel(self)
        w.title(title)
        w.geometry("760x360")
        w.transient(self.winfo_toplevel())
        tx = tk.Text(w, wrap="word", font=(UI_FONT, 10), padx=12, pady=10)
        tx.pack(fill="both", expand=True)
        tx.insert("end", "\n".join(lines))
        tx.configure(state="disabled")

    # ---------- Exports ----------
    def export_report(self):
        if not self.an:
            messagebox.showinfo("提示", "请先分析一份骑砍2编年史文件", parent=self)
            return
        choice = messagebox.askyesnocancel(
            "选择战史总览导出版本",
            "请选择要导出的战史总览报告版本：\n\n"
            "• 点击【是】：导出「详细版」（包含完整结婚/怀孕/分娩与第三方模组事件明细）\n"
            "• 点击【否】：导出「精简版」（聚焦核心战争、攻城、异常重大事件，省略常规家事）\n"
            "• 点击【取消】：取消导出",
            parent=self,
        )
        if choice is None:
            return
        mode = "detailed" if choice else "compact"
        suffix = "骑砍2战史总览_详细版" if choice else "骑砍2战史总览_精简版"
        p = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("文本战史报告", "*.txt")],
            initialfile=export_name(self.cur_path, suffix, ".txt"),
        )
        if not p:
            return
        try:
            with open(p, "w", encoding="utf-8-sig") as f:
                f.write(self.an.build_summary_report(detail_mode=mode))
            messagebox.showinfo("导出完成", f"已导出{'详细版' if choice else '精简版'}战史报告：\n{p}", parent=self)
        except Exception as exc:
            messagebox.showerror("导出失败", str(exc), parent=self)

    def export_csv(self):
        if not self.an:
            messagebox.showinfo("提示", "还没有可导出的数据", parent=self)
            return
        tab = self.nb.index(self.nb.select())
        if tab == 0:
            return self.export_report()
        mapping = {
            1: ("骑砍2主角纪事", COLS_BL_RULER, self.tv_ruler),
            2: ("骑砍2战争账本", COLS_BL_WAR, self.tv_war),
            3: ("骑砍2关键战役", COLS_BL_BATTLE, self.tv_bat),
            4: ("骑砍2城池易手", COLS_BL_SETTLEMENT, self.tv_set),
            5: ("骑砍2王国势力", COLS_BL_KINGDOM, self.tv_kin) if self._kingdom_submode.get() == "kingdom"
               else ("骑砍2家族豪门", COLS_BL_CLAN, self.tv_clan),
            6: ("骑砍2英雄英烈录", COLS_BL_FALLEN, self.tv_fal),
            7: ("骑砍2编年史事件流", COLS_BL_EVENT, self.tv_ev),
        }
        cat, head, tv = mapping[tab]
        rows = [tv.item(i, "values") for i in tv.get_children()]
        p = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV 文件", "*.csv")],
            initialfile=export_name(self.cur_path, cat, ".csv"),
        )
        if not p:
            return
        try:
            with open(p, "w", encoding="utf-8-sig", newline="") as f:
                w = csv.writer(f)
                w.writerow(head)
                for row in rows:
                    w.writerow([export_guard._safe(val) for val in row])
            messagebox.showinfo("导出完成", f"已导出 {len(rows)} 行：\n{p}", parent=self)
        except Exception as exc:
            messagebox.showerror("导出失败", str(exc), parent=self)


def bannerlord_selftest(path, out=None):
    an = BannerlordAnalysis()
    an.load(path)
    rep = an.build_summary_report()
    msg = (
        f"ok=True lines={an.total_lines} bad={an.bad_lines} "
        f"kingdoms={len(an.kingdoms)} clans={len(an.clans)} settlements={len(an.settlements)} "
        f"wars={len(an.war_rows)} battles={len(an.battles)} events={len(an.events)} fallen={len(an.fallen_rows)}\n"
    )
    if out:
        with open(out, "w", encoding="utf-8") as f:
            f.write(msg + "\n" + rep)
    return msg, rep
