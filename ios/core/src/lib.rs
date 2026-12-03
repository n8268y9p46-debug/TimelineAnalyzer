mod bannerlord;
mod em2026;
mod script;

use aho_corasick::AhoCorasick;
use regex::Regex;
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::collections::{BTreeMap, HashMap};
use std::ffi::{c_char, CStr, CString};
use std::fs::{self, File};
use std::io::{BufRead, BufReader, BufWriter, Write};
use std::path::Path;
use std::sync::OnceLock;

type Rules = Vec<(String, String, String)>;
type Date = [u32; 3];
type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;
const UNKNOWN: &str = "未识别";

#[derive(Deserialize)]
struct RuleData {
    zh: Rules,
    en: Rules,
    fr: Rules,
    names: Vec<String>,
    ordinals: HashMap<String, u32>,
    repair: HashMap<String, String>,
}

struct Matcher {
    keywords: AhoCorasick,
    groups: Vec<Vec<usize>>,
    rules: Vec<(String, Regex)>,
}

impl Matcher {
    fn new(rules: impl Iterator<Item = (String, String, String)>) -> Self {
        let rules: Vec<_> = rules.collect();
        let mut keyword_groups: BTreeMap<&str, Vec<usize>> = BTreeMap::new();
        for (index, (keyword, _, _)) in rules.iter().enumerate() {
            keyword_groups.entry(keyword).or_default().push(index);
        }
        let keywords = AhoCorasick::new(keyword_groups.keys()).unwrap();
        let groups = keyword_groups.into_values().collect();
        let rules = rules
            .into_iter()
            .map(|(_, cat, pattern)| (cat, Regex::new(&pattern).unwrap()))
            .collect();
        Self {
            keywords,
            groups,
            rules,
        }
    }

    fn find<'a, 'b>(&'a self, text: &'b str) -> Option<(&'a str, Vec<&'b str>)> {
        let mut matches: Vec<_> = self
            .keywords
            .find_overlapping_iter(text)
            .flat_map(|m| self.groups[m.pattern().as_usize()].iter().copied())
            .collect();
        matches.sort_unstable();
        matches.dedup();
        for index in matches {
            let (cat, pattern) = &self.rules[index];
            if let Some(parts) = pattern.captures(text) {
                return Some((
                    cat,
                    parts
                        .iter()
                        .skip(1)
                        .map(|m| m.map_or("", |s| s.as_str()))
                        .collect(),
                ));
            }
        }
        None
    }
}

struct Engine {
    lang: [Matcher; 3],
    names: Vec<Regex>,
    ordinals: HashMap<String, u32>,
    repair: HashMap<String, Regex>,
    year: Regex,
    date: Regex,
}

fn engine() -> &'static Engine {
    static ENGINE: OnceLock<Engine> = OnceLock::new();
    ENGINE.get_or_init(|| {
        let r: RuleData = serde_json::from_str(include_str!("rules.json")).unwrap();
        Engine {
            lang: [
                Matcher::new(r.zh.clone().into_iter()),
                Matcher::new(r.en.into_iter().chain(r.zh.clone())),
                Matcher::new(r.fr.into_iter().chain(r.zh)),
            ],
            names: r.names.iter().map(|p| Regex::new(p).unwrap()).collect(),
            ordinals: r.ordinals,
            repair: r
                .repair
                .into_iter()
                .map(|(k, p)| (k, Regex::new(&p).unwrap()))
                .collect(),
            year: Regex::new(r"^=+\s*(\d+)年\s*=+$").unwrap(),
            date: Regex::new(r"^(\d+)\.(\d+)\s").unwrap(),
        }
    })
}

#[derive(Default, Serialize, Deserialize)]
struct Entity {
    name: String,
    base: String,
    form: String,
    ordinal: String,
    number: Option<u32>,
    found: Option<u32>,
    first: Option<u32>,
    last: u32,
    history: Vec<Event>,
    puppet: Vec<(u32, String)>,
    independent: Vec<(u32, String)>,
}

#[derive(Clone, Serialize, Deserialize)]
struct Event {
    date: Date,
    kind: String,
    actor: String,
    raw: String,
}

#[derive(Serialize)]
struct Cycle {
    start: u32,
    end: u32,
    inferred: bool,
    #[serde(skip)]
    previous_death: Option<Date>,
    #[serde(skip)]
    evidence: Option<Date>,
}

impl Cycle {
    fn new(start: u32, end: u32) -> Self {
        Self {
            start,
            end: end.max(start),
            inferred: false,
            previous_death: None,
            evidence: None,
        }
    }
}

fn death_precedes(death: Date, event: Date) -> bool {
    if death[0] != event[0] {
        death[0] < event[0]
    } else {
        death[1] != 0 && death[2] != 0 && event[1] != 0 && event[2] != 0 && death < event
    }
}

impl Entity {
    fn touch(&mut self, year: u32) {
        self.first = Some(self.first.map_or(year, |old| old.min(year)));
        self.last = self.last.max(year);
    }

