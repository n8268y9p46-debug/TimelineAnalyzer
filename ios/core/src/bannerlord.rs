use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::collections::{BTreeMap, HashMap};
use std::error::Error;
use std::fs::{self, File};
use std::io::{BufRead, BufReader, BufWriter, Write};
use std::path::Path;

pub type Result<T> = std::result::Result<T, Box<dyn Error>>;

pub fn battle_type_label(t: &str) -> &str {
    match t {
        "field" => "野战会战",
        "naval" => "海战/舰队会战",
        "siege_assault" => "攻城强攻",
        "siege_outside" => "解围野战",
        "siege_ambush" => "围城伏击",
        "sally_out" => "守军突围",
        "raid" => "村庄劫掠战",
        "hideout" => "藏身处突袭",
        other if !other.is_empty() => other,
        _ => "会战",
    }
}

pub fn event_cat_label(cat: &str) -> &str {
    match cat {
        "WAR_DECLARE" => "宣战",
        "PEACE_MAKE" => "停战议和",
        "SIEGE_START" => "发起围城",
        "FIEF_CAPTURE" => "攻城夺地",
        "FIEF_TRANSFER" => "领地易主",
        "SIEGE_AFTERMATH" => "破城处置",
        "REBELLION" => "城池叛乱",
        "HERO_EXECUTED" => "处决斩首",
        "HERO_KILLED" => "领主阵亡/去世",
        "HERO_CAPTURED" => "俘虏领主",
        "HERO_RELEASED" => "释放/脱困",
        "CLAN_DEFECT" => "家族叛逃/变节",
        "MERC_CHANGE" => "佣兵签约/解约",
        "KINGDOM_CREATE" => "建立王国",
        "KINGDOM_DESTROY" => "王国覆灭",
        "CLAN_DESTROY" => "家族灭绝",
        "VILLAGE_RAID" => "劫掠村庄",
        "ARMY_GATHER" => "集结军团",
        "PLAYER_BATTLE" => "主角战役",
        "PARTY_DESTROYED" => "部队覆灭",
        "ALLIANCE" => "结盟/解盟",
        "CALL_TO_WAR" => "召唤参战协议",
        "TRADE_AGREEMENT" => "王国贸易协定",
        "LEADER_CHANGED" => "族长/王位更替",
        "PLAYER_SUCCESSION" => "主角王朝换代",
        "PLAYER_RETIRED" => "主角功成隐退",
        "ROYAL_OVERRULE" => "君主强权否决",
        "FIEF_CLAIM" => "宣称封地",
        "ARMY_DISPERSE" => "军团解散/溃散",
        "HERO_FUGITIVE" => "领主流亡逃匿",
        "HERO_MARRIED" => "联姻成婚",
        "HERO_PREGNANT" => "身怀有孕",
        "HERO_CHILDBIRTH" => "分娩产子",
        "HERO_BORN" => "新生命诞生",
        "TOURNAMENT" => "竞技大会夺冠",
        "KINGDOM_DECISION" => "王国决议",
        "PREBATTLE_SACRIFICE" => "战前祭旗/反斩",
        "PREBATTLE_DUEL" => "阵前单挑决斗",
        "PREBATTLE_SURRENDER" => "阵前迫降/献城",
        "PUBLIC_EXECUTION" => "城池公开处决",
        "CAMP_RIOT" => "强征营啸兵变",
        "ENVOY_RAID" => "钦差奇袭攻城",
        "DIPLO_PACT" => "外交条约",
        "CIVIL_WAR" => "王国内战",
        "BANDIT_KINGDOM" => "强盗建国",
        "PRISONER_REVOLT" => "囚犯暴动",
        "BATTLEFIELD_DUEL" => "战场单挑决斗",
        "WORLD_EVENT" => "动态世界事件",
        "ROGUE_CONTRACT" => "地下契约",
        "ASSASSINATION" => "潜行/密谋暗杀",
        "CAPTIVITY_DEATH" => "囚禁虐待/反杀致死",
        "MOD_DRAMA" => "领主秘闻/俘虏事件",
        "THIRD_PARTY_LOG" => "模组世界史录",
        "DUNGEON_DETENTION" => "领主下狱关押",
        "HERO_IMPRISONED" => "领主押入地牢",
        "HERO_RANSOM_SOLD" => "战俘赎买/发卖",
        "KINGDOM_RENAME" => "王国改换国号",
        "CLAN_RENAME" => "家族更名",
        "CLAN_TIER_UP" => "家族升阶",
        "CLAN_CREATED" => "新家族创立",
        "RULING_CLAN_CHANGED" => "执政家族更替",
        "PRISONER_SOLD" => "战俘赎买/发卖",
        "PRISONER_DONATED" => "战俘移交地牢",
        "REBELLION_WARNING" => "城池叛乱预警",
        "DIPLOMACY_CIVIL_WAR" => "王国内战起义",
        "DIPLOMACY_NAP" => "互不侵犯条约",
        "DIPLOMACY_FIEF_GRANT" => "赏赐封地",
        "RULER_CLAN_TIER" => "主角家族升阶",
        "RULER_RENOWN" => "主角声望变动",
        "RULER_PIT_FIGHT" => "地下搏击赛",
        "RULER_DUEL" => "主角单挑对决",
        "RULER_ASSET" => "主角资产变动",
        "RULER_SPY" => "主角发起间谍阴谋",
        "RULER_SPY_OUTCOME" => "间谍阴谋结果",
        "RULER_SPY_VICTIM" => "主角遭间谍暗算",
        "RULER_CAROUSING_SIMPLE" => "酒馆寻欢（平稳）",
        "RULER_CAROUSING_DETAIL" => "酒馆寻欢（特殊事件）",
        "RULER_PROSTITUTION_SIMPLE" => "卖身接客（平稳）",
        "RULER_PROSTITUTION_DETAIL" => "卖身接客（特殊事件）",
        "RULER_PERSONAL" => "主角个人遭遇",
        "RULER_PERSONAL_DETAIL" => "主角私事秘闻",
        "RULER_ARMY_MORALE" => "犒军提振士气",
        "RULER_BANDIT" => "强盗收编/买路",
        "RULER_BARTER" => "重大易物协议",
        "RULER_QUEST" => "主角委托任务",
        "RULER_TOURNAMENT" => "主角竞技大会",
        "RULER_HIDEOUT" => "清剿强盗藏身处",
        "RULER_ALLEY" => "帮派街区经营",
        "RULER_FAMILY" => "王室/家族成员",
        "RULER_COMPANION" => "同伴入队/离队",
        "RULER_TRAIT" => "主角特质变动",
        "RULER_CRIME" => "犯罪度变动",
        "RULER_DESERTION" => "战阵脱逃",
        "RULER_ARMY" => "主角军团动向",
        "RULER_BOARDGAME" => "酒馆棋局博弈",
        "RULER_WOUNDED" => "主角负伤",
        "RULER_CAPTIVITY" => "主角被俘/越狱",
        "RULER_DONATION" => "赈济城池粮草",
        "RULER_CONSCRIPTION" => "战地强征战俘",
        other => other,
    }
}

