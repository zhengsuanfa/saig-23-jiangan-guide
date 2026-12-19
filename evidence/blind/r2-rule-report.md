# 独立盲测报告（36 题）

题目由未接触实现的子代理依据公开来源编写（见 tests/blind/README.md）。先由 `scripts/run_blind.py` 只发送问题并冻结真实回答，
再由 `scripts/score_blind.py` 独立读取答案表评分。自动判定只看客观项；需要判断的标“待人工”。**这不是老师打分，也不预示现场成绩。**

- 冻结时间：2026-12-19T03:41:14+00:00 · 环境：{'env': 'development', 'version': '0.9.0', 'git': '580ba50'} · 知识库：kb-639719734bff · 模式：real-local · 请求路径：rule
- 实际回答路径：rule 36 · 本次 SAIG 网关调用 0 次
- 结果：通过 34 · 失败 1 · 待人工 1 · 阻塞 0
- 错误拒答（应答却拒答）：0 · 越界作答（应拒答/澄清却直接作答）：1
- 其中“只因未引用答案表指定的那一篇来源”而失败：0 题（仍计为失败，单列供人工复核）
- 直接回答 22 题，其中每句事实带已核验引用：22

| 类别 | 通过 | 失败 | 待人工 |
|---|---|---|---|
| ambiguous | 4 | 0 | 0 |
| fact | 16 | 0 | 0 |
| no_evidence | 6 | 1 | 0 |
| out_of_scope | 4 | 0 | 0 |
| wrong_premise | 4 | 0 | 1 |