    fn cycles(&self, end: u32) -> (Vec<Cycle>, bool, Vec<(&Event, Date)>) {
        let mut timeline = Vec::new();
        if !self.history.iter().any(|event| event.kind == "建国") {
            if let Some(year) = self.found {
                timeline.push(([year, 0, 0], "建国", None));
            }
        }
        timeline.extend(
            self.history
                .iter()
                .filter(|event| event.kind != "残缺")
                .map(|event| (event.date, event.kind.as_str(), Some(event))),
        );
        timeline.sort_by_key(|(date, kind, _)| (*date, *kind == "灭亡"));

        let mut cycles = Vec::new();
        let mut rebuilds = Vec::new();
        let mut open = None;
        let mut previous_death: Option<Date> = None;
        for &(date, kind, event) in &timeline {
            let year = date[0];
            match kind {
                "灭亡" => {
                    if let Some(start) = open.take() {
                        cycles.push(Cycle::new(start, year));
                    } else {
                        if previous_death.is_some_and(|previous| !death_precedes(previous, date)) {
                            continue;
                        }
                        let start =
                            previous_death.map_or(self.first.unwrap_or(year).min(year), |p| p[0]);
                        cycles.push(Cycle {
                            inferred: true,
                            previous_death,
                            evidence: Some(date),
                            ..Cycle::new(start, year)
                        });
                    }
                    previous_death = Some(date);
                }
                "建国" | "重建" => {
                    if open.is_some() {
                        continue;
                    }
                    if let Some(previous) = previous_death {
                        if !death_precedes(previous, date) {
                            continue;
                        }
                        if let Some(event) = event {
                            rebuilds.push((event, previous));
                        }
                    }
                    open = Some(year);
                }
                _ => {
                    if let Some(start) = open.replace(year) {
                        cycles.push(Cycle::new(start, year));
                    }
                }
            }
        }

        if let Some(start) = open {
            cycles.push(Cycle::new(start, end));
        } else if cycles.is_empty() {
            if let Some(start) = self.first {
                cycles.push(Cycle {
                    inferred: true,
                    ..Cycle::new(start, end)
                });
            }
        }
        (cycles, open.is_some() || timeline.is_empty(), rebuilds)
    }
}

fn ordinal(text: &str, rules: &Engine) -> Option<u32> {
    if text.is_empty() {
        return None;
    }
    if let Some(number) = rules.ordinals.get(text) {
        return Some(*number);
    }
    let digits: String = text.chars().take_while(char::is_ascii_digit).collect();
    if !digits.is_empty() {
        return digits.parse().ok();
    }
    let cn = |s: &str| {
        "〇一二三四五六七八九"
            .chars()
            .position(|c| s.starts_with(c))
            .map(|i| i as u32)
    };
    let body = text.trim_start_matches('第');
    Some(if let Some((a, b)) = body.split_once('十') {
        cn(a).unwrap_or(1) * 10 + cn(b).unwrap_or(0)
    } else {
        cn(body).unwrap_or(0)
    })
}

fn parse_entity(name: &str, lang: usize) -> Option<Entity> {
    let engine = engine();
    let name = name
        .strip_suffix("'s")
        .or_else(|| name.strip_suffix("’s"))
        .unwrap_or(name);
    let parsed = if lang > 0 {
        engine.names[lang + 1].captures(name).map(|c| {
            (
                c[3].to_owned(),
                c[2].to_owned(),
                c.get(1).map_or("", |s| s.as_str()).to_owned(),
            )
        })
    } else {
        None
    };
    let (base, form, ord) = parsed
        .or_else(|| {
            engine.names[0]
                .captures(name)
                .map(|c| (c[1].to_owned(), c[3].to_owned(), c[2].to_owned()))
        })
        .or_else(|| {
            engine.names[1]
                .captures(name)
                .map(|c| (c[1].to_owned(), c[2].to_owned(), String::new()))
        })?;
    Some(Entity {
        name: name.into(),
        base,
        form,
        number: ordinal(&ord, engine),
        ordinal: ord,
        ..Entity::default()
    })
}

#[derive(Default, Serialize, Deserialize)]
struct Category {
    label: String,
    count: usize,
    example: String,
}

#[derive(Default, Serialize, Deserialize)]
struct Report {
    #[serde(default)]
    schema: u32,
    name: String,
    lang: usize,
    lines: usize,
    total: usize,
    headers: usize,
    first: Option<u32>,
    last: u32,
    entities: BTreeMap<String, Entity>,
    categories: Vec<Category>,
}

impl Report {
    fn entity(&mut self, name: &str, year: u32) -> Option<&mut Entity> {
        let name = name
            .strip_suffix("'s")
            .or_else(|| name.strip_suffix("’s"))
            .unwrap_or(name);
        if !self.entities.contains_key(name) {
            self.entities
                .insert(name.to_owned(), parse_entity(name, self.lang)?);
        }
        let found = self.entities.get_mut(name)?;
        found.touch(year);
        Some(found)
    }

    fn resolve(&self, name: &str, year: u32) -> Option<String> {
        if self.entities.contains_key(name) {
            return Some(name.to_owned());
        }
        self.entities
            .values()
            .filter(|e| e.base == name)
            .max_by_key(|e| {
                let started = e.found.or(e.first).is_some_and(|start| start <= year);
                let last_event = e
                    .history
                    .iter()
                    .filter(|event| event.kind != "残缺" && event.date[0] <= year)
                    .map(|event| (event.date[0], event.kind != "灭亡"))
                    .max();
                let alive = started && last_event.is_none_or(|(_, alive)| alive);
                let dependent = e
                    .puppet
                    .last()
                    .is_some_and(|(start, _)| !e.independent.iter().any(|(end, _)| end >= start));
                (alive, dependent, e.last)
            })
            .map(|e| e.name.clone())
    }

    fn resolve_repair(&self, name: &str, year: u32) -> Option<String> {
        if self.entities.contains_key(name) {
            return Some(name.to_owned());
        }
        self.entities
            .values()
            .filter(|e| e.base == name)
            .max_by_key(|e| {
                let (cycles, _, _) = e.cycles(self.last);
                let recent = cycles
                    .iter()
                    .rev()
                    .find(|c| c.start <= year && year <= c.end)
                    .map(|c| c.start);
                let distance = cycles
                    .iter()
                    .map(|c| c.start.abs_diff(year).min(c.end.abs_diff(year)))
                    .min()
                    .unwrap_or(u32::MAX);
                (recent, std::cmp::Reverse(distance))
            })
            .map(|e| e.name.clone())
    }