fn normalize_chronicle_text(raw: &str) -> String {
    if raw.is_empty() {
        return String::new();
    }
    let mut s = raw
        .replace("{newline}", " ")
        .replace("{NEWLINE}", " ")
        .replace('\r', " ")
        .replace('\n', " ");

    // Strip {=xxxx} localization prefixes
    while let Some(start) = s.find("{=") {
        if let Some(rel_end) = s[start..].find('}') {
            s.replace_range(start..start + rel_end + 1, "");
        } else {
            break;
        }
    }
    // Strip <a ...> and </a> markup
    while let Some(start) = s.find("<a") {
        if let Some(rel_end) = s[start..].find('>') {
            s.replace_range(start..start + rel_end + 1, "");
        } else {
            break;
        }
    }
    s = s.replace("</a>", "").replace("</A>", "");

    // Repair known mixed CN/EN third-party mod strings
    if s.contains("拥有 lost ") {
        s = s.replace("拥有 lost ", "损失了 ");
    }
    if s.contains("拥有 gained ") {
        s = s.replace("拥有 gained ", "获得了 ");
    }
    if s.contains("disgracefully") {
        s = s.replace("You have failed the mission disgracefully.", "委托任务未能完成。")
             .replace("You have failed the mission disgracefully", "委托任务未能完成。");
    }

    if s.contains('（') {
        for (old_e, cn_e) in [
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
        ] {
            if s.contains(old_e) {
                s = s.replace(old_e, cn_e);
            }
        }
    }

    s.split_whitespace().collect::<Vec<_>>().join(" ")
}

fn ruler_section_label(cat: &str) -> &'static str {
    match cat {
        "PLAYER_BATTLE_ROW" => "参战战役",
        "RULER_CLAN_TIER" | "RULER_RENOWN" | "RULER_DUEL" | "RULER_PIT_FIGHT"
        | "PREBATTLE_DUEL" | "BATTLEFIELD_DUEL" | "TOURNAMENT" | "RULER_TOURNAMENT" | "CLAN_TIER_UP" => "声望与单挑/搏击",
        "RULER_ASSET" | "RULER_ALLEY" | "RULER_BARTER" | "RULER_DONATION" => "资产与贸易",
        "RULER_SPY" | "RULER_SPY_OUTCOME" | "RULER_SPY_VICTIM" | "ASSASSINATION" | "ROGUE_CONTRACT" => "间谍与暗算",
        "RULER_CAROUSING_SIMPLE" | "RULER_CAROUSING_DETAIL"
        | "RULER_PROSTITUTION_SIMPLE" | "RULER_PROSTITUTION_DETAIL"
        | "RULER_PERSONAL" | "RULER_PERSONAL_DETAIL" | "RULER_ARMY_MORALE"
        | "HERO_MARRIED" | "HERO_PREGNANT" | "HERO_CHILDBIRTH" | "HERO_BORN" | "RULER_FAMILY" => "寻欢/卖身/私事",
        "RULER_CAPTIVITY" | "HERO_CAPTURED" | "HERO_RELEASED" | "HERO_EXECUTED"
        | "PREBATTLE_SACRIFICE" | "PREBATTLE_SURRENDER" | "PUBLIC_EXECUTION"
        | "DUNGEON_DETENTION" | "HERO_IMPRISONED" | "CAPTIVITY_DEATH" => "被俘/脱困/处决",
        "RULER_QUEST" | "RULER_BANDIT" | "RULER_HIDEOUT" | "RULER_ARMY"
        | "RULER_COMPANION" | "RULER_TRAIT" | "RULER_CRIME" | "RULER_WOUNDED"
        | "RULER_DESERTION" | "RULER_BOARDGAME" | "RULER_CONSCRIPTION"
        | "KINGDOM_CREATE" | "KINGDOM_RENAME" | "CLAN_RENAME" | "CLAN_DEFECT" | "MERC_CHANGE" => "任务/军团/江湖",
        _ => "主角相关",
    }
}

fn dedup_bug_residue(events: &mut Vec<Value>) -> usize {
    let mut cleaned = Vec::with_capacity(events.len());
    let mut seen_clan_tier: std::collections::HashSet<(String, String)> = std::collections::HashSet::new();
    let mut seen_same_day: std::collections::HashSet<(i64, String, String, String, String, String, String)> =
        std::collections::HashSet::new();
    let mut last_forced_conception_day: HashMap<String, i64> = HashMap::new();
    let mut dropped = 0usize;

    for mut ev in events.drain(..) {
        if let Some(obj) = ev.as_object_mut() {
            if let Some(t) = obj.get("text").and_then(|v| v.as_str()) {
                let norm = normalize_chronicle_text(t);
                obj.insert("text".into(), Value::String(norm));
            }
        }
        let cat = s_val(&ev, "cat").to_string();
        let det = s_val(&ev, "detail").to_string();
        let txt = s_val(&ev, "text").to_string();
        let day = i_val(&ev, "day");

        if cat == "RULER_CLAN_TIER" || cat == "CLAN_TIER_UP" {
            if det.eq_ignore_ascii_case("clantier:0") || txt.contains("晋升至 0 级") {
                dropped += 1;
                continue;
            }
            let ck = {
                let x = s_val(&ev, "b_id");
                if !x.is_empty() { x } else {
                    let y = s_val(&ev, "b");
                    if !y.is_empty() { y } else { s_val(&ev, "hero") }
                }
            }.trim().to_string();
            let tk = (ck, if !det.is_empty() { det.clone() } else { txt.clone() });
            if !seen_clan_tier.insert(tk) {
                dropped += 1;
                continue;
            }
        }

        if det == "CaptivityEvents:ForcedConception" || (txt.contains("囚禁强迫后果") && txt.contains("羁押期间受孕")) {
            let hkey = {
                let x = s_val(&ev, "hero_id");
                if !x.is_empty() { x } else { s_val(&ev, "hero") }
            }.trim().to_string();
            let hkey = if hkey.is_empty() { txt.clone() } else { hkey };
            if let Some(&prev) = last_forced_conception_day.get(&hkey) {
                if day >= prev && (day - prev) <= 22 {
                    dropped += 1;
                    continue;
                }
            }
            last_forced_conception_day.insert(hkey, day);
        }

        let sem = (
            day,
            cat,
            s_val(&ev, "a").trim().to_string(),
            s_val(&ev, "b").trim().to_string(),
            s_val(&ev, "place").trim().to_string(),
            s_val(&ev, "hero").trim().to_string(),
            txt.trim().to_string(),
        );
        if !seen_same_day.insert(sem) {
            dropped += 1;
            continue;
        }
        cleaned.push(ev);
    }
    *events = cleaned;
    dropped
}

pub fn death_cause_label(cause: &str) -> &str {
    match cause {
        "execution" => "被处决斩首",
        "battle" => "战死沙场",
        "wounds" => "重伤/营啸致死",
        "old_age" => "自然老死",
        "labor" => "难产去世",
        "murder" => "遇刺身亡",
        "lost" => "失踪/失陷",
        "other" => "其他原因",
        other => other,
    }
}

pub fn is_bannerlord_file(path: &Path) -> bool {
    let Ok(file) = File::open(path) else {
        return false;
    };
    let mut reader = BufReader::new(file);
    let mut line = String::new();
    for _ in 0..8 {
        line.clear();
        match reader.read_line(&mut line) {
            Ok(0) => return false,
            Ok(_) => {
                let s = line.trim_start_matches('\u{feff}').trim();
                if s.is_empty() {
                    continue;
                }
                return s.starts_with("#!BLCHRONICLE");
            }
            Err(_) => return false,
        }
    }
    false
}

pub fn is_bannerlord_dir(dir: &Path) -> bool {
    dir.join("bannerlord.json").is_file()
}

fn s_val<'a>(v: &'a Value, key: &str) -> &'a str {
    v.get(key).and_then(|x| x.as_str()).unwrap_or("")
}

fn i_val(v: &Value, key: &str) -> i64 {
    v.get(key)
        .and_then(|x| x.as_i64().or_else(|| x.as_f64().map(|f| f as i64)))
        .unwrap_or(0)
}

