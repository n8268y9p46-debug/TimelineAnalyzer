# -*- coding: utf-8 -*-
"""三语文案表：中文原文作为键，(English, Français) 作为值。

只翻译界面用语；国家名、家族名、原文例句保持原样（它们是数据，不是文案）。
"""

LANGS = [("zh", "中文"), ("en", "English"), ("fr", "Français")]

_TR = {
    "模拟历史事件文件分析器 v1.5": ("SimHistoryAnalyzer v1.5", "SimHistoryAnalyzer v1.5"),
    # ---------- 顶栏 / 状态 ----------
    "选择文件…": ("Open file…", "Ouvrir un fichier…"),
    "尚未选择文件": ("No file selected", "Aucun fichier sélectionné"),
    "开始分析": ("Analyze", "Analyser"),
    "导出当前表 CSV": ("Export table (CSV)", "Exporter le tableau (CSV)"),
    "就绪：请选择一个历史事件 txt 文件": (
        "Ready — choose a history-event .txt file",
        "Prêt — choisissez un fichier .txt d'événements"),
    "已选择文件，点击「开始分析」": (
        "File selected — click Analyze", "Fichier choisi — cliquez sur Analyser"),
    "正在解析…": ("Parsing…", "Analyse en cours…"),
    "完成：%s 条事件": ("Done: %s events", "Terminé : %s événements"),
    "解析失败": ("Parse failed", "Échec de l'analyse"),
    "已取消": ("Cancelled", "Annulé"),
    "已读 %s 行…": ("%s lines read…", "%s lignes lues…"),
    "语言": ("Language", "Langue"),

    # ---------- 页签 / 工具条 ----------
    "概览 / 体检": ("Overview / Checks", "Aperçu / Contrôles"),
    "国家实体": ("States", "États"),
    "复国事件": ("Restorations", "Restaurations"),
    "灭亡事件": ("Destructions", "Destructions"),
    "事件分类": ("Event types", "Types d'événements"),
    "未识别原文": ("Unmatched lines", "Lignes non reconnues"),
    "筛选（名称/基础国名）:": ("Filter (name / base name):", "Filtrer (nom / nom de base) :"),
    "双击行查看该国存亡年表": (
        "Double-click a row for its timeline", "Double-cliquez pour la chronologie"),
    "按被傀儡次数 ↓": ("Sort by times vassalized ↓", "Trier par vassalisations ↓"),
    "双击任意类别 → 查看该类别下的全部事件原文": (
        "Double-click a category to list all its events",
        "Double-cliquez sur une catégorie pour lister ses événements"),
    "规则未能归类的原始行（规则未覆盖，或原文本身残缺）": (
        "Lines matched by no rule (missing rule, or broken source text)",
        "Lignes non reconnues (règle manquante ou texte source incomplet)"),
    "导出这些行": ("Export these lines", "Exporter ces lignes"),
    "筛选:": ("Filter:", "Filtrer :"),
    "共 %d 条": ("%d rows", "%d lignes"),
    "事件明细 · %s（%d 条）": ("Events · %s (%d)", "Événements · %s (%d)"),
    "存亡年表 · ": ("Timeline · ", "Chronologie · "),
    "关于本工具": ("About this tool", "À propos de cet outil"),
    "推断": ("Inferred", "Déduit"),
    "七、倒挂（序号倒挂）是什么": ("7. What is an ordinal inversion?", "7. Qu'est-ce qu'une inversion d'ordre ?"),
    "同一个基础国名的多个世代，正常应当按序号先后出现（第二早于第三……）。":
        ("Successive incarnations of one base name normally appear in ordinal order (the 2nd before the 3rd ...).",
         "Les incarnations d'un même nom apparaissent normalement dans l'ordre des numéros (le 2e avant le 3e ...)."),
    "如果序号大的反而先出现、序号小的后来才出现，就叫倒挂：":
        ("If a higher ordinal appears first and a lower one later, that is an inversion:",
         "Si un numéro élevé apparaît d'abord et un plus petit ensuite, c'est une inversion :"),
    "  例如「某国第十七」在公元 800 年就已灭亡，而「某国第十五」到 1500 年才出现。":
        ("  e.g. \"X XVII\" fell in 800 AD while \"X XV\" only appeared in 1500.",
         "  ex. : « X XVII » tombe en 800, alors que « X XV » n'apparaît qu'en 1500."),
    "国家实体表的「倒挂」列会标出这类实体，双击可看年表核对。":
        ("The \"Inversion\" column flags such states; double-click to check the timeline.",
         "La colonne « Inversion » signale ces États ; double-cliquez pour vérifier."),
    "本日志倒挂实体": ("Inverted states in this log", "États inversés dans ce journal"),
    "· 右上「导出当前表 CSV」可导出实体表，Excel 可直接打开。":
        ("· Top-right \"Export table (CSV)\" exports the state table; Excel opens it directly.",
         "· En haut à droite, « Exporter le tableau (CSV) » exporte le tableau des États ; Excel l'ouvre directement."),
    "原文": ("Source", "Source"),
    "中文": ("Chinese", "chinois"),
    "英语": ("English", "anglais"),
    "法语": ("French", "français"),
    "（无复国宣告原文）": ("(no restoration text)", "(aucun texte de restauration)"),
    "（说明：该行是建国事件。此前该实体已灭亡，故按「重建」计入复国；它不是正式的复国宣告。）":
        ("(Note: this line is a founding event. The state had already fallen, so it is counted as a "
         "rebuild; it is not a formal restoration proclamation.)",
         "(Note : cette ligne est un événement de fondation. L'État était déjà tombé ; elle est donc "
         "comptée comme reconstruction, et non comme proclamation de restauration.)"),
    "推断依据：该实体在 %d 年仍有灭亡记载 ——\n%s\n\n说明：能再次灭亡，说明此前已经复国（日志没有建国/复国宣告）。":
        ("Evidence: the state still has a fall recorded in %d —\n%s\n\n"
         "A second fall implies it had been restored (no founding/restoration line in the log).",
         "Preuve : l'État a encore une chute enregistrée en %d —\n%s\n\n"
         "Une seconde chute implique qu'il avait été restauré (aucune ligne de fondation dans le journal)."),
    "推断依据：该实体在 %d 年仍有灭亡记载 ——\n%s\n\n说明：有灭亡就必然先存在，因此这次复国成立（无正式复国宣告）。":
        ("Evidence: the state still has a fall recorded in %d —\n%s\n\n"
         "A fall requires prior existence, so the restoration holds (no formal proclamation).",
         "Preuve : l'État a encore une chute enregistrée en %d —\n%s\n\n"
         "Une chute suppose une existence préalable : la restauration est retenue (sans proclamation)."),
    "（无建国记载）": ("(no founding record)", "(aucune fondation enregistrée)"),
    "（无后续记载可佐证）": ("(no later record to support it)", "(aucune trace ultérieure)"),
    "（无复国宣告原文，且无后续记载可佐证）":
        ("(no restoration text and no later record to support it)",
         "(aucun texte de restauration ni trace ultérieure)"),
    "语言支持说明": ("Language support", "Prise en charge des langues"),
    "周期数": ("Cycles", "Cycles"),
    "单次最长": ("Longest cycle", "Plus long cycle"),
    "总存续": ("Total years", "Années totales"),
    "断档总年": ("Gap years (total)", "Années d'interruption (total)"),
    "周期与断档": ("Cycles and gaps", "Cycles et interruptions"),
    "周期": ("Cycle", "Cycle"),
    "断档": ("Gap", "Interruption"),
    "无建国记载，按推测补记": ("no founding record — inferred",
                              "aucune fondation enregistrée — déduit"),
    "注：另有 %d 次灭亡未记载复国，期间按存续计算":
        ("Note: %d falls have no recorded restoration; the interval is counted as continuous rule",
         "Note : %d chutes sans restauration enregistrée ; l'intervalle est compté comme continu"),

    "重建": ("Rebuilt", "Reconstruit"),
    "建国事件再次出现": ("founding event recorded again", "événement de fondation à nouveau"),

    "重新检查识别": ("Re-check text", "Revérifier le texte"),
    "重新检查完成": ("Re-check finished", "Revérification terminée"),
    "已根据可识别的一侧补全：": ("Filled in from the readable side: ",
                                 "Complété depuis le côté lisible : "),
    "没有发现可修复的残缺行": ("No repairable broken lines found",
                              "Aucune ligne incomplète réparable trouvée"),
    "残缺": ("Partial", "Partiel"),
    "曾灭亡某国（原文国名缺失）": ("destroyed a state (name missing in source)",
                                  "a détruit un État (nom absent à la source)"),
    "导出国家实体表": ("Export states table", "Exporter le tableau des États"),
    "选择导出详细程度：": ("Choose the level of detail:", "Choisissez le niveau de détail :"),
    "简洁（约 9 列：国名 / 政体 / 起止年 / 国祚 / 复国 / 灭亡 / 状态）":
        ("Compact (about 9 columns: name / regime / years / duration / restorations / falls / status)",
         "Compact (environ 9 colonnes : nom / régime / années / durée / restaurations / chutes / statut)"),
    "标准（19 列：当前表格的全部字段）":
        ("Standard (19 columns: every field of the current table)",
         "Standard (19 colonnes : tous les champs du tableau courant)"),
    "详细（标准字段 + 傀儡时长 / 独立年 / 年表摘要，最全）":
        ("Detailed (standard fields + vassal years / independence / timeline summary)",
         "Détaillé (champs standard + années de vassalité / indépendance / résumé chronologique)"),
    "导出": ("Export", "Exporter"),
    "首见年": ("First seen", "Première mention"),
    "末见年": ("Last seen", "Dernière mention"),
    "傀儡起始年": ("Vassal since", "Vassal depuis"),
    "傀儡时长": ("Vassal years", "Années de vassalité"),
    "傀儡结局": ("Vassalage end", "Fin de vassalité"),
    "年表摘要": ("Timeline summary", "Résumé chronologique"),
    "国家实体表_简洁": ("states_compact", "etats_compact"),
    "国家实体表_详细": ("states_detailed", "etats_detaille"),
    "双击某行 → 查看该条事件的原文": ("Double-click a row to see its original line",
                                   "Double-cliquez une ligne pour voir le texte d'origine"),
    "事件原文": ("Original line", "Texte d'origine"),
    "（无原文）": ("(no original line)", "(pas de texte d'origine)"),
    "复制": ("Copy", "Copier"),
    "已复制到剪贴板": ("Copied to clipboard", "Copié dans le presse-papiers"),
    "关闭": ("Close", "Fermer"),
    "选择模拟历史事件文件": ("Choose a history-event file", "Choisir un fichier d'événements"),
    "文本文件": ("Text file", "Fichier texte"),
    "所有文件": ("All files", "Tous les fichiers"),
    "CSV 文件": ("CSV file", "Fichier CSV"),
    "国家实体表": ("States table", "Tableau des États"),

    # ---------- 列名 ----------
    "实体全名": ("Full name", "Nom complet"),
    "基础国名": ("Base name", "Nom de base"),
    "序号": ("Ordinal", "Ordinal"),
    "政体": ("Regime", "Régime"),
    "起始年": ("Start year", "Année de début"),
    "终止年": ("End year", "Année de fin"),
    "国祚年": ("Years alive", "Années d'existence"),
    "断档次": ("Gaps", "Interruptions"),
    "断档年": ("Gap years", "Années d'interruption"),
    "最长断档": ("Longest gap", "Plus longue interruption"),
    "复国次": ("Restorations", "Restaurations"),
    "灭亡次": ("Destructions", "Destructions"),
    "被傀儡次": ("Times vassalized", "Vassalisations subies"),
    "傀儡他国次": ("Times it vassalized others", "Vassalisations imposées"),
    "同时傀儡最多": ("Peak simultaneous vassals", "Vassaux simultanés max"),
    "状态": ("Status", "Statut"),
    "末代灭亡者": ("Final destroyer", "Destructeur final"),
    "宗主国": ("Suzerain", "Suzerain"),
    "倒挂": ("Inversion", "Inversion"),
    "复国年": ("Year", "Année"),
    "月": ("Month", "Mois"),
    "日": ("Day", "Jour"),
    "实体": ("Entity", "Entité"),
    "前身灭亡年": ("Previous fall", "Chute précédente"),
    "方式": ("Mode", "Mode"),
    "推动者": ("Actor", "Acteur"),
    "年": ("Year", "Année"),
    "被灭国": ("Destroyed state", "État détruit"),
    "灭亡者": ("Destroyer", "Destructeur"),
    "事件类别": ("Event type", "Type d'événement"),
    "事件数": ("Count", "Nombre"),
    "占比": ("Share", "Part"),
    "示例": ("Example", "Exemple"),

    # ---------- 取值 ----------
    "存续至记载末": ("Alive at end", "Toujours existant"),
    "已灭亡": ("Destroyed", "Détruit"),
    "无": ("None", "Aucun"),
    "是": ("Yes", "Oui"),
    "否": ("No", "Non"),

    # ---------- 概览 ----------
    "文件：": ("File: ", "Fichier : "),
    "一、识别情况": ("1. Recognition", "1. Reconnaissance"),
    "总行数": ("Total lines", "Lignes totales"),
    "年份区块": ("Year blocks", "Blocs d'années"),
    "事件总数": ("Events", "Événements"),
    "已归类": ("Classified", "Classés"),
    "未识别": ("Unmatched", "Non reconnus"),
    "事件类别数": ("Event types", "Types d'événements"),
    "日志语言": ("Log language", "Langue du journal"),
    "二、国家实体": ("2. State entities", "2. Entités étatiques"),
    "实体总数": ("Entities", "Entités"),
    "基础国名数": ("Base names", "Noms de base"),
    "存续至末": ("Alive at end", "Toujours existants"),
    "至少灭亡一次": ("Destroyed (>=1)", "Détruits (>=1)"),
    "灭亡事件数": ("Destructions", "Destructions"),
    "复国事件数": ("Restorations", "Restaurations"),
    "傀儡关系数": ("Vassal relations", "Relations de vassalité"),
    "倒挂实体": ("Inverted ordinals", "Ordinals inversés"),
    "三、字段体检": ("3. Field checks", "3. Contrôles des champs"),
    "起止年/国祚异常": ("Inconsistent dates/duration", "Dates ou durées incohérentes"),
    "实体字段完整率": ("Field completeness", "Complétude des champs"),
    "四、用法": ("4. How to use", "4. Utilisation"),
    "五、国祚最长（累计在位年）": ("5. Longest-lived (cumulative years)",
                                  "5. Les plus durables (années cumulées)"),
    "六、傀儡他国最多": ("6. Most vassals created", "6. Plus de vassaux créés"),
    "说明": ("Note", "Remarque"),
    "同名不同政体视为不同实体；同名同政体但序号不同，也算不同实体。":
        ("Same name with a different regime counts as a separate entity; same name and regime "
         "with a different ordinal does too.",
         "Un même nom avec un régime différent compte comme une entité distincte ; même nom et "
         "même régime avec un ordinal différent aussi."),
    "国祚为累计在位年数（扣除断档），断档 = 灭亡年到下次复国年之差。":
        ("Years alive are cumulative (gaps excluded); a gap is the interval between a fall and "
         "the next restoration.",
         "Les années d'existence sont cumulées (interruptions exclues) ; une interruption va de "
         "la chute à la restauration suivante."),
    "· 切到「国家实体」页，输入国名筛选；双击任意行查看该国完整存亡年表。":
        ("· On the States tab, type a name to filter; double-click a row for the full timeline.",
         "· Onglet États : filtrez par nom ; double-cliquez pour la chronologie complète."),
    "· 「复国事件」「灭亡事件」「事件分类」页可点击表头排序。":
        ("· Click any column header on the other tabs to sort.",
         "· Cliquez sur un en-tête de colonne pour trier."),
    "· 右上「导出当前表 CSV」导出实体表，Excel 可直接打开。":
        ("· Use “Export table (CSV)” to save the state table for Excel.",
         "· « Exporter le tableau (CSV) » enregistre le tableau pour Excel."),

    # ---------- 详情窗 ----------
    "世代序号": ("Ordinal", "Ordinal"),
    "国祚年数": ("Years alive", "Années d'existence"),
    "断档情况": ("Gaps", "Interruptions"),
    "复国次数": ("Restorations", "Restaurations"),
    "灭亡次数": ("Destructions", "Destructions"),
    "被傀儡次数": ("Times vassalized", "Vassalisations subies"),
    "傀儡他国": ("Vassals created", "Vassaux créés"),
    "末代灭亡": ("Final destroyer", "Destructeur final"),
    "傀儡宗主": ("Suzerain", "Suzerain"),
    "倒挂标记": ("Ordinal inversion", "Inversion d'ordinal"),
    "年表（按时间）": ("Timeline (chronological)", "Chronologie"),
    "建国": ("Founded", "Fondation"),
    "复国": ("Restored", "Restauration"),
    "傀儡": ("Vassal", "Vassal"),
    "独立": ("Independent", "Indépendance"),
    "正式建国记载": ("recorded founding", "fondation enregistrée"),
    "最早事件记载": ("first event mention", "première mention"),
    "（该实体仅有战争/外交提及，无存亡事件记载）":
        ("(war/diplomacy mentions only — no state events recorded)",
         "(mentions de guerre/diplomatie uniquement — aucun événement d'État)"),
    "次，共 %d 年，最长一次 %d 年": ("times, %d years total, longest %d years",
                                    "fois, %d ans au total, max %d ans"),
    "次，最多同时 %d 个": ("times, peak %d at once", "fois, %d simultanément au maximum"),

    # ---------- 对话框 ----------
    "提示": ("Notice", "Information"),
    "请先选择有效的 txt 文件": ("Please choose a valid .txt file", "Veuillez choisir un fichier .txt valide"),
    "还没有可导出的数据": ("Nothing to export yet", "Rien à exporter pour l'instant"),
    "完成": ("Done", "Terminé"),
    "导出失败": ("Export failed", "Échec de l'export"),
    "没有可导出的行": ("No lines to export", "Aucune ligne à exporter"),
    "已导出 %d 行：\n%s": ("Exported %d rows:\n%s", "%d lignes exportées :\n%s"),
    "没有未识别行": ("No unmatched lines", "Aucune ligne non reconnue"),

    # ---------- 类别 ----------
    "复国·家族武装": ("Restoration · family arms", "Restauration · armes familiales"),
    "复国·独立战争": ("Restoration · war of independence", "Restauration · guerre d'indépendance"),
    "复国·正式宣告": ("Restoration · proclamation", "Restauration · proclamation"),
    "建国·家族夺权": ("Founding · family coup", "Fondation · coup familial"),
    "建国·叛乱推翻": ("Founding · revolt", "Fondation · révolte"),
    "建国·分离叛乱": ("Founding · secession", "Fondation · sécession"),
    "建国·排挤独立": ("Founding · pushed-out independence", "Fondation · indépendance forcée"),
    "建国·边境军阀": ("Founding · border warlord", "Fondation · seigneur de guerre"),
    "建国·正式成立": ("Founding · formal", "Fondation · officielle"),
    "灭亡": ("Destruction", "Destruction"),
    "傀儡化": ("Became a vassal", "Vassalisation"),
    "独立": ("Independence", "Indépendance"),
    "独立·势力成长": ("Independence · growing power", "Indépendance · montée en puissance"),
    "独立·宣布": ("Independence · declaration", "Indépendance · déclaration"),
    "独立·臣服中止": ("Independence · vassalage ended", "Indépendance · fin de vassalité"),
    "脱离傀儡": ("Left vassalage", "Sortie de vassalité"),
    "建国·趁机自立": ("Founding · seized the moment", "Fondation · saisit l'occasion"),
    "建国·起兵自立": ("Founding · rose in arms", "Fondation · soulèvement"),
    "建国·势力膨胀": ("Founding · swelling power", "Fondation · puissance croissante"),
    "建国·宣布自治": ("Founding · autonomy", "Fondation · autonomie"),
    "建国·家族叛乱": ("Founding · family rebellion", "Fondation · rébellion familiale"),
    "统治者更替": ("Ruler change", "Changement de dirigeant"),
    "镇压叛乱": ("Rebellion suppressed", "Rébellion réprimée"),
    "镇压叛军": ("Rebels crushed", "Rebelles écrasés"),
    "镇压改革派": ("Reformists suppressed", "Réformistes réprimés"),
    "镇压推翻": ("Coup suppressed", "Putsch réprimé"),
    "邦联解散": ("Union dissolved", "Union dissoute"),
    "结成联盟": ("Alliance formed", "Alliance conclue"),
    "宣战": ("Declaration of war", "Déclaration de guerre"),
    "停战": ("Armistice", "Armistice"),
    "战役": ("Campaign", "Campagne"),
    "城市沦陷": ("City fell", "Ville tombée"),
    "城镇占领": ("City occupied", "Ville occupée"),
    "选举": ("Election", "Élection"),
    "教宗选举": ("Pontiff elected", "Élection du pontife"),
    "建国·改革战争": ("Founding · reform war", "Fondation · guerre de réforme"),
    "建国·改革战争·联盟": ("Founding · reform war (coalition)", "Fondation · guerre de réforme (coalition)"),
    "建国·改革战争·联合": ("Founding · reform war (united)", "Fondation · guerre de réforme (unie)"),
    "建国·举兵自立": ("Founding · armed secession", "Fondation · sécession armée"),
    "建国·异教独立": ("Founding · heretic independence", "Fondation · indépendance hérétique"),
    "政权颠覆·腐败": ("Regime toppled · corruption", "Régime renversé · corruption"),
    "加入联盟": ("Joined a union", "Adhésion à une union"),
    "反抗宣言": ("Defiance declared", "Déclaration de défiance"),
    "领导人就任": ("Leader takes office", "Prise de fonction"),
    "王位继承": ("Succession", "Succession"),
    "首任统治者": ("First ruler", "Premier dirigeant"),
    "酋长就任": ("Chief takes office", "Investiture du chef"),
    "改革成功": ("Reform succeeded", "Réforme réussie"),
    "改革失败": ("Reform failed", "Réforme échouée"),
    "领土重分配": ("Territory redistributed", "Redistribution territoriale"),
    "领土重分配·省份": ("Territory redistributed (provinces)", "Redistribution (provinces)"),
    "家族失地": ("Family lost lands", "Famille dépossédée"),
    "家族复地": ("Family lands restored", "Terres familiales restituées"),
    "家族清洗": ("Family purged", "Famille purgée"),
    "家族流亡": ("Family exiled", "Famille exilée"),
    "家族投降": ("Family submitted", "Famille soumise"),
    "家族崛起": ("Family rises", "Ascension familiale"),
    "家族野心": ("Family ambition", "Ambition familiale"),
    "贡金": ("Tribute", "Tribut"),
    "贵族推翻": ("Noble overthrew the ruler", "Noble renverse le pouvoir"),
    "家族推翻统治": ("Family overthrew the regime", "Famille renverse le régime"),
    "出生": ("Birth", "Naissance"),
    "逝世": ("Death", "Décès"),
    "逝世·国名": ("Death (state context)", "Décès (contexte d'État)"),
    "结婚": ("Marriage", "Mariage"),
    "城镇叛乱": ("Town revolt", "Révolte urbaine"),

    # ---------- 声明 / 页脚 ----------
    "AI 翻译，如有不准请您反馈；如因翻译问题导致冒犯，绝非作者本意，提前向您致歉。":
        ("AI translation — please report any inaccuracy. Any offence caused by the translation "
         "is entirely unintended; our apologies in advance.",
         "Traduction par IA — merci de signaler toute inexactitude. Toute maladresse due à la "
         "traduction n'est en rien intentionnelle ; toutes nos excuses par avance."),
}


def get(lang, key):
    """取译文；中文或无译文时返回原文。"""
    if lang == "zh":
        return key
    pair = _TR.get(key)
    if not pair:
        return key
    return pair[0] if lang == "en" else pair[1]

