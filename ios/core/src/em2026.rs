use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::collections::HashMap;
use std::fs::{self, File};
use std::io::{BufRead, BufReader, BufWriter, Write};
use std::path::Path;

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;

pub fn is_em2026_file(path: &Path) -> bool {
    let Ok(f) = File::open(path) else { return false };
    let mut r = BufReader::new(f);
    let mut line = String::new();
    if r.read_line(&mut line).is_err() {
        return false;
    }
    let trimmed = line.trim_start_matches('\u{feff}').trim();
    trimmed.starts_with("#!EM2026CHRONICLE")
}

pub fn is_em2026_dir(dir: &Path) -> bool {
    dir.join("em2026.json").is_file()
}

#[derive(Serialize, Deserialize)]
struct StoredEm2026 {
    name: String,
    club_name: String,
    game_date: String,
    vrs_rank: i64,
    lines: usize,
    bad_lines: usize,
    total_events: usize,
    summary: String,
    counts: Value,
    tournaments: Vec<Vec<Value>>,
    matches: Vec<Vec<Value>>,
    players: Vec<Vec<Value>>,
    teams: Vec<Vec<Value>>,
}

pub fn analyze(
    input_path: &Path,
    dir: &Path,
    display_name: &str,
    progress: &dyn Fn(usize) -> bool,
) -> Result<Value> {
    let f = File::open(input_path)?;
    let reader = BufReader::new(f);

    let mut lines: usize = 0;
    let mut bad_lines: usize = 0;
    let mut meta = json!({});
    let mut raw_tours: Vec<Value> = Vec::new();
    let mut raw_matches: Vec<Value> = Vec::new();
    let mut raw_players: Vec<Value> = Vec::new();
    let mut raw_teams: Vec<Value> = Vec::new();

    for line_res in reader.lines() {
        let raw = line_res?;
        lines += 1;
        if lines % 2000 == 0 && !progress(lines) {
            return Err("分析已取消。".into());
        }
        let s = raw.trim_start_matches('\u{feff}').trim();
        if s.is_empty() || s.starts_with("#!") {
            continue;
        }
        let Ok(obj) = serde_json::from_str::<Value>(s) else {
            bad_lines += 1;
            continue;
        };
        match obj["rec"].as_str().unwrap_or("") {
            "meta" => meta = obj,
            "tournament" => raw_tours.push(obj),
            "match" => raw_matches.push(obj),
            "player" => raw_players.push(obj),
            "team" => raw_teams.push(obj),
            _ => {}
        }
    }

    let club_name = meta["club_name"].as_str().unwrap_or("未知俱乐部").to_string();
    let club_id = meta["club_id"].as_str().unwrap_or("").to_string();
    let game_date = meta["game_date"].as_str().unwrap_or("").to_string();
    let vrs_rank = meta["vrs_rank"].as_i64().unwrap_or(0);
    let ers = meta["ers"].as_i64().unwrap_or(0);

    let mut user_matches: usize = 0;
    let mut user_wins: usize = 0;
    let mut cur_streak: usize = 0;
    let mut best_streak: usize = 0;
    let mut opp_stats: HashMap<String, (usize, usize)> = HashMap::new();

    for m in &raw_matches {
        if m["is_user"].as_bool().unwrap_or(false) {
            user_matches += 1;
            let won = m["user_won"].as_bool().unwrap_or(false);
            if won {
                user_wins += 1;
                cur_streak += 1;
                if cur_streak > best_streak {
                    best_streak = cur_streak;
                }
            } else {
                cur_streak = 0;
            }
            let t1_id = m["team1_id"].as_str().unwrap_or("");
            let opp = if !club_id.is_empty() && t1_id.eq_ignore_ascii_case(&club_id) {
                m["team2_name"].as_str().unwrap_or("未知")
            } else if m["team1_name"].as_str().unwrap_or("") == club_name {
                m["team2_name"].as_str().unwrap_or("未知")
            } else {
                m["team1_name"].as_str().unwrap_or("未知")
            };
            let entry = opp_stats.entry(opp.to_string()).or_insert((0, 0));
            if won { entry.0 += 1; } else { entry.1 += 1; }
        }
    }
    let user_losses = user_matches.saturating_sub(user_wins);
    let win_rate = if user_matches > 0 {
        (user_wins as f64) * 100.0 / (user_matches as f64)
    } else {
        0.0
    };

    let mut user_tours: usize = 0;
    let mut titles: usize = 0;
    let mut major_titles: usize = 0;
    let mut t1_titles: usize = 0;
    let mut title_lines: Vec<String> = Vec::new();
    for t in &raw_tours {
        if t["user_played"].as_bool().unwrap_or(false) {
            user_tours += 1;
            if t["user_place"].as_i64().unwrap_or(0) == 1 {
                titles += 1;
                let tier = t["tier"].as_str().unwrap_or("");
                if tier == "Major" { major_titles += 1; }
                if tier == "T1" { t1_titles += 1; }
                title_lines.push(format!(
                    "  ★ [{}] [{}] {} ({}) 奖金 ${}",
                    t["date_end"].as_str().unwrap_or("-"),
                    tier,
                    t["name"].as_str().unwrap_or("-"),
                    t["city"].as_str().unwrap_or("-"),
                    t["prize"].as_i64().unwrap_or(0)
                ));
            }
        }
    }

    let roster_str = meta["roster"]
        .as_array()
        .map(|arr| {
            arr.iter()
                .filter_map(|v| v.as_str())
                .collect::<Vec<_>>()
                .join(", ")
        })
        .unwrap_or_default();

    let mut summary_lines = vec![
        format!("俱乐部：{} ({})", club_name, meta["club_country"].as_str().unwrap_or("-")),
        format!("存档日期：{} | VRS 排名：#{} | ERS 积分：{}", game_date, vrs_rank, ers),
        format!("主力阵容：{}", if roster_str.is_empty() { "暂无" } else { &roster_str }),
        String::new(),
        "【主队战绩概览】".to_string(),
        format!(
            "  总场次：{} 场 | {} 胜 {} 负 | 胜率：{:.1}% | 最长连胜：{}",
            user_matches, user_wins, user_losses, win_rate, best_streak
        ),
        format!(
            "  参赛赛事：{} 项 | 夺冠：{} 冠（Major {} 冠 · T1 {} 冠）",
            user_tours, titles, major_titles, t1_titles
        ),
    ];
    if !title_lines.is_empty() {
        summary_lines.push(String::new());
        summary_lines.push("【夺冠荣誉殿堂】".to_string());
        summary_lines.extend(title_lines);
    }

    let mut opp_vec: Vec<(String, (usize, usize))> = opp_stats.into_iter().collect();
    opp_vec.sort_by(|a, b| (b.1 .0 + b.1 .1).cmp(&(a.1 .0 + a.1 .1)).then(b.1 .0.cmp(&a.1 .0)));
    if !opp_vec.is_empty() {
        summary_lines.push(String::new());
        summary_lines.push("【最常交手对手 Top 10】".to_string());
        for (opp, (w, l)) in opp_vec.into_iter().take(10) {
            let tot = w + l;
            let wr = if tot > 0 { (w as f64) * 100.0 / (tot as f64) } else { 0.0 };
            summary_lines.push(format!("  - vs {}  {} 胜 {} 负 ({:.1}%)", opp, w, l, wr));
        }
    }

    let tour_rows: Vec<Vec<Value>> = raw_tours
        .iter()
        .rev()
        .map(|t| {
            let up = t["user_place"].as_i64().unwrap_or(0);
            let place = if up > 0 {
                format!("第 {} 名", up)
            } else if t["user_played"].as_bool().unwrap_or(false) {
                "参赛".to_string()
            } else {
                "-".to_string()
            };
            vec![
                json!(t["date_end"].as_str().unwrap_or("-")),
                json!(t["tier"].as_str().unwrap_or("-")),
                json!(t["name"].as_str().unwrap_or("-")),
                json!(t["city"].as_str().unwrap_or("-")),
                json!(format!("${}", t["prize"].as_i64().unwrap_or(0))),
                json!(t["winner_name"].as_str().unwrap_or("-")),
                json!(t["runner_up"].as_str().unwrap_or("-")),
                json!(place),
                json!(t["mvp_name"].as_str().unwrap_or("-")),
            ]
        })
        .collect();

    let match_rows: Vec<Vec<Value>> = raw_matches
        .iter()
        .rev()
        .map(|m| {
            let res = if m["is_user"].as_bool().unwrap_or(false) {
                if m["user_won"].as_bool().unwrap_or(false) { "主队胜" } else { "主队负" }
            } else {
                m["winner_name"].as_str().unwrap_or("-")
            };
            vec![
                json!(m["date"].as_str().unwrap_or("-")),
                json!(m["tier"].as_str().unwrap_or("-")),
                json!(m["tournament_name"].as_str().unwrap_or("-")),
                json!(m["bo"].as_str().unwrap_or("-")),
                json!(m["team1_name"].as_str().unwrap_or("-")),
                json!(format!("{}:{}", m["score1"].as_i64().unwrap_or(0), m["score2"].as_i64().unwrap_or(0))),
                json!(m["team2_name"].as_str().unwrap_or("-")),
                json!(res),
                json!(m["mvp_name"].as_str().unwrap_or("-")),
            ]
        })
        .collect();

    let player_rows: Vec<Vec<Value>> = raw_players
        .iter()
        .map(|p| {
            let sq = if p["is_main_squad"].as_bool().unwrap_or(false) {
                "主力"
            } else if p["is_user_team"].as_bool().unwrap_or(false) {
                "替补"
            } else if p["retired"].as_bool().unwrap_or(false) {
                "退役"
            } else {
                "现役"
            };
            vec![
                json!(p["nick"].as_str().unwrap_or("-")),
                json!(p["team_name"].as_str().unwrap_or("-")),
                json!(p["role"].as_str().unwrap_or("-")),
                json!(p["age"].as_i64().unwrap_or(0)),
                json!(p["country"].as_str().unwrap_or("-")),
                json!(p["rating"].as_f64().unwrap_or(0.0)),
                json!(format!("${}", p["career_earnings"].as_i64().unwrap_or(0))),
                json!(sq),
            ]
        })
        .collect();

    raw_teams.sort_by(|a, b| {
        let ra = a["rank"].as_i64().unwrap_or(9999);
        let rb = b["rank"].as_i64().unwrap_or(9999);
        let ra = if ra <= 0 { 9999 } else { ra };
        let rb = if rb <= 0 { 9999 } else { rb };
        ra.cmp(&rb).then(b["ers"].as_i64().unwrap_or(0).cmp(&a["ers"].as_i64().unwrap_or(0)))
    });
    let team_rows: Vec<Vec<Value>> = raw_teams
        .iter()
        .map(|tm| {
            let rk = tm["rank"].as_i64().unwrap_or(0);
            let st = if tm["is_user"].as_bool().unwrap_or(false) {
                "玩家俱乐部"
            } else if tm["is_disbanded"].as_bool().unwrap_or(false) {
                "已破产解散"
            } else {
                "现役"
            };
            vec![
                json!(if rk > 0 { format!("#{}", rk) } else { "-".to_string() }),
                json!(tm["name"].as_str().unwrap_or("-")),
                json!(tm["country"].as_str().unwrap_or("-")),
                json!(tm["ers"].as_i64().unwrap_or(0)),
                json!(tm["rating"].as_f64().unwrap_or(0.0)),
                json!(tm["trophies"].as_i64().unwrap_or(0)),
                json!(st),
            ]
        })
        .collect();

    let name = if display_name.is_empty() {
        input_path.file_name().and_then(|s| s.to_str()).unwrap_or("EM2026_History.txt").to_string()
    } else {
        display_name.to_string()
    };

    let stored = StoredEm2026 {
        name,
        club_name,
        game_date,
        vrs_rank,
        lines,
        bad_lines,
        total_events: raw_tours.len() + raw_matches.len(),
        summary: summary_lines.join("\n"),
        counts: json!({
            "user_matches": user_matches,
            "user_wins": user_wins,
            "user_losses": user_losses,
            "win_rate": format!("{:.1}%", win_rate),
            "titles": titles,
            "major_titles": major_titles,
            "tournaments": raw_tours.len(),
            "matches": raw_matches.len(),
        }),
        tournaments: tour_rows,
        matches: match_rows,
        players: player_rows,
        teams: team_rows,
    };

    fs::create_dir_all(dir)?;
    serde_json::to_writer(File::create(dir.join("em2026.json"))?, &stored)?;
    serde_json::to_writer(
        File::create(dir.join("meta.json"))?,
        &json!({"schema": 1, "game": "em2026"}),
    )?;
    Ok(present(&stored))
}