fn f_val(v: &Value, key: &str) -> f64 {
    v.get(key).and_then(|x| x.as_f64()).unwrap_or(0.0)
}

fn b_val(v: &Value, key: &str) -> bool {
    v.get(key).and_then(|x| x.as_bool()).unwrap_or(false)
}

fn war_intensity(total_cas: i64, total_sieges: i64, total_raids: i64, dur: i64) -> &'static str {
    let score = total_cas + total_sieges * 400 + total_raids * 60;
    if total_sieges >= 5 || total_cas >= 8000 || score >= 10000 {
        "灭国级血战"
    } else if total_sieges >= 2 || total_cas >= 3000 || score >= 4000 {
        "全面大战"
    } else if total_sieges >= 1 || total_cas >= 1200 || total_raids >= 5 {
        "焦土拉锯"
    } else if total_cas >= 300 || total_raids >= 2 || dur >= 30 {
        "局部冲突"
    } else {
        "边境摩擦"
    }
}

fn war_balance(
    f1: &str,
    f2: &str,
    cas1: i64,
    cas2: i64,
    s1: i64,
    s2: i64,
    r1: i64,
    r2: i64,
) -> String {
    let adv1 = (cas2 - cas1) + (s1 - s2) * 500 + (r1 - r2) * 80;
    if adv1 >= 1500 {
        format!("{f1} 压倒性优势")
    } else if adv1 >= 400 {
        format!("{f1} 占优")
    } else if adv1 <= -1500 {
        format!("{f2} 压倒性优势")
    } else if adv1 <= -400 {
        format!("{f2} 占优")
    } else {
        "势均力敌".into()
    }
}

#[derive(Serialize, Deserialize)]
struct StoredBannerlord {
    name: String,
    lines: usize,
    bad_lines: usize,
    total_events: usize,
    summary: String,
    campaign_date: String,
    campaign_day: i64,
    player_name: String,
    player_faction: String,
    counts: Value,
    categories: Vec<Value>,
    #[serde(default)]
    ruler_rows: Vec<Value>,
    kingdom_rows: Vec<Value>,
    war_rows: Vec<Value>,
    battle_rows: Vec<Value>,
    settlement_rows: Vec<Value>,
    clan_rows: Vec<Value>,
    fallen_rows: Vec<Value>,
    kingdom_timelines: HashMap<String, Vec<String>>,
    settlement_timelines: HashMap<String, Vec<String>>,
    war_timelines: HashMap<String, Vec<String>>,
}

#[derive(Default)]
struct SetStat {
    captures: i64,
    sieges: i64,
    rebellions: i64,
    last_capture: String,
}

#[derive(Default)]
struct KStat {
    gained_fiefs: i64,
    lost_fiefs: i64,
    cas_inflicted: i64,
    cas_taken: i64,
    clans_in: i64,
    clans_out: i64,
}

struct FallenRec {
    name: String,
    clan: String,
    faction: String,
    culture: String,
    age: f64,
    cause: String,
    killer: String,
    killer_faction: String,
    death_day: i64,
    death_date: String,
    text: String,
}

struct WarMeta {
    f1: String,
    f2: String,
    at_war: bool,
    start_date: String,
    peace_date: String,
    dur: i64,
    cas1: i64,
    cas2: i64,
    tot_cas: i64,
    s1: i64,
    s2: i64,
    r1: i64,
    r2: i64,
    tribute: String,
    intensity: String,
    balance: String,
}

