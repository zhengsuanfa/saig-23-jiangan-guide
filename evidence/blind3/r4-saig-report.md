# 独立盲测报告（30 题）

题目由未接触实现的子代理依据公开来源编写（见 tests/blind/README.md）。先由 `scripts/run_blind.py` 只发送问题并冻结真实回答，
再由 `scripts/score_blind.py` 独立读取答案表评分。自动判定只看客观项；需要判断的标“待人工”。**这不是老师打分，也不预示现场成绩。**

- 冻结时间：2026-12-19T04:53:08+00:00 · 环境：{'env': 'development', 'version': '0.9.0', 'git': 'ab0a990'} · 知识库：kb-639719734bff · 模式：real-local · 请求路径：saig
- 实际回答路径：rule_fallback 2 · saig 14 · saig_nlu_template 14 · 本次 SAIG 网关调用 46 次
- 结果：通过 16 · 失败 14 · 待人工 0 · 阻塞 0
- 错误拒答（应答却拒答）：2 · 越界作答（应拒答/澄清却直接作答）：0
- 其中“只因未引用答案表指定的那一篇来源”而失败：12 题（仍计为失败，单列供人工复核）
- 直接回答 20 题，其中每句事实带已核验引用：20

| 类别 | 通过 | 失败 | 待人工 |
|---|---|---|---|
| ambiguous | 2 | 0 | 0 |
| fact | 7 | 11 | 0 |
| no_evidence | 5 | 0 | 0 |
| out_of_scope | 1 | 0 | 0 |
| wrong_premise | 1 | 3 | 0 |

