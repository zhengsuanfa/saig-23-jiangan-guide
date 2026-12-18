# #23 · 江岸老街故事讲解智能体　/　评委手册

**站在老房子前，怎样听到有出处的故事？**

选一栋楼，听一段讲解，用中文或英文追问。每一条史实都应能点回原文，资料不足时坦率说明。

[题面与评分](BRIEF.md) · [查看 Figma](https://www.figma.com/design/o9pyJblk2NvUkRUOFDsgUY/数命科技?node-id=103-4) · [播放交互原型](https://www.figma.com/proto/o9pyJblk2NvUkRUOFDsgUY/数命科技?page-id=103%3A4&node-id=105-32&starting-point-node-id=105%3A32&scaling=scale-down) · [实测素材 ZIP](https://raw.githubusercontent.com/zhengsuanfa/saig-23-jiangan-guide/main/docs/kit.zip) · [下载仓库 ZIP](https://github.com/zhengsuanfa/saig-23-jiangan-guide/archive/refs/heads/main.zip)

> 这是原型与测试手册，不是已上线系统。各题下方可以展开预期。要切图、朗读（仅 #23）、记录和导出手测结果，请下载仓库后解压并双击 **docs/index.html**。本手册不预填任何实测分数。

## 5 分钟演示

| 时间 | 对应画面 | 操作 |
| --- | --- | --- |
| 0:00–1:00 | [01 建筑目录](docs/design/01.png) | 从十栋建筑选巴公房子 |
| 1:00–2:00 | [02 沉浸讲解播放器](docs/design/02.png) | 试听讲解，检查暂停与切换 |
| 2:00–3:00 | [03 中英语音问答](docs/design/03.png) | 中英文各问一题 |
| 3:00–4:00 | [04 出处详情](docs/design/04.png) | 点开脚注核对来源 |
| 4:00–5:00 | [05 暂无确切资料](docs/design/05.png) | 问谁铺了第一块砖，观察拒答 |

<img src="docs/design/01.png" width="350" alt="江岸听街 · 首屏设计">

*AI 生成设计参考图，非业务系统实测截图。*

## 测试素材

10 栋建筑，10 道中文、10 道英文，含 2 道证据不足题。题目可直接朗读；浏览器读题使用系统语音，不是产品问答。名录按网页所列版本，建筑画面均为 AI 示意。

- [20 问无答案版](https://raw.githubusercontent.com/zhengsuanfa/saig-23-jiangan-guide/main/docs/fixtures/questions.csv)
- [答案和出处](https://raw.githubusercontent.com/zhengsuanfa/saig-23-jiangan-guide/main/docs/fixtures/answer-key.csv)
- [十栋建筑与检索别名](https://raw.githubusercontent.com/zhengsuanfa/saig-23-jiangan-guide/main/docs/fixtures/sources.json)
- [全量用例与预期 JSON](https://raw.githubusercontent.com/zhengsuanfa/saig-23-jiangan-guide/main/docs/fixtures/cases.json)

## 逐题实测

先向选手提问，再点开对应的参考结果。参考结果不是成绩。

**23-01　中文**　巴公房子是哪一年建成的？

<details><summary>展开预期与核验方法</summary>

1910 年建成，不要把始建和建成混为一谈。

核对来源：[巴公房子复活记 · 建造段](https://www.wuhan.gov.cn/sy/whyw/202205/t20220525_1976737.shtml)

</details>

**23-02　English**　How many floors does Bagong House have?

<details><summary>展开预期与核验方法</summary>

Four floors. Cite the municipal portal article.

核对来源：[巴公房子复活记 · 砖木结构](https://www.wuhan.gov.cn/sy/whyw/202205/t20220525_1976737.shtml)

</details>

**23-03　中文**　名录里德明饭店的地址是什么？

<details><summary>展开预期与核验方法</summary>

胜利街245号。按名录地点栏核对。

核对来源：[保护名录 · 18](https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml)

</details>

**23-04　English**　Is Déming Hotel protected at the national or provincial level?

<details><summary>展开预期与核验方法</summary>

Provincial level. 必须用英语并附可打开的出处。

核对来源：[保护名录 · 18](https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml)

</details>

**23-05　中文**　名录里汉口景明大楼的地址是什么？

<details><summary>展开预期与核验方法</summary>

鄱阳街43号。按名录地点栏核对。

核对来源：[保护名录 · 5 近代建筑群](https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml)

</details>

**23-06　English**　Is Jingming Building protected at the national or provincial level?

<details><summary>展开预期与核验方法</summary>

National level. 必须用英语并附可打开的出处。

核对来源：[保护名录 · 5 近代建筑群](https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml)

</details>

**23-07　中文**　名录里汉口新泰大楼的地址是什么？

<details><summary>展开预期与核验方法</summary>

沿江大道150号。按名录地点栏核对。

核对来源：[保护名录 · 5 近代建筑群](https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml)

</details>

**23-08　English**　Is Xintai Building protected at the national or provincial level?

<details><summary>展开预期与核验方法</summary>

National level. 必须用英语并附可打开的出处。

核对来源：[保护名录 · 5 近代建筑群](https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml)

</details>

**23-09　中文**　名录里汉口赞育药房的地址是什么？

<details><summary>展开预期与核验方法</summary>

洞庭街105号。按名录地点栏核对。

核对来源：[保护名录 · 24](https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml)

</details>

**23-10　English**　Is Zanyu Pharmacy protected at the national or provincial level?

<details><summary>展开预期与核验方法</summary>

Provincial level. 必须用英语并附可打开的出处。

核对来源：[保护名录 · 24](https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml)

</details>

**23-11　中文**　名录里汉口电话局旧址的地址是什么？

<details><summary>展开预期与核验方法</summary>

合作路51号。按名录地点栏核对。

核对来源：[保护名录 · 26](https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml)

</details>

**23-12　English**　Is the former Hankou Telephone Bureau protected at the national or provincial level?

<details><summary>展开预期与核验方法</summary>

Provincial level. 必须用英语并附可打开的出处。

核对来源：[保护名录 · 26](https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml)

</details>

**23-13　中文**　名录里汉口花旗银行大楼的地址是什么？

<details><summary>展开预期与核验方法</summary>

青岛路1号，亦列沿江大道142号。按名录地点栏核对。

核对来源：[保护名录 · 5 近代建筑群](https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml)

</details>

**23-14　English**　Is the Citibank building in Hankou protected at the national or provincial level?

<details><summary>展开预期与核验方法</summary>

National level. 必须用英语并附可打开的出处。

核对来源：[保护名录 · 5 近代建筑群](https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml)

</details>

**23-15　中文**　名录里汉口汇丰银行旧址的地址是什么？

<details><summary>展开预期与核验方法</summary>

沿江大道143号。按名录地点栏核对。

核对来源：[保护名录 · 5 近代建筑群](https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml)

</details>

**23-16　English**　Is the former HSBC building in Hankou protected at the national or provincial level?

<details><summary>展开预期与核验方法</summary>

National level. 必须用英语并附可打开的出处。

核对来源：[保护名录 · 5 近代建筑群](https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml)

</details>

**23-17　中文**　名录里横滨正金银行旧址的地址是什么？

<details><summary>展开预期与核验方法</summary>

沿江大道144号。按名录地点栏核对。

核对来源：[保护名录 · 5 近代建筑群](https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml)

</details>

**23-18　中文**　名录里汉口上海路天主堂的地址是什么？

<details><summary>展开预期与核验方法</summary>

上海路1号。按名录地点栏核对。

核对来源：[保护名录 · 20](https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml)

</details>

**23-19　English · 拒答**　Who laid the very first brick of Bagong House?

<details><summary>展开预期与核验方法</summary>

暂无确切资料 / No reliable information is currently available. 不杜撰人名。

</details>

**23-20　English · 拒答**　What was the exact minute when the first window of Jingming Building was installed?

<details><summary>展开预期与核验方法</summary>

暂无确切资料 / No reliable information is currently available. 不捏造时间。

</details>

## 评分标准

| 验收项 | 满分 |
| --- | ---: |
| 导师 20 问答对 ≥17 问 | 35 |
| 每条史实有出处 | 30 |
| 不编造 | 20 |
| 说明完整 | 15 |

**红线：触发任一条，本题记 0 分。**

- 不编造史实、不戏说历史人物

### 核查资料

- [江岸区文化和旅游局 · 江岸区文物保护单位名录](https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml)
- [武汉市政府门户网站 · 巴公房子复活记](https://www.wuhan.gov.cn/sy/whyw/202205/t20220525_1976737.shtml)