pub fn analyze(
    path: &Path,
    dir: &Path,
    name: &str,
    progress: &dyn Fn(usize) -> bool,
) -> Result<Value> {
    fs::create_dir_all(dir)?;
    let file = File::open(path)?;
    let reader = BufReader::new(file);

    let mut meta = Value::Object(Default::default());
    let mut meta_events: Vec<Value> = Vec::new();
    let mut kingdoms: Vec<Value> = Vec::new();
    let mut clans: Vec<Value> = Vec::new();
    let mut settlements: Vec<Value> = Vec::new();
    let mut stances: Vec<Value> = Vec::new();
    let mut fallen_heroes: Vec<Value> = Vec::new();
    let mut battles: Vec<Value> = Vec::new();
    let mut events: Vec<Value> = Vec::new();
    let mut total_lines = 0usize;
    let mut bad_lines = 0usize;

    for raw in reader.lines() {
        let raw = raw.map_err(|_| "日志含有无法按 UTF-8 读取的字节。")?;
        total_lines += 1;
        if total_lines % 5000 == 0 && !progress(total_lines) {
            return Err("已取消".into());
        }
        let line = raw.trim_start_matches('\u{feff}').trim();
        if line.is_empty() || line.starts_with('#') {
            continue;
        }
        let Ok(rec) = serde_json::from_str::<Value>(line) else {
            bad_lines += 1;
            continue;
        };
        if !rec.is_object() {
            bad_lines += 1;
            continue;
        }
        match s_val(&rec, "t") {
            "META" => meta = rec,
            "META_EVENT" => meta_events.push(rec),
            "KINGDOM" => kingdoms.push(rec),
            "CLAN" => clans.push(rec),
            "SETTLEMENT" => settlements.push(rec),
            "STANCE" => stances.push(rec),
            "HERO_FALLEN" => fallen_heroes.push(rec),
            "BATTLE" => battles.push(rec),
            "EVENT" => events.push(rec),
            _ => bad_lines += 1,
        }
    }

    let _deduped = dedup_bug_residue(&mut events);

    let cur_day = i_val(&meta, "campaign_day");
    let player_name = s_val(&meta, "player_name");
    let player_id = s_val(&meta, "player_id");
    let player_clan = s_val(&meta, "player_clan");
    let mut set_stats: HashMap<String, SetStat> = HashMap::new();
    let mut k_stats: HashMap<String, KStat> = HashMap::new();
    let mut fallen_by_name: HashMap<String, FallenRec> = HashMap::new();

    for h in &fallen_heroes {
        let nm = s_val(h, "name").trim();
        if nm.is_empty() {
            continue;
        }
        fallen_by_name.insert(
            nm.into(),
            FallenRec {
                name: nm.into(),
                clan: s_val(h, "clan").into(),
                faction: s_val(h, "faction").into(),
                culture: s_val(h, "culture").into(),
                age: f_val(h, "age"),
                cause: {
                    let c = s_val(h, "cause");
                    if c.is_empty() { "other".into() } else { c.into() }
                },
                killer: s_val(h, "killer").trim().into(),
                killer_faction: s_val(h, "killer_faction").into(),
                death_day: i_val(h, "death_day"),
                death_date: s_val(h, "death_date").into(),
                text: s_val(h, "text").into(),
            },
        );
    }

    let mut cat_lines: BTreeMap<String, Vec<String>> = BTreeMap::new();
    let mut mod_counts: HashMap<String, usize> = HashMap::new();
    let mut kingdom_timelines: HashMap<String, Vec<(i64, String)>> = HashMap::new();
    let mut settlement_timelines: HashMap<String, Vec<(i64, String)>> = HashMap::new();

    for ev in &events {
        let cat = s_val(ev, "cat");
        let a = s_val(ev, "a");
        let b = s_val(ev, "b");
        let place = s_val(ev, "place");
        let hero = s_val(ev, "hero");
        let hero2 = s_val(ev, "hero2");
        let date = s_val(ev, "date");
        let day = i_val(ev, "day");
        let detail = s_val(ev, "detail");
        let raw_text = s_val(ev, "text");
        let label = event_cat_label(cat);
        let display_text = if raw_text.is_empty() {
            format!("{a} {label} {b} {place} {hero}").trim().to_string()
        } else {
            raw_text.to_string()
        };
        let formatted = format!("[{date}] 【{label}】 {display_text}");

        cat_lines
            .entry(label.to_string())
            .or_default()
            .push(formatted.clone());

        if matches!(
            cat,
            "PREBATTLE_DUEL"
                | "PREBATTLE_SURRENDER"
                | "PREBATTLE_SACRIFICE"
                | "PUBLIC_EXECUTION"
                | "ENVOY_RAID"
                | "CAMP_RIOT"
                | "DIPLO_PACT"
                | "CIVIL_WAR"
                | "BANDIT_KINGDOM"
                | "PRISONER_REVOLT"
                | "BATTLEFIELD_DUEL"
                | "WORLD_EVENT"
                | "ROGUE_CONTRACT"
                | "ASSASSINATION"
                | "CAPTIVITY_DEATH"
                | "MOD_DRAMA"
                | "THIRD_PARTY_LOG"
        ) {
            *mod_counts.entry(cat.to_string()).or_default() += 1;
        }

        if !place.is_empty() {
            let st = set_stats.entry(place.to_string()).or_default();
            if cat == "FIEF_CAPTURE" {
                st.captures += 1;
                st.last_capture = format!("{date} {a} 攻克（原属 {b}）");
            } else if cat == "SIEGE_START" {
                st.sieges += 1;
            } else if cat == "REBELLION" {
                st.rebellions += 1;
            }
            settlement_timelines
                .entry(place.to_string())
                .or_default()
                .push((day, formatted.clone()));
        }

        if !matches!(cat, "TOURNAMENT" | "HERO_BORN" | "HERO_MARRIED") {
            if !a.is_empty() {
                kingdom_timelines
                    .entry(a.to_string())
                    .or_default()
                    .push((day, formatted.clone()));
            }
            if !b.is_empty() && b != a {
                kingdom_timelines
                    .entry(b.to_string())
                    .or_default()
                    .push((day, formatted.clone()));
            }
        }

        if cat == "FIEF_CAPTURE" {
            if !a.is_empty() {
                k_stats.entry(a.to_string()).or_default().gained_fiefs += 1;
            }
            if !b.is_empty() {
                k_stats.entry(b.to_string()).or_default().lost_fiefs += 1;
            }
        } else if cat == "CLAN_DEFECT" {
            if !a.is_empty() && !matches!(a, "独立" | "独立/无归属" | "无归属") {
                k_stats.entry(a.to_string()).or_default().clans_in += 1;
            }
            if !b.is_empty() && !matches!(b, "独立" | "独立/无归属" | "无归属") {
                k_stats.entry(b.to_string()).or_default().clans_out += 1;
            }
        } else if (cat == "HERO_EXECUTED" || cat == "HERO_KILLED") && !hero.is_empty() {
            let cause = if cat == "HERO_EXECUTED" {
                "execution"
            } else if detail.contains("Wounded") {
                "wounds"
            } else if detail.contains("Battle") {
                "battle"
            } else {
                "other"
            };
            fallen_by_name
                .entry(hero.to_string())
                .and_modify(|e| {
                    if e.text.is_empty() && !raw_text.is_empty() {
                        e.text = raw_text.to_string();
                    }
                    if e.killer.is_empty() && !hero2.is_empty() {
                        e.killer = hero2.to_string();
                    }
                })
                .or_insert_with(|| FallenRec {
                    name: hero.to_string(),
                    clan: String::new(),
                    faction: b.to_string(),
                    culture: String::new(),
                    age: 0.0,
                    cause: cause.to_string(),
                    killer: hero2.to_string(),
                    killer_faction: a.to_string(),
                    death_day: day,
                    death_date: date.to_string(),
                    text: raw_text.to_string(),
                });
        }
    }

    for b in &battles {
        let place = s_val(b, "settlement");
        if !place.is_empty() {
            let btype = battle_type_label(s_val(b, "type"));
            settlement_timelines
                .entry(place.to_string())
                .or_default()
                .push((
                    i_val(b, "day"),
                    format!(
                        "[{}] 【{btype}】 {} 攻打 {} | 伤亡 {}:{}",
                        s_val(b, "date"),
                        s_val(b, "atk_faction"),
                        s_val(b, "def_faction"),
                        i_val(b, "atk_cas"),
                        i_val(b, "def_cas")
                    ),
                ));
        }
    }

    // Build war ledgers
    let mut wars: Vec<WarMeta> = Vec::new();
    for st in &stances {
        let f1 = s_val(st, "f1");
        let f2 = s_val(st, "f2");
        if f1.is_empty() || f2.is_empty() {
            continue;
        }
        let at_war = b_val(st, "at_war");
        let s_day = i_val(st, "war_start_day");
        let p_day = i_val(st, "peace_day");
        let dur = if at_war && s_day > 0 && cur_day >= s_day {
            (cur_day - s_day).max(1)
        } else if !at_war && s_day > 0 && p_day >= s_day {
            (p_day - s_day).max(1)
        } else {
            0
        };
        let cas1 = i_val(st, "cas1");
        let cas2 = i_val(st, "cas2");
        let tot_cas = cas1 + cas2;
        let s1 = i_val(st, "sieges1");
        let s2 = i_val(st, "sieges2");
        let r1 = i_val(st, "raids1");
        let r2 = i_val(st, "raids2");
        let t12 = i_val(st, "tribute_1to2");
        let t21 = i_val(st, "tribute_2to1");
        let daily = i_val(st, "daily_tribute");

        {
            let k1 = k_stats.entry(f1.to_string()).or_default();
            k1.cas_taken += cas1;
            k1.cas_inflicted += cas2;
        }
        {
            let k2 = k_stats.entry(f2.to_string()).or_default();
            k2.cas_taken += cas2;
            k2.cas_inflicted += cas1;
        }

        let tribute = if daily > 0 {
            format!("{f1}→{f2} {daily}/日")
        } else if daily < 0 {
            format!("{f2}→{f1} {}/日", -daily)
        } else if t12 > 0 {
            format!("{f1}付 {t12}")
        } else if t21 > 0 {
            format!("{f2}付 {t21}")
        } else {
            "无".into()
        };

        let start_date = {
            let sd = s_val(st, "war_start_date");
            if sd.is_empty() { "—".into() } else { sd.into() }
        };
        let peace_date = {
            let pd = s_val(st, "peace_date");
            if !pd.is_empty() {
                pd.into()
            } else if at_war {
                "交战中".into()
            } else {
                "—".into()
            }
        };

        wars.push(WarMeta {
            f1: f1.into(),
            f2: f2.into(),
            at_war,
            start_date,
            peace_date,
            dur,
            cas1,
            cas2,
            tot_cas,
            s1,
            s2,
            r1,
            r2,
            tribute,
            intensity: war_intensity(tot_cas, s1 + s2, r1 + r2, dur).into(),
            balance: war_balance(f1, f2, cas1, cas2, s1, s2, r1, r2),
        });
    }
    wars.sort_by(|a, b| {
        (!a.at_war)
            .cmp(&(!b.at_war))
            .then_with(|| {
                (b.tot_cas + (b.s1 + b.s2) * 400).cmp(&(a.tot_cas + (a.s1 + a.s2) * 400))
            })
    });

    let mut war_timelines: HashMap<String, Vec<String>> = HashMap::new();
    for w in &wars {
        let mut items: Vec<(i64, i32, String)> = Vec::new();
        for b in &battles {
            let af = s_val(b, "atk_faction");
            let df = s_val(b, "def_faction");
            if (af == w.f1 && df == w.f2) || (af == w.f2 && df == w.f1) {
                let btype = battle_type_label(s_val(b, "type"));
                let place = {
                    let p = s_val(b, "settlement");
                    if p.is_empty() { "野外" } else { p }
                };
                let win = match s_val(b, "winner") {
                    "atk" => "攻方胜",
                    "def" => "守方胜",
                    _ => "未明",
                };
                items.push((
                    i_val(b, "day"),
                    1,
                    format!(
                        "[{}] 【{btype}·{place}】 {af} vs {df} | 伤亡 {}:{} | {win}",
                        s_val(b, "date"),
                        i_val(b, "atk_cas"),
                        i_val(b, "def_cas")
                    ),
                ));
            }
        }
        for ev in &events {
            let ea = s_val(ev, "a");
            let eb = s_val(ev, "b");
            let cat = s_val(ev, "cat");
            let exact = (ea == w.f1 && eb == w.f2) || (ea == w.f2 && eb == w.f1);
            if exact {
                let label = event_cat_label(cat);
                let txt = s_val(ev, "text");
                items.push((
                    i_val(ev, "day"),
                    0,
                    format!("[{}] 【{label}】 {txt}", s_val(ev, "date")),
                ));
            }
        }
        items.sort_by_key(|x| (x.0, x.1));
        war_timelines.insert(
            format!("{} vs {}", w.f1, w.f2),
            items.into_iter().map(|x| x.2).collect(),
        );
    }

    let war_rows: Vec<Value> = wars
        .iter()
        .map(|w| {
            json!([
                if w.at_war { "交战中" } else { "已停战" },
                w.f1,
                w.f2,
                w.start_date,
                w.peace_date,
                if w.dur > 0 { json!(w.dur) } else { json!("—") },
                w.cas1,
                w.cas2,
                w.tot_cas,
                format!("{} : {}", w.s1, w.s2),
                format!("{} : {}", w.r1, w.r2),
                w.tribute,
                w.intensity,
                w.balance,
            ])
        })
        .collect();

    // Battles
    let mut sorted_battles = battles.clone();
    sorted_battles.sort_by(|a, b| {
        i_val(b, "day")
            .cmp(&i_val(a, "day"))
            .then_with(|| (i_val(b, "atk_cas") + i_val(b, "def_cas")).cmp(&(i_val(a, "atk_cas") + i_val(a, "def_cas"))))
    });
    let battle_rows: Vec<Value> = sorted_battles
        .iter()
        .map(|b| {
            let ac = i_val(b, "atk_cas");
            let dc = i_val(b, "def_cas");
            let at = i_val(b, "atk_troops");
            let dt = i_val(b, "def_troops");
            let win_str = match s_val(b, "winner") {
                "atk" => "攻方胜",
                "def" => "守方胜",
                "draw" => "平局",
                _ => "未明",
            };
            let pin = if b_val(b, "player_in") && b_val(b, "player_won") {
                "是（胜）"
            } else if b_val(b, "player_in") {
                "是（败）"
            } else {
                "否"
            };
            let mut b_text = s_val(b, "text").to_string();
            if b_text.is_empty() {
                let (ak, aw, ar) = (i_val(b, "atk_killed"), i_val(b, "atk_wounded"), i_val(b, "atk_routed"));
                let (dk, dw, dr) = (i_val(b, "def_killed"), i_val(b, "def_wounded"), i_val(b, "def_routed"));
                if ak > 0 || aw > 0 || ar > 0 || dk > 0 || dw > 0 || dr > 0 {
                    b_text = format!(
                        "{}（亡{ak}/伤{aw}/溃{ar}） vs {}（亡{dk}/伤{dw}/溃{dr}）",
                        s_val(b, "atk_faction"),
                        s_val(b, "def_faction")
                    );
                } else {
                    b_text = format!("{} vs {}", s_val(b, "atk_faction"), s_val(b, "def_faction"));
                }
            }
            if b_val(b, "against_odds") && !b_text.contains("以少胜多") {
                b_text = format!("【以少胜多】{b_text}");
            }
            let b_date = {
                let d = s_val(b, "date");
                if d.is_empty() { format!("第{}天", i_val(b, "day")) } else { d.into() }
            };
            let b_place = { let p = s_val(b, "settlement"); if p.is_empty() { "野外" } else { p } };
            let b_af = { let x = s_val(b, "atk_faction"); if x.is_empty() { "—" } else { x } };
            let b_al = { let x = s_val(b, "atk_leader"); if x.is_empty() { "—" } else { x } };
            let b_df = { let x = s_val(b, "def_faction"); if x.is_empty() { "—" } else { x } };
            let b_dl = { let x = s_val(b, "def_leader"); if x.is_empty() { "—" } else { x } };
            json!([
                b_date,
                battle_type_label(s_val(b, "type")),
                b_place,
                b_af,
                b_al,
                if at > 0 { json!(at) } else { json!("—") },
                ac,
                b_df,
                b_dl,
                if dt > 0 { json!(dt) } else { json!("—") },
                dc,
                ac + dc,
                win_str,
                pin,
                b_text,
            ])
        })
        .collect();

    // Settlements
    let mut sorted_sets = settlements.clone();
    sorted_sets.sort_by(|a, b| {
        let sa = set_stats.get(s_val(a, "name"));
        let sb = set_stats.get(s_val(b, "name"));
        sb.map(|x| x.captures)
            .unwrap_or(0)
            .cmp(&sa.map(|x| x.captures).unwrap_or(0))
            .then_with(|| {
                sb.map(|x| x.sieges)
                    .unwrap_or(0)
                    .cmp(&sa.map(|x| x.sieges).unwrap_or(0))
            })
            .then_with(|| i_val(b, "prosperity").cmp(&i_val(a, "prosperity")))
    });
    let settlement_rows: Vec<Value> = sorted_sets
        .iter()
        .map(|s| {
            let nm = s_val(s, "name");
            let st = set_stats.get(nm);
            let caps = st.map(|x| x.captures).unwrap_or(0);
            let sieges = st.map(|x| x.sieges).unwrap_or(0);
            let rebs = st.map(|x| x.rebellions).unwrap_or(0);
            let last_cap = st
                .filter(|x| !x.last_capture.is_empty())
                .map(|x| x.last_capture.clone())
                .unwrap_or_else(|| {
                    if sieges > 0 {
                        format!("曾遭围城 {sieges} 次但未被攻破")
                    } else {
                        "开局迄今未易手".into()
                    }
                });
            json!([
                nm,
                if s_val(s, "kind") == "town" { "城镇" } else { "城堡" },
                s_val(s, "culture"),
                s_val(s, "owner_kingdom"),
                s_val(s, "owner_clan"),
                i_val(s, "prosperity"),
                format!("{:.1}", f_val(s, "security")),
                format!("{:.1}", f_val(s, "loyalty")),
                format!("{}+{}", i_val(s, "garrison"), i_val(s, "militia")),
                caps,
                sieges,
                rebs,
                if b_val(s, "under_siege") { "被围攻！" } else { "平稳" },
                last_cap,
            ])
        })
        .collect();

    // Kingdoms
    let mut sorted_k = kingdoms.clone();
    sorted_k.sort_by(|a, b| {
        b_val(a, "eliminated")
            .cmp(&b_val(b, "eliminated"))
            .then_with(|| i_val(b, "strength").cmp(&i_val(a, "strength")))
    });
    let kingdom_rows: Vec<Value> = sorted_k
        .iter()
        .map(|k| {
            let nm = s_val(k, "name");
            let ks = k_stats.get(nm);
            let gained = ks.map(|x| x.gained_fiefs).unwrap_or(0);
            let lost = ks.map(|x| x.lost_fiefs).unwrap_or(0);
            let inf = ks.map(|x| x.cas_inflicted).unwrap_or(0);
            let tak = ks.map(|x| x.cas_taken).unwrap_or(0);
            let cin = ks.map(|x| x.clans_in).unwrap_or(0);
            let cout = ks.map(|x| x.clans_out).unwrap_or(0);
            let kd = if inf > 0 || tak > 0 {
                format!("{:.2}", inf as f64 / tak.max(1) as f64)
            } else {
                "—".into()
            };
            let war_list: Vec<&str> = k
                .get("wars")
                .and_then(|x| x.as_array())
                .map(|arr| arr.iter().filter_map(|v| v.as_str()).collect())
                .unwrap_or_default();
            json!([
                nm,
                if b_val(k, "eliminated") { "已覆灭" } else { "存续" },
                s_val(k, "leader"),
                s_val(k, "culture"),
                i_val(k, "strength"),
                i_val(k, "towns"),
                i_val(k, "castles"),
                i_val(k, "clans"),
                war_list.len(),
                gained,
                lost,
                inf,
                tak,
                kd,
                format!("+{cin} / -{cout}"),
                if war_list.is_empty() { "和平".into() } else { war_list.join("、") },
            ])
        })
        .collect();

    // Clans
    let mut sorted_c = clans.clone();
    sorted_c.sort_by(|a, b| {
        (!b_val(a, "is_player"))
            .cmp(&(!b_val(b, "is_player")))
            .then_with(|| b_val(a, "eliminated").cmp(&b_val(b, "eliminated")))
            .then_with(|| i_val(b, "strength").cmp(&i_val(a, "strength")))
    });
    let clan_rows: Vec<Value> = sorted_c
        .iter()
        .map(|c| {
            let tag = if b_val(c, "is_player") {
                "玩家家族"
            } else if b_val(c, "eliminated") {
                "已灭绝"
            } else if b_val(c, "is_rebel") {
                "叛军"
            } else if b_val(c, "is_merc") {
                "佣兵/小家族"
            } else {
                "正规豪门"
            };
            json!([
                s_val(c, "name"),
                tag,
                s_val(c, "kingdom"),
                s_val(c, "leader"),
                s_val(c, "culture"),
                i_val(c, "tier"),
                f_val(c, "renown").round() as i64,
                i_val(c, "fiefs"),
                i_val(c, "strength"),
            ])
        })
        .collect();

    // Fallen heroes
    let mut fallen_vec: Vec<FallenRec> = fallen_by_name.into_values().collect();
    fallen_vec.sort_by(|a, b| {
        (a.cause != "execution")
            .cmp(&(b.cause != "execution"))
            .then_with(|| (a.cause != "battle").cmp(&(b.cause != "battle")))
            .then_with(|| b.death_day.cmp(&a.death_day))
    });
    let mut exec_counts: HashMap<String, usize> = HashMap::new();
    let mut battle_killer_counts: HashMap<String, usize> = HashMap::new();
    let mut exec_total = 0usize;
    let mut battle_dead_total = 0usize;
    let fallen_rows: Vec<Value> = fallen_vec
        .iter()
        .map(|h| {
            if h.cause == "execution" {
                exec_total += 1;
                if !h.killer.is_empty() {
                    *exec_counts.entry(h.killer.clone()).or_default() += 1;
                }
            } else if h.cause == "battle" {
                battle_dead_total += 1;
                if !h.killer.is_empty() {
                    *battle_killer_counts.entry(h.killer.clone()).or_default() += 1;
                }
            }
            json!([
                h.name,
                if h.clan.is_empty() { "—" } else { &h.clan },
                if h.faction.is_empty() { "—" } else { &h.faction },
                if h.culture.is_empty() { "—" } else { &h.culture },
                if h.age > 0.0 { format!("{:.1}", h.age) } else { "—".into() },
                death_cause_label(&h.cause),
                if h.killer.is_empty() { "—" } else { &h.killer },
                if h.killer_faction.is_empty() { "—" } else { &h.killer_faction },
                if h.death_date.is_empty() { "—" } else { &h.death_date },
                h.text,
            ])
        })
        .collect();

    // Write category line files (compatible with core's read_page & export by id!)
    let mut cat_entries: Vec<(String, Vec<String>)> = cat_lines.into_iter().collect();
    cat_entries.sort_by(|a, b| b.1.len().cmp(&a.1.len()).then_with(|| a.0.cmp(&b.0)));
    let mut categories: Vec<Value> = Vec::new();
    for (id, (label, lines)) in cat_entries.into_iter().enumerate() {
        let mut w = BufWriter::new(File::create(dir.join(format!("{id}.txt")))?);
        for l in &lines {
            writeln!(w, "{l}")?;
        }
        w.flush()?;
        categories.push(json!({
            "id": id,
            "label": label,
            "count": lines.len(),
            "example": lines.first().cloned().unwrap_or_default(),
        }));
    }

    // Build narrative summary
    let alive_k = kingdoms.iter().filter(|k| !b_val(k, "eliminated")).count();
    let dead_k = kingdoms.len().saturating_sub(alive_k);
    let active_wars: Vec<&WarMeta> = wars.iter().filter(|w| w.at_war).collect();
    let total_war_cas: i64 = wars.iter().map(|w| w.tot_cas).sum();

    let mut sum = Vec::new();
    sum.push("========================================================================".into());
    sum.push("          卡拉迪亚战史与局势深度总览（骑马与砍杀二专属分析）".into());
    sum.push("========================================================================".into());
    sum.push(format!("数据文件：{name}    导出时间：{}", s_val(&meta, "exported_at")));
    sum.push(format!(
        "当前游戏时间：{}（第 {cur_day} 天）    生老病死：{}",
        s_val(&meta, "campaign_date"),
        if meta.get("life_death_enabled").and_then(|v| v.as_bool()).unwrap_or(true) {
            "已开启"
        } else {
            "已关闭"
        }
    ));
    sum.push(format!(
        "主角档案：{} | 家族：{}（{}级，声望 {}） | 所属势力：{} | 财富：{} 第纳尔",
        s_val(&meta, "player_name"),
        s_val(&meta, "player_clan"),
        i_val(&meta, "player_clan_tier"),
        f_val(&meta, "player_renown"),
        s_val(&meta, "player_faction"),
        i_val(&meta, "player_gold")
    ));
    sum.push(String::new());
    sum.push("一、卡拉迪亚一句话全景".into());
    sum.push(format!(
        "  • 现存王国 {alive_k} 个，已覆灭王国 {dead_k} 个；共统计 {} 座城镇与城堡、{} 个家族。",
        settlements.len(),
        clans.len()
    ));
    sum.push(format!(
        "  • 当前正在燃烧的战争：{} 场；历史已停战记录：{} 条；账本累计士兵伤亡：{total_war_cas} 人。",
        active_wars.len(),
        wars.len().saturating_sub(active_wars.len())
    ));
    sum.push(format!(
        "  • 编年史已收录关键战役 {} 场、结构化大事件 {} 条；已故领主 {} 人（战死 {battle_dead_total} 人、被处决斩首 {exec_total} 人）。",
        battles.len(),
        events.len(),
        fallen_rows.len()
    ));
    let recreated = meta_events
        .iter()
        .filter(|e| s_val(e, "cat") == "FILE_RECREATED")
        .count();
    if recreated > 0 {
        sum.push(format!(
            "  • 【续录声明】检测到外部历史流曾被清理或移动（共 {recreated} 次），已自动续录。"
        ));
    }
    if i_val(&meta, "sl_rollbacks") > 0 {
        sum.push(format!(
            "  • 【时间线净化】已自动拦截并回滚 {} 次 S/L 读档平行宇宙废案。",
            i_val(&meta, "sl_rollbacks")
        ));
    }
    if !mod_counts.is_empty() {
        let order = [
            "PREBATTLE_DUEL",
            "PREBATTLE_SURRENDER",
            "PREBATTLE_SACRIFICE",
            "PUBLIC_EXECUTION",
            "ENVOY_RAID",
            "CAMP_RIOT",
            "DIPLO_PACT",
            "CIVIL_WAR",
            "BANDIT_KINGDOM",
            "PRISONER_REVOLT",
            "BATTLEFIELD_DUEL",
            "WORLD_EVENT",
            "ROGUE_CONTRACT",
            "ASSASSINATION",
            "CAPTIVITY_DEATH",
            "MOD_DRAMA",
            "THIRD_PARTY_LOG",
        ];
        let parts: Vec<String> = order
            .iter()
            .filter_map(|c| {
                mod_counts
                    .get(*c)
                    .map(|n| format!("{} {n} 次", event_cat_label(c)))
            })
            .collect();
        if !parts.is_empty() {
            sum.push(format!("  • 特色战史与模组事件统计：{}", parts.join(" | ")));
        }
    }
    sum.push(String::new());
    sum.push("二、正在燃烧的战火".into());
    if active_wars.is_empty() {
        sum.push("  当前卡拉迪亚大陆处于全面和平状态。".into());
    } else {
        for (i, w) in active_wars.iter().enumerate() {
            sum.push(format!(
                "  {}. 【{}】{} vs {} —— 伤亡 {}:{} | 攻城 {}:{} | {}",
                i + 1,
                w.intensity,
                w.f1,
                w.f2,
                w.cas1,
                w.cas2,
                w.s1,
                w.s2,
                w.balance
            ));
        }
    }

    let k_tl: HashMap<String, Vec<String>> = kingdom_timelines
        .into_iter()
        .map(|(k, mut v)| {
            v.sort_by_key(|x| x.0);
            (k, v.into_iter().map(|x| x.1).collect())
        })
        .collect();
    let s_tl: HashMap<String, Vec<String>> = settlement_timelines
        .into_iter()
        .map(|(k, mut v)| {
            v.sort_by_key(|x| x.0);
            (k, v.into_iter().map(|x| x.1).collect())
        })
        .collect();

    // Build contextual pregnancy classification sets (prostitution / captivity days for protagonist)
    let mut prost_days: std::collections::HashSet<i64> = std::collections::HashSet::new();
    let mut forced_cap_days: std::collections::HashSet<i64> = std::collections::HashSet::new();
    for ev in &events {
        let c = s_val(ev, "cat");
        let d = i_val(ev, "day");
        let t = s_val(ev, "text");
        if matches!(c, "RULER_PROSTITUTION_SIMPLE" | "RULER_PROSTITUTION_DETAIL")
            || t.contains("卖身")
            || t.contains("妓院")
        {
            for dd in (d - 2)..=(d + 2) {
                prost_days.insert(dd);
            }
        }
        if t.contains("囚禁强迫后果") || t.contains("羁押期间受孕") || t.contains("凌辱后怀") {
            for dd in (d - 2)..=(d + 2) {
                forced_cap_days.insert(dd);
            }
        }
    }

    // Build protagonist chronicle rows (主角纪事)
    let mut ruler_items: Vec<(i64, Value)> = Vec::new();
    for ev in &events {
        let cat = s_val(ev, "cat");
        let hero = s_val(ev, "hero");
        let hero_id = s_val(ev, "hero_id");
        let hero2 = s_val(ev, "hero2");
        let hero2_id = s_val(ev, "hero2_id");
        let txt = s_val(ev, "text");
        let is_ruler = cat.starts_with("RULER_")
            || (!player_id.is_empty() && (hero_id == player_id || hero2_id == player_id))
            || (!player_name.is_empty()
                && (hero == player_name || hero2 == player_name || txt.contains(player_name)));
        if !is_ruler {
            continue;
        }
        let day = i_val(ev, "day");
        let date = s_val(ev, "date");
        let place = {
            let p = s_val(ev, "place");
            if p.is_empty() { "—" } else { p }
        };
        let other = if !hero2.is_empty() && hero2 != player_name {
            hero2
        } else if !hero.is_empty() && hero != player_name {
            hero
        } else {
            "—"
        };
        let a = s_val(ev, "a");
        let b = s_val(ev, "b");
        let facs = if !a.is_empty() && !b.is_empty() && a != b {
            format!("{a} / {b}")
        } else if !a.is_empty() {
            a.to_string()
        } else if !b.is_empty() {
            b.to_string()
        } else if !player_clan.is_empty() {
            player_clan.to_string()
        } else {
            "—".to_string()
        };
        let cat_lbl = if cat == "HERO_PREGNANT" {
            if prost_days.contains(&day) || txt.contains("卖身") {
                "卖身意外受孕"
            } else if forced_cap_days.contains(&day) || txt.contains("囚禁") || txt.contains("羁押") {
                "囚禁受孕"
            } else if txt.contains("私生") || txt.contains("非婚") {
                "非婚受孕"
            } else {
                "身怀有孕"
            }
        } else {
            event_cat_label(cat)
        };
        ruler_items.push((
            day,
            json!([
                date,
                cat_lbl,
                ruler_section_label(cat),
                place,
                other,
                facs,
                txt,
            ]),
        ));
    }
    for b in &battles {
        if !b_val(b, "player_in") {
            continue;
        }
        let day = i_val(b, "day");
        let date = s_val(b, "date");
        let btype = battle_type_label(s_val(b, "type"));
        let place = {
            let p = s_val(b, "settlement");
            if p.is_empty() { "野外" } else { p }
        };
        let af = s_val(b, "atk_faction");
        let df = s_val(b, "def_faction");
        let res = if b_val(b, "player_won") { "胜" } else { "败" };
        let desc = format!(
            "【{res}】{af}（{}人/损{}） vs {df}（{}人/损{}）",
            i_val(b, "atk_troops"),
            i_val(b, "atk_cas"),
            i_val(b, "def_troops"),
            i_val(b, "def_cas")
        );
        ruler_items.push((
            day,
            json!([
                date,
                format!("{btype}（{res}）"),
                "参战战役",
                place,
                format!("{af} vs {df}"),
                format!("{af} / {df}"),
                desc,
            ]),
        ));
    }
    ruler_items.sort_by(|a, b| b.0.cmp(&a.0));
    let ruler_rows: Vec<Value> = ruler_items.into_iter().map(|x| x.1).collect();

    let stored = StoredBannerlord {
        name: name.into(),
        lines: total_lines,
        bad_lines,
        total_events: events.len(),
        summary: sum.join("\n"),
        campaign_date: s_val(&meta, "campaign_date").into(),
        campaign_day: cur_day,
        player_name: s_val(&meta, "player_name").into(),
        player_faction: s_val(&meta, "player_faction").into(),
        counts: json!({
            "kingdoms": kingdoms.len(),
            "alive_kingdoms": alive_k,
            "clans": clans.len(),
            "settlements": settlements.len(),
            "active_wars": active_wars.len(),
            "wars": wars.len(),
            "battles": battles.len(),
            "events": events.len(),
            "fallen": fallen_rows.len(),
            "ruler": ruler_rows.len(),
        }),
        categories,
        ruler_rows,
        kingdom_rows,
        war_rows,
        battle_rows,
        settlement_rows,
        clan_rows,
        fallen_rows,
        kingdom_timelines: k_tl,
        settlement_timelines: s_tl,
        war_timelines,
    };

    serde_json::to_writer(File::create(dir.join("bannerlord.json"))?, &stored)?;
    serde_json::to_writer(
        File::create(dir.join("report.json"))?,
        &json!({"schema": 2, "game": "bannerlord", "name": name}),
    )?;
    Ok(present(&stored))
}

