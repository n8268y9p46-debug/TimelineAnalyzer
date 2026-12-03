# -*- coding: utf-8 -*-
"""英语 / 法语日志的语言包：句式规则 + 国家名语法。

游戏在英法日志里把「句子」和「国名」都本地化了，
只有人名、家族名还是中文，所以这里不能复用中文词表，
必须用本地化的政体词（Empire / Kingdom / République …）做锚点。
"""
import re

# ---------------------------------------------------------------- 英语
EN_ORD = {
    "First": 1, "Second": 2, "Third": 3, "Fourth": 4, "Fifth": 5,
    "Sixth": 6, "Seventh": 7, "Eighth": 8, "Ninth": 9, "Tenth": 10,
    "Eleventh": 11, "Twelfth": 12, "Thirteenth": 13, "Fourteenth": 14,
    "Fifteenth": 15, "Sixteenth": 16, "Seventeenth": 17, "Eighteenth": 18,
    "Nineteenth": 19, "Twentieth": 20, "Twenty-First": 21, "Twenty-Second": 22,
    "Twenty-Third": 23, "Twenty-Fourth": 24, "Twenty-Fifth": 25,
    "Twenty-Sixth": 26, "Twenty-Seventh": 27, "Twenty-Eighth": 28,
    "Twenty-Ninth": 29, "Thirtieth": 30, "Thirty-First": 31,
    "Thirty-Second": 32, "Thirty-Third": 33,
}
_EN_ORD_NUM = r"\d{1,3}(?:st|nd|rd|th)"
_EN_ORD_RE = ("(?:" + "|".join(sorted(EN_ORD, key=len, reverse=True))
               + "|" + _EN_ORD_NUM + ")")
POL_EN = (r"(?:Grand Duchy|Tribal Alliance|Duchy|Empire|Kingdom|Federation|"
          r"Republic|Theocracy|Alliance|Union|Khanate|Caliphate|Commonwealth)")
_NAME_EN = r"[A-ZÀ-Þ][\w'’\-]*(?:\s+(?:of\s+the\s+|the\s+)?[A-ZÀ-Þ][\w'’\-]*){0,3}"
ENT_EN = r"(?:(?:" + _EN_ORD_RE + r")\s+)?" + POL_EN + r"\s+of\s+" + _NAME_EN
BASE_EN = _NAME_EN
PERSON = (r"(?:[\w\u00C0-\u024F\u0400-\u04FF·'’\-]{1,16}(?:\s[\w\u00C0-\u024F\u0400-\u04FF·'’\-]{1,16})?"
          r"|Leader\d+|Candidate\d+|Unknown)")
FAMZ = r"[\u4e00-\u9fff·]{2,9}"


def parse_ent_en(name):
    name = re.sub(r"['’]s$", "", name)
    m = re.match(r"^(?:(?:" + _EN_ORD_RE + r")\s+)?(" + POL_EN + r")\s+of\s+(.+)$", name)
    if m:
        om = re.match(r"^(" + _EN_ORD_RE + r")\s+", name)
        ordcn = om.group(1) if om else ""
        if not ordcn:
            ordv = None
        elif ordcn in EN_ORD:
            ordv = EN_ORD[ordcn]
        else:
            mm = re.match(r"(\d+)", ordcn)
            ordv = int(mm.group(1)) if mm else None
        return m.group(2), ordv, ordcn, m.group(1)
    m2 = re.match(r"^(" + POL_EN + r")\s+of\s+(.+)$", name)
    if m2:
        return m2.group(2), None, "", m2.group(1)
    return name, None, "", ""


EN_RULES = []


def _en(cat, kw, pat):
    EN_RULES.append((kw, cat, re.compile(pat)))


E = "(" + ENT_EN + ")"
B = "(" + BASE_EN + ")"
P = "(" + PERSON + ")"
F = "(" + FAMZ + ")"

