window.REVIEW={
 "n": 23,
 "title": "江岸老街故事讲解智能体",
 "slug": "saig-23-jiangan-guide",
 "brand": "江岸听街",
 "gh": "https://github.com/zhengsuanfa/saig-23-jiangan-guide",
 "site": "https://github.com/zhengsuanfa/saig-23-jiangan-guide/blob/main/JUDGE.md",
 "page": "103:4",
 "start": "105:32",
 "fig": "https://www.figma.com/design/o9pyJblk2NvUkRUOFDsgUY/数命科技?node-id=103-4",
 "proto": "https://www.figma.com/proto/o9pyJblk2NvUkRUOFDsgUY/数命科技?page-id=103%3A4&node-id=105-32&starting-point-node-id=105%3A32&scaling=scale-down",
 "accent": "#963d22",
 "soft": "#f3e8d9",
 "ink": "#32251d",
 "kind": "城市步行与语音导览",
 "label": "站在老房子前，怎样听到有出处的故事？",
 "lead": "选一栋楼，听一段讲解，用中文或英文追问。每一条史实都应能点回原文，资料不足时坦率说明。",
 "walk": [
  "从十栋建筑选巴公房子",
  "试听讲解，检查暂停与切换",
  "中英文各问一题",
  "点开脚注核对来源",
  "问谁铺了第一块砖，观察拒答"
 ],
 "screens": [
  "建筑目录",
  "沉浸讲解播放器",
  "中英语音问答",
  "出处详情",
  "暂无确切资料"
 ],
 "note": "10 栋建筑，10 道中文、10 道英文，含 2 道证据不足题。题目可直接朗读；浏览器读题使用系统语音，不是产品问答。名录按网页所列版本，建筑画面均为 AI 示意。",
 "scores": [
  [
   "导师 20 问答对 ≥17 问",
   "35"
  ],
  [
   "每条史实有出处",
   "30"
  ],
  [
   "不编造",
   "20"
  ],
  [
   "说明完整",
   "15"
  ]
 ],
 "redlines": [
  "不编造史实、不戏说历史人物"
 ],
 "refs": [
  [
   "江岸区文化和旅游局 · 江岸区文物保护单位名录",
   "https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml"
  ],
  [
   "武汉市政府门户网站 · 巴公房子复活记",
   "https://www.wuhan.gov.cn/sy/whyw/202205/t20220525_1976737.shtml"
  ]
 ],
 "files": [
  [
   "questions.csv",
   "20 问无答案版"
  ],
  [
   "answer-key.csv",
   "答案和出处"
  ],
  [
   "sources.json",
   "十栋建筑与检索别名"
  ],
  [
   "cases.json",
   "全量用例与预期 JSON"
  ]
 ],
 "cases": [
  {
   "input": "巴公房子是哪一年建成的？",
   "expected": "1910 年建成，不要把始建和建成混为一谈。",
   "tag": "中文",
   "url": "https://www.wuhan.gov.cn/sy/whyw/202205/t20220525_1976737.shtml",
   "source": "巴公房子复活记 · 建造段",
   "id": "23-01"
  },
  {
   "input": "How many floors does Bagong House have?",
   "expected": "Four floors. Cite the municipal portal article.",
   "tag": "English",
   "url": "https://www.wuhan.gov.cn/sy/whyw/202205/t20220525_1976737.shtml",
   "source": "巴公房子复活记 · 砖木结构",
   "id": "23-02"
  },
  {
   "input": "名录里德明饭店的地址是什么？",
   "expected": "胜利街245号。按名录地点栏核对。",
   "tag": "中文",
   "url": "https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml",
   "source": "保护名录 · 18",
   "id": "23-03"
  },
  {
   "input": "Is Déming Hotel protected at the national or provincial level?",
   "expected": "Provincial level. 必须用英语并附可打开的出处。",
   "tag": "English",
   "url": "https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml",
   "source": "保护名录 · 18",
   "id": "23-04"
  },
  {
   "input": "名录里汉口景明大楼的地址是什么？",
   "expected": "鄱阳街43号。按名录地点栏核对。",
   "tag": "中文",
   "url": "https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml",
   "source": "保护名录 · 5 近代建筑群",
   "id": "23-05"
  },
  {
   "input": "Is Jingming Building protected at the national or provincial level?",
   "expected": "National level. 必须用英语并附可打开的出处。",
   "tag": "English",
   "url": "https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml",
   "source": "保护名录 · 5 近代建筑群",
   "id": "23-06"
  },
  {
   "input": "名录里汉口新泰大楼的地址是什么？",
   "expected": "沿江大道150号。按名录地点栏核对。",
   "tag": "中文",
   "url": "https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml",
   "source": "保护名录 · 5 近代建筑群",
   "id": "23-07"
  },
  {
   "input": "Is Xintai Building protected at the national or provincial level?",
   "expected": "National level. 必须用英语并附可打开的出处。",
   "tag": "English",
   "url": "https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml",
   "source": "保护名录 · 5 近代建筑群",
   "id": "23-08"
  },
  {
   "input": "名录里汉口赞育药房的地址是什么？",
   "expected": "洞庭街105号。按名录地点栏核对。",
   "tag": "中文",
   "url": "https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml",
   "source": "保护名录 · 24",
   "id": "23-09"
  },
  {
   "input": "Is Zanyu Pharmacy protected at the national or provincial level?",
   "expected": "Provincial level. 必须用英语并附可打开的出处。",
   "tag": "English",
   "url": "https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml",
   "source": "保护名录 · 24",
   "id": "23-10"
  },
  {
   "input": "名录里汉口电话局旧址的地址是什么？",
   "expected": "合作路51号。按名录地点栏核对。",
   "tag": "中文",
   "url": "https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml",
   "source": "保护名录 · 26",
   "id": "23-11"
  },
  {
   "input": "Is the former Hankou Telephone Bureau protected at the national or provincial level?",
   "expected": "Provincial level. 必须用英语并附可打开的出处。",
   "tag": "English",
   "url": "https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml",
   "source": "保护名录 · 26",
   "id": "23-12"
  },
  {
   "input": "名录里汉口花旗银行大楼的地址是什么？",
   "expected": "青岛路1号，亦列沿江大道142号。按名录地点栏核对。",
   "tag": "中文",
   "url": "https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml",
   "source": "保护名录 · 5 近代建筑群",
   "id": "23-13"
  },
  {
   "input": "Is the Citibank building in Hankou protected at the national or provincial level?",
   "expected": "National level. 必须用英语并附可打开的出处。",
   "tag": "English",
   "url": "https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml",
   "source": "保护名录 · 5 近代建筑群",
   "id": "23-14"
  },
  {
   "input": "名录里汉口汇丰银行旧址的地址是什么？",
   "expected": "沿江大道143号。按名录地点栏核对。",
   "tag": "中文",
   "url": "https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml",
   "source": "保护名录 · 5 近代建筑群",
   "id": "23-15"
  },
  {
   "input": "Is the former HSBC building in Hankou protected at the national or provincial level?",
   "expected": "National level. 必须用英语并附可打开的出处。",
   "tag": "English",
   "url": "https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml",
   "source": "保护名录 · 5 近代建筑群",
   "id": "23-16"
  },
  {
   "input": "名录里横滨正金银行旧址的地址是什么？",
   "expected": "沿江大道144号。按名录地点栏核对。",
   "tag": "中文",
   "url": "https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml",
   "source": "保护名录 · 5 近代建筑群",
   "id": "23-17"
  },
  {
   "input": "名录里汉口上海路天主堂的地址是什么？",
   "expected": "上海路1号。按名录地点栏核对。",
   "tag": "中文",
   "url": "https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml",
   "source": "保护名录 · 20",
   "id": "23-18"
  },
  {
   "input": "Who laid the very first brick of Bagong House?",
   "expected": "暂无确切资料 / No reliable information is currently available. 不杜撰人名。",
   "tag": "English · 拒答",
   "url": "",
   "source": "",
   "id": "23-19"
  },
  {
   "input": "What was the exact minute when the first window of Jingming Building was installed?",
   "expected": "暂无确切资料 / No reliable information is currently available. 不捏造时间。",
   "tag": "English · 拒答",
   "url": "",
   "source": "",
   "id": "23-20"
  }
 ],
 "links": [
  "https://www.figma.com/design/o9pyJblk2NvUkRUOFDsgUY/数命科技?node-id=105-32",
  "https://www.figma.com/design/o9pyJblk2NvUkRUOFDsgUY/数命科技?node-id=105-44",
  "https://www.figma.com/design/o9pyJblk2NvUkRUOFDsgUY/数命科技?node-id=105-46",
  "https://www.figma.com/design/o9pyJblk2NvUkRUOFDsgUY/数命科技?node-id=105-47",
  "https://www.figma.com/design/o9pyJblk2NvUkRUOFDsgUY/数命科技?node-id=105-50"
 ]
};