fn load_stored(dir: &Path) -> Result<StoredBannerlord> {
    let f = File::open(dir.join("bannerlord.json"))?;
    Ok(serde_json::from_reader(BufReader::new(f))?)
}

fn present(s: &StoredBannerlord) -> Value {
    json!({
        "game": "bannerlord",
        "name": s.name,
        "locale": "bl",
        "lines": s.lines,
        "headers": 0,
        "total": s.total_events,
        "unrecognized": s.bad_lines,
        "alive": s.counts["alive_kingdoms"],
        "restorationEvents": s.war_rows.len(),
        "first": s.campaign_date,
        "last": format!("第{}天", s.campaign_day),
        "summary": s.summary,
        "counts": s.counts,
        "categories": s.categories,
        "ruler": s.ruler_rows,
        "entities": s.kingdom_rows,
        "restores": s.war_rows,
        "deaths": s.fallen_rows,
        "battles": s.battle_rows,
        "settlements": s.settlement_rows,
        "clans": s.clan_rows,
        "blHeaders": {
            "ruler": ["日期","事件/战役类别","所属板块","地点","关联人物/对手","相关势力","主角纪事详述"],
            "entities": ["王国名称","状态","君主","文化","总军力","城镇","城堡","家族数","交战国数","攻城数","失城数","造成伤亡","自身折损","伤亡比","家族进出","当前敌国"],
            "restores": ["状态","一方势力","另一方势力","开战日期","停战日期","持续天数","一方伤亡","另一方伤亡","总伤亡","攻城比","劫掠比","战争赔款","烈度评级","战局判读"],
            "deaths": ["英雄姓名","所属家族","所属王国","文化","终年","死因分类","击杀/处决者","击杀方势力","死亡日期","备注/原文"],
            "battles": ["日期","战役类型","地点/城池","进攻方","攻方统帅","攻方兵力","攻方伤亡","防守方","守方统帅","守方兵力","守方伤亡","总伤亡","胜负","主角参战","战况简述"],
            "settlements": ["定居点","类型","原文化","当前王国","当前家族","繁荣度","治安","忠诚","驻军+民兵","攻克易手次","遭围城次","叛乱次","当前状态","最新易主经过"],
            "clans": ["家族名称","身份类型","所属王国","族长","文化","阶数","声望","封地数","军力"],
        },
        "blTabs": [
            ["overview", "战史总览"],
            ["ruler", "主角纪事"],
            ["restores", "战争账本"],
            ["battles", "关键战役"],
            ["settlements", "城池易手"],
            ["entities", "王国势力"],
            ["deaths", "英雄英烈录"],
            ["categories", "事件分类"]
        ]
    })
}

