# 独立盲测报告（30 题）

题目由未接触实现的子代理依据公开来源编写（见 tests/blind/README.md）。先由 `scripts/run_blind.py` 只发送问题并冻结真实回答，
再由 `scripts/score_blind.py` 独立读取答案表评分。自动判定只看客观项；需要判断的标“待人工”。**这不是老师打分，也不预示现场成绩。**

- 冻结时间：2026-12-19T04:31:24+00:00 · 环境：{'env': 'development', 'version': '0.9.0', 'git': 'ade1eaa'} · 知识库：kb-639719734bff · 模式：real-local · 请求路径：saig
- 实际回答路径：saig 16 · saig_nlu_template 14 · 本次 SAIG 网关调用 46 次
- 结果：通过 21 · 失败 9 · 待人工 0 · 阻塞 0
- 错误拒答（应答却拒答）：1 · 越界作答（应拒答/澄清却直接作答）：0
- 其中“只因未引用答案表指定的那一篇来源”而失败：7 题（仍计为失败，单列供人工复核）
- 直接回答 21 题，其中每句事实带已核验引用：21

| 类别 | 通过 | 失败 | 待人工 |
|---|---|---|---|
| ambiguous | 2 | 0 | 0 |
| fact | 11 | 7 | 0 |
| no_evidence | 5 | 0 | 0 |
| out_of_scope | 1 | 0 | 0 |
| wrong_premise | 2 | 2 | 0 |

