# -*- coding: utf-8 -*-
"""Esports Manager 2026 dedicated match & career history analyzer & UI panel.

Works in tandem with EM2026-ModSuite's F9 export button
("导出历史战绩供 TimelineAnalyzer 分析"), reading the standardized
`#!EM2026CHRONICLE v1` JSONL-in-.txt export with zero regex ambiguity.
"""

from collections import Counter, defaultdict
import csv
import json
import os
from pathlib import Path
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

UI_FONT = os.environ.get("TIMELINE_UI_FONT") or "Microsoft YaHei UI"
MONO_FONT = os.environ.get("TIMELINE_MONO_FONT") or "Consolas"

TIER_LABELS = {
    "Major": "Major",
    "T1": "T1 大赛",
    "T2": "T2 赛事",
    "T3": "T3 赛事",
    "T4": "T4 赛事",
}


def is_em2026_file(path):
    try:
        with open(path, "r", encoding="utf-8-sig", errors="ignore") as f:
            first = f.readline().strip()
            return first.startswith("#!EM2026CHRONICLE")
    except Exception:
        return False


def parse_em2026_file(path):
    meta = {}
    tournaments = []
    matches = []
    players = []
    teams = []
    lines = 0
    bad_lines = 0

    with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
        for raw in f:
            lines += 1
            s = raw.strip()
            if not s or s.startswith("#!"):
                continue
            try:
                obj = json.loads(s)
            except Exception:
                bad_lines += 1
                continue
            rec = obj.get("rec")
            if rec == "meta":
                meta = obj
            elif rec == "tournament":
                tournaments.append(obj)
            elif rec == "match":
                matches.append(obj)
            elif rec == "player":
                players.append(obj)
            elif rec == "team":
                teams.append(obj)

    user_matches = [m for m in matches if m.get("is_user")]
    user_wins = sum(1 for m in user_matches if m.get("user_won"))
    user_losses = len(user_matches) - user_wins
    win_rate = (user_wins * 100.0 / len(user_matches)) if user_matches else 0.0

    user_tours = [t for t in tournaments if t.get("user_played")]
    titles = [t for t in user_tours if t.get("user_place") == 1]
    major_titles = [t for t in titles if t.get("tier") == "Major"]
    t1_titles = [t for t in titles if t.get("tier") == "T1"]
    runner_ups = [t for t in user_tours if t.get("user_place") == 2]

    # Longest win streak
    cur_streak = 0
    best_streak = 0
    for m in user_matches:
        if m.get("user_won"):
            cur_streak += 1
            if cur_streak > best_streak:
                best_streak = cur_streak
        else:
            cur_streak = 0

    # Opponent H2H summary
    opp_stats = defaultdict(lambda: [0, 0])
    club_id = str(meta.get("club_id") or "")
    club_name = str(meta.get("club_name") or "")
    for m in user_matches:
        t1_id = str(m.get("team1_id") or "")
        if club_id and t1_id.lower() == club_id.lower():
            opp = m.get("team2_name") or m.get("team2_id") or "未知"
        elif m.get("team1_name") == club_name:
            opp = m.get("team2_name") or "未知"
        else:
            opp = m.get("team1_name") or "未知"
        if m.get("user_won"):
            opp_stats[opp][0] += 1
        else:
            opp_stats[opp][1] += 1

    top_opps = sorted(opp_stats.items(), key=lambda kv: (kv[1][0] + kv[1][1], kv[1][0]), reverse=True)[:10]

    # Build overview summary text
    roster = meta.get("roster") or []
    summary_lines = [
        f"俱乐部：{club_name or '未知俱乐部'} ({meta.get('club_country') or '-'})",
        f"存档日期：{meta.get('game_date') or '-'}   |   VRS 世界排名：#{meta.get('vrs_rank') or '-'}   |   ERS 积分：{meta.get('ers') or 0}",
        f"当前主力阵容：{', '.join(roster) if roster else '暂无数据'}",
        "",
        "【主队战绩概览】",
        f"  总场次：{len(user_matches)} 场   |   胜 / 负：{user_wins} 胜 {user_losses} 负   |   总胜率：{win_rate:.1f}%   |   最长连胜：{best_streak} 连胜",
        f"  参赛赛事：{len(user_tours)} 项   |   夺冠：{len(titles)} 冠（Major {len(major_titles)} 冠 · T1 {len(t1_titles)} 冠）   |   亚军：{len(runner_ups)} 次",
        f"  存档全联盟记录：{len(tournaments)} 项赛事 · {len(matches)} 场比赛 · {len(teams)} 支俱乐部 · {len(players)} 名选手",
        "",
    ]

    if titles:
        summary_lines.append("【夺冠荣誉殿堂】")
        for t in titles:
            city = f" ({t.get('city')})" if t.get("city") else ""
            mvp = f" · MVP: {t.get('mvp_name')}" if t.get("mvp_name") else ""
            summary_lines.append(
                f"  ★ [{t.get('date_end') or '-'}] [{t.get('tier')}] {t.get('name')}{city}  奖金 ${int(t.get('prize') or 0):,}{mvp}"
            )
        summary_lines.append("")

    if top_opps:
        summary_lines.append("【最常交手对手 Top 10】")
        for opp, (w, l) in top_opps:
            tot = w + l
            wr = w * 100.0 / tot if tot else 0.0
            summary_lines.append(f"  - vs {opp:22s}  {w} 胜 {l} 负 ({wr:.1f}%)")
        summary_lines.append("")

    return {
        "path": str(path),
        "lines": lines,
        "bad_lines": bad_lines,
        "meta": meta,
        "tournaments": tournaments,
        "matches": matches,
        "players": players,
        "teams": teams,
        "stats": {
            "user_matches": len(user_matches),
            "user_wins": user_wins,
            "user_losses": user_losses,
            "win_rate": round(win_rate, 1),
            "best_streak": best_streak,
            "user_tours": len(user_tours),
            "titles": len(titles),
            "major_titles": len(major_titles),
            "t1_titles": len(t1_titles),
            "runner_ups": len(runner_ups),
        },
        "summary_text": "\n".join(summary_lines),
    }