pub fn open(dir: &Path) -> Result<Value> {
    Ok(present(&load_stored(dir)?))
}

pub fn detail(dir: &Path, name: &str) -> Result<Value> {
    let s = load_stored(dir)?;
    let lines = s
        .kingdom_timelines
        .get(name)
        .or_else(|| s.settlement_timelines.get(name))
        .or_else(|| s.war_timelines.get(name))
        .cloned()
        .unwrap_or_default();
    let body = if lines.is_empty() {
        "（暂无关联的详细编年史记录）".to_string()
    } else {
        lines.join("\n")
    };
    Ok(json!({
        "bannerlord_detail": {
            "title": name,
            "text": body,
        },
        "entity": {
            "name": name,
            "base": "骑马与砍杀二",
            "form": "编年史时间轴",
            "found": Value::Null,
            "puppet": [],
            "independent": [],
            "history": lines.iter().map(|l| json!({"date":[0,0,0],"kind":"","actor":"","raw":l})).collect::<Vec<_>>(),
        },
        "cycles": [],
        "alive": true,
    }))
}

fn csv_cell(v: &Value) -> String {
    let raw = match v {
        Value::Null => String::new(),
        Value::String(s) => s.clone(),
        other => other.to_string(),
    };
    let safe = if raw.starts_with(['=', '+', '-', '@', '\t', '\r']) {
        format!("'{raw}")
    } else {
        raw
    };
    if safe.contains([',', '"', '\n', '\r']) {
        format!("\"{}\"", safe.replace('"', "\"\""))
    } else {
        safe
    }
}

