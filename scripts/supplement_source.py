"""Source for backend/data/supplement.json: additional government-published facts for all ten buildings.

Every excerpt below was located on the live page (HTTP 200) and is re-checked verbatim by scripts/verify_sources.py.
Table rows use " | " between cells; "under" names the section-header evidence the row must sit beneath.
Run: python3 scripts/supplement_source.py && backend/.venv/bin/python scripts/build_knowledge.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HB = "http://wlt.hubei.gov.cn/bsfw/bmcxfw/wwbhdwml/202306/t20230625_4721281.shtml"
GOV = "https://www.gov.cn/zhengce/content/2019-10/16/content_5440577.htm"
SEC3 = "省人民政府关于公布湖北省第三批文物保护单位的通知（211处），鄂政发〔1992〕166号，1992年12月16日"
SEC2003 = "湖北省人民政府2003年10月21日单独公布"
SEC5 = "湖北省人民政府关于公布第五批湖北省文物保护单位和与现有文物保护单位合并项目的通知（368处，合并6处），鄂政发〔2008〕16号，2008年3月27日"
SEC8 = "省人民政府关于公布第八批湖北省文物保护单位的通知（80处，合并4处），鄂政发〔2021〕34号，2021年12月9日"

sources = [
    {"id": "S-HB-LIST", "title": "湖北省省级文物保护单位公布名录（1098处）", "title_en": "Hubei Province list of provincial-level protected heritage sites (1,098 entries)",
     "org": "湖北省文化和旅游厅", "platform": "湖北省文化和旅游厅网站", "url": HB, "published_at": "2023-06-25", "published_note": "URL 路径日期 2023-06-25",
     "kind": "heritage_list", "reuse_note": "仅保存单行表格短摘与分节标题。"},
    {"id": "S-GOV-8TH", "title": "国务院关于核定并公布第八批全国重点文物保护单位的通知", "title_en": "State Council notice announcing the eighth batch of major heritage sites protected at the national level (Guofa [2019] No. 22)",
     "org": "国务院", "platform": "中国政府网", "url": GOV, "published_at": "2019-10-16", "published_note": "国发〔2019〕22号；中国政府网发布日期",
     "kind": "heritage_announcement", "reuse_note": "仅保存附件名单单行短摘。"},
    {"id": "S-HB-NINGBO", "title": "宁波帮在汉口（续完）", "title_en": "The Ningbo merchants in Hankou (concluded) — Hubei local chronicles column",
     "org": "湖北方志", "platform": "湖北省文化和旅游厅网站“志说湖北”栏目", "url": "http://wlt.hubei.gov.cn/bmdt/ztzl/zshb/201912/t20191226_1799427.shtml",
     "published_at": "2010-11-16", "published_note": "页面 PubDate 2010-11-16；来源：湖北方志", "kind": "local_chronicle", "reuse_note": "仅保存单句短摘。"},
    {"id": "S-JA-PROPOSAL", "title": "对市十四届人大六次会议第20210367号建议会办工作的意见", "title_en": "Jiang'an District reply to municipal People's Congress proposal No. 20210367",
     "org": "江岸区人民政府办公室", "platform": "江岸区人民政府门户网站", "url": "https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/qtzdgknr/jytabl_41355/rdya/202109/t20210930_1789011.shtml",
     "published_at": "2021-09-30", "published_note": "页面发布时间 2021-09-30 15:44；来源：政府办", "kind": "government_document", "reuse_note": "仅保存单句短摘。"},
    {"id": "S-JA-FIN12", "title": "江岸区金融业“十二五”发展规划", "title_en": "Jiang'an District 12th Five-Year Plan for the financial sector",
     "org": "武汉市江岸区人民政府", "platform": "江岸区人民政府门户网站", "url": "https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/ghjh/lsgh/202110/t20211026_1819416.shtml",
     "published_at": "2012-11-07", "published_note": "正文日期 2012-11-07；页面 PubDate 2016-03-09", "kind": "government_plan", "reuse_note": "仅保存单句/单行短摘。"},
    {"id": "S-WH-PHOTO2025", "title": "帧帧照片诉说：江岸人间烟火、诗意栖居", "title_en": "Photos tell the story of Jiang'an (Wuhan government portal, 2025)",
     "org": "中共江岸区委宣传部、长江网", "platform": "武汉市人民政府门户网站", "url": "https://www.wuhan.gov.cn/sy/whyw/202508/t20250801_2628418.shtml",
     "published_at": "2025-08-01", "published_note": "页面发布日期 2025-08-01 20:53", "kind": "government_portal_news", "reuse_note": "仅保存单句短摘，图片不入库。"},
    {"id": "S-JA-TEAROAD2015", "title": "万里茶道沿线开始遴选申遗点 湖北初选23处武汉占10席", "title_en": "Tea Road World Heritage candidate sites shortlisted: 10 of Hubei's 23 are in Wuhan (2015)",
     "org": "武汉市江岸区自然资源和城乡建设局", "platform": "武汉市国土资源和规划局江岸分局网站", "url": "http://ja.zrzyhgh.wuhan.gov.cn/pc-434-82318.html",
     "published_at": "2015-11-03", "published_note": "页面 PubDate 2015-11-03 10:23", "kind": "government_portal_news", "reuse_note": "仅保存单句短摘。"},
    {"id": "S-HB-REPLY2015", "title": "湖北省文化厅留言公示：关于江岸区上海路天主堂古籍的来信回复", "title_en": "Hubei Department of Culture public reply about old books at the Shanghai Road Catholic church (2015)",
     "org": "湖北省文化厅", "platform": "湖北省文化和旅游厅网站“留言公示”栏目", "url": "http://wlt.hubei.gov.cn/hdjl/lxgs/201911/t20191121_1359146.shtml",
     "published_at": "2015-12-31", "published_note": "回复时间 2015-12-31（页面标题含留言人姓名，本库不转录）", "kind": "government_reply", "reuse_note": "仅保存单句短摘。"},
    {"id": "S-WLJ-2024", "title": "古韵今风交融，车手们深入体验武汉“茶港”风情", "title_en": "Riders experience Wuhan's 'tea port' (Changjiang Daily, republished by Wuhan Culture and Tourism Bureau)",
     "org": "长江日报", "platform": "武汉市文化和旅游局网站", "url": "https://wlj.wuhan.gov.cn/zwgk_27/zwdt/xydt/202408/t20240819_2443375.shtml",
     "published_at": "2024-08-19", "published_note": "页面发布时间 2024-08-19 16:35；来源：长江日报", "kind": "government_portal_news", "reuse_note": "仅保存单句短摘。"},
    {"id": "S-WLJ-2021", "title": "武汉市新增6处省级文物保护单位", "title_en": "Wuhan gains six new provincial-level protected heritage sites (2021)",
     "org": "武汉市文化和旅游局", "platform": "武汉市文化和旅游局网站", "url": "https://wlj.wuhan.gov.cn/whly/wbsy/202112/t20211227_1882211.shtml",
     "published_at": "2021-12-27", "published_note": "页面发布时间 2021-12-27 14:41", "kind": "government_portal_news", "reuse_note": "仅保存单句短摘。"},
]

evidence = [
    {"id": "E-HB-SEC3", "source_id": "S-HB-LIST", "locator": "名录表格分节标题（第三批）", "excerpt": SEC3, "match": "table_row"},
    {"id": "E-HB-SEC2003", "source_id": "S-HB-LIST", "locator": "名录表格分节标题（2003年单独公布）", "excerpt": SEC2003, "match": "table_row"},
    {"id": "E-HB-SEC5", "source_id": "S-HB-LIST", "locator": "名录表格分节标题（第五批）", "excerpt": SEC5, "match": "table_row"},
    {"id": "E-HB-SEC8", "source_id": "S-HB-LIST", "locator": "名录表格分节标题（第八批）", "excerpt": SEC8, "match": "table_row"},
    {"id": "E-HB-deming", "source_id": "S-HB-LIST", "locator": "名录表格 总序号458行（“湖北省人民政府2003年10月21日单独公布”分节下）", "match": "table_row", "under": "E-HB-SEC2003",
     "excerpt": "458 | 1 | 近现代重要史迹及代表性建筑 | 德明饭店 | 1919 | 湖北省 | 武汉市 | 江岸区"},
    {"id": "E-HB-jingming", "source_id": "S-HB-LIST", "locator": "名录表格 总序号747行（第五批分节下）", "match": "table_row", "under": "E-HB-SEC5",
     "excerpt": "747 | 289 | 近现代重要史迹及代表性建筑 | 汉口景明大楼 | 1921 | 湖北省 | 武汉市 | 江岸区 | 2019年公布为第八批全国重点文物保护单位，公布名称：汉口景明大楼旧址；归入第六批全国重点文物保护单位汉口近代建筑群"},
    {"id": "E-HB-xintai", "source_id": "S-HB-LIST", "locator": "名录表格 总序号738行（第五批分节下）", "match": "table_row", "under": "E-HB-SEC5",
     "excerpt": "738 | 280 | 近现代重要史迹及代表性建筑 | 汉口俄商新泰大楼 | 1874 | 湖北省 | 武汉市 | 江岸区 | 2019年公布为第八批全国重点文物保护单位，公布名称：汉口新泰大楼旧址；归入第六批全国重点文物保护单位汉口近代建筑群"},
    {"id": "E-HB-zanyu", "source_id": "S-HB-LIST", "locator": "名录表格 总序号744行（第五批分节下）", "match": "table_row", "under": "E-HB-SEC5",
     "excerpt": "744 | 286 | 近现代重要史迹及代表性建筑 | 汉口赞育药房 | 1913 | 湖北省 | 武汉市 | 江岸区"},
    {"id": "E-HB-telephone", "source_id": "S-HB-LIST", "locator": "名录表格 总序号746行（第五批分节下）", "match": "table_row", "under": "E-HB-SEC5",
     "excerpt": "746 | 288 | 近现代重要史迹及代表性建筑 | 汉口电话局旧址 | 1915 | 湖北省 | 武汉市 | 江岸区"},
    {"id": "E-HB-citibank", "source_id": "S-HB-LIST", "locator": "名录表格 总序号264行（第三批分节下）", "match": "table_row", "under": "E-HB-SEC3",
     "excerpt": "264 | 109 | 古建筑 | 汉口花旗银行大楼 | 1921 | 湖北省 | 武汉市 | 江岸区 | 2006年公布为第六批全国重点文物保护单位，公布名称：汉口近代建筑群－汉口花旗银行大楼旧址"},
    {"id": "E-HB-hsbc", "source_id": "S-HB-LIST", "locator": "名录表格 总序号258行（第三批分节下）", "match": "table_row", "under": "E-HB-SEC3",
     "excerpt": "258 | 103 | 古建筑 | 汉口汇丰银行大楼 | 清 | 湖北省 | 武汉市 | 江岸区 | 2006年公布为第六批全国重点文物保护单位，公布名称：汉口近代建筑群－汉口汇丰银行大楼"},
    {"id": "E-HB-catholic", "source_id": "S-HB-LIST", "locator": "名录表格 总序号739行（第五批分节下）", "match": "table_row", "under": "E-HB-SEC5",
     "excerpt": "739 | 281 | 近现代重要史迹及代表性建筑 | 汉口上海路天主堂 | 1876 | 湖北省 | 武汉市 | 江岸区"},
    {"id": "E-HB-bagong", "source_id": "S-HB-LIST", "locator": "名录表格 总序号1060行（第八批分节下）", "match": "table_row", "under": "E-HB-SEC8",
     "excerpt": "1060 | 42 | 近现代重要史迹及代表性建筑 | 巴公房子 | 1910年 | 湖北省 | 武汉市 | 江岸区"},
    {"id": "E-GOV-jingming", "source_id": "S-GOV-8TH", "locator": "附件“与现有全国重点文物保护单位合并的项目”表 序号42", "match": "table_row",
     "excerpt": "42 | 8-0000-5-017 | 汉口景明大楼旧址 | 1921年 | 湖北省武汉市江岸区 | 并入第六批全国重点文物保护单位汉口近代建筑群"},
    {"id": "E-GOV-xintai", "source_id": "S-GOV-8TH", "locator": "附件“与现有全国重点文物保护单位合并的项目”表 序号38", "match": "table_row",
     "excerpt": "38 | 8-0000-5-013 | 汉口新泰大楼旧址 | 1924年 | 湖北省武汉市江岸区 | 并入第六批全国重点文物保护单位汉口近代建筑群"},
    {"id": "E-GOV-citibank", "source_id": "S-GOV-8TH", "locator": "附件“与现有全国重点文物保护单位合并的项目”表 序号41", "match": "table_row",
     "excerpt": "41 | 8-0000-5-016 | 汉口花旗银行大楼旧址 | 1921年 | 湖北省武汉市江岸区 | 并入第六批全国重点文物保护单位汉口近代建筑群"},
    {"id": "E-NB-HXS", "source_id": "S-HB-NINGBO", "locator": "正文第五部分“汉协盛营造厂”段落",
     "excerpt": "从1908至1949年，汉协盛营造厂在武汉共营造了56个重大的建筑工程项目，这些建筑包括平和打包厂、景明大楼、武昌第一纱厂、协和医院、国货商场、横滨正金银行、普爱医院、金城银行、卜内门洋行、日清邮船公司、四明银行等等"},
    {"id": "E-JA-PROP-1", "source_id": "S-JA-PROPOSAL", "locator": "正文“文物建筑的腾退及后续保护利用工作”一段",
     "excerpt": "坤厚里、延庆里、赞育药房腾退工作已启动"},
    {"id": "E-JA-PROP-2", "source_id": "S-JA-PROPOSAL", "locator": "正文“文物建筑的腾退及后续保护利用工作”一段",
     "excerpt": "会同市文旅局、市房管局认真研讨巴公房子修缮项目方案、德明饭店修缮（修复）勘查设计方案。"},
    {"id": "E-JA-FIN-1", "source_id": "S-JA-FIN12", "locator": "附件1“‘十二五’时期江岸区金融业重点项目库”表 “花旗银行改建”行", "match": "table_row",
     "excerpt": "花旗银行改建 | 省工行 | 沿江大道142号 | 1.25 | 改造 | 2010.11 | 2011.6 | 对优秀历史建筑进行维护、更新，引进省工行高端理财中心"},
    {"id": "E-JA-FIN-2", "source_id": "S-JA-FIN12", "locator": "附件1“‘十二五’时期江岸区金融业重点项目库”表 “横滨正金银行大楼改造”行", "match": "table_row",
     "excerpt": "横滨正金银行大楼改造 | 光大银行 | 南京路2号 | 1.35 | 改造 | 2010.9 | 2011.6"},
    {"id": "E-JA-FIN-3", "source_id": "S-JA-FIN12", "locator": "“发展基础及环境分析”中“沿江大道沿线的金融高端商务区”一段",
     "excerpt": "目前光大银行武汉分行迁址原汇丰银行大楼"},
    {"id": "E-WH25-1", "source_id": "S-WH-PHOTO2025", "locator": "正文“金融业在江岸早有源流”一段",
     "excerpt": "汉口汇丰银行大楼是香港上海汇丰银行在汉口建造的分行大楼"},
    {"id": "E-WH25-2", "source_id": "S-WH-PHOTO2025", "locator": "正文“金融业在江岸早有源流”一段",
     "excerpt": "大楼至今还耸立在汉口沿江大道上（现为光大银行）。"},
    {"id": "E-TEA-1", "source_id": "S-JA-TEAROAD2015", "locator": "正文第3段",
     "excerpt": "列入我省23处初选名单的武汉市申遗点共有10处，分别是江汉关大楼、汉口俄商新泰大楼、华俄道胜银行旧址、汉口东正教堂、源泰洋行旧址、汉口俄国领事馆、顺丰茶栈、巴公房子、李凡诺夫公馆和大智门火车站。"},
    {"id": "E-HBR-1", "source_id": "S-HB-REPLY2015", "locator": "“回复内容”第2段", "excerpt": "经初步核实，上海路天主堂的确存有一批珍贵古籍"},
    {"id": "E-WLJ24-1", "source_id": "S-WLJ-2024", "locator": "正文第2段",
     "excerpt": "巴公房子，始建于1901年，建成于1910年，是武汉最早的高端公寓楼，也是中俄万里茶道的重要遗存。"},
    {"id": "E-WLJ21-1", "source_id": "S-WLJ-2021", "locator": "正文第2段",
     "excerpt": "我市新增6处省级文物保护单位皆为近现代重要史迹及代表性建筑，分别是俄商新泰茶厂水塔、顺丰茶栈旧址、源泰洋行旧址、巴公房子"},
]

NAMES = {"deming": ("德明饭店", "Déming Hotel"), "jingming": ("汉口景明大楼", "Jingming Building"), "xintai": ("汉口新泰大楼", "Xintai Building"),
         "zanyu": ("汉口赞育药房", "Zanyu Pharmacy"), "telephone": ("汉口电话局旧址", "the former Hankou Telephone Bureau"),
         "citibank": ("汉口花旗银行大楼", "the Citibank building in Hankou"), "hsbc": ("汉口汇丰银行旧址", "the former HSBC building in Hankou"),
         "catholic": ("汉口上海路天主堂", "the Catholic church on Shanghai Road"), "bagong": ("巴公房子", "Bagong House")}
facts = []


def F(fid, b, attr, value, zh, en, ev, answer_type="text", questions=None):
    facts.append({"id": fid, "building_id": b, "attribute": attr, "value": value, "statement_zh": zh, "statement_en": en,
                  "evidence_ids": ev, "answer_type": answer_type, "questions": questions or {}})


# ---- Hubei provincial list: section (batch) and its own period column, per building ----
PROV = {  # building: (row evidence, section evidence, row name, period cell, batch zh, batch en, value)
    "deming": ("E-HB-deming", "E-HB-SEC2003", "德明饭店", "1919", "“湖北省人民政府2003年10月21日单独公布”一节", "the section “separately announced by the Hubei Provincial Government on 21 October 2003”", "湖北省人民政府2003年10月21日单独公布"),
    "jingming": ("E-HB-jingming", "E-HB-SEC5", "汉口景明大楼", "1921", "第五批湖北省文物保护单位（鄂政发〔2008〕16号，2008年3月27日）", "the fifth batch of Hubei provincial protected sites (27 March 2008)", "鄂政发〔2008〕16号"),
    "xintai": ("E-HB-xintai", "E-HB-SEC5", "汉口俄商新泰大楼", "1874", "第五批湖北省文物保护单位（鄂政发〔2008〕16号，2008年3月27日）", "the fifth batch of Hubei provincial protected sites (27 March 2008)", "鄂政发〔2008〕16号"),
    "zanyu": ("E-HB-zanyu", "E-HB-SEC5", "汉口赞育药房", "1913", "第五批湖北省文物保护单位（鄂政发〔2008〕16号，2008年3月27日）", "the fifth batch of Hubei provincial protected sites (27 March 2008)", "鄂政发〔2008〕16号"),
    "telephone": ("E-HB-telephone", "E-HB-SEC5", "汉口电话局旧址", "1915", "第五批湖北省文物保护单位（鄂政发〔2008〕16号，2008年3月27日）", "the fifth batch of Hubei provincial protected sites (27 March 2008)", "鄂政发〔2008〕16号"),
    "citibank": ("E-HB-citibank", "E-HB-SEC3", "汉口花旗银行大楼", "1921", "湖北省第三批文物保护单位（鄂政发〔1992〕166号，1992年12月16日）", "the third batch of Hubei provincial protected sites (16 December 1992)", "鄂政发〔1992〕166号"),
    "hsbc": ("E-HB-hsbc", "E-HB-SEC3", "汉口汇丰银行大楼", "清", "湖北省第三批文物保护单位（鄂政发〔1992〕166号，1992年12月16日）", "the third batch of Hubei provincial protected sites (16 December 1992)", "鄂政发〔1992〕166号"),
    "catholic": ("E-HB-catholic", "E-HB-SEC5", "汉口上海路天主堂", "1876", "第五批湖北省文物保护单位（鄂政发〔2008〕16号，2008年3月27日）", "the fifth batch of Hubei provincial protected sites (27 March 2008)", "鄂政发〔2008〕16号"),
    "bagong": ("E-HB-bagong", "E-HB-SEC8", "巴公房子", "1910年", "第八批湖北省文物保护单位（鄂政发〔2021〕34号，2021年12月9日）", "the eighth batch of Hubei provincial protected sites (9 December 2021)", "鄂政发〔2021〕34号"),
}
for b, (row, sec, rowname, period, batch_zh, batch_en, value) in PROV.items():
    zh_name, en_name = NAMES[b]
    named = "" if rowname == zh_name else f"（名录中名称为“{rowname}”）"
    named_en = "" if rowname == zh_name else f" (listed under the name “{rowname}”)"
    F(f"{b}.provlist.hb", b, "provincial_listing", value,
      f"湖北省省级文物保护单位公布名录将{zh_name}{named}列在{batch_zh}中。",
      f"The Hubei provincial heritage list places {en_name}{named_en} in {batch_en}.", [row, sec], "year",
      {"zh": [f"{zh_name}是哪一批省级文物保护单位？"], "en": [f"In which batch was {en_name} listed by Hubei Province?"]})
    era_en = "Qing dynasty" if period == "清" else period.rstrip("年")
    F(f"{b}.era.hb", b, "era_column", period,
      f"湖北省省级文物保护单位公布名录“年代”栏对{zh_name}记为“{period}”；该名录未说明这是否为建成年份。",
      f"The Hubei provincial heritage list's period column (年代) for {en_name} reads “{era_en}”; the list does not say whether this is the year of completion.",
      [row], "year")

# national listing remarks in the provincial list (the citibank remark disagrees with the State Council notice on the year)
F("jingming.national.hb", "jingming", "national_listing", "2019年公布为第八批全国重点文物保护单位",
  "湖北省名录备注栏记载，汉口景明大楼于2019年公布为第八批全国重点文物保护单位（公布名称：汉口景明大楼旧址），归入第六批全国重点文物保护单位汉口近代建筑群。",
  "A remark in the Hubei provincial list says Jingming Building was announced in 2019 as part of the eighth batch of national-level protected sites (as “汉口景明大楼旧址”) and grouped into the sixth-batch national site, the Hankou modern buildings group.", ["E-HB-jingming"], "year")
F("xintai.national.hb", "xintai", "national_listing", "2019年公布为第八批全国重点文物保护单位",
  "湖北省名录备注栏记载，汉口新泰大楼于2019年公布为第八批全国重点文物保护单位（公布名称：汉口新泰大楼旧址），归入第六批全国重点文物保护单位汉口近代建筑群。",
  "A remark in the Hubei provincial list says Xintai Building was announced in 2019 as part of the eighth batch of national-level protected sites (as “汉口新泰大楼旧址”) and grouped into the sixth-batch national site, the Hankou modern buildings group.", ["E-HB-xintai"], "year")
F("citibank.national.hb", "citibank", "national_listing", "2006年公布为第六批全国重点文物保护单位",
  "湖北省名录备注栏记载，汉口花旗银行大楼于2006年公布为第六批全国重点文物保护单位，公布名称为“汉口近代建筑群－汉口花旗银行大楼旧址”。",
  "A remark in the Hubei provincial list says the Citibank building was announced in 2006 as part of the sixth batch of national-level protected sites, under the name “汉口近代建筑群－汉口花旗银行大楼旧址”.", ["E-HB-citibank"], "year")
F("hsbc.national.hb", "hsbc", "national_listing", "2006年公布为第六批全国重点文物保护单位",
  "湖北省名录备注栏记载，汉口汇丰银行大楼于2006年公布为第六批全国重点文物保护单位，公布名称为“汉口近代建筑群－汉口汇丰银行大楼”。",
  "A remark in the Hubei provincial list says the HSBC building was announced in 2006 as part of the sixth batch of national-level protected sites, under the name “汉口近代建筑群－汉口汇丰银行大楼”.", ["E-HB-hsbc"], "year",
  {"zh": ["汇丰银行旧址哪年成为全国重点文物保护单位？"], "en": ["When did the former HSBC building become a national-level heritage site?"]})
for b, ev, period in (("jingming", "E-GOV-jingming", "1921年"), ("xintai", "E-GOV-xintai", "1924年"), ("citibank", "E-GOV-citibank", "1921年")):
    zh_name, en_name = NAMES[b]
    gov_name = zh_name + "旧址"
    F(f"{b}.national.gov", b, "national_listing", "并入第六批全国重点文物保护单位汉口近代建筑群",
      f"国务院2019年公布的第八批全国重点文物保护单位名单中，{gov_name}列为与现有全国重点文物保护单位合并的项目，并入第六批全国重点文物保护单位汉口近代建筑群。",
      f"In the State Council's eighth batch of national-level protected sites, published in 2019, “{gov_name}” is listed as a project merged into an existing national site: the sixth-batch Hankou modern buildings group.",
      [ev], "year", {"zh": [f"{zh_name}哪年成为全国重点文物保护单位？"], "en": [f"When did {en_name} become a national-level protected site?"]})
    F(f"{b}.era.gov", b, "era_column", period,
      f"国务院第八批全国重点文物保护单位名单“时代”栏对{gov_name}记为“{period}”；名单未说明这是否为建成年份。",
      f"The State Council's eighth-batch list gives “{period.rstrip('年')}” in its period column (时代) for “{gov_name}”; the list does not say whether this is the year of completion.", [ev], "year")

F("xintai.name.hb", "xintai", "name", "汉口俄商新泰大楼",
  "湖北省省级文物保护单位公布名录中，这栋楼的名称写作“汉口俄商新泰大楼”。",
  "In the Hubei provincial heritage list this building is named “汉口俄商新泰大楼” (Hankou Russian-merchant Xintai Building).", ["E-HB-xintai"], "text",
  {"zh": ["汉口新泰大楼还有别的名字吗？"], "en": ["Does Xintai Building have another name?"]})

# construction firm (营造 = built as contractor; NOT a designer)
for b in ("jingming", "yokohama"):
    zh_name, en_name = NAMES.get(b, ("横滨正金银行旧址", "the former Yokohama Specie Bank building"))
    short = "景明大楼" if b == "jingming" else "横滨正金银行"
    F(f"{b}.builder.nb", b, "builder", short,
      f"据湖北方志《宁波帮在汉口（续完）》，1908至1949年间汉协盛营造厂在武汉营造的重大建筑工程项目包括{short}。",
      f"According to the Hubei local-chronicle article “The Ningbo merchants in Hankou”, the projects built by the Han Xie Sheng construction firm (汉协盛营造厂) in Wuhan between 1908 and 1949 include {short}.",
      ["E-NB-HXS"], "person", {"zh": [f"{zh_name}是谁建造的？"], "en": [f"Which firm built {en_name}?"]})

F("xintai.tearoad.ja", "xintai", "heritage_titles", "汉口俄商新泰大楼",
  "2015年的报道称，湖北省初选的万里茶道申遗点中，武汉市的10处包括汉口俄商新泰大楼。",
  "A 2015 report said that the 10 Wuhan sites among Hubei's shortlisted Tea Road World Heritage candidates include the Hankou Russian-merchant Xintai Building (汉口俄商新泰大楼).", ["E-TEA-1"], "year",
  {"zh": ["汉口新泰大楼和万里茶道有什么关系？"], "en": ["Is Xintai Building connected with the Tea Road?"]})
F("bagong.tearoad.ja", "bagong", "heritage_titles", "巴公房子",
  "2015年的报道称，湖北省初选的万里茶道申遗点中，武汉市的10处包括巴公房子。",
  "A 2015 report said that the 10 Wuhan sites among Hubei's shortlisted Tea Road World Heritage candidates include Bagong House.", ["E-TEA-1"], "year")
F("bagong.earliest.wlj", "bagong", "original_use", "武汉最早的高端公寓楼",
  "武汉市文化和旅游局网站2024年转载的报道称，巴公房子是武汉最早的高端公寓楼，也是中俄万里茶道的重要遗存。",
  "A 2024 report republished by the Wuhan Culture and Tourism Bureau calls Bagong House Wuhan's earliest high-end apartment building and an important relic of the China–Russia Tea Road.", ["E-WLJ24-1"], "text")
F("bagong.newsite.wlj", "bagong", "provincial_listing", "巴公房子",
  "武汉市文化和旅游局2021年12月发布，武汉市新增的6处省级文物保护单位包括巴公房子。",
  "In December 2021 the Wuhan Culture and Tourism Bureau announced six new provincial-level protected sites in Wuhan, including Bagong House.", ["E-WLJ21-1"], "year")

F("zanyu.vacate.ja", "zanyu", "renovation", "赞育药房腾退工作已启动",
  "江岸区2021年9月公开的建议办理意见称，赞育药房的腾退工作已经启动。",
  "A Jiang'an District reply published in September 2021 said that work to vacate the Zanyu Pharmacy building had begun.", ["E-JA-PROP-1"], "year",
  {"zh": ["赞育药房现在有什么保护措施？"], "en": ["Is anything being done to protect Zanyu Pharmacy?"]})
F("deming.repair.ja", "deming", "renovation", "德明饭店修缮（修复）勘查设计方案",
  "江岸区2021年9月公开的建议办理意见称，当时正会同市文旅局、市房管局研讨德明饭店修缮（修复）勘查设计方案。",
  "A Jiang'an District reply published in September 2021 said the district was studying a survey and design plan to repair (restore) Déming Hotel together with municipal bureaus.", ["E-JA-PROP-2"], "year",
  {"zh": ["德明饭店修缮了吗？"], "en": ["Has Déming Hotel been restored?"]})
F("citibank.renovation.ja", "citibank", "renovation", "花旗银行改建",
  "2012年的《江岸区金融业“十二五”发展规划》重点项目库列有“花旗银行改建”项目：地点为沿江大道142号，内容为对优秀历史建筑进行维护、更新，引进省工行高端理财中心。",
  "Jiang'an District's 2012 financial-sector plan lists a “Citibank building renovation” project at No. 142 Yanjiang Avenue: maintaining and updating the historic building and bringing in a high-end wealth-management centre of the provincial ICBC branch.",
  ["E-JA-FIN-1"], "year", {"zh": ["花旗银行大楼现在做什么用？"], "en": ["What is the Citibank building used for now?"]})
F("yokohama.renovation.ja", "yokohama", "renovation", "横滨正金银行大楼改造",
  "2012年的《江岸区金融业“十二五”发展规划》重点项目库列有“横滨正金银行大楼改造”项目，投资主体为光大银行，建设地点写作南京路2号，开工、竣工时间分别列为2010.9和2011.6。",
  "Jiang'an District's 2012 financial-sector plan lists a “Yokohama Specie Bank building renovation” project, with China Everbright Bank as investor, the site given as No. 2 Nanjing Road, and start and completion dates listed as 2010.9 and 2011.6.",
  ["E-JA-FIN-2"], "year", {"zh": ["横滨正金银行旧址改造过吗？"], "en": ["Was the Yokohama Specie Bank building renovated?"]})
F("hsbc.use.wh25", "hsbc", "original_use", "香港上海汇丰银行在汉口建造的分行大楼",
  "武汉市政府门户网站2025年刊发的文章称，汉口汇丰银行大楼是香港上海汇丰银行在汉口建造的分行大楼。",
  "A 2025 article on the Wuhan government portal says the HSBC building in Hankou was the branch building that the Hongkong and Shanghai Banking Corporation built in Hankou.",
  ["E-WH25-1"], "text", {"zh": ["汇丰银行大楼原来是做什么的？"], "en": ["What was the HSBC building originally?"]})
F("hsbc.current.wh25", "hsbc", "current_use", "现为光大银行",
  "该文同时称，这栋大楼至今还耸立在汉口沿江大道上，现为光大银行。",
  "The same 2025 article says the building still stands on Yanjiang Avenue in Hankou and is now used by China Everbright Bank.",
  ["E-WH25-2"], "text", {"zh": ["汇丰银行旧址现在是什么？"], "en": ["What is the former HSBC building now?"]})
F("hsbc.current.ja12", "hsbc", "current_use", "光大银行武汉分行迁址原汇丰银行大楼",
  "2012年的《江岸区金融业“十二五”发展规划》称，当时光大银行武汉分行已迁址原汇丰银行大楼。",
  "Jiang'an District's 2012 financial-sector plan said the Wuhan branch of China Everbright Bank had moved into the former HSBC building.", ["E-JA-FIN-3"], "year")
F("catholic.books.hb", "catholic", "collections", "上海路天主堂的确存有一批珍贵古籍",
  "湖北省文化厅2015年12月公开的留言回复称，经初步核实，上海路天主堂的确存有一批珍贵古籍。",
  "A public reply by the Hubei Department of Culture in December 2015 said that, on preliminary checking, the Shanghai Road Catholic church does hold a collection of valuable old books.",
  ["E-HBR-1"], "year", {"zh": ["上海路天主堂有什么收藏？"], "en": ["Does the Shanghai Road church hold old books?"]})

out = {"sources": sources, "evidence": evidence, "facts": facts,
       "extra_evidence_for": {"bagong.completion.wh": ["E-WLJ24-1"], "bagong.start.wh": ["E-WLJ24-1"]}}
(ROOT / "backend" / "data" / "supplement.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print(f"supplement: {len(sources)} sources, {len(evidence)} evidence, {len(facts)} facts")