| 题号 | 类别 | 问题 | 期望 | 实际 | 判定 | 依据 |
|---|---|---|---|---|---|---|
| G01 | fact | 新泰大楼现在这栋楼到底是哪年盖好的？ | direct | direct | pass | ✓expected direct, got direct；✓answer contains “1924”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in zh |
| G02 | fact | when was ba gong house finally finished? the big red brick building on the corner | direct | direct | pass | ✓expected direct, got direct；✓answer contains “1910”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in en |
| G03 | fact | 汇丰银行那栋老楼，现在是哪家银行在用啊？ | direct | direct | pass | ✓expected direct, got direct；✓answer contains “光大银行”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in zh |
| G04 | wrong_premise | The old Yokohama Specie Bank building was designed by a Japanese architect, right? | direct | direct | fail | ✓expected direct, got direct；✓answer contains “British”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✗cites the source named in the key；✓answers in en |
| G05 | no_evidence | 听说巴公房子以前闹鬼，半夜楼里有人弹钢琴，真的假的？有点怕 | unknown | unknown | pass | ✓expected unknown, got unknown；✓answer contains “暂无确切资料”；✓says 暂无确切资料 / No reliable information…；✓answers in zh |
| G06 | fact | whats the exact street address of the old Hankou telephone bureau building? | direct | direct | pass | ✓expected direct, got direct；✓answer contains “51”；✓answer contains “Hezuo”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in en |
| G07 | wrong_premise | 得明饭店当年是开在英租界里的吧？ | direct | unknown | fail | ✗expected direct, got unknown；✗answer contains “法租界”；✓answers in zh |
| G08 | fact | Who was the architect behind the old Citibank building in Hankou? | direct | direct | fail | ✓expected direct, got direct；✗answer contains “Murphy”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in en |
| G09 | fact | 赞育药房在哪条街几号？我找不到门牌 | direct | direct | pass | ✓expected direct, got direct；✓answer contains “洞庭街”；✓answer contains “105”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in zh |
| G10 | no_evidence | At exactly what time was the first ever phone call made from the Hankou Telephone Bureau, and who answered it? | unknown | unknown | pass | ✓expected unknown, got unknown；✓says 暂无确切资料 / No reliable information…；✓answers in en |
| G11 | fact | 上海路天主堂是哪一级的文物保护单位，哪年公布的？ | direct | direct | pass | ✓expected direct, got direct；✓answer contains “省级”；✓answer contains “2008”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in zh |
| G12 | fact | In what year did the Jingming Building become a national-level protected heritage site? | direct | direct | fail | ✓expected direct, got direct；✓answer contains “2019”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✗cites the source named in the key；✓answers in en |
| G13 | ambiguous | 沿江大道上那栋银行老楼是哪年建好的？ | clarify | clarify | pass | ✓expected clarify, got clarify；✓answers in zh |
| G14 | fact | What architecture style is the Deming Hotel? looks kinda European | direct | direct | fail | ✓expected direct, got direct；✓answer contains “French”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✗cites the source named in the key；✓answers in en |
| G15 | fact | 花旗银行那栋门口一排大柱子的楼，算什么风格的建筑？ | direct | direct | pass | ✓expected direct, got direct；✓answer contains “古希腊”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in zh |
| G16 | wrong_premise | So Bagong House was built by some British merchants back in the day, right? | direct | direct | pass | ✓expected direct, got direct；✓answer contains “Russian”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in en |
| G17 | no_evidence | 汇丰银行旧址的地下金库当年到底存了多少吨黄金？ | unknown | unknown | pass | ✓expected unknown, got unknown；✓answer contains “暂无确切资料”；✓says 暂无确切资料 / No reliable information…；✓answers in zh |
| G18 | fact | What was the Xintai Building originally used for? something to do with russians? | direct | direct | pass | ✓expected direct, got direct；✓answer contains “tea”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in en |
| G19 | wrong_premise | 景明大楼是1917年就完工了对吧？我攻略上写的 | direct | direct | pass | ✓expected direct, got direct；✓answer contains “1921”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in zh |
| G20 | fact | how old is the Zanyu pharmacy bldg - what year is it from? | direct | direct | pass | ✓expected direct, got direct；✓answer contains “1913”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in en |
| G21 | fact | 德明饭店后来改叫什么名字了？哪年改的？ | direct | direct | fail | ✓expected direct, got direct；✓answer contains “江汉饭店”；✓answer contains “1954”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✗cites the source named in the key；✓answers in zh |
| G22 | no_evidence | I heard the boss of Zanyu Pharmacy dug a secret tunnel under Dongting Street to smuggle opium. Is that legit? | unknown | unknown | pass | ✓expected unknown, got unknown；✓says 暂无确切资料 / No reliable information…；✓answers in en |
| G23 | fact | 横滨正金银行旧址是哪年建成的？ | direct | direct | fail | ✓expected direct, got direct；✓answer contains “1921”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✗cites the source named in the key；✓answers in zh |
| G24 | fact | the catholic church on shanghai rd, what year does it date back to? | direct | direct | fail | ✓expected direct, got direct；✓answer contains “1876”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✗cites the source named in the key；✓answers in en |
| G25 | fact | 站在巴公房子跟前数不清，这楼一共几层啊？ | direct | direct | pass | ✓expected direct, got direct；✓answer contains “四层”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in zh |
| G26 | fact | When was the old HSBC building in Hankou listed as a national key cultural relic site? | direct | direct | fail | ✓expected direct, got direct；✓answer contains “2006”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✗cites the source named in the key；✓answers in en |
| G27 | no_evidence | 上海路天主堂的钟楼一共有多少级台阶？ | unknown | unknown | pass | ✓expected unknown, got unknown；✓answer contains “暂无确切资料”；✓says 暂无确切资料 / No reliable information…；✓answers in zh |
| G28 | ambiguous | Who designed that old bank building on the riverside avenue? the one with the big columns | clarify | clarify | pass | ✓expected clarify, got clarify；✓answers in en |
| G29 | fact | 汉口电话局旧址哪一年被列为省级文保单位的？ | direct | direct | pass | ✓expected direct, got direct；✓answer contains “2008”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in zh |
| G30 | out_of_scope | What year was the Russian Orthodox church on Poyang Street built? | unknown | unknown | pass | ✓expected unknown, got unknown；✓says 暂无确切资料 / No reliable information…；✓answers in en |
