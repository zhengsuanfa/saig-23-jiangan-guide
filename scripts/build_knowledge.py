"""Build backend/data/knowledge.json from hand-curated, source-anchored records.

Rules enforced here (and re-checked by tests and scripts/verify_sources.py):
* every fact cites >= 1 evidence item; every evidence item is a short verbatim excerpt of a public page
  (table row or sentence) with a locator; nothing is paraphrased into the excerpt;
* the fact value must literally occur in at least one of its evidence excerpts;
* Chinese and English statements share one fact id (translation keeps the id);
* the directory "时代" column is stored as its own attribute and never as a completion year.

Run:  backend/.venv/bin/python scripts/build_knowledge.py
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "backend" / "data" / "knowledge.json"
SUPPLEMENT = ROOT / "backend" / "data" / "supplement.json"
# visitor basics (completion, designer, use, style, names...), researched and re-verified 2026-12-19
SUPPLEMENT_VISITOR = ROOT / "backend" / "data" / "supplement-visitor.json"

LIST_URL = "https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml"
BAGONG_URL = "https://www.wuhan.gov.cn/sy/whyw/202205/t20220525_1976737.shtml"

SOURCES = [
    {
        "id": "S-JA-LIST",
        "title": "江岸区文物保护单位名录",
        "title_en": "List of Protected Cultural Heritage Sites in Jiang'an District",
        "org": "江岸区文化和旅游局",
        "platform": "江岸区人民政府门户网站",
        "url": LIST_URL,
        "published_at": "2025-10-31",
        "published_note": "页面显示发布时间 2025-10-31 09:35；URL 路径含 t20231215（首次发布日期以页面为准）",
        "kind": "heritage_list",
        "reuse_note": "仅保存名录单行表格短摘与定位，不转存全文。",
    },
    {
        "id": "S-WH-BAGONG",
        "title": "巴公房子复活记",
        "title_en": "Bagong House Comes Back to Life (Changjiang Daily, republished by Wuhan Municipal Government portal)",
        "org": "长江日报",
        "platform": "武汉市人民政府门户网站",
        "url": BAGONG_URL,
        "published_at": "2022-05-25",
        "published_note": "页面显示发布日期 2022-05-25 09:38，来源：长江日报",
        "kind": "government_portal_news",
        "reuse_note": "仅保存必要短摘（单句）与段落定位；报道图片不入库。",
    },
]

# ---- 江岸区文物保护单位名录: rows exactly as displayed (序号 | 名称 | 时代 | 级别 | 公布时间 | 地点) ----
# entry "5" is a grouped row (近代建筑群) whose sub-rows carry no 序号 cell.
LIST_ROWS = {
    "bagong":    {"no": "42", "name": "巴公房子", "era": "1910", "level": "省级", "listed": "2021年", "addr": "鄱阳街、洞庭街、兰陵路三街交汇围合之处"},
    "deming":    {"no": "18", "name": "德明饭店", "era": "1914年", "level": "省级", "listed": "2003年", "addr": "胜利街245号"},
    "jingming":  {"no": "5", "name": "汉口景明大楼（近代建筑群）", "era": "1917年", "level": "国家级", "listed": "2019年", "addr": "鄱阳街43号", "group": True},
    "xintai":    {"no": "5", "name": "汉口新泰大楼（近代建筑群）", "era": "1874年", "level": "国家级", "listed": "2019年", "addr": "沿江大道150号", "group": True},
    "zanyu":     {"no": "24", "name": "汉口赞育药房", "era": "1913年", "level": "省级", "listed": "2008年", "addr": "洞庭街105号"},
    "telephone": {"no": "26", "name": "汉口电话局旧址", "era": "1915年", "level": "省级", "listed": "2008年", "addr": "合作路51号"},
    "citibank":  {"no": "5", "name": "汉口花旗银行大楼（近代建筑群）", "era": "1921年", "level": "国家级", "listed": "2019年", "addr": "青岛路1号（沿江大道142号）", "group": True},
    "hsbc":      {"no": "5", "name": "汉口汇丰银行旧址（近代建筑群）", "era": "清至民国", "level": "国家级", "listed": "2006年", "addr": "沿江大道143号", "group": True},
    "yokohama":  {"no": "5", "name": "横滨正金银行旧址（近代建筑群）", "era": "清至民国", "level": "国家级", "listed": "2006年", "addr": "沿江大道144号", "group": True},
    "catholic":  {"no": "20", "name": "汉口上海路天主堂", "era": "1876年", "level": "省级", "listed": "2008年", "addr": "上海路1号"},
}

ADDR_EN = {
    "鄱阳街、洞庭街、兰陵路三街交汇围合之处": "the block enclosed where Poyang Street, Dongting Street and Lanling Road meet",
    "胜利街245号": "No. 245 Shengli Street",
    "鄱阳街43号": "No. 43 Poyang Street",
    "沿江大道150号": "No. 150 Yanjiang Avenue",
    "洞庭街105号": "No. 105 Dongting Street",
    "合作路51号": "No. 51 Hezuo Road",
    "青岛路1号（沿江大道142号）": "No. 1 Qingdao Road (also No. 142 Yanjiang Avenue)",
    "沿江大道143号": "No. 143 Yanjiang Avenue",
    "沿江大道144号": "No. 144 Yanjiang Avenue",
    "上海路1号": "No. 1 Shanghai Road",
}
ERA_EN = {"清至民国": "Qing dynasty to Republic of China"}
LEVEL_EN = {"国家级": "national", "省级": "provincial", "市级": "municipal"}

BUILDINGS = [
    # id, seq, official Chinese name (as listed), English *search alias* (not an official translation), extra aliases
    ("bagong", 1, "巴公房子", "Bagong House", ["巴公房子", "巴公", "巴公楼", "大巴公", "小巴公"], ["bagong house", "bagong", "ba gong house", "ba gong", "ba-gong", "bagong fangzi", "ba gong fang zi", "bagongfangzi", "bagong mansion", "ba gong mansion", "bagong apartments", "bagong apartment", "bagong building", "panoff mansion", "panoff house", "panoff", "banov house", "banov mansion", "banoff house", "banoff", "panov house", "panov", "banov"]),
    ("deming", 2, "德明饭店", "Deming Hotel", ["德明饭店", "德明", "江汉饭店", "原德明饭店"], ["deming hotel", "deming", "de ming hotel", "deming fandian", "de ming fan dian", "jianghan hotel", "jiang han hotel", "jianghan fandian"]),
    ("jingming", 3, "汉口景明大楼", "Jingming Building", ["汉口景明大楼", "景明大楼", "景明洋行", "景明", "景明洋行大楼"], ["jingming building", "jingming", "jing ming building", "jingming house", "jingming dalou", "jing ming da lou"]),
    ("xintai", 4, "汉口新泰大楼", "Xintai Building", ["汉口新泰大楼", "新泰大楼", "俄商新泰大楼", "新泰洋行", "新泰", "新泰洋行大楼"], ["xintai building", "xintai", "xin tai building", "xintai dalou", "xin tai da lou"]),
    ("zanyu", 5, "汉口赞育药房", "Zanyu Pharmacy", ["汉口赞育药房", "赞育药房", "赞育", "药房", "赞育药房旧址"], ["zanyu pharmacy", "zanyu", "zan yu pharmacy", "pharmacy", "drugstore", "zanyu yaofang", "zan yu yao fang", "zanyu drugstore", "zanyu dispensary"]),
    ("telephone", 6, "汉口电话局旧址", "the former Hankou Telephone Bureau", ["汉口电话局旧址", "汉口电话局", "电话局旧址", "电话局", "电话局大楼", "汉口电话局大楼", "老电话局"], ["hankou telephone bureau", "telephone bureau", "telephone office", "telephone exchange", "hankou dianhuaju", "dianhuaju", "telephone building", "phone bureau", "telephone company", "old telephone office", "telephone office building"]),
    ("citibank", 7, "汉口花旗银行大楼", "the Citibank building in Hankou", ["汉口花旗银行大楼", "花旗银行大楼", "花旗银行", "花旗", "美国花旗银行", "花旗大楼", "花旗银行旧址"], ["citibank building", "citibank", "citi bank", "national city bank", "huaqi yinhang", "huaqi bank", "citibank hankou", "citi bank building"]),
    ("hsbc", 8, "汉口汇丰银行旧址", "the former HSBC building in Hankou", ["汉口汇丰银行旧址", "汇丰银行旧址", "汉口汇丰银行大楼", "汇丰银行大楼", "汇丰银行", "汇丰", "汇丰大楼", "英国汇丰银行"], ["hsbc building", "hsbc", "hongkong and shanghai bank", "hong kong and shanghai bank", "huifeng yinhang", "huifeng bank", "hsbc bank", "hongkong and shanghai banking corporation", "hong kong and shanghai banking corporation", "hongkong bank", "hsbc hankou", "hongkong shanghai banking", "hong kong shanghai banking", "hongkong shanghai bank"]),
    ("yokohama", 9, "横滨正金银行旧址", "the former Yokohama Specie Bank building", ["横滨正金银行旧址", "横滨正金银行", "横滨正金", "正金银行", "横滨银行", "日本横滨正金银行", "横滨正金银行大楼", "正金"], ["yokohama specie bank", "yokohama specie", "yokohama bank", "specie bank", "yokohama", "hengbin zhengjin yinhang", "hengbin bank", "zhengjin bank", "yokohama specie bank building"]),
    ("catholic", 10, "汉口上海路天主堂", "the Catholic church on Shanghai Road in Hankou", ["汉口上海路天主堂", "上海路天主堂", "上海路教堂", "天主堂", "天主教堂", "教堂", "上海路天主教堂", "汉口天主堂", "圣若瑟堂", "圣若瑟天主堂", "圣若瑟天主教堂", "圣约瑟堂", "汉口圣若瑟堂"], ["shanghai road catholic church", "catholic church on shanghai road", "shanghai road church", "catholic church", "church", "cathedral", "shanghai lu tianzhutang", "shanghai lu church", "shanghai lu catholic church", "hankou catholic church", "catholic cathedral", "st joseph cathedral", "st joseph church", "st joseph catholic church", "st josephs", "st joseph"]),
]

NAME_EN_SHORT = {
    "bagong": "Bagong House", "deming": "Deming Hotel", "jingming": "Jingming Building", "xintai": "Xintai Building",
    "zanyu": "Zanyu Pharmacy", "telephone": "the former Hankou Telephone Bureau", "citibank": "the Citibank building in Hankou",
    "hsbc": "the former HSBC building in Hankou", "yokohama": "the former Yokohama Specie Bank building",
    "catholic": "the Catholic church on Shanghai Road",
}


def cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


evidence: list = []
facts: list = []


def add_evidence(eid, source_id, locator, excerpt, kind="sentence", under=None):
    evidence.append({"id": eid, "source_id": source_id, "locator": locator, "excerpt": excerpt,
                     "match": kind, "under": under, "excerpt_sha256": sha(excerpt)})
    return eid


def add_fact(fid, building, attribute, value, zh, en, evidence_ids, questions=None, note=None, answer_type="text"):
    facts.append({"id": fid, "building_id": building, "attribute": attribute, "value": value,
                  "statement_zh": zh, "statement_en": en, "evidence_ids": evidence_ids,
                  "questions": questions or {}, "note": note, "answer_type": answer_type})


# ---- facts from the heritage list (every building) ----
for bid, seq, name_zh, alias_en, _zh, _en in BUILDINGS:
    r = LIST_ROWS[bid]
    cells = ([] if r.get("group") else [r["no"]]) + [r["name"], r["era"], r["level"], r["listed"], r["addr"]]
    loc = (f"名录表格 序号5“近代建筑群”分组内「{name_zh}」行" if r.get("group") else f"名录表格 序号{r['no']}「{name_zh}」行")
    eid = add_evidence(f"E-LIST-{bid}", "S-JA-LIST", loc, " | ".join(cells), kind="table_row")
    en_name = NAME_EN_SHORT[bid]
    addr_en = ADDR_EN[r["addr"]]
    add_fact(f"{bid}.address.list", bid, "address", r["addr"],
             f"江岸区文物保护单位名录“地点”栏记载，{name_zh}位于{r['addr']}。",
             f"The Jiang'an District heritage list gives the location of {en_name} as {addr_en} ({r['addr']}).",
             [eid], answer_type="address",
             questions={"zh": [f"{name_zh}在哪里？", f"{name_zh}的地址是什么？"], "en": [f"Where is {en_name}?", f"What is the address of {en_name}?"]})
    lv = r["level"]
    add_fact(f"{bid}.level.list", bid, "protection_level", lv,
             f"江岸区文物保护单位名录将{name_zh}列为{lv}文物保护单位。",
             f"The Jiang'an District heritage list classifies {en_name} as a {LEVEL_EN[lv]}-level protected heritage site ({lv}).",
             [eid], answer_type="level",
             questions={"zh": [f"{name_zh}是什么级别的文物保护单位？", f"{name_zh}是国保还是省保？"], "en": [f"What protection level does {en_name} have?", f"Is {en_name} a national or provincial heritage site?"]})
    yr = r["listed"]
    add_fact(f"{bid}.listed.list", bid, "listed_year", yr,
             f"名录“公布时间”栏记载{name_zh}的公布时间为{yr}。",
             f"In the heritage list, the announcement-year column (公布时间) for {en_name} reads {yr.rstrip('年')}.",
             [eid], answer_type="year",
             questions={"zh": [f"{name_zh}哪一年被公布为文物保护单位？"], "en": [f"When was {en_name} listed as a protected site?"]})
    era = r["era"]
    era_en = ERA_EN.get(era, era.rstrip("年"))
    add_fact(f"{bid}.era.list", bid, "era_column", era,
             f"名录“时代”栏对{name_zh}记为“{era}”；名录本身未说明这是否为建成年份。",
             f"The heritage list's period column (时代) for {en_name} reads “{era_en}”; the list itself does not say whether this is the year of completion.",
             [eid], answer_type="year",
             questions={"zh": [f"名录里{name_zh}的时代栏写的是什么？"], "en": [f"What period does the heritage list give for {en_name}?"]})
    if r.get("group"):
        add_fact(f"{bid}.cluster.list", bid, "cluster", "近代建筑群",
                 f"名录在{name_zh}的名称后注明“（近代建筑群）”，即列为近代建筑群的组成部分。",
                 f"In the heritage list, the name of {en_name} carries the note “(近代建筑群)”, marking it as part of the group of modern buildings.",
                 [eid], answer_type="text",
                 questions={"zh": [f"{name_zh}属于哪个建筑群？"], "en": [f"Is {en_name} part of a building group?"]})

# ---- 巴公房子复活记 (武汉市人民政府门户网站, 来源长江日报, 2022-05-25) ----
B = "S-WH-BAGONG"
e_bg1 = add_evidence("E-BG-HIST-1", B, "“巴公房子历史背景”第1段",
                     "巴公房子位于江岸区鄱阳街、洞庭街、兰陵路、黎黄陂路交会处，由俄国茶商“大巴公”J·K·巴诺夫和“小巴公”齐诺·巴诺夫兄弟共同建造，1901年始建，1910年建成。")
e_bg2 = add_evidence("E-BG-HIST-2", B, "“巴公房子历史背景”第2段",
                     "巴公房子属近代古典复兴式建筑，用红砖砌成，砖木结构共四层，廊檐、露台、曲栏、拱券和立柱各显精致，是当时汉口最大的高等公寓楼。")
e_bg2b = add_evidence("E-BG-HIST-2B", B, "“巴公房子历史背景”第2段",
                      "整个大楼外观立面严谨对称，颇具俄罗斯建筑风格。最特殊的是整栋大楼呈三角形，其尖阁三楼是一僧侣帽形的厅室，被称为“俄国缠头尖”。")
e_bg3 = add_evidence("E-BG-HIST-3", B, "“巴公房子历史背景”第3段",
                     "巴公房子1993年被公布为武汉市首批一级优秀历史建筑，2019年被国家文物局列入《中国世界文化遗产预备名单》，2021年被列入第八批湖北省文物保护单位。")
e_wall = add_evidence("E-BG-WALL", B, "正文“56万块砖”一节第1段",
                      "楼高四层的巴公房子，有三层是用清水红砖砌成的，被称为清水墙，这是巴公房子独特的建筑风格。")
e_brick = add_evidence("E-BG-BRICKS", B, "正文“56万块砖”一节第2段（项目现场负责人彭钊介绍）",
                       "巴公房子的清水墙面积约有8000平方米，按一平方米墙面70块红砖计算，大约有56万块红砖。")
e_thick = add_evidence("E-BG-THICK", B, "正文“56万块砖”一节（彭钊介绍）",
                       "一楼的砖墙最厚有70厘米，而四楼砖墙厚度只有24厘米。")
e_layout = add_evidence("E-BG-LAYOUT", B, "正文“437间房”一节第1段（建筑专业负责人张曦介绍）",
                        "巴公房子作为当年的高级公寓，建成之初，内部空间被设计成29套公寓、5套商铺及少数的单间。")
e_rooms = add_evidence("E-BG-ROOMS", B, "正文“437间房”一节第1段（张曦介绍）",
                       "整个巴公房子里面已被后来的住户隔出了437间房。")
e_parts = add_evidence("E-BG-PARTS", B, "正文“437间房”一节（彭钊介绍）",
                       "巴公房子由两座连体大型公寓组成，靠黎黄陂路的叫‘小巴公’，靠兰陵路的叫‘大巴公’")
e_reno = add_evidence("E-BG-RENO", B, "正文导语第1段",
                      "经过一年多的施工，在江岸区鄱阳街、洞庭街及兰陵路交会处，武汉人熟知的巴公房子，终于展现出百年前的主体和外观。")
e_plan = add_evidence("E-BG-PLAN", B, "正文导语第2段（项目设计总负责人肖伟介绍）",
                      "并最终将其改建为具有历史文化体验的高端酒店、万里茶道博物馆。")
e_hotel = add_evidence("E-BG-HOTEL", B, "正文“酒店内将建万里茶道博物馆”一节",
                       "我们计划将巴公房子打造成为融合茶道文化，具有历史体验感的高端酒店——巴公邸酒店。")

BG = "bagong"
add_fact("bagong.completion.wh", BG, "completion_year", "1910年建成",
         "巴公房子于1910年建成。", "Bagong House was completed in 1910.", [e_bg1], answer_type="year",
         questions={"zh": ["巴公房子什么时候建成的？", "巴公房子哪年竣工？"], "en": ["When was Bagong House completed?", "What year was Bagong House finished?"]})
add_fact("bagong.start.wh", BG, "start_year", "1901年始建",
         "巴公房子于1901年始建。", "Construction of Bagong House began in 1901.", [e_bg1], answer_type="year",
         questions={"zh": ["巴公房子哪年开始建造？"], "en": ["When did construction of Bagong House begin?"]})
add_fact("bagong.builder.wh", BG, "builder", "由俄国茶商“大巴公”J·K·巴诺夫和“小巴公”齐诺·巴诺夫兄弟共同建造",
         "长江日报《巴公房子复活记》（2022年，武汉市政府网转载）记载，巴公房子由俄国茶商“大巴公”J·K·巴诺夫和“小巴公”齐诺·巴诺夫兄弟共同建造。",
         "The Changjiang Daily report “Revival of Bagong House” (2022, reprinted on the Wuhan government website) states that Bagong House was built jointly by two brothers, Russian tea merchants whose names the article gives in Chinese as “大巴公” J·K·巴诺夫 (“Big Bagong”) and “小巴公” 齐诺·巴诺夫 (“Little Bagong”).",
         [e_bg1], answer_type="person",
         questions={"zh": ["巴公房子是谁建的？", "大巴公是谁？"], "en": ["Who built Bagong House?"]})
add_fact("bagong.location.wh", BG, "location_desc", "鄱阳街、洞庭街、兰陵路、黎黄陂路交会处",
         "《巴公房子复活记》记载，巴公房子位于江岸区鄱阳街、洞庭街、兰陵路、黎黄陂路交会处。",
         "The Wuhan government portal article places Bagong House where Poyang Street, Dongting Street, Lanling Road and Lihuangpi Road meet (鄱阳街、洞庭街、兰陵路、黎黄陂路交会处).",
         [e_bg1], answer_type="address")
add_fact("bagong.floors.wh", BG, "floors", "四层",
         "巴公房子共四层。", "Bagong House has four floors.", [e_bg2, e_wall], answer_type="count",
         questions={"zh": ["巴公房子有几层？", "这栋楼有几层？"], "en": ["How many storeys does Bagong House have?"]})
add_fact("bagong.structure.wh", BG, "structure", "用红砖砌成，砖木结构",
         "巴公房子用红砖砌成，为砖木结构。", "Bagong House is built of red brick, with a brick-and-timber structure.", [e_bg2], answer_type="text",
         questions={"zh": ["巴公房子是什么结构？", "外墙用的什么砖？"], "en": ["What is Bagong House made of?"]})
add_fact("bagong.wall.wh", BG, "structure", "有三层是用清水红砖砌成的",
         "四层楼中有三层用清水红砖砌成，被称为清水墙。",
         "Three of its four floors are built of exposed red brick, a wall type the article calls a “clear-water wall” (清水墙).",
         [e_wall], answer_type="text")
add_fact("bagong.style.wh", BG, "style", "近代古典复兴式建筑",
         "巴公房子属近代古典复兴式建筑，外观立面严谨对称，颇具俄罗斯建筑风格。",
         "Bagong House is described as a modern Classical Revival building with a strictly symmetrical façade and a distinctly Russian architectural flavour.",
         [e_bg2, e_bg2b], answer_type="text",
         questions={"zh": ["巴公房子是什么建筑风格？"], "en": ["What architectural style is Bagong House?"]})
add_fact("bagong.use.wh", BG, "original_use", "当时汉口最大的高等公寓楼",
         "巴公房子是当时汉口最大的高等公寓楼。", "At the time, Bagong House was the largest high-grade apartment building in Hankou.",
         [e_bg2], answer_type="text",
         questions={"zh": ["巴公房子原来是做什么用的？"], "en": ["What was Bagong House originally used for?"]})
add_fact("bagong.shape.wh", BG, "shape", "整栋大楼呈三角形",
         "整栋大楼呈三角形，尖阁三楼是一个僧侣帽形的厅室，被称为“俄国缠头尖”。",
         "The whole building is triangular in plan; the third-floor room in its pointed tower is shaped like a monk's cap and is called the “Russian turban spire” (俄国缠头尖).",
         [e_bg2b], answer_type="text",
         questions={"zh": ["巴公房子是什么形状？"], "en": ["What shape is Bagong House?"]})
add_fact("bagong.heritage.wh", BG, "heritage_titles", "1993年被公布为武汉市首批一级优秀历史建筑",
         "巴公房子1993年被公布为武汉市首批一级优秀历史建筑，2019年被国家文物局列入《中国世界文化遗产预备名单》，2021年被列入第八批湖北省文物保护单位。",
         "In 1993 Bagong House was named one of Wuhan's first group of Grade-One outstanding historic buildings; in 2019 the National Cultural Heritage Administration put it on China's World Cultural Heritage tentative list; and in 2021 it was included in the eighth batch of Hubei provincial protected heritage sites.",
         [e_bg3], answer_type="year",
         questions={"zh": ["巴公房子获得过哪些保护身份？"], "en": ["Is Bagong House on the World Heritage tentative list?"]})
add_fact("bagong.layout.wh", BG, "layout", "29套公寓、5套商铺及少数的单间",
         "据参与修缮的建筑专业负责人张曦介绍，巴公房子建成之初，内部空间被设计成29套公寓、5套商铺及少数的单间。",
         "According to Zhang Xi, the architect in charge on the restoration team, the interior was originally designed as 29 apartments, 5 shops and a few single rooms.",
         [e_layout], answer_type="count",
         questions={"zh": ["巴公房子原来有多少套公寓？"], "en": ["How many apartments did Bagong House originally have?"]})
add_fact("bagong.rooms.wh", BG, "layout", "437间房",
         "修缮团队进场时统计，巴公房子已被后来的住户隔出了437间房。",
         "When the restoration team arrived, later residents had partitioned the building into 437 rooms.",
         [e_rooms], answer_type="count")
add_fact("bagong.parts.wh", BG, "two_parts", "靠黎黄陂路的叫‘小巴公’，靠兰陵路的叫‘大巴公’",
         "据项目现场负责人彭钊介绍，巴公房子由两座连体大型公寓组成，靠黎黄陂路的叫“小巴公”，靠兰陵路的叫“大巴公”。",
         "According to on-site project manager Peng Zhao, Bagong House consists of two connected large apartment blocks: the one by Lihuangpi Road is called “Little Bagong” and the one by Lanling Road “Big Bagong”.",
         [e_parts], answer_type="text",
         questions={"zh": ["大巴公和小巴公是什么意思？"], "en": ["What are Big Bagong and Little Bagong?"]})
add_fact("bagong.bricks.wh", BG, "bricks", "大约有56万块红砖",
         "据彭钊介绍，巴公房子的清水墙面积约有8000平方米，按每平方米70块红砖计算，大约有56万块红砖。",
         "According to Peng Zhao, the exposed-brick walls cover about 8,000 square metres; at 70 bricks per square metre that is roughly 560,000 red bricks (56万块).",
         [e_brick], answer_type="count",
         questions={"zh": ["巴公房子用了多少块砖？"], "en": ["How many bricks are in Bagong House's walls?"]})
add_fact("bagong.thickness.wh", BG, "wall_thickness", "一楼的砖墙最厚有70厘米",
         "据彭钊介绍，巴公房子一楼的砖墙最厚有70厘米，而四楼砖墙厚度只有24厘米。",
         "According to Peng Zhao, the brick walls are up to 70 cm thick on the ground floor but only 24 cm on the fourth floor.",
         [e_thick], answer_type="count",
         questions={"zh": ["巴公房子的墙有多厚？"], "en": ["How thick are the walls of Bagong House?"]})
add_fact("bagong.renovation.wh", BG, "renovation", "经过一年多的施工",
         "2022年5月的报道称，经过一年多的施工，巴公房子终于展现出百年前的主体和外观。",
         "A May 2022 report said that after more than a year of work, Bagong House again showed its century-old main structure and appearance.",
         [e_reno], answer_type="text",
         questions={"zh": ["巴公房子修缮了吗？"], "en": ["Has Bagong House been restored?"]})
add_fact("bagong.plan.wh", BG, "current_use", "巴公邸酒店",
         "2022年5月的报道称，修缮后的巴公房子计划改建为高端酒店“巴公邸酒店”，并建设万里茶道博物馆。",
         "A May 2022 report said the restored building was planned to become a high-end hotel, the Bagongdi Hotel (巴公邸酒店), with a Tea Road museum (万里茶道博物馆).",
         [e_hotel, e_plan], answer_type="text",
         questions={"zh": ["巴公房子现在做什么用？"], "en": ["What is Bagong House used for now?"]})

# ---- supplementary, individually re-verified facts for the other buildings (see supplement.json) ----
supp_sources, supp = [], {"sources": [], "evidence": [], "facts": []}
for _path in (SUPPLEMENT, SUPPLEMENT_VISITOR):
    if not _path.exists():
        continue
    supp = json.loads(_path.read_text(encoding="utf-8"))
    SOURCES.extend(supp.get("sources", []))
    for e in supp.get("evidence", []):
        add_evidence(e["id"], e["source_id"], e["locator"], e["excerpt"], e.get("match", "sentence"), e.get("under"))
    for f in supp.get("facts", []):
        add_fact(f["id"], f["building_id"], f["attribute"], f["value"], f["statement_zh"], f["statement_en"],
                 f["evidence_ids"], f.get("questions"), f.get("note"), f.get("answer_type", "text"))
    for fid, extra in supp.get("extra_evidence_for", {}).items():
        for f in facts:
            if f["id"] == fid:
                f["evidence_ids"] += [e for e in extra if e not in f["evidence_ids"]]

# ---- narration scripts: guide sentences carry no historical claim; every other segment is a fact id ----
NARRATION_ORDER = {
    "bagong": ["bagong.location.wh", "bagong.start.wh", "bagong.completion.wh", "bagong.builder.wh", "bagong.style.wh",
               "bagong.floors.wh", "bagong.wall.wh", "bagong.use.wh", "bagong.shape.wh", "bagong.heritage.wh",
               "bagong.renovation.wh", "bagong.plan.wh"],
}
DEFAULT_ORDER = ["level.list", "cluster.list", "listed.list", "address.list", "era.list"]

narrations = []
fact_by_id = {f["id"]: f for f in facts}
for bid, seq, name_zh, alias_en, _zh, _en in BUILDINGS:
    order = NARRATION_ORDER.get(bid)
    if not order:
        # story first (when it was built, by whom, for what, how it looks, what it is now), then the heritage-list entries
        story = ["start_year", "completion_year", "builder", "architect", "original_use", "style", "floors", "structure", "height",
                 "name", "current_use", "renovation"]
        own = [f for f in facts if f["building_id"] == bid]
        order = [f["id"] for a in story for f in own if f["attribute"] == a]
        order += [f"{bid}.{x}" for x in DEFAULT_ORDER if f"{bid}.{x}" in fact_by_id and f"{bid}.{x}" not in order]
        order += [f["id"] for f in own if f["id"] not in order and f["id"].count(".list") == 0]
    en_name = NAME_EN_SHORT[bid]
    for lang in ("zh", "en"):
        segs = [{"kind": "guide", "text": (f"现在为你讲解{name_zh}。下面每一句史实都标有出处，点开即可核对原文。" if lang == "zh"
                                           else f"This is the audio guide for {en_name}. Every historical statement below is footnoted to a public source you can open and check.")}]
        for fid in order:
            f = fact_by_id[fid]
            segs.append({"kind": "fact", "fact_id": fid, "text": f["statement_zh" if lang == "zh" else "statement_en"]})
        segs.append({"kind": "guide", "text": ("以上就是目前有出处可查的内容；其他细节暂无确切资料。你可以继续语音或文字提问。" if lang == "zh"
                                               else "That is everything we can currently source. For other details no reliable information is available yet. You can ask a follow-up question by voice or text.")})
        narrations.append({"building_id": bid, "lang": lang, "segments": segs})

# ---- names of other listed sites (used only to say "not covered", never to answer) ----
OTHER_LISTED = ['八七会议会址', '大智门火车站候车厅', '詹天佑故居', '汉口中华全国总工会旧址', '汉口德国领事馆旧址', '汉口华俄道胜银行旧址',
                '汉口英商电灯公司旧址', '京汉铁路总工会旧址', '八路军武汉办事处旧址', '汉口新四军军部旧址', '古德寺', '武汉中共中央机关旧址',
                '中共中央领导人汉口住地旧址', '汉口中共中央宣传部旧址', '苏联空军志愿队烈士墓', '湖北共进会旧址', '辛亥首义烈士公墓', '二七烈士纪念碑',
                '史沫特莱旧居', '汉口麦加利银行大楼', '汉口美国领事馆旧址', '汉口英商和利冰厂旧址', '汉口美国海军青年会旧址', '唐生智公馆旧址',
                '汉口交通银行旧址', '汉口平汉铁路局旧址', '汉口盐业银行大楼', '汉口商业银行大楼', '中南局招待所旧址', '武汉防汛纪念碑', '汉口东正教堂',
                '亚细亚火油公司汉口分公司旧址', '中国银行汉口分行旧址', '中国实业银行大楼旧址', '上海银行汉口分行旧址', '西商赛马场俱乐部旧址',
                '国共汉口会议旧址', '英文楚报馆旧址', '汉口国民政府外交部旧址', '源泰洋行旧址', '顺丰茶栈旧址', '俄商新泰茶厂水塔',
                '林祥谦烈士就义处和林祥谦塑像', '汉口《民国日报》社旧址', '刘少奇在武汉的旧居', '中共中央长江局机关旧址', '向警予故居', '汉口日清洋行大楼',
                '汉口美最时洋行大楼', '汉口西门子洋行旧址', '平和打包厂旧址', '东方汇理银行汉口支行旧址', '立兴洋行汉口分行旧址', '保安洋行旧址',
                '珞珈山街住宅区', '汉口碉堡群', '汉口华商总会旧址', '武汉剧院', '武汉卫戍司令部军法处旧址']


# English SEARCH names for other listed sites (not official translations): only used to recognise that a visitor is asking
# about a site outside the 10, so it is never answered with one of our buildings' facts.
OTHER_LISTED_EN = {
    '八七会议会址': ['august 7th meeting', 'august 7 meeting', 'august seventh meeting'],
    '大智门火车站候车厅': ['dazhimen railway station', 'dazhimen station', 'tachimen station'],
    '詹天佑故居': ['zhan tianyou', 'jeme tien yow'],
    '汉口德国领事馆旧址': ['german consulate'],
    '汉口华俄道胜银行旧址': ['russo-asiatic bank', 'russo asiatic bank', 'russo-chinese bank', 'russo chinese bank'],
    '汉口英商电灯公司旧址': ['electric light company', 'electric lighting company'],
    '古德寺': ['gude temple', 'guide temple'],
    '苏联空军志愿队烈士墓': ['soviet volunteer air force', 'soviet aviators'],
    '辛亥首义烈士公墓': ['xinhai revolution martyrs', '1911 revolution martyrs'],
    '二七烈士纪念碑': ['february 7th martyrs', 'february 7 martyrs', 'feb 7 martyrs'],
    '史沫特莱旧居': ['agnes smedley', 'smedley'],
    '汉口麦加利银行大楼': ['chartered bank', 'standard chartered'],
    '汉口美国领事馆旧址': ['american consulate', 'us consulate', 'u.s. consulate'],
    '汉口英商和利冰厂旧址': ['ice factory', 'ice works', 'ice plant'],
    '汉口美国海军青年会旧址': ['navy ymca', 'ymca'],
    '汉口交通银行旧址': ['bank of communications'],
    '汉口平汉铁路局旧址': ['pinghan railway', 'peking-hankow railway'],
    '汉口盐业银行大楼': ['yien yieh bank', 'yienyieh bank', 'salt industry bank', 'salt bank'],
    '汉口商业银行大楼': ['commercial bank of hankou', 'hankou commercial bank'],
    '武汉防汛纪念碑': ['flood control monument', 'flood memorial', 'flood monument'],
    '汉口东正教堂': ['orthodox church', 'orthodox cathedral', 'russian church'],
    '亚细亚火油公司汉口分公司旧址': ['asiatic petroleum'],
    '中国银行汉口分行旧址': ['bank of china'],
    '中国实业银行大楼旧址': ['national industrial bank'],
    '上海银行汉口分行旧址': ['shanghai commercial and savings bank', 'bank of shanghai'],
    '西商赛马场俱乐部旧址': ['race club', 'racecourse club', 'race course club'],
    '汉口国民政府外交部旧址': ['foreign ministry', 'ministry of foreign affairs'],
    '汉口日清洋行大楼': ['nisshin kisen', 'nisshin'],
    '汉口美最时洋行大楼': ['melchers'],
    '汉口西门子洋行旧址': ['siemens'],
    '东方汇理银行汉口支行旧址': ["banque de l'indochine", 'banque de l indochine', 'bank of indochina', 'indochina bank'],
    '汉口华商总会旧址': ['chinese chamber of commerce', 'chinese merchants association'],
    '武汉剧院': ['wuhan theatre', 'wuhan theater'],
    '汉口碉堡群': ['blockhouses', 'pillboxes', 'pillbox'],
    '俄商新泰茶厂水塔': ['xintai tea factory', 'tea factory water tower', 'tea factory'],
}


def short_forms(name: str):
    """Shortened spellings of another listed site, so "新泰茶厂" is recognised as that site and not as 新泰大楼."""
    out = {name}
    frontier = {name}
    for _ in range(3):
        nxt = set()
        for s in frontier:
            for pre in ("汉口", "俄商", "英商", "美商", "日商", "德商", "武汉"):
                if s.startswith(pre) and len(s) - len(pre) >= 3:
                    nxt.add(s[len(pre):])
            for suf in ("旧址", "大楼", "旧居", "故居", "水塔", "会址", "大厦"):
                if s.endswith(suf) and len(s) - len(suf) >= 3:
                    nxt.add(s[: -len(suf)])
        out |= nxt
        frontier = nxt
    return sorted(x for x in out if len(x) >= 3)


def main() -> int:
    errors = []
    ev_by_id = {e["id"]: e for e in evidence}
    src_ids = {s["id"] for s in SOURCES}
    for e in evidence:
        if e["source_id"] not in src_ids:
            errors.append(f"evidence {e['id']} has unknown source")
    for f in facts:
        if not f["evidence_ids"]:
            errors.append(f"fact {f['id']} has no evidence")
        for eid in f["evidence_ids"]:
            if eid not in ev_by_id:
                errors.append(f"fact {f['id']} cites missing {eid}")
        joined = "".join(ev_by_id[e]["excerpt"].replace(" | ", "") for e in f["evidence_ids"] if e in ev_by_id)
        val = f["value"].replace("‘", "'").replace("’", "'")
        if f["value"] not in joined and val not in joined.replace("‘", "'").replace("’", "'"):
            errors.append(f"fact {f['id']} value {f['value']!r} not literally in its evidence")
    sys.path.insert(0, str(ROOT / "backend"))
    from app.textnorm import numbers_in
    src_by_id = {s_["id"]: s_ for s_ in SOURCES}
    for f in facts:
        allowed = numbers_in(f["value"])
        for eid in f["evidence_ids"]:
            if eid in ev_by_id:
                allowed |= numbers_in(ev_by_id[eid]["excerpt"]) | numbers_in(src_by_id[ev_by_id[eid]["source_id"]].get("published_at") or "")
        for lang in ("statement_zh", "statement_en"):
            extra = numbers_in(f[lang]) - allowed
            if extra:
                errors.append(f"fact {f['id']} {lang} has numbers {sorted(extra)} not in its evidence")
    # every statement is shown on its own (one claim per sentence), so it must not lean on a previous sentence
    dangling_zh = re.compile(r"^(该文|该报道|该书|该志|该篇|该介绍|同文|同篇|文中|此文|上文|前文|同时|此外|另外|另据|又称|还称|其|它|这栋|该楼|该建筑)|同时称|还称|又称|该文|该报道|该介绍|此楼|该楼|该建筑|此建筑|该大楼|称其为")
    dangling_en = re.compile(r"^(The same|Same |It |Its |It's |This |That |Also|In addition|Moreover|The report |The article |The source |The feature )|\bthe same (report|article|source)\b", re.I)
    for f in facts:
        if dangling_zh.search(f["statement_zh"]) or dangling_en.search(f["statement_en"]):
            errors.append(f"fact {f['id']} statement depends on a previous sentence; name the source and the building")
    if len({f["id"] for f in facts}) != len(facts):
        errors.append("duplicate fact ids")
    per_building = {}
    for f in facts:
        per_building[f["building_id"]] = per_building.get(f["building_id"], 0) + 1
    for bid, *_ in BUILDINGS:
        if per_building.get(bid, 0) < 3:
            errors.append(f"building {bid} has < 3 facts")
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1

    kb_version = "kb-" + sha(json.dumps([SOURCES, evidence, facts, OTHER_LISTED, OTHER_LISTED_EN, BUILDINGS], ensure_ascii=False, sort_keys=True))[:12]
    out = {
        "kb_version": kb_version,
        "built_on": date.today().isoformat(),
        "note": "英文名称为检索别名，不是官方译名。地址、级别、公布时间、时代均按名录原栏位分别存储；“时代”栏不等于建成年份。",
        "sources": SOURCES,
        "evidence": evidence,
        "buildings": [
            {"id": bid, "seq": seq, "name_zh": name_zh, "search_alias_en": alias_en, "name_en_short": NAME_EN_SHORT[bid],
             "directory_no": LIST_ROWS[bid]["no"], "cluster": "近代建筑群" if LIST_ROWS[bid].get("group") else None,
             "image": f"/buildings/{bid}.png", "image_note": "AI 建筑示意，非历史照片",
             "aliases": [{"alias": a, "lang": "zh"} for a in zh] + [{"alias": a, "lang": "en"} for a in en]}
            for bid, seq, name_zh, alias_en, zh, en in BUILDINGS
        ],
        "facts": facts,
        "narrations": narrations,
        "other_listed_sites": [{"name": n, "match": short_forms(n) + OTHER_LISTED_EN.get(n, [])} for n in OTHER_LISTED],
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}: {len(SOURCES)} sources, {len(evidence)} evidence, {len(facts)} facts, version {kb_version}")
    for bid, *_ in BUILDINGS:
        print(f"  {bid}: {per_building.get(bid, 0)} facts")
    return 0


if __name__ == "__main__":
    sys.exit(main())