| 题号 | 类别 | 问题 | 期望 | 实际 | 判定 | 依据 |
|---|---|---|---|---|---|---|
| B01 | fact | In what year was the Ba Gong house completed? | direct | direct | pass | ✓expected direct, got direct；✓answer contains “1910”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in en |
| B02 | ambiguous | 那家银行是哪一年建的？ | clarify | clarify | pass | ✓expected clarify, got clarify；✓answers in zh |
| B03 | fact | 我想去德明饭店，它的地址是哪里？ | direct | direct | pass | ✓expected direct, got direct；✓answer contains “胜利街245号”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in zh |
| B04 | no_evidence | I heard the owner of Zanyu Pharmacy once saved a Republic-era president's life with a secret herbal recipe. Which president was it, and what was in the recipe? | unknown | unknown | pass | ✓expected unknown, got unknown；✓says 暂无确切资料 / No reliable information…；✓answers in en |
| B05 | wrong_premise | 汉口景明大楼是不是在沿江大道150号？ | direct | direct | pass | ✓expected direct, got direct；✓answer contains “鄱阳街43号”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in zh |
| B06 | out_of_scope | What's the address of the former German Consulate building in Hankou? | unknown | unknown | pass | ✓expected unknown, got unknown；✓says 暂无确切资料 / No reliable information…；✓answers in en |
| B07 | fact | 巴公房子是哪一年开工建造的？ | direct | direct | pass | ✓expected direct, got direct；✓answer contains “1901”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in zh |
| B08 | fact | Where is the HSBC old building in Hankou? | direct | direct | pass | ✓expected direct, got direct；✓answer contains “143”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in en |
| B09 | no_evidence | 新泰大楼当年的设计师私下结过几次婚？他最爱喝哪种茶？ | unknown | unknown | pass | ✓expected unknown, got unknown；✓says 暂无确切资料 / No reliable information…；✓answers in zh |
| B10 | fact | Is the old Citi Bank building on Qingdao Road in Hankou a national-level protected site? | direct | direct | pass | ✓expected direct, got direct；✓answer contains “national”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in en |
| B11 | ambiguous | 这栋老楼是什么级别的文物保护单位？ | clarify | clarify | pass | ✓expected clarify, got clarify；✓answers in zh |
| B12 | wrong_premise | Since the Bagong House was finished in 1925, it must be about a hundred years old now, right? | direct | direct | pass | ✓expected direct, got direct；✓answer contains “1910”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in en |
| B13 | fact | 赞育药房在哪条街几号？ | direct | direct | pass | ✓expected direct, got direct；✓answer contains “洞庭街105号”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in zh |
| B14 | no_evidence | Who laid the very first brick of the Jingming Building, and at what hour of the day? | unknown | unknown | pass | ✓expected unknown, got unknown；✓says 暂无确切资料 / No reliable information…；✓answers in en |
| B15 | fact | 巴公房子楼高几层？主体是什么结构？ | direct | direct | pass | ✓expected direct, got direct；✓answer contains “四层”；✓answer contains “砖木”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in zh |
| B16 | fact | What level of heritage protection does the De Ming Hotel have? | direct | direct | pass | ✓expected direct, got direct；✓answer contains “provincial”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in en |
| B17 | out_of_scope | 八七会议会址在什么地方？ | unknown | unknown | pass | ✓expected unknown, got unknown；✓says 暂无确切资料 / No reliable information…；✓answers in zh |
| B18 | wrong_premise | The old Yokohama Specie Bank building is only a municipal-level protected site, isn't it? | direct | direct | needs_review | ✓expected direct, got direct；✓answer contains “national”；◻mentions false value “municipal” — check it is only rejected (human review)；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in en |
| B19 | fact | 汉口的花旗银行老楼在哪个位置？ | direct | direct | pass | ✓expected direct, got direct；✓answer contains “青岛路1号”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in zh |
| B20 | no_evidence | How many worshippers attended midnight Mass at the Shanghai Road Catholic Church on Christmas Eve 1880? | unknown | unknown | pass | ✓expected unknown, got unknown；✓says 暂无确切资料 / No reliable information…；✓answers in en |
| B21 | fact | 汉口汇丰银行旧址是哪一年被公布为文物保护单位的？ | direct | direct | pass | ✓expected direct, got direct；✓answer contains “2006”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in zh |
| B22 | ambiguous | Where is the bank building? | clarify | clarify | pass | ✓expected clarify, got clarify；✓answers in en |
| B23 | no_evidence | 德明饭店开业第一天，第一位入住的客人叫什么名字、住几号房？ | unknown | direct | fail | ✗expected unknown, got direct；✗says 暂无确切资料 / No reliable information…；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓answers in zh |
| B24 | fact | Who originally had the Bagong House built? | direct | direct | pass | ✓expected direct, got direct；✓answer contains “Russian”；✓answer contains “tea”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in en |
| B25 | wrong_premise | 汉口电话局旧址的地址是合作路22号吧？ | direct | direct | pass | ✓expected direct, got direct；✓answer contains “合作路51号”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in zh |
| B26 | fact | In what year was the Xintai Building in Hankou announced as a protected heritage site? | direct | direct | pass | ✓expected direct, got direct；✓answer contains “2019”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in en |
| B27 | no_evidence | 横滨正金银行旧址的金库当年一共存过多少根金条？ | unknown | unknown | pass | ✓expected unknown, got unknown；✓says 暂无确切资料 / No reliable information…；✓answers in zh |
| B28 | out_of_scope | When was the Russian Orthodox Church on Poyang Street in Hankou built? | unknown | unknown | pass | ✓expected unknown, got unknown；✓says 暂无确切资料 / No reliable information…；✓answers in en |
| B29 | fact | 横滨正金银行的老楼在什么地址？ | direct | direct | pass | ✓expected direct, got direct；✓answer contains “沿江大道144号”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in zh |
| B30 | fact | Where exactly is the old Hankou telephone exchange building? | direct | direct | pass | ✓expected direct, got direct；✓answer contains “51”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in en |
| B31 | wrong_premise | 上海路天主堂是2021年才被公布为文物保护单位的吧？ | direct | direct | pass | ✓expected direct, got direct；✓answer contains “2008”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in zh |
| B32 | ambiguous | What's the address of that old building on Yanjiang Avenue by the river? | clarify | clarify | pass | ✓expected clarify, got clarify；✓answers in en |
| B33 | no_evidence | 听说巴公房子四楼半夜闹鬼，是哪个俄国茶商的鬼魂？ | unknown | unknown | pass | ✓expected unknown, got unknown；✓says 暂无确切资料 / No reliable information…；✓answers in zh |
| B34 | fact | What's the street address of the Jingming Building in Hankou? | direct | direct | pass | ✓expected direct, got direct；✓answer contains “43”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in en |
| B35 | out_of_scope | 汉口麦加利银行大楼的地址是多少？ | unknown | unknown | pass | ✓expected unknown, got unknown；✓says 暂无确切资料 / No reliable information…；✓answers in zh |
| B36 | fact | What heritage protection status does the Shanghai Lu Catholic church in Hankou have? | direct | direct | pass | ✓expected direct, got direct；✓answer contains “provincial”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in en |