    fn event(&mut self, name: &str, kind: &str, actor: &str, date: Date, raw: &str) {
        if let Some(e) = self.entity(name, date[0]) {
            e.history.push(Event {
                date,
                kind: kind.into(),
                actor: actor.into(),
                raw: raw.into(),
            });
        }
    }

    fn apply(&mut self, cat: &str, groups: &[&str], d: Date, original: &str) {
        let g = |n| groups.get(n).copied().unwrap_or("");
        let year = d[0];
        let raw = || format!("{year}年 {original}");
        if cat.starts_with("复国") {
            let formal = cat == "复国·正式宣告";
            self.event(
                g(if formal { 0 } else { 1 }),
                cat,
                if formal { "国家" } else { g(0) },
                d,
                &raw(),
            );
            return;
        }
        if cat.starts_with("建国") && cat != "建国·家族夺权" {
            let target = if cat == "建国·正式成立" {
                g(0)
            } else {
                groups.last().copied().unwrap_or("")
            };
            if cat != "建国·正式成立" {
                if cat == "建国·异教独立" {
                    self.entity(g(1), year);
                } else if matches!(
                    cat,
                    "建国·叛乱推翻"
                        | "建国·分离叛乱"
                        | "建国·继承内战"
                        | "建国·改革战争"
                        | "建国·改革战争·联盟"
                        | "建国·改革战争·联合"
                        | "建国·趁机自立"
                        | "建国·起兵自立"
                        | "建国·势力膨胀"
                ) {
                    self.entity(g(0), year);
                }
            }
            if let Some(e) = self.entity(target, year) {
                e.found = Some(e.found.map_or(year, |first| first.min(year)));
                e.history.push(Event {
                    date: d,
                    kind: "建国".into(),
                    actor: String::new(),
                    raw: raw(),
                });
            }
            return;
        }
        match cat {
            "灭亡" => {
                self.event(g(0), cat, g(1), d, &raw());
                self.entity(g(1), year);
            }
            "傀儡化" | "独立" => {
                if let Some(e) = self.entity(g(0), year) {
                    (if cat == "傀儡化" {
                        &mut e.puppet
                    } else {
                        &mut e.independent
                    })
                    .push((year, g(1).into()));
                }
                self.entity(g(1), year);
            }
            "独立·势力成长" | "独立·宣布" | "反抗宣言" | "独立·臣服中止" | "脱离傀儡" =>
            {
                let (subject, master) = if cat == "独立·势力成长" {
                    (g(0), g(2))
                } else if cat == "脱离傀儡" {
                    (g(1), g(0))
                } else {
                    (g(0), g(1))
                };
                let lord = self.resolve(master, year).unwrap_or_else(|| master.into());
                if let Some(e) = self
                    .resolve(subject, year)
                    .and_then(|name| self.entity(&name, year))
                {
                    e.independent.push((year, lord));
                }
            }
            "吞并" | "战争结局" | "攻陷首都" | "内战" => {
                for n in 0..3 {
                    self.entity(g(n), year);
                }
            }
            "宣战" | "结成联盟" | "贡金" | "镇压叛乱" | "镇压叛军" | "镇压改革派" | "镇压推翻"
            | "贵族推翻" | "家族推翻统治" => {
                self.entity(g(0), year);
                self.entity(g(1), year);
            }
            "战役" | "选举" | "加入联盟" | "政权颠覆·腐败" | "领土重分配" | "领土重分配·省份" =>
            {
                self.entity(g(0), year);
            }
            "统治者更替" | "教宗选举" | "城镇占领" | "首任统治者" | "酋长就任" | "领导人就任"
            | "王位继承" | "改革成功" | "改革失败" | "邦联解散" => {
                self.entity(g(1), year);
            }
            _ => {}
        }
    }
}

struct Archive<'a> {
    dir: &'a Path,
    ids: HashMap<String, usize>,
    writers: Vec<BufWriter<File>>,
}

impl Archive<'_> {
    fn append(&mut self, report: &mut Report, category: &str, row: &str) -> Result<()> {
        let id = if let Some(id) = self.ids.get(category) {
            *id
        } else {
            let id = self.writers.len();
            if id >= 512 {
                return Err("分类过多，请减少脚本生成的分类。".into());
            }
            self.ids.insert(category.into(), id);
            report.categories.push(Category {
                label: category.into(),
                count: 0,
                example: row.into(),
            });
            self.writers.push(BufWriter::new(File::create(
                self.dir.join(format!("{id}.txt")),
            )?));
            id
        };
        let category = &mut report.categories[id];
        category.count += 1;
        writeln!(self.writers[id], "{row}")?;
        Ok(())
    }
    fn finish(mut self) -> Result<()> {
        for writer in &mut self.writers {
            writer.flush()?;
        }
        Ok(())
    }
}

fn line_text(line: &str) -> &str {
    line.trim_end_matches(['\r', '\n'])
        .trim_start_matches('\u{feff}')
}

fn parse_date(line: &str, year: u32) -> (Date, &str) {
    match engine().date.captures(line) {
        Some(m) => (
            [year, m[1].parse().unwrap_or(0), m[2].parse().unwrap_or(0)],
            &line[m.get(0).unwrap().end()..],
        ),
        None => ([year, 0, 0], line),
    }
}

fn detect(path: &Path) -> Result<usize> {
    let mut scores = [0; 3];
    for line in BufReader::new(File::open(path)?).lines().take(3000) {
        let line = line.map_err(|_| "日志不是有效的 UTF-8 文本。")?;
        let (_, text) = parse_date(line_text(&line), 0);
        let rules = &engine().lang;
        if rules[0].find(text).is_some() {
            scores[0] += 1;
        } else {
            if rules[1].find(text).is_some() {
                scores[1] += 1;
            }
            if rules[2].find(text).is_some() {
                scores[2] += 1;
            }
        }
    }
    Ok(
        if scores[1] >= 5 && scores[1] > scores[0] && scores[1] >= scores[2] {
            1
        } else if scores[2] >= 5 && scores[2] > scores[0] {
            2
        } else {
            0
        },
    )
}