fn load_stored(dir: &Path) -> Result<StoredEm2026> {
    let f = File::open(dir.join("em2026.json"))?;
    Ok(serde_json::from_reader(BufReader::new(f))?)
}

fn present(s: &StoredEm2026) -> Value {
    json!({
        "game": "em2026",
        "name": s.name,
        "locale": "em2026",
        "lines": s.lines,
        "headers": 0,
        "total": s.total_events,
        "unrecognized": s.bad_lines,
        "alive": s.teams.len(),
        "restorationEvents": s.tournaments.len(),
        "first": s.club_name,
        "last": format!("{} · VRS #{}", s.game_date, s.vrs_rank),
        "summary": s.summary,
        "counts": s.counts,
        "categories": [],
        "tournaments": s.tournaments,
        "matches": s.matches,
        "players": s.players,
        "entities": s.teams,
        "blHeaders": {
            "tournaments": ["结束日期","级别","赛事名称","举办地","奖金池","冠军","亚军","主队名次","MVP"],
            "matches": ["日期","级别","赛事","赛制","队伍1","比分","队伍2","胜方/结果","MVP"],
            "players": ["ID","所属俱乐部","位置","年龄","国籍","Rating","生涯奖金","阵容"],
            "entities": ["VRS排名","俱乐部名称","国家/地区","ERS积分","战力评分","奖杯数","状态"],
        },
        "blTabs": [
            ["overview", "战绩总览"],
            ["tournaments", "赛事夺冠史"],
            ["matches", "比赛明细"],
            ["players", "选手统计"],
            ["entities", "世界排名"]
        ]
    })
}