_en("攻占", "Conquered ", r"^Conquered (.+)$")
_en("城镇占领", "was conquered by", r"^(.+?) was conquered by " + E + r"$")
_en("战役", "launched an attack", r"^" + E + r" launched an attack on (.+?) with (\d+) armies$")
_en("结婚", " family marries ", r"^" + P + r" of " + F + r" family marries " + P + r" of " + F + r" family \((patrilineal|matrilineal)\)$")
_en("出生", " is born", r"^" + P + r" is born$")
_en("领土重分配", "territory redistribution: ", r"^" + E + r" conducted territory redistribution: House " + F + r" had highest merit, House " + F + r" had lowest merit$")
_en("领土重分配·省份", "territory redistribution involving", r"^" + E + r" conducted territory redistribution involving (\d+) provinces?$")
_en("贡金", "paid tribute", r"^" + E + r" paid tribute of (\d+) to " + E + r"$")
_en("家族流亡", "was exiled to", r"^House " + F + r" was exiled to " + B + r" after defeat by " + B + r"$")
_en("家族失地", "is dispossessed", r"^House " + F + r" is dispossessed by " + B + r" and loses all lands$")
_en("家族复地", "historical territories", r"^House " + F + r" is allowed to restore (\d+) of (\d+) historical territories after conquest by " + B + r"$")
_en("逝世·国名", " dies", r"^" + E + r" " + P + r" dies$")
_en("选举", "Election held in", r"^Election held in " + E + r"、 " + P + r" wins with ([\d.,]+)% of votes \((\d+) candidates?\)$")
_en("家族投降", "swears fealty", r"^House " + F + r" swears fealty to " + B + r" after losing to " + B + r"\. Influence reduced by (\d+)%$")
_en("灭亡", "was destroyed by", r"^" + E + r" was destroyed by " + E + r"$")
_en("宣战", "declared war on", r"^" + E + r" declared war on " + E + r" for (.+?), goal: (.+?)(?: \(.+\))?$")
_en("攻陷首都", "the capital of", r"^" + E + r" captured (.+?), the capital of " + E + r", forcing the court to relocate$")
_en("领导人就任", "elected as leader of", r"^" + P + r" elected as leader of " + E + r"、 predecessor " + P + r" steps down$")
_en("结成联盟", "formed an alliance", r"^" + E + r" formed an alliance with " + E + r"$")
_en("邦联解散", "alliance disbanded", r"^([\u4e00-\u9fff·]+-[\u4e00-\u9fff·]*联盟) alliance disbanded by " + E + r"$")
_en("首任统治者", "becomes the first ruler", r"^" + P + r" becomes the first ruler of " + E + r"$")
_en("家族清洗", "is completely purged", r"^House " + F + r" is completely purged by " + B + r" with all (\d+) members executed$")
_en("城镇叛乱", "rebellion occurred in", r"^A rebellion occurred in (.+)$")
_en("家族崛起", "rose to prominence", r"^House " + F + r" rose to prominence$")
_en("傀儡化", "became a puppet state", r"^" + E + r" became a puppet state of " + E + r"$")
_en("建国·正式成立", "was founded on", r"^" + E + r" was founded on AD (\d+)-(\d+)-(\d+)$")
_en("复国·正式宣告", "was reestablished on", r"^" + E + r" was reestablished on AD (\d+)-(\d+)-(\d+)$")
_en("王位继承", "ascends to", r"^" + P + r" ascends to (?:the )?(?:imperial )?throne of " + E + r"、 former (?:Emperor|King|Chief|Ruler) " + P + r" deceased$")
_en("统治者更替", " of ", r"^" + P + r" (?:becomes|chosen as) .+? of " + E + r"、 former .+? " + P + r" deceased$")
_en("复国·家族武装", "successfully restored", r"^House " + F + r" successfully restored " + E + r", reclaiming (\d+) provinces$")
_en("停战", "ceased fire", r"^" + E + r" and " + E + r" ceased fire, (.+?), lasted (.+)$")
_en("吞并", "crushed and annexed", r"^" + E + r" crushed and annexed " + E + r", (.+?), lasted (.+)$")
_en("战争结局", "lasted", r"^" + E + r" (defeated|repelled) " + E + r", (.+?), lasted (.+)$")
_en("内战", "civil war erupted", r"^The fall of the capital shook " + E + r"(?:'s)? rule; House " + F + r" rose in revolt and civil war erupted$")
_en("建国·排挤独立", "seeks independence", r"^(?:[A-Za-z\u00C0-\u00FF]+\s+)*" + F + r" family seeks independence due to cultural oppression\s*(?:Rebels established |Established )?(" + ENT_EN + r")$")
_en("建国·分离叛乱", "Separatist rebellion", r"^Separatist rebellion erupts in " + E + r"，(?:[A-Za-z\u00C0-\u00FF]+\s+)*" + F + r".*?(?:Rebels established )?(" + ENT_EN + r")$")
_en("建国·叛乱推翻", "war erupts in", r"^(?:Overthrow war|War) erupts in " + E + r"，(?:Puissante |Powerful )?(?:[A-Za-z\u00C0-\u00FF]+\s+)*" + F + r" family (?:rises against oppression by|refuses to remain subordinate).*?(?:Rebels established )?(" + ENT_EN + r")$")
_en("建国·改革战争·联盟", "and allies unite", r"^Reform war erupts in " + E + r"，(?:[A-Za-z\u00C0-\u00FF]+\s+)*" + F + r" and allies unite against corrupt .+? regime(?:Rebels established )?(" + ENT_EN + r")$")
_en("建国·改革战争·联合", "coalition of", r"^Reform war erupts in " + E + r"，(?:[A-Za-z\u00C0-\u00FF]+\s+)*" + F + r" leads coalition of \d+ families to overthrow regime(?:Rebels established )?(" + ENT_EN + r")$")
_en("建国·改革战争", "Reform war erupts", r"^Reform war erupts in " + E + r"，(?:[A-Za-z\u00C0-\u00FF]+\s+)*" + F + r" family demands radical political reform(?:Rebels established )?(" + ENT_EN + r")$")
_en("建国·继承内战", "Succession war", r"^Succession war erupts in " + E + r"，(?:[A-Za-z\u00C0-\u00FF]+\s+)*" + F + r" family branch disputes succession rights(?:Rebels established )?(" + ENT_EN + r")$")
_en("建国·趁机自立", "exploits chaos", r"^(?:[A-Za-z\u00C0-\u00FF]+\s+)*" + F + r" family exploits chaos in " + E + r" to rebel(?:Established )?(" + ENT_EN + r")$")
_en("建国·趁机自立", "seizes the moment", r"^(?:[A-Za-z\u00C0-\u00FF]+\s+)*" + F + r" family seizes the moment to declare independence(?:Established )?(" + ENT_EN + r")$")
_en("建国·宣布自治", "declares autonomy", r"^(?:Distant |[A-Za-z\u00C0-\u00FF]+\s+)*" + F + r" family declares autonomy(?:Established )?(" + ENT_EN + r")$")
_en("建国·边境军阀", "Border warlord", r"^Border warlord (?:[A-Za-z\u00C0-\u00FF]+\s+)*" + F + r" family with \d+ provinces defies central authority(?:Established )?(" + ENT_EN + r")$")
_en("建国·异教独立", "religious persecution", r"^" + F + r" family rebels against " + E + r"'s religious persecution(?:Established )?(" + ENT_EN + r")$")
_en("改革成功", "successfully reformed", r"^" + P + r" successfully reformed " + E + r"! (.+?) level decreased from (.+?) to (.+)$")
_en("改革失败", "attempted to reform", r"^" + P + r" attempted to reform " + E + r" but failed\. (.+?) level worsened from (.+?) to (.+)$")
_en("复国·独立战争", "through independence war", r"^House " + F + r" restored " + E + r" through independence war$")
_en("建国·异教独立", "family rises against", r"^(?:[A-Z][\w'’-]*\s+)*" + F + r" family rises against (.+?)'s oppression\s*(?:Established )?(" + ENT_EN + r")$")
_en("建国·家族叛乱", "family rebellion", r"^(?:[A-Z][\w'’-]*\s+)*" + F + r" family rebellion\s*(?:Established )?(" + ENT_EN + r")$")
_en("建国·拒绝臣服", "refuses to serve weak", r"^(?:Powerful |Ambitious |Puissante |Ambitieuse )?" + F + r" family refuses to serve (?:the )?weak (.+?)\s*(?:Established )?(" + ENT_EN + r")$")
_en("建国·图谋颠覆", "seeks to overthrow", r"^(?:Powerful |Ambitious |Puissante |Ambitieuse )?" + F + r" family controlling \d+ provinces seeks to overthrow\s*(?:Established )?(" + ENT_EN + r")$")
_en("统治者更替", "becomes ruler of", r"^" + P + r" becomes ruler of " + E + r" as previous leader " + P + r" steps down$")
_en("内战", "rose in revolt", r"^The fall of the capital shook " + E + r"(?:'s)? rule; House (?:\?|" + F + r") rose in revolt and civil war erupted$")
_en("加入联盟", "joined the", r"^" + E + r" joined the (.+)$")

