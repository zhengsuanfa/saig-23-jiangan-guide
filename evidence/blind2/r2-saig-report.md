# 独立盲测报告（30 题）

题目由未接触实现的子代理依据公开来源编写（见 tests/blind/README.md）。先由 `scripts/run_blind.py` 只发送问题并冻结真实回答，
再由 `scripts/score_blind.py` 独立读取答案表评分。自动判定只看客观项；需要判断的标“待人工”。**这不是老师打分，也不预示现场成绩。**

- 冻结时间：2026-12-19T03:53:22+00:00 · 环境：{'env': 'development', 'version': '0.9.0', 'git': '580ba50'} · 知识库：kb-639719734bff · 模式：real-local · 请求路径：saig
- 实际回答路径：rule_fallback 4 · saig 16 · saig_nlu_template 10 · 本次 SAIG 网关调用 45 次
- 结果：通过 30 · 失败 0 · 待人工 0 · 阻塞 0
- 错误拒答（应答却拒答）：0 · 越界作答（应拒答/澄清却直接作答）：0
- 其中“只因未引用答案表指定的那一篇来源”而失败：0 题（仍计为失败，单列供人工复核）
- 直接回答 18 题，其中每句事实带已核验引用：18

| 类别 | 通过 | 失败 | 待人工 |
|---|---|---|---|
| ambiguous | 3 | 0 | 0 |
| fact | 13 | 0 | 0 |
| no_evidence | 6 | 0 | 0 |
| out_of_scope | 3 | 0 | 0 |
| wrong_premise | 5 | 0 | 0 |