fn analyze(
    path: &Path,
    dir: &Path,
    name: &str,
    source: &str,
    progress: &dyn Fn(usize) -> bool,
) -> Result<Value> {
    let mut bytes = [0; 8];
    use std::io::Read;
    let size = File::open(path)?.read(&mut bytes)?;
    if bytes.starts_with(b"PK\x03\x04")
        || bytes.starts_with(b"\xd0\xcf\x11\xe0")
        || bytes[..size].contains(&0)
    {
        return Err("请选择游戏导出的 UTF-8 HistoryEvents TXT 日志。".into());
    }
    let lang = detect(path)?;
    let matcher = &engine().lang[lang];
    let javascript = if source.trim().is_empty() {
        None
    } else {
        Some(script::Script::new(source)?)
    };
    fs::create_dir_all(dir)?;
    let mut report = Report {
        schema: 2,
        name: name.into(),
        lang,
        ..Report::default()
    };
    let mut archive = Archive {
        dir,
        ids: HashMap::new(),
        writers: Vec::new(),
    };
    let mut year = 0;
    let mut file = BufReader::new(File::open(path)?);
    let mut owned = String::new();
    loop {
        owned.clear();
        if file
            .read_line(&mut owned)
            .map_err(|_| "日志含有无法按 UTF-8 读取的字节。")?
            == 0
        {
            break;
        }
        report.lines += 1;
        if report.lines % 4096 == 0 && !progress(report.lines) {
            return Err("已取消".into());
        }
        let line = line_text(&owned);
        if line.trim().is_empty() {
            continue;
        }
        if line.contains('\0') {
            return Err("文件含有二进制内容。".into());
        }
        if let Some(m) = engine().year.captures(line) {
            year = m[1].parse()?;
            report.last = report.last.max(year);
            report.first.get_or_insert(year);
            report.headers += 1;
            continue;
        }
        report.total += 1;
        let (d, body) = parse_date(line, year);
        let raw = format!("{year}年 {line}");
        let hit = matcher.find(body);
        let normalized;
        let custom;
        let mut matched = hit;
        if matched.is_none() {
            if let Some(js) = &javascript {
                normalized = js
                    .call(body, d, ["zh", "en", "fr"][lang])
                    .map_err(|e| format!("JavaScript · 第 {} 行：{e}", report.lines))?;
                if let Some(line) = normalized.as_str() {
                    matched = matcher.find(line);
                } else if let Some(category) = normalized.get("category").and_then(Value::as_str) {
                    custom = format!("JS · {}", category.trim());
                    archive.append(&mut report, &custom, &raw)?;
                    continue;
                }
            }
        }
        let category = if let Some((cat, groups)) = matched {
            report.apply(cat, &groups, d, line);
            cat
        } else {
            UNKNOWN
        };
        archive.append(&mut report, category, &raw)?;
    }
    if !progress(report.lines) {
        return Err("已取消".into());
    }
    archive.finish()?;
    save(dir, &report)?;
    Ok(presentation(&report))
}

fn save(dir: &Path, report: &Report) -> Result<()> {
    let stage = dir.join("report.tmp");
    let mut out = BufWriter::new(File::create(&stage)?);
    serde_json::to_writer(&mut out, report)?;
    out.flush()?;
    drop(out);
    let target = dir.join("report.json");
    #[cfg(windows)]
    if target.exists() {
        fs::remove_file(&target)?;
    }
    fs::rename(stage, target)?;
    Ok(())
}

fn repair_one(report: &mut Report, raw: &str) -> Option<&'static str> {
    let (year, dated) = raw.split_once("年 ")?;
    let (date, text) = parse_date(dated, year.parse().ok()?);
    if date[1] == 0 && date[2] == 0 {
        return None;
    }
    let rules = &engine().repair;
    let captures = |name: &str| rules.get(name).and_then(|rx| rx.captures(text));
    let has = |name: &str| captures(name).is_some();
    if let Some(parts) = captures("FOUND_FUZZY") {
        report.apply("建国·正式成立", &[&parts[1]], date, dated);
        return Some("建国·正式成立");
    }
    if let Some(parts) = captures("REST_FUZZY") {
        report.event(&parts[1], "复国·正式宣告", "国家", date, raw);
        return Some("复国·正式宣告");
    }
    if let Some(parts) = captures("EN_DIE").or_else(|| captures("FR_DIE")) {
        if let Some(name) = report.resolve_repair(&parts[1], date[0]) {
            report.event(&name, "灭亡", "【原文残缺】", date, raw);
            return Some("灭亡");
        }
    }
    if has("EN_CITY") || has("FR_CITY") {
        return Some("城市沦陷");
    }
    if let Some(parts) = captures("EN_ALLY").or_else(|| captures("FR_ALLY")) {
        if let Some(e) = report.entities.get_mut(&parts[1]) {
            e.touch(date[0]);
        }
        return Some("结成联盟");
    }
    if let Some(parts) = captures("BARE_DIE") {
        if let Some(name) = report.resolve_repair(&parts[1], date[0]) {
            report.event(&name, "灭亡", "【原文残缺】", date, raw);
            return Some("灭亡");
        }
        if &parts[2] == "占领" {
            return Some("城市沦陷");
        }
    }
    if has("FAM_SWEAR") {
        return Some("家族投降");
    }
    if let Some(parts) = captures("DIE_VICTIM") {
        report.event(&parts[1], "灭亡", "【原文残缺】", date, raw);
        return Some("灭亡");
    }
    if let Some(parts) = captures("DIE_KILLER") {
        report.event(&parts[1], "残缺", "", date, raw);
        return Some("残缺记录");
    }
    if let Some(parts) = captures("ALLI_A").or_else(|| captures("ALLI_B")) {
        report.entity(&parts[1], date[0]);
        return Some("结成联盟");
    }
    if let Some(parts) = captures("UNION_A") {
        report.entity(&parts[2], date[0]);
        return Some("邦联解散");
    }
    if has("UNION_B") || has("FAM") {
        return Some("残缺记录");
    }
    None
}