# ---------------------------------------------------------------- 法语
POL_FR = (r"(?:Grand-Duché|Alliance Tribale|Duché|Empire|Royaume|Fédération|"
          r"République|Théocratie|Alliance|Union|Khanat|Califat|Commonwealth)")
_NAME_FR = r"[A-ZÀ-Þ][\w'’\-]*(?:\s+[A-ZÀ-Þ][\w'’\-]*){0,3}"
_ORD_FR = r"\d{1,2}(?:er|e|ème)"
ENT_FR = r"(?:" + _ORD_FR + r"\s+)?" + POL_FR + r"\s+d[eu]\s+" + _NAME_FR
BASE_FR = _NAME_FR


def parse_ent_fr(name):
    m = re.match(r"^(" + _ORD_FR + r")\s+(" + POL_FR + r")\s+d[eu]\s+(.+)$", name)
    if m:
        num = re.match(r"^(\d+)", m.group(1))
        return m.group(3), (int(num.group(1)) if num else None), m.group(1), m.group(2)
    m2 = re.match(r"^(" + POL_FR + r")\s+d[eu]\s+(.+)$", name)
    if m2:
        return m2.group(2), None, "", m2.group(1)
    return name, None, "", ""


FR_RULES = []


def _fr(cat, kw, pat):
    FR_RULES.append((kw, cat, re.compile(pat)))