| 题号 | 类别 | 问题 | 期望 | 实际 | 判定 | 依据 |
|---|---|---|---|---|---|---|
| D01 | fact | 景明大楼是哪家设计的？ | direct | direct | fail | ✓expected direct, got direct；✓answer contains “景明洋行”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✗cites the source named in the key；✓answers in zh |
| D02 | fact | what was ba gong house originally used for? | direct | direct | fail | ✓expected direct, got direct；✓answer contains “apartment”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✗cites the source named in the key；✓answers in en |
| D03 | fact | HSBC老楼现在是哪家银行在用？ | direct | direct | pass | ✓expected direct, got direct；✓answer contains “光大银行”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in zh |
| D04 | out_of_scope | what about the old Russo-Chinese Bank building where Song Qingling lived, when was it built? | unknown | unknown | pass | ✓expected unknown, got unknown；✓says 暂无确切资料 / No reliable information…；✓answers in en |
| D05 | wrong_premise | 德明饭店当年是开在英租界里的吧？ | direct | unknown | fail | ✗expected direct, got unknown；✗answer contains “法租界”；✓answers in zh |
| D06 | fact | who designed st joesph's cathedral on shanghai road? | direct | unknown | fail | ✗expected direct, got unknown；✗answer contains “Vaudagna”；✓any related-fact citation is verified (no fabricated source)；✓answers in en |
| D07 | no_evidence | how many phone calls did the Hankou Telephone Bureau put through on its very first day? | unknown | unknown | pass | ✓expected unknown, got unknown；✓says 暂无确切资料 / No reliable information…；✓answers in en |
| D08 | fact | 新泰大楼以前是做啥生意的 | direct | direct | fail | ✓expected direct, got direct；✓answer contains “茶”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✗cites the source named in the key；✓answers in zh |
| D09 | fact | when was the Yokohama Specie Bank building in hankou completed? | direct | direct | fail | ✓expected direct, got direct；✓answer contains “1921”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✗cites the source named in the key；✓answers in en |
| D10 | no_evidence | 听说宋庆龄在花旗银行大楼那部老电梯里被困过，是哪一年的事？ | unknown | unknown | pass | ✓expected unknown, got unknown；✓answer contains “暂无确切资料”；✓says 暂无确切资料 / No reliable information…；✓answers in zh |
| D11 | wrong_premise | Zanyu Pharmacy is a national-level heritage site, isn't it? | direct | direct | pass | ✓expected direct, got direct；✓answer contains “provincial”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in en |
| D12 | fact | 巴公房子是谁盖滴呀？ | direct | direct | pass | ✓expected direct, got direct；✓answer contains “巴诺夫”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in zh |
| D13 | ambiguous | hi what is this building and when was it built? | clarify | clarify | pass | ✓expected clarify, got clarify；✓answers in en |
| D14 | fact | what architectural style is the Deming Hotel? looks kinda european | direct | direct | fail | ✓expected direct, got direct；✓answer contains “French”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✗cites the source named in the key；✓answers in en |
| D15 | fact | 汉口电话局旧址是哪年公布为省级文保单位的？ | direct | direct | pass | ✓expected direct, got direct；✓answer contains “2008”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in zh |
| D16 | no_evidence | What exact time, hour and minute, did the Jingming Building officially open? | unknown | unknown | pass | ✓expected unknown, got unknown；✓says 暂无确切资料 / No reliable information…；✓answers in en |
| D17 | fact | 横宾正金银行旧址在沿江大道几号？ | direct | direct | pass | ✓expected direct, got direct；✓answer contains “144”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in zh |
| D18 | fact | citibank building in hankou - what architecture style is it? | direct | direct | fail | ✓expected direct, got direct；✓answer contains “Greek”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✗cites the source named in the key；✓answers in en |
| D19 | no_evidence | 上海路天主堂第一任神父最爱吃什么菜？ | unknown | unknown | pass | ✓expected unknown, got unknown；✓answer contains “暂无确切资料”；✓says 暂无确切资料 / No reliable information…；✓answers in zh |
| D20 | wrong_premise | xintai building was built in 1874 right? so it's like 150 yrs old | direct | direct | fail | ✓expected direct, got direct；✓answer contains “1924”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✗cites the source named in the key；✓answers in en |
| D21 | fact | 赞育药房具体在哪条街几号 | direct | direct | pass | ✓expected direct, got direct；✓answer contains “洞庭街”；✓answer contains “105”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in zh |
| D22 | fact | old HSBC building on yanjiang ave, what's the street number? | direct | direct | pass | ✓expected direct, got direct；✓answer contains “143”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in en |
| D23 | no_evidence | is bagong house haunted?? which room is the ghost in lol | unknown | unknown | pass | ✓expected unknown, got unknown；✓says 暂无确切资料 / No reliable information…；✓answers in en |
| D24 | fact | 德明饭店后来改名叫啥了 | direct | direct | fail | ✓expected direct, got direct；✓answer contains “江汉饭店”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✗cites the source named in the key；✓answers in zh |
| D25 | ambiguous | 沿江大道上这栋老银行大楼是谁设计的？ | clarify | clarify | pass | ✓expected clarify, got clarify；✓answers in zh |
| D26 | fact | where exactly is the old hankou telephone bureau? street and number pls | direct | direct | pass | ✓expected direct, got direct；✓answer contains “51”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✓cites the source named in the key；✓answers in en |
| D27 | wrong_premise | 正金是日本的银行，那这楼肯定是日本建筑师设计的吧？ | direct | direct | fail | ✓expected direct, got direct；✓answer contains “海明斯”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✗cites the source named in the key；✓answers in zh |
| D28 | fact | when was the Jingming bldg finished? | direct | direct | fail | ✓expected direct, got direct；✓answer contains “1921”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✗cites the source named in the key；✓answers in en |
| D29 | fact | 花旗银行大楼当年是哪个营造厂盖的 | direct | direct | fail | ✓expected direct, got direct；✓answer contains “魏清记”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✗cites the source named in the key；✓answers in zh |
| D30 | fact | 上海路天主堂哪年建成的？ | direct | direct | fail | ✓expected direct, got direct；✓answer contains “1876”；✓every fact sentence carries a citation；✓citations have verified excerpt + URL；✗cites the source named in the key；✓answers in zh |