fn repair(dir: &Path, target: &Path) -> Result<Value> {
    let mut report = load(dir)?;
    fs::create_dir_all(target)?;
    let unknown = report.categories.iter().position(|c| c.label == UNKNOWN);
    let mut archive = Archive {
        dir: target,
        ids: HashMap::new(),
        writers: Vec::new(),
    };
    for (id, cat) in report.categories.iter_mut().enumerate() {
        let name = format!("{id}.txt");
        if unknown == Some(id) {
            cat.count = 0;
            cat.example.clear();
        } else {
            fs::copy(dir.join(&name), target.join(&name))?;
        }
        archive.ids.insert(cat.label.clone(), id);
        archive.writers.push(BufWriter::new(
            File::options()
                .create(true)
                .append(true)
                .open(target.join(name))?,
        ));
    }
    let mut count = 0;
    if let Some(id) = unknown {
        for row in BufReader::new(File::open(dir.join(format!("{id}.txt")))?).lines() {
            let row = row?;
            let label = repair_one(&mut report, &row);
            count += usize::from(label.is_some());
            archive.append(&mut report, label.unwrap_or(UNKNOWN), &row)?;
        }
    }
    archive.finish()?;
    save(target, &report)?;
    Ok(json!({"count":count,"report":presentation(&report)}))
}

fn load(dir: &Path) -> Result<Report> {
    let report: Report =
        serde_json::from_reader(BufReader::new(File::open(dir.join("report.json"))?))?;
    if report.schema != 2 {
        return Err("缓存使用旧版统计口径。请重新分析原始日志。".into());
    }
    Ok(report)
}

fn next_death(entity: &Entity, year: u32) -> Option<&Event> {
    entity
        .history
        .iter()
        .filter(|event| event.kind == "灭亡" && event.date[0] >= year)
        .min_by_key(|event| event.date)
}

fn dependency_end(
    report: &Report,
    entity: &Entity,
    start: u32,
    lord: &str,
    next: Option<u32>,
) -> Option<u32> {
    let independence = entity
        .independent
        .iter()
        .filter(|(year, _)| *year >= start)
        .map(|(year, _)| *year)
        .min();
    let subject_death = next_death(entity, start).map(|e| e.date[0]);
    let lord_death = report
        .entities
        .get(lord)
        .and_then(|e| next_death(e, start))
        .map(|e| e.date[0]);
    [next, independence, subject_death, lord_death]
        .into_iter()
        .flatten()
        .min()
}