EF = "(" + ENT_FR + ")"
BF = "(" + BASE_FR + ")"
PF = "(" + PERSON + ")"
FF = "(" + FAMZ + ")"

_fr("攻占", "A conquis", r"^A conquis (.+)$")
_fr("城镇占领", "a été conquis par", r"^(.+?) a été conquis par " + EF + r"$")
_fr("战役", "a lancé une attaque", r"^" + EF + r" a lancé une attaque sur (.+?) avec (\d+) armées$")
_fr("结婚", "épouse", r"^" + PF + r" de la famille " + FF + r" épouse " + PF + r" de la famille " + FF + r" \((patrilinéaire|matrilinéaire)\)$")
_fr("出生", "naît", r"^" + PF + r" naît$")
_fr("领土重分配", "redistribution territoriale: ", r"^" + EF + r" a effectué une redistribution territoriale: Maison " + FF + r" avait le mérite le plus élevé, Maison " + FF + r" avait le mérite le plus bas$")
_fr("领土重分配·省份", "redistribution territoriale impliquant", r"^" + EF + r" a effectué une redistribution territoriale impliquant (\d+) provinces?$")
_fr("贡金", "a payé un tribut", r"^" + EF + r" a payé un tribut de (\d+) à " + EF + r"$")
_fr("家族流亡", "a été exilée vers", r"^(?:La )?Maison " + FF + r" a été exilée vers " + BF + r" après la défaite par " + BF + r"$")
_fr("家族失地", "est dépossédée", r"^(?:La )?Maison " + FF + r" est dépossédée par " + BF + r" et perd toutes ses terres$")
_fr("家族复地", "territoires historiques", r"^(?:La )?Maison " + FF + r" est autorisée à restaurer (\d+) sur (\d+) territoires historiques après la conquête par " + BF + r"$")
_fr("逝世·国名", "meurt", r"^" + EF + r" " + PF + r" meurt$")
_fr("选举", "Élection à", r"^Élection à " + EF + r"、 " + PF + r" gagne avec ([\d.,]+)% des voix \((\d+) candidats?\)$")
_fr("家族投降", "prête allégeance", r"^(?:La )?Maison " + FF + r" prête allégeance à " + BF + r" après avoir perdu contre " + BF + r"\. Influence réduite de (\d+)%$")
_fr("灭亡", "a été détruit par", r"^" + EF + r" a été détruit par " + EF + r"$")
_fr("宣战", "a déclaré la guerre", r"^" + EF + r" a déclaré la guerre à " + EF + r" pour (.+?), objectif : (.+?)(?: \(.+\))?$")
_fr("攻陷首都", "la capitale de", r"^" + EF + r" a pris (.+?), la capitale de " + EF + r", forçant la cour à se déplacer$")
_fr("领导人就任", "élu dirigeant", r"^" + PF + r" élu dirigeant de " + EF + r"、 prédécesseur " + PF + r" démissionne$")
_fr("结成联盟", "a formé une alliance", r"^" + EF + r" a formé une alliance avec " + EF + r"$")
_fr("邦联解散", "alliance dissoute", r"^([\u4e00-\u9fff·]+-[\u4e00-\u9fff·]*联盟) alliance dissoute par " + EF + r"$")
_fr("首任统治者", "premier dirigeant", r"^" + PF + r" devient le premier dirigeant de " + EF + r"$")
_fr("家族清洗", "est complètement purgée", r"^(?:La )?Maison " + FF + r" est complètement purgée par " + BF + r" avec tous les (\d+) membres exécutés$")
_fr("城镇叛乱", "rébellion s'est produite", r"^Une rébellion s'est produite dans (.+)$")
_fr("家族崛起", "a pris le pouvoir", r"^(?:La )?Maison " + FF + r" a pris le pouvoir$")
_fr("傀儡化", "état fantoche", r"^" + EF + r" est devenu un état fantoche de " + EF + r"$")
_fr("建国·正式成立", "a été fondé", r"^" + EF + r" a été fondé le apr\. J\.-C\. (\d+)-(\d+)-(\d+)$")
_fr("复国·正式宣告", "a été rétabli", r"^" + EF + r" a été rétabli le apr\. J\.-C\. (\d+)-(\d+)-(\d+)$")
_fr("王位继承", "monte sur le trône", r"^" + PF + r" monte sur le trône (?:impérial )?de " + EF + r"、 ancien (?:Empereur|Roi|Chef|Dirigeant) " + PF + r" décédé$")
_fr("统治者更替", " de ", r"^" + PF + r" (?:devient|choisi comme) .+? de " + EF + r"、 ancien .+? " + PF + r" décédé$")
_fr("复国·家族武装", "a restauré avec succès", r"^(?:La )?Maison " + FF + r" a restauré avec succès " + EF + r", récupérant (\d+) provinces$")
_fr("停战", "ont cessé la guerre", r"^" + EF + r" et " + EF + r" ont cessé la guerre, (.+?), a duré (.+)$")
_fr("吞并", "a écrasé et annexé", r"^" + EF + r" a écrasé et annexé " + EF + r", (.+?), a duré (.+)$")
_fr("战争结局", "a duré", r"^" + EF + r" (a vaincu|a repoussé) " + EF + r", (.+?), a duré (.+)$")
_fr("内战", "guerre civile a éclaté", r"^La chute de la capitale a ébranlé le pouvoir de " + EF + r" ; la maison " + FF + r" s'est soulevée et la guerre civile a éclaté$")
_fr("建国·排挤独立", "cherche indépendance", r"^(?:Famille )?(?:[A-Za-z\u00C0-\u00FF]+\s+)*" + FF + r" cherche indépendance suite à oppression culturelle(?:A établi )?(" + ENT_FR + r")$")
_fr("建国·分离叛乱", "Rébellion séparatiste", r"^Rébellion séparatiste éclate en " + EF + r"，(?:[A-Za-z\u00C0-\u00FF]+\s+)*" + FF + r".*?(?:Rebelles ont établi )?(" + ENT_FR + r")$")
_fr("建国·叛乱推翻", "renversement éclate en", r"^Guerre de renversement éclate en " + EF + r"，(?:Puissante famille |Famille )?(?:[A-Za-z\u00C0-\u00FF]+\s+)*" + FF + r".*?(?:Rebelles ont établi )?(" + ENT_FR + r")$")
_fr("建国·改革战争·联盟", "et alliés s'unissent", r"^Guerre de réforme éclate en " + EF + r"，(?:[A-Za-z\u00C0-\u00FF]+\s+)*" + FF + r" et alliés s'unissent contre régime corrompu de .*?(?:Rebelles ont établi )?(" + ENT_FR + r")$")
_fr("建国·改革战争·联合", "mène coalition", r"^Guerre de réforme éclate en " + EF + r"，(?:[A-Za-z\u00C0-\u00FF]+\s+)*" + FF + r" mène coalition de \d+ familles pour renverser régime(?:Rebelles ont établi )?(" + ENT_FR + r")$")
_fr("建国·改革战争", "réforme éclate en", r"^Guerre de réforme éclate en " + EF + r"，(?:Famille )?(?:[A-Za-z\u00C0-\u00FF]+\s+)*" + FF + r" exige réforme politique radicale(?:Rebelles ont établi )?(" + ENT_FR + r")$")
_fr("建国·继承内战", "succession éclate en", r"^Guerre de succession éclate en " + EF + r"，Branche de la famille " + FF + r".*?(?:Rebelles ont établi )?(" + ENT_FR + r")$")
_fr("建国·趁机自立", "exploite le chaos", r"^Famille " + FF + r" exploite le chaos en " + EF + r" pour se rebeller(?:A établi )?(" + ENT_FR + r")$")
_fr("建国·趁机自立", "saisit le moment", r"^Famille " + FF + r" saisit le moment pour déclarer indépendance(?:A établi )?(" + ENT_FR + r")$")
_fr("建国·宣布自治", "déclare autonomie", r"^Famille " + FF + r" éloignée déclare autonomie(?:A établi )?(" + ENT_FR + r")$")
_fr("建国·边境军阀", "Seigneur de guerre", r"^Seigneur de guerre frontalier famille " + FF + r" avec \d+ provinces défie autorité centrale(?:A établi )?(" + ENT_FR + r")$")
_fr("建国·异教独立", "persécution religieuse", r"^Famille " + FF + r" se rebelle contre persécution religieuse de " + EF + r"A établi (" + ENT_FR + r")$")
_fr("改革成功", "a réformé avec succès", r"^" + PF + r" a réformé avec succès " + EF + r"! (.+?) est passé de (.+?) à (.+)$")
_fr("改革失败", "a tenté de réformer", r"^" + PF + r" a tenté de réformer " + EF + r" mais a échoué\. (.+?) s'est aggravé de (.+?) à (.+)$")
_fr("复国·独立战争", "guerre d'indépendance", r"^(?:La )?Maison " + FF + r" a restauré " + EF + r" par guerre d'indépendance$")
_fr("建国·异教独立", "se soulève contre oppression", r"^Famille " + FF + r" se soulève contre oppression de (.+?)A? établi (" + ENT_FR + r")$")
_fr("建国·家族叛乱", "Rébellion de la famille", r"^Rébellion de la famille " + FF + r"A? établi (" + ENT_FR + r")$")
_fr("建国·拒绝臣服", "refuse de servir", r"^(?:Puissante |Ambitieuse )?famille " + FF + r" refuse de servir (?:le )?faible (.+?)A? établi (" + ENT_FR + r")$")
_fr("建国·图谋颠覆", "cherche à renverser", r"^(?:Puissante |Ambitieuse )?famille " + FF + r" contrôlant \d+ provinces cherche à renverserA? établi (" + ENT_FR + r")$")
_fr("统治者更替", "devient dirigeant", r"^" + PF + r" devient dirigeant de " + EF + r" après le départ de " + PF + r"$")
_fr("内战", "s'est soulevée", r"^La chute de la capitale a ébranlé le pouvoir de " + EF + r" ; la maison (?:\?|" + FF + r") s'est soulevée et la guerre civile a éclaté$")
_fr("加入联盟", "a rejoint", r"^" + EF + r" a rejoint l'(.+)$")

PACKS = {
    "en": dict(rules=EN_RULES, parse=parse_ent_en, name="en"),
    "fr": dict(rules=FR_RULES, parse=parse_ent_fr, name="fr"),
}