| 题号 | 类别 | 问题 | 期望 | 实际 | 判定 | 依据 |
|---|---|---|---|---|---|---|
| C01 | fact | 巴公房子是啥结构的，一共几层楼？ | direct | direct | pass | ✓expected direct, got direct；✓answer contains “砖木”；✓answer contains “四层”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in zh |
| C02 | fact | deming hotle whats the address? which number | direct | direct | pass | ✓expected direct, got direct；✓answer contains “245”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in en |
| C03 | ambiguous | 这栋楼哪年建的？ | clarify | clarify | pass | ✓expected clarify, got clarify；✓answers in zh |
| C04 | wrong_premise | Zanyu Pharmacy is at No. 150 Dongting Street right? | direct | direct | pass | ✓expected direct, got direct；✓answer contains “105”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in en |
| C05 | fact | 新泰大楼的门牌地址是多少？ | direct | direct | pass | ✓expected direct, got direct；✓answer contains “沿江大道150号”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in zh |
| C06 | no_evidence | how much did it cost to open an account at the HSBC bldg in Hankou back in 1930? | unknown | unknown | pass | ✓expected unknown, got unknown；✓says 暂无确切资料 / No reliable information…；✓answers in en |
| C07 | wrong_premise | 景明大楼是1998年公布的市级文保单位，对吧？ | direct | direct | pass | ✓expected direct, got direct；✓answer contains “国家级”；✓answer contains “2019”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in zh |
| C08 | fact | the citi bank bldg in Hankou, what number is it on Yanjiang Avenue? | direct | direct | pass | ✓expected direct, got direct；✓answer contains “142”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in en |
| C09 | out_of_scope | 新泰茶厂那个水塔是什么级别的文保单位？ | unknown | unknown | pass | ✓expected unknown, got unknown；✓says 暂无确切资料 / No reliable information…；✓answers in zh |
| C10 | fact | what's the address of the jingming building? | direct | direct | pass | ✓expected direct, got direct；✓answer contains “43”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in en |
| C11 | no_evidence | 汉口电话局开通那天，第一通电话是谁打给谁的呀？ | unknown | unknown | pass | ✓expected unknown, got unknown；✓answer contains “暂无确切资料”；✓says 暂无确切资料 / No reliable information…；✓answers in zh |
| C12 | fact | 巴公房子 when did they start building it and when was it done? | direct | direct | pass | ✓expected direct, got direct；✓answer contains “1901”；✓answer contains “1910”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in en |
| C13 | fact | 汇丰银行那栋老楼门牌是沿江大道多少号？ | direct | direct | pass | ✓expected direct, got direct；✓answer contains “沿江大道143号”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in zh |
| C14 | out_of_scope | that russian orthodox church on Poyang St, when was it listed as protected? | unknown | unknown | pass | ✓expected unknown, got unknown；✓says 暂无确切资料 / No reliable information…；✓answers in en |
| C15 | fact | 德明酒店是哪年公布成文物保护单位的？ | direct | direct | pass | ✓expected direct, got direct；✓answer contains “2003”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in zh |
| C16 | no_evidence | how many guests stayed at deming hotel on its opening night? | unknown | unknown | pass | ✓expected unknown, got unknown；✓says 暂无确切资料 / No reliable information…；✓any related-fact citation is verified (no fabricated source)；✓answers in en |
| C17 | wrong_premise | 上海路天主堂是2019年才列进国家级文保的吧？ | direct | direct | pass | ✓expected direct, got direct；✓answer contains “省级”；✓answer contains “2008”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in zh |
| C18 | fact | Yokohoma bank bldg - what year was it announced as a protected site? | direct | direct | pass | ✓expected direct, got direct；✓answer contains “2006”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in en |
| C19 | no_evidence | 横滨正金银行那栋楼是不是闹鬼？听说晚上有人看见过 | unknown | unknown | pass | ✓expected unknown, got unknown；✓answer contains “暂无确切资料”；✓says 暂无确切资料 / No reliable information…；✓answers in zh |
| C20 | ambiguous | that old bank by the river - what year did it get listed as protected? | clarify | clarify | pass | ✓expected clarify, got clarify；✓answers in en |
| C21 | fact | 那个天主教堂（上海路的）具体在几号？ | direct | direct | pass | ✓expected direct, got direct；✓answer contains “上海路1号”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in zh |
| C22 | wrong_premise | the Citibank building was listed in 2006 together with HSBC, correct? | direct | direct | pass | ✓expected direct, got direct；✓answer contains “2019”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in en |
| C23 | fact | 汉口电话局旧址算哪一级的文物保护单位？ | direct | direct | pass | ✓expected direct, got direct；✓answer contains “省级”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in zh |
| C24 | fact | zanyu drug store - what level of heritage protection does it have? | direct | direct | pass | ✓expected direct, got direct；✓answer contains “provincial”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in en |
| C25 | no_evidence | 听说巴诺夫兄弟俩是因为吵架分家，才把房子分成大巴公小巴公的，真的吗？ | unknown | unknown | pass | ✓expected unknown, got unknown；✓answer contains “暂无确切资料”；✓says 暂无确切资料 / No reliable information…；✓any related-fact citation is verified (no fabricated source)；✓answers in zh |
| C26 | wrong_premise | Xintai bldg is just a municipal level site isnt it | direct | direct | pass | ✓expected direct, got direct；✓answer contains “national”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in en |
| C27 | ambiguous | 鄱阳街上那栋老房子门牌几号？ | clarify | clarify | pass | ✓expected clarify, got clarify；✓answers in zh |
| C28 | no_evidence | what did a bottle of medicine cost at the Zanyu pharmacy in the 1930s? | unknown | unknown | pass | ✓expected unknown, got unknown；✓says 暂无确切资料 / No reliable information…；✓answers in en |
| C29 | fact | 巴公房子当初是谁家盖的？ | direct | direct | pass | ✓expected direct, got direct；✓answer contains “巴诺夫”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in zh |
| C30 | out_of_scope | the Russo-Asiatic bank bldg on Yanjiang Ave (where Soong Ching-ling lived), whats the number? | unknown | unknown | pass | ✓expected unknown, got unknown；✓says 暂无确切资料 / No reliable information…；✓answers in en |