fn presentation(r: &Report) -> Value {
    let mut entities = Vec::new();
    let mut deaths = Vec::new();
    let mut restores = Vec::new();
    let mut vassals: BTreeMap<&str, Vec<(u32, i32)>> = BTreeMap::new();
    let mut totals: BTreeMap<&str, u32> = BTreeMap::new();
    for e in r.entities.values() {
        let mut puppet: Vec<_> = e.puppet.iter().collect();
        puppet.sort_unstable();
        for (index, (start, lord)) in puppet.iter().copied().enumerate() {
            let next = puppet.get(index + 1).map(|(year, _)| *year);
            let lord = lord.as_str();
            let end = dependency_end(r, e, *start, lord, next).unwrap_or(r.last.saturating_add(1));
            *totals.entry(lord).or_default() += 1;
            vassals
                .entry(lord)
                .or_default()
                .extend([(*start, 1), (end.max(start.saturating_add(1)), -1)]);
        }
    }
    let peak: BTreeMap<_, _> = vassals
        .into_iter()
        .map(|(name, mut years)| {
            years.sort();
            let mut active = 0;
            let p = years
                .into_iter()
                .map(|(_, change)| {
                    active += change;
                    active
                })
                .max()
                .unwrap_or(0);
            (name, p)
        })
        .collect();
    let mut alive_count = 0;
    for e in r.entities.values() {
        let (cycles, alive, rebuilds) = e.cycles(r.last);
        if alive {
            alive_count += 1;
        }
        let durations: Vec<_> = cycles.iter().map(|c| c.end - c.start).collect();
        let gap: u32 = cycles
            .windows(2)
            .filter(|w| !w[1].inferred)
            .map(|w| w[1].start.saturating_sub(w[0].end))
            .sum();
        let dur = durations.iter().sum::<u32>();
        let kills = e
            .history
            .iter()
            .filter(|event| event.kind == "灭亡")
            .count();
        let first = cycles.first().map_or(0, |c| c.start);
        let last = cycles.last().map_or(first, |c| c.end);
        let killer = e
            .history
            .iter()
            .rev()
            .find(|event| event.kind == "灭亡")
            .map(|event| event.actor.as_str())
            .unwrap_or("—");
        let inverted = e.number.is_some_and(|n| {
            r.entities.values().any(|other| {
                other.base == e.base && other.number.is_some_and(|m| m > n) && other.first < e.first
            })
        });
        entities.push(json!([
            e.name,
            e.base,
            if e.ordinal.is_empty() {
                "—"
            } else {
                &e.ordinal
            },
            e.form,
            first,
            last,
            cycles.len(),
            durations.iter().max().copied().unwrap_or(0),
            dur,
            gap,
            e.history
                .iter()
                .filter(|event| event.kind.starts_with("复国"))
                .count()
                + rebuilds.len()
                + cycles
                    .iter()
                    .filter(|cycle| cycle.previous_death.is_some())
                    .count(),
            kills,
            e.puppet.len(),
            totals.get(e.name.as_str()).copied().unwrap_or(0),
            peak.get(e.name.as_str()).copied().unwrap_or(0),
            if alive {
                "存续至记载末"
            } else {
                "已灭亡"
            },
            if alive { "—" } else { killer },
            e.puppet.first().map(|(_, s)| s.as_str()).unwrap_or("无"),
            if inverted { "倒挂" } else { "" }
        ]));
        let mut sorted_history: Vec<_> = e.history.iter().collect();
        sorted_history
            .sort_by(|a, b| (a.date, &a.actor, &a.kind).cmp(&(b.date, &b.actor, &b.kind)));
        for event in sorted_history {
            let [year, month, day] = event.date;
            if event.kind == "灭亡" {
                deaths.push(json!([
                    year,
                    month,
                    day,
                    e.name,
                    e.base,
                    e.form,
                    event.actor,
                    event.raw
                ]));
            } else if event.kind.starts_with("复国") {
                let preceding = e
                    .history
                    .iter()
                    .filter(|k| k.kind == "灭亡" && death_precedes(k.date, event.date))
                    .map(|k| k.date[0])
                    .max();
                restores.push(json!([
                    year,
                    month,
                    day,
                    e.name,
                    e.base,
                    e.form,
                    preceding.map_or_else(|| "无记载".to_owned(), |p| format!("{p}年")),
                    preceding.map(|p| year - p),
                    event.kind.trim_start_matches("复国·"),
                    event.actor,
                    event.raw,
                ]));
            }
        }
        for (event, previous) in rebuilds {
            let [year, month, day] = event.date;
            restores.push(json!([
                year,
                month,
                day,
                e.name,
                e.base,
                e.form,
                format!("{}年", previous[0]),
                year - previous[0],
                "重建",
                "",
                format!("{}\\n\\n灭亡后有新的建国记载，按重建计入复国。", event.raw),
            ]));
        }
        for cycle in &cycles {
            let (Some(previous), Some(date)) = (cycle.previous_death, cycle.evidence) else {
                continue;
            };
            let raw = e
                .history
                .iter()
                .find(|event| event.kind == "灭亡" && event.date == date)
                .map_or("", |event| event.raw.as_str());
            restores.push(json!([
                previous[0], 0, 0, e.name, e.base, e.form,
                format!("{}年", previous[0]), null, "推断", "（无建国记载）",
                format!("推断依据：该实体在 {} 年仍有灭亡记载 ——\\n{}\\n\\n两次灭亡之间有存续迹象，具体复国日期无记载。", date[0], raw),
            ]));
        }
    }

    entities.sort_by(|a, b| {
        b[8].as_u64()
            .cmp(&a[8].as_u64())
            .then(a[0].as_str().cmp(&b[0].as_str()))
    });
    for rows in [&mut deaths, &mut restores] {
        rows.sort_by(|a, b| {
            a[0].as_u64()
                .cmp(&b[0].as_u64())
                .then(a[1].as_u64().cmp(&b[1].as_u64()))
                .then(a[2].as_u64().cmp(&b[2].as_u64()))
                .then(a[3].as_str().cmp(&b[3].as_str()))
        });
    }
    let mut categories: Vec<_> = r
        .categories
        .iter()
        .enumerate()
        .filter(|(_, c)| c.count > 0)
        .map(|(id, c)| json!({"id":id,"label":c.label,"count":c.count,"example":c.example}))
        .collect();
    categories.sort_by_key(|c| {
        (
            c["label"] == UNKNOWN,
            std::cmp::Reverse(c["count"].as_u64()),
        )
    });
    let locale = ["zh", "en", "fr"][r.lang];
    json!({"name":r.name,"locale":locale,"lines":r.lines,"total":r.total,
        "first":r.first,"last":r.last,"headers":r.headers,"alive":alive_count,"restorationEvents":restores.len(),
        "unrecognized":r.categories.iter().find(|c|c.label==UNKNOWN).map_or(0,|c|c.count),
        "entities":entities,"deaths":deaths,"restores":restores,"categories":categories})
}

fn read_page(dir: &Path, id: usize, offset: usize, filter: &str) -> Result<Value> {
    let rows = BufReader::new(File::open(dir.join(format!("{id}.txt")))?);
    let mut total = 0;
    let mut lines = Vec::new();
    for row in rows.lines() {
        let row = row?;
        if !row.contains(filter) {
            continue;
        }
        if total >= offset && lines.len() < 200 {
            lines.push(row);
        }
        total += 1;
    }
    Ok(json!({"total":total,"lines":lines}))
}

fn csv_cell(value: &Value) -> String {
    let text = value.as_str().map(str::to_owned).unwrap_or_else(|| {
        if value.is_null() {
            String::new()
        } else {
            value.to_string()
        }
    });
    let prefix = if value.is_string() && text.starts_with(['=', '+', '-', '@', '\t', '\r']) {
        "'"
    } else {
        ""
    };
    format!("\"{prefix}{}\"", text.replace('"', "\"\""))
}

const ENTITY_FIELDS: [&str; 19] = [
    "实体全名",
    "基础国名",
    "序号",
    "政体",
    "起始年",
    "终止年",
    "周期数",
    "单次最长",
    "总存续",
    "断档总年",
    "复国次",
    "灭亡次",
    "被傀儡次",
    "傀儡他国次",
    "同时傀儡最多",
    "状态",
    "末代灭亡者",
    "宗主国",
    "倒挂",
];