pub fn open(dir: &Path) -> Result<Value> {
    Ok(present(&load_stored(dir)?))
}

pub fn detail(_dir: &Path, name: &str) -> Result<Value> {
    Ok(json!({
        "bannerlord_detail": {
            "title": name,
            "text": format!("俱乐部 / 实体：{name}"),
        }
    }))
}

fn csv_cell(v: &Value) -> String {
    let raw = match v {
        Value::Null => String::new(),
        Value::String(s) => s.clone(),
        other => other.to_string(),
    };
    if raw.contains([',', '"', '\n', '\r']) {
        format!("\"{}\"", raw.replace('"', "\"\""))
    } else {
        raw
    }
}

pub fn suggested_export(dir: &Path, params: &Value) -> Result<String> {
    let s = load_stored(dir)?;
    let kind = params["kind"].as_str().unwrap_or("matches");
    let label = match kind {
        "tournaments" => "赛事夺冠史",
        "players" => "选手统计",
        "entities" => "世界排名",
        _ => "比赛明细",
    };
    Ok(format!("EM2026_{}_{}.csv", s.club_name, label))
}

pub fn export(dir: &Path, target: &Path, params: &Value) -> Result<usize> {
    let s = load_stored(dir)?;
    let kind = params["kind"].as_str().unwrap_or("matches");
    let (headers, rows): (&[&str], &[Vec<Value>]) = match kind {
        "tournaments" => (
            &["结束日期","级别","赛事名称","举办地","奖金池","冠军","亚军","主队名次","MVP"],
            &s.tournaments,
        ),
        "players" => (
            &["ID","所属俱乐部","位置","年龄","国籍","Rating","生涯奖金","阵容"],
            &s.players,
        ),
        "entities" => (
            &["VRS排名","俱乐部名称","国家/地区","ERS积分","战力评分","奖杯数","状态"],
            &s.teams,
        ),
        _ => (
            &["日期","级别","赛事","赛制","队伍1","比分","队伍2","胜方/结果","MVP"],
            &s.matches,
        ),
    };
    let mut out = BufWriter::new(File::create(target)?);
    out.write_all(&[0xEF, 0xBB, 0xBF])?;
    writeln!(out, "{}", headers.join(","))?;
    for row in rows {
        let cells: Vec<String> = row.iter().map(csv_cell).collect();
        writeln!(out, "{}", cells.join(","))?;
    }
    out.flush()?;
    Ok(rows.len())
}