pub fn suggested_export(dir: &Path, params: &Value) -> Result<String> {
    let s = load_stored(dir)?;
    let (label, ext) = if let Some(id) = params["id"].as_u64() {
        let cat = s
            .categories
            .get(id as usize)
            .and_then(|c| c["label"].as_str())
            .unwrap_or("事件");
        (format!("骑砍2事件_{cat}"), ".txt")
    } else {
        let lbl = match params["kind"].as_str().unwrap_or("entities") {
            "ruler" => "骑砍2主角纪事",
            "restores" => "骑砍2战争账本",
            "battles" => "骑砍2关键战役",
            "settlements" => "骑砍2城池易手",
            "clans" => "骑砍2家族豪门",
            "deaths" => "骑砍2英雄英烈录",
            "categories" => "骑砍2事件分类汇总",
            _ => "骑砍2王国势力",
        };
        (lbl.to_string(), ".csv")
    };
    let stem = s.name.trim_end_matches(".txt");
    Ok(format!("{stem}_{label}{ext}"))
}

pub fn export(dir: &Path, target: &Path, params: &Value) -> Result<usize> {
    let mut out = BufWriter::new(File::create(target)?);
    out.write_all(b"\xEF\xBB\xBF")?;
    let mut count = 0usize;
    if let Some(id) = params["id"].as_u64() {
        let filter = params["filter"].as_str().unwrap_or("");
        for line in BufReader::new(File::open(dir.join(format!("{id}.txt")))?).lines() {
            let line = line?;
            if line.contains(filter) {
                writeln!(out, "{line}")?;
                count += 1;
            }
        }
    } else {
        let s = load_stored(dir)?;
        let pres = present(&s);
        let kind = params["kind"].as_str().unwrap_or("entities");
        if kind == "categories" {
            writeln!(out, "事件类别,事件数,占比,示例")?;
            for row in &s.categories {
                let c = row["count"].as_u64().unwrap_or(0);
                let share = format!("{:.2}%", c as f64 * 100.0 / s.total_events.max(1) as f64);
                writeln!(
                    out,
                    "{},{},{},{}",
                    csv_cell(&row["label"]),
                    c,
                    share,
                    csv_cell(&row["example"])
                )?;
                count += 1;
            }
        } else {
            let headers = pres["blHeaders"][kind]
                .as_array()
                .ok_or("无此表格。")?;
            writeln!(
                out,
                "{}",
                headers.iter().map(csv_cell).collect::<Vec<_>>().join(",")
            )?;
            let rows = pres[kind].as_array().ok_or("无此表格。")?;
            for row in rows {
                if let Some(arr) = row.as_array() {
                    writeln!(
                        out,
                        "{}",
                        arr.iter().map(csv_cell).collect::<Vec<_>>().join(",")
                    )?;
                    count += 1;
                }
            }
        }
    }
    out.flush()?;
    Ok(count)
}