def em2026_selftest(in_path, out_path=None):
    data = parse_em2026_file(in_path)
    st = data["stats"]
    msg = (
        f"EM2026_SELFTEST OK club={data['meta'].get('club_name')} "
        f"tours={len(data['tournaments'])} matches={len(data['matches'])} "
        f"user_matches={st['user_matches']} wins={st['user_wins']} titles={st['titles']}\n"
    )
    if out_path:
        Path(out_path).write_text(data["summary_text"], encoding="utf-8")
    return msg, data


class Em2026Panel(tk.Frame):
    """Dedicated secondary page for Esports Manager 2026 career & match history."""

    def __init__(self, master, on_analyzed=None):
        super().__init__(master, bg="#f8fafc")
        self._on_analyzed = on_analyzed
        self.cur_path = None
        self.data = None

        self._build_top_bar()
        self._build_notebook()

    def _build_top_bar(self):
        top = tk.Frame(self, bg="#ffffff", padx=10, pady=8, highlightthickness=1, highlightbackground="#e2e8f0")
        top.pack(fill="x", padx=8, pady=(6, 4))

        tk.Label(top, text="战绩文件：", bg="#ffffff", fg="#334155", font=(UI_FONT, 9, "bold")).pack(side="left")
        self.path_var = tk.StringVar(value="未选择（请在游戏内按 F9 → 导出历史战绩 .txt）")
        tk.Entry(top, textvariable=self.path_var, state="readonly", width=62, font=(UI_FONT, 9)).pack(
            side="left", padx=(4, 6), fill="x", expand=True
        )

        tk.Button(
            top, text="选择战绩 TXT", relief="flat", bg="#e2e8f0", fg="#0f172a", padx=12, pady=4,
            cursor="hand2", font=(UI_FONT, 9), command=self._pick_file
        ).pack(side="left", padx=(0, 6))

        self.btn_run = tk.Button(
            top, text="开始分析", relief="flat", bg="#2563eb", fg="#ffffff", padx=14, pady=4,
            cursor="hand2", font=(UI_FONT, 9, "bold"), state="disabled", command=self.run_analysis
        )
        self.btn_run.pack(side="left", padx=(0, 6))

        self.btn_export_md = tk.Button(
            top, text="导出 MD 报告", relief="flat", bg="#0f766e", fg="#ffffff", padx=10, pady=4,
            cursor="hand2", font=(UI_FONT, 9), state="disabled", command=self._export_markdown
        )
        self.btn_export_md.pack(side="left", padx=(0, 6))

        self.btn_export_csv = tk.Button(
            top, text="导出比赛 CSV", relief="flat", bg="#475569", fg="#ffffff", padx=10, pady=4,
            cursor="hand2", font=(UI_FONT, 9), state="disabled", command=self._export_csv
        )
        self.btn_export_csv.pack(side="left")

        self.status_var = tk.StringVar(value="就绪 · 支持 #!EM2026CHRONICLE v1 格式")
        tk.Label(self, textvariable=self.status_var, bg="#f8fafc", fg="#475569", anchor="w",
                 font=(UI_FONT, 9)).pack(fill="x", padx=12, pady=(0, 4))

    def _build_notebook(self):
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=8, pady=(0, 6))

        # Tab 1: Overview
        tab_ov = tk.Frame(self.nb, bg="#ffffff")
        self.nb.add(tab_ov, text="战绩总览")
        self.txt_overview = tk.Text(tab_ov, wrap="word", font=(MONO_FONT, 10), bg="#ffffff", fg="#0f172a", padx=12, pady=10)
        sb_ov = ttk.Scrollbar(tab_ov, orient="vertical", command=self.txt_overview.yview)
        self.txt_overview.configure(yscrollcommand=sb_ov.set)
        sb_ov.pack(side="right", fill="y")
        self.txt_overview.pack(fill="both", expand=True)

        # Tab 2: Tournaments
        tab_tr = tk.Frame(self.nb, bg="#ffffff")
        self.nb.add(tab_tr, text="赛事与夺冠史")
        f_tr = tk.Frame(tab_tr, bg="#f8fafc", padx=8, pady=6)
        f_tr.pack(fill="x")
        self.tr_tier_var = tk.StringVar(value="全部级别")
        ttk.Combobox(f_tr, textvariable=self.tr_tier_var, values=["全部级别", "Major", "T1", "T2", "T3", "T4"],
                     state="readonly", width=10).pack(side="left", padx=(0, 8))
        self.tr_only_user = tk.BooleanVar(value=False)
        tk.Checkbutton(f_tr, text="仅主队参赛", variable=self.tr_only_user, bg="#f8fafc",
                       command=self._refresh_tournaments).pack(side="left", padx=(0, 8))
        self.tr_q_var = tk.StringVar()
        tk.Entry(f_tr, textvariable=self.tr_q_var, width=28).pack(side="left", padx=(0, 6))
        tk.Button(f_tr, text="筛选", command=self._refresh_tournaments).pack(side="left")
        self.tr_tier_var.trace_add("write", lambda *_: self._refresh_tournaments())

        self.tree_tours = self._make_tree(
            tab_tr,
            columns=("date", "tier", "name", "city", "prize", "winner", "runner_up", "user_place", "mvp"),
            headings=("结束日期", "级别", "赛事名称", "举办地", "奖金池", "冠军", "亚军", "主队名次", "MVP"),
            widths=(95, 70, 230, 120, 95, 140, 130, 75, 110),
        )

        # Tab 3: Matches
        tab_m = tk.Frame(self.nb, bg="#ffffff")
        self.nb.add(tab_m, text="比赛战绩明细")
        f_m = tk.Frame(tab_m, bg="#f8fafc", padx=8, pady=6)
        f_m.pack(fill="x")
        self.m_only_user = tk.BooleanVar(value=True)
        tk.Checkbutton(f_m, text="仅主队比赛", variable=self.m_only_user, bg="#f8fafc",
                       command=self._refresh_matches).pack(side="left", padx=(0, 8))
        self.m_res_var = tk.StringVar(value="全部结果")
        ttk.Combobox(f_m, textvariable=self.m_res_var, values=["全部结果", "仅胜场", "仅负场"],
                     state="readonly", width=10).pack(side="left", padx=(0, 8))
        self.m_q_var = tk.StringVar()
        tk.Entry(f_m, textvariable=self.m_q_var, width=28).pack(side="left", padx=(0, 6))
        tk.Button(f_m, text="筛选", command=self._refresh_matches).pack(side="left")
        self.m_res_var.trace_add("write", lambda *_: self._refresh_matches())

        self.tree_matches = self._make_tree(
            tab_m,
            columns=("date", "tier", "tour", "bo", "t1", "score", "t2", "res", "mvp"),
            headings=("日期", "级别", "赛事", "赛制", "队伍 1", "比分", "队伍 2", "胜方/主队结果", "MVP"),
            widths=(95, 65, 200, 55, 140, 65, 140, 130, 110),
        )

        # Tab 4: Players
        tab_p = tk.Frame(self.nb, bg="#ffffff")
        self.nb.add(tab_p, text="阵容与选手统计")
        f_p = tk.Frame(tab_p, bg="#f8fafc", padx=8, pady=6)
        f_p.pack(fill="x")
        self.p_only_user = tk.BooleanVar(value=False)
        tk.Checkbutton(f_p, text="仅主队选手", variable=self.p_only_user, bg="#f8fafc",
                       command=self._refresh_players).pack(side="left", padx=(0, 8))
        self.p_q_var = tk.StringVar()
        tk.Entry(f_p, textvariable=self.p_q_var, width=26).pack(side="left", padx=(0, 6))
        tk.Button(f_p, text="筛选", command=self._refresh_players).pack(side="left")

        self.tree_players = self._make_tree(
            tab_p,
            columns=("nick", "team", "role", "age", "country", "rating", "earnings", "squad"),
            headings=("ID", "所属俱乐部", "位置", "年龄", "国籍", "Rating", "生涯奖金", "阵容状态"),
            widths=(130, 160, 100, 60, 110, 75, 110, 90),
        )

        # Tab 5: Teams / VRS
        tab_tm = tk.Frame(self.nb, bg="#ffffff")
        self.nb.add(tab_tm, text="世界排名与俱乐部")
        self.tree_teams = self._make_tree(
            tab_tm,
            columns=("rank", "name", "country", "ers", "rating", "trophies", "state"),
            headings=("VRS 排名", "俱乐部名称", "国家/地区", "ERS 积分", "战力评分", "奖杯数", "状态"),
            widths=(80, 220, 120, 90, 90, 80, 100),
        )

    def _make_tree(self, parent, columns, headings, widths):
        wrap = tk.Frame(parent, bg="#ffffff")
        wrap.pack(fill="both", expand=True)
        tree = ttk.Treeview(wrap, columns=columns, show="headings")
        for col, title, w in zip(columns, headings, widths):
            tree.heading(col, text=title)
            tree.column(col, width=w, anchor="w")
        vsb = ttk.Scrollbar(wrap, orient="vertical", command=tree.yview)
        hsb = ttk.Scrollbar(wrap, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        vsb.pack(side="right", fill="y")
        hsb.pack(side="bottom", fill="x")
        tree.pack(fill="both", expand=True)
        return tree

    def _pick_file(self):
        p = filedialog.askopenfilename(
            title="选择 EM2026 导出的历史战绩文件",
            filetypes=[("EM2026 战绩文件", "*.txt"), ("所有文件", "*.*")],
        )
        if not p:
            return
        self.cur_path = p
        self.path_var.set(p)
        self.btn_run.configure(state="normal")
        self.run_analysis()

    def run_analysis(self):
        if not self.cur_path or not os.path.isfile(self.cur_path):
            messagebox.showwarning("提示", "请先选择有效的 EM2026 历史战绩 TXT 文件。")
            return
        self.status_var.set("正在解析 EM2026 历史战绩...")
        self.btn_run.configure(state="disabled")

        def _worker():
            try:
                res = parse_em2026_file(self.cur_path)
                self.after(0, lambda: self._on_loaded(res))
            except Exception as ex:
                self.after(0, lambda: self._on_error(str(ex)))

        threading.Thread(target=_worker, daemon=True).start()

    def _on_error(self, msg):
        self.btn_run.configure(state="normal")
        self.status_var.set(f"解析失败：{msg}")
        messagebox.showerror("解析失败", msg)

    def _on_loaded(self, data):
        self.data = data
        self.btn_run.configure(state="normal")
        self.btn_export_md.configure(state="normal")
        self.btn_export_csv.configure(state="normal")

        st = data["stats"]
        self.status_var.set(
            f"已加载：{data['meta'].get('club_name') or '俱乐部'} · "
            f"{len(data['tournaments'])} 项赛事 · {len(data['matches'])} 场比赛"
            f"（主队 {st['user_matches']} 场，{st['user_wins']} 胜 {st['user_losses']} 负，{st['titles']} 冠）"
        )

        self.txt_overview.configure(state="normal")
        self.txt_overview.delete("1.0", "end")
        self.txt_overview.insert("1.0", data["summary_text"])
        self.txt_overview.configure(state="disabled")

        self._refresh_tournaments()
        self._refresh_matches()
        self._refresh_players()
        self._refresh_teams()

        if callable(self._on_analyzed):
            try:
                self._on_analyzed()
            except Exception:
                pass

    def _refresh_tournaments(self):
        self.tree_tours.delete(*self.tree_tours.get_children())
        if not self.data:
            return
        want_tier = self.tr_tier_var.get()
        only_u = self.tr_only_user.get()
        q = self.tr_q_var.get().strip().lower()
        for t in reversed(self.data["tournaments"]):
            if want_tier != "全部级别" and t.get("tier") != want_tier:
                continue
            if only_u and not t.get("user_played"):
                continue
            if q and q not in (f"{t.get('name')} {t.get('city')} {t.get('winner_name')} {t.get('mvp_name')}".lower()):
                continue
            up = t.get("user_place") or 0
            place_str = f"第 {up} 名" if up > 0 else ("参赛" if t.get("user_played") else "-")
            city_str = f"{t.get('country')}/{t.get('city')}" if t.get("city") else ("线上" if not t.get("is_lan") else "-")
            self.tree_tours.insert("", "end", values=(
                t.get("date_end") or "-",
                t.get("tier") or "-",
                t.get("name") or "-",
                city_str,
                f"${int(t.get('prize') or 0):,}",
                t.get("winner_name") or "-",
                t.get("runner_up") or "-",
                place_str,
                t.get("mvp_name") or "-",
            ))

    def _refresh_matches(self):
        self.tree_matches.delete(*self.tree_matches.get_children())
        if not self.data:
            return
        only_u = self.m_only_user.get()
        res_f = self.m_res_var.get()
        q = self.m_q_var.get().strip().lower()
        for m in reversed(self.data["matches"]):
            if only_u and not m.get("is_user"):
                continue
            if res_f == "仅胜场" and not m.get("user_won"):
                continue
            if res_f == "仅负场" and (not m.get("is_user") or m.get("user_won")):
                continue
            if q and q not in (f"{m.get('tournament_name')} {m.get('team1_name')} {m.get('team2_name')} {m.get('mvp_name')}".lower()):
                continue
            if m.get("is_user"):
                res_txt = "✅ 主队胜" if m.get("user_won") else "❌ 主队负"
            else:
                res_txt = m.get("winner_name") or "-"
            self.tree_matches.insert("", "end", values=(
                m.get("date") or "-",
                m.get("tier") or "-",
                m.get("tournament_name") or "-",
                m.get("bo") or "-",
                m.get("team1_name") or "-",
                f"{m.get('score1', 0)} : {m.get('score2', 0)}",
                m.get("team2_name") or "-",
                res_txt,
                m.get("mvp_name") or "-",
            ))

    def _refresh_players(self):
        self.tree_players.delete(*self.tree_players.get_children())
        if not self.data:
            return
        only_u = self.p_only_user.get()
        q = self.p_q_var.get().strip().lower()
        for p in self.data["players"]:
            if only_u and not p.get("is_user_team"):
                continue
            if q and q not in (f"{p.get('nick')} {p.get('team_name')} {p.get('country')}".lower()):
                continue
            sq = "主力" if p.get("is_main_squad") else ("替补/青训" if p.get("is_user_team") else ("退役" if p.get("retired") else "现役"))
            self.tree_players.insert("", "end", values=(
                p.get("nick") or "-",
                p.get("team_name") or "-",
                p.get("role") or "-",
                p.get("age") or "-",
                p.get("country") or "-",
                p.get("rating") or 0,
                f"${int(p.get('career_earnings') or 0):,}",
                sq,
            ))

    def _refresh_teams(self):
        self.tree_teams.delete(*self.tree_teams.get_children())
        if not self.data:
            return
        for tm in sorted(self.data["teams"], key=lambda x: (x.get("rank") or 9999, -(x.get("ers") or 0))):
            rk = f"#{tm.get('rank')}" if (tm.get("rank") or 0) > 0 else "-"
            st = "★ 玩家俱乐部" if tm.get("is_user") else ("已破产解散" if tm.get("is_disbanded") else "现役")
            self.tree_teams.insert("", "end", values=(
                rk,
                tm.get("name") or "-",
                tm.get("country") or "-",
                tm.get("ers") or 0,
                tm.get("rating") or 0,
                tm.get("trophies") or 0,
                st,
            ))

    def _export_markdown(self):
        if not self.data:
            return
        p = filedialog.asksaveasfilename(
            title="导出 EM2026 战史 Markdown 报告",
            defaultextension=".md",
            filetypes=[("Markdown 文件", "*.md")],
        )
        if not p:
            return
        Path(p).write_text(self.data["summary_text"], encoding="utf-8")
        messagebox.showinfo("导出成功", f"已保存至：{p}")

    def _export_csv(self):
        if not self.data:
            return
        p = filedialog.asksaveasfilename(
            title="导出 EM2026 比赛战绩 CSV",
            defaultextension=".csv",
            filetypes=[("CSV 文件", "*.csv")],
        )
        if not p:
            return
        import export_guard
        with open(p, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["日期", "级别", "赛事", "赛制", "队伍1", "比分1", "比分2", "队伍2", "胜方", "是否主队", "主队胜", "MVP"])
            for m in self.data["matches"]:
                w.writerow([export_guard._safe(v) for v in (
                    m.get("date", ""), m.get("tier", ""), m.get("tournament_name", ""), m.get("bo", ""),
                    m.get("team1_name", ""), m.get("score1", 0), m.get("score2", 0), m.get("team2_name", ""),
                    m.get("winner_name", ""), m.get("is_user", False), m.get("user_won", False), m.get("mvp_name", ""),
                )])
        messagebox.showinfo("导出成功", f"已保存至：{p}")