fn filename(source: &str, category: &str, extension: &str) -> String {
    let name = source.rsplit(['/', '\\']).next().unwrap_or(source);
    let stem = name
        .rsplit_once('.')
        .filter(|(stem, _)| !stem.is_empty())
        .map_or(name, |(stem, _)| stem);
    let clean = |value: &str| {
        value
            .chars()
            .map(|c| {
                if matches!(
                    c,
                    '<' | '>' | ':' | '"' | '/' | '\\' | '|' | '?' | '*' | '\u{7f}'
                ) || c < ' '
                {
                    '_'
                } else {
                    c
                }
            })
            .collect::<String>()
            .trim_matches([' ', '.'])
            .to_owned()
    };
    fn truncate(text: &str, max: usize) -> &str {
        let mut end = text.len().min(max);
        while !text.is_char_boundary(end) {
            end -= 1;
        }
        &text[..end]
    }
    let stem = clean(stem);
    let category = clean(category);
    let suffix = format!(
        "TimelineAnalyzer{}{}",
        if category.is_empty() {
            "分析结果"
        } else {
            truncate(&category, 120)
        },
        extension
    );
    format!(
        "{}{}",
        if stem.is_empty() {
            "HistoryEvents"
        } else {
            truncate(&stem, 240 - suffix.len())
        },
        suffix
    )
}

fn suggested_export(dir: &Path, params: &Value) -> Result<String> {
    let report = load(dir)?;
    let (label, extension) = if let Some(id) = params["id"].as_u64() {
        let category = &report
            .categories
            .get(id as usize)
            .ok_or("无此分类。")?
            .label;
        (
            if category == UNKNOWN {
                "未识别原文".into()
            } else {
                format!("事件分类{category}")
            },
            ".txt",
        )
    } else {
        let label = match params["kind"].as_str().unwrap_or("entities") {
            "deaths" => "灭亡事件",
            "restores" => "复国事件",
            "categories" => "事件分类汇总",
            "entities" => match params["level"].as_u64() {
                Some(0) => "国家实体简单",
                Some(2) => "国家实体详细",
                _ => "国家实体标准",
            },
            _ => return Err("无此表格。".into()),
        };
        (label.into(), ".csv")
    };
    Ok(filename(&report.name, &label, extension))
}

fn export(dir: &Path, target: &Path, params: &Value) -> Result<usize> {
    let mut out = BufWriter::new(File::create(target)?);
    out.write_all(b"\xEF\xBB\xBF")?;
    let mut count = 0;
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
        let report = load(dir)?;
        let tables = presentation(&report);
        let kind = params["kind"].as_str().unwrap_or("entities");
        if kind == "categories" {
            writeln!(out, "事件类别,事件数,占比,示例")?;
            for row in tables["categories"].as_array().ok_or("无此表格。")? {
                let share =
                    row["count"].as_u64().unwrap_or(0) as f64 * 100.0 / report.total.max(1) as f64;
                let cells = [
                    row["label"].clone(),
                    row["count"].clone(),
                    json!(format!("{share:.2}%")),
                    row["example"].clone(),
                ];
                writeln!(
                    out,
                    "{}",
                    cells.iter().map(csv_cell).collect::<Vec<_>>().join(",")
                )?;
                count += 1;
            }
            out.flush()?;
            return Ok(count);
        }
        let fields: &[&str] = match kind {
            "deaths" => &[
                "年份",
                "月",
                "日",
                "实体",
                "基础国名",
                "政体",
                "灭亡者",
                "原文",
            ],
            "restores" => &[
                "年份",
                "月",
                "日",
                "实体",
                "基础国名",
                "政体",
                "上次灭亡",
                "断档",
                "方式",
                "推动者",
                "原文",
            ],
            _ => &ENTITY_FIELDS,
        };
        let selected: Vec<_> = if kind == "entities" && params["level"] == 0 {
            vec![0, 1, 2, 3, 4, 5, 6, 7, 8, 15]
        } else {
            (0..fields.len()).collect()
        };
        let mut headers: Vec<_> = selected
            .iter()
            .map(|&n| csv_cell(&json!(fields[n])))
            .collect();
        let detail = kind == "entities" && params["level"] == 2;
        if detail {
            headers.extend(
                [
                    "首见年",
                    "末见年",
                    "傀儡起始年",
                    "傀儡时长",
                    "傀儡结局",
                    "独立年份",
                    "年表摘要",
                ]
                .map(|s| csv_cell(&json!(s))),
            );
        }
        writeln!(out, "{}", headers.join(","))?;
        for row in tables[kind].as_array().ok_or("无此表格。")? {
            let mut cells: Vec<_> = selected.iter().map(|&n| csv_cell(&row[n])).collect();
            if detail {
                let e = &report.entities[row[0].as_str().unwrap()];
                let history = e
                    .history
                    .iter()
                    .map(|event| format!("{} {} {}", event.date[0], event.kind, event.actor))
                    .collect::<Vec<_>>()
                    .join("；");
                let dependency = e.puppet.first().map(|(year, _)| *year);
                let independent = e.independent.iter().map(|(year, _)| *year).min();
                let end = dependency.and_then(|year| {
                    e.independent
                        .iter()
                        .filter(|(y, _)| *y >= year)
                        .map(|(y, _)| *y)
                        .chain(e.puppet.get(1).map(|(y, _)| *y))
                        .min()
                });
                let duration =
                    dependency.map(|year| end.unwrap_or(report.last).saturating_sub(year));
                let outcome = dependency
                    .map(|_| end.map_or_else(|| "未结束".into(), |year| format!("至{year}年")));
                cells.extend(
                    [
                        json!(e.first),
                        json!(e.last),
                        json!(dependency),
                        json!(duration),
                        json!(outcome),
                        json!(independent),
                        json!(history),
                    ]
                    .iter()
                    .map(csv_cell),
                );
            }
            writeln!(out, "{}", cells.join(","))?;
            count += 1;
        }
    }
    out.flush()?;
    Ok(count)
}

fn command(q: &Value, progress: &dyn Fn(usize) -> bool) -> Result<Value> {
    let dir = Path::new(q["dir"].as_str().unwrap_or(""));
    match q["op"].as_str().unwrap_or("") {
        "analyze" => {
            let input_path = Path::new(q["path"].as_str().ok_or("缺少路径。")?);
            if bannerlord::is_bannerlord_file(input_path) {
                bannerlord::analyze(input_path, dir, q["name"].as_str().unwrap_or(""), progress)
            } else if em2026::is_em2026_file(input_path) {
                em2026::analyze(input_path, dir, q["name"].as_str().unwrap_or(""), progress)
            } else {
                analyze(
                    input_path,
                    dir,
                    q["name"].as_str().unwrap_or(""),
                    q["script"].as_str().unwrap_or(""),
                    progress,
                )
            }
        }
        "open" => {
            if bannerlord::is_bannerlord_dir(dir) {
                bannerlord::open(dir)
            } else if em2026::is_em2026_dir(dir) {
                em2026::open(dir)
            } else {
                Ok(presentation(&load(dir)?))
            }
        }
        "repair" => {
            if bannerlord::is_bannerlord_dir(dir) {
                Ok(json!({"count": 0, "report": bannerlord::open(dir)?}))
            } else if em2026::is_em2026_dir(dir) {
                Ok(json!({"count": 0, "report": em2026::open(dir)?}))
            } else {
                repair(
                    dir,
                    Path::new(q["target"].as_str().ok_or("缺少目标路径。")?),
                )
            }
        }
        "page" => read_page(
            dir,
            q["id"].as_u64().ok_or("缺少分类。")? as usize,
            q["offset"].as_u64().unwrap_or(0) as usize,
            q["filter"].as_str().unwrap_or(""),
        ),
        "detail" => {
            if bannerlord::is_bannerlord_dir(dir) {
                bannerlord::detail(dir, q["name"].as_str().unwrap_or(""))
            } else if em2026::is_em2026_dir(dir) {
                em2026::detail(dir, q["name"].as_str().unwrap_or(""))
            } else {
                let r = load(dir)?;
                let e = r
                    .entities
                    .get(q["name"].as_str().unwrap_or(""))
                    .ok_or("无此实体。")?;
                let (cycles, alive, _) = e.cycles(r.last);
                Ok(json!({"entity":e,"cycles":cycles,"alive":alive}))
            }
        }
        "export" => {
            if bannerlord::is_bannerlord_dir(dir) {
                if let Some(folder) = q["outputDirectory"].as_str() {
                    let name = bannerlord::suggested_export(dir, q)?;
                    let count = bannerlord::export(dir, &Path::new(folder).join(&name), q)?;
                    Ok(json!({"name":name,"count":count}))
                } else {
                    Ok(json!(bannerlord::export(
                        dir,
                        Path::new(q["target"].as_str().ok_or("缺少导出路径。")?),
                        q
                    )?))
                }
            } else if em2026::is_em2026_dir(dir) {
                if let Some(folder) = q["outputDirectory"].as_str() {
                    let name = em2026::suggested_export(dir, q)?;
                    let count = em2026::export(dir, &Path::new(folder).join(&name), q)?;
                    Ok(json!({"name":name,"count":count}))
                } else {
                    Ok(json!(em2026::export(
                        dir,
                        Path::new(q["target"].as_str().ok_or("缺少导出路径。")?),
                        q
                    )?))
                }
            } else if let Some(folder) = q["outputDirectory"].as_str() {
                let name = suggested_export(dir, q)?;
                let count = export(dir, &Path::new(folder).join(&name), q)?;
                Ok(json!({"name":name,"count":count}))
            } else {
                Ok(json!(export(
                    dir,
                    Path::new(q["target"].as_str().ok_or("缺少导出路径。")?),
                    q
                )?))
            }
        }
        "test" => {
            let source = q["script"].as_str().unwrap_or("");
            if source.trim().is_empty() {
                return Ok(Value::Null);
            }
            let js = script::Script::new(source)?;
            match q["sample"].as_str() {
                Some(s) => Ok(js.call(s, [1, 1, 1], "zh")?),
                None => Ok(Value::Null),
            }
        }
        "debug" => {
            Ok(json!({"rules":engine().lang[0].rules.len(),"quickjs":cfg!(feature="quickjs")}))
        }
        _ => Err("未知操作。".into()),
    }
}

pub fn execute(input: &str) -> String {
    execute_with(input, &|_| true)
}

fn execute_with(input: &str, progress: &dyn Fn(usize) -> bool) -> String {
    let result = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| -> Result<Value> {
        command(&serde_json::from_str(input)?, progress)
    }));
    match result {
        Ok(Ok(value)) => json!({"value":value}).to_string(),
        Ok(Err(error)) => json!({"error":error.to_string()}).to_string(),
        Err(_) => json!({"error":"分析核心发生了意外错误。"}).to_string(),
    }
}

/// # Safety
/// `input` must point to a valid null-terminated string for the duration of this call.
#[no_mangle]
pub unsafe extern "C" fn timeline_execute(input: *const c_char) -> *mut c_char {
    timeline_execute_with_progress(input, None, std::ptr::null_mut())
}

/// # Safety
/// The callback and context must remain valid for this entire synchronous call.
#[no_mangle]
pub unsafe extern "C" fn timeline_execute_with_progress(
    input: *const c_char,
    callback: Option<unsafe extern "C" fn(*mut std::ffi::c_void, usize) -> i32>,
    context: *mut std::ffi::c_void,
) -> *mut c_char {
    let output = if input.is_null() {
        json!({"error":"参数为空。"}).to_string()
    } else {
        execute_with(&CStr::from_ptr(input).to_string_lossy(), &|count| {
            callback.is_none_or(|notify| notify(context, count) != 0)
        })
    };
    CString::new(output).unwrap().into_raw()
}

/// # Safety
/// `data` must have been returned by timeline_execute and not already freed.
#[no_mangle]
pub unsafe extern "C" fn timeline_free(data: *mut c_char) {
    if !data.is_null() {
        drop(CString::from_raw(data));
    }
}
