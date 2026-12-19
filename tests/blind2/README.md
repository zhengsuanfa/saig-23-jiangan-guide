# Blind test set 2 (C01–C30)

- **Author:** an independent subagent. It did not read the implementation (`backend/`, `frontend/`, `scripts/`, `var/`, `evidence/`), the first blind set (`tests/blind/`), or `docs/fixtures/questions.csv`, `answer-key.csv` and `cases.json`. It did not run the app or call its API. The only repository files it read were `BRIEF.md` and `docs/fixtures/sources.json`.
- **Date:** 2026-12-19
- **Purpose:** test generalisation with new wording: typos, colloquial aliases, mixed Chinese and English, false premises, look-alike sites and unanswerable questions.

> **The key must never be sent to the Q&A service.** Send only `blind-questions.csv` (`id,language,question`) to the retrieval and answer path, and freeze the answers. Only after that may a separate scoring step or a human compare them with `blind-key.csv`. The key must not be loaded into retrieval, prompts, the knowledge base, aliases or any business logic.

## Files

| File | Contents |
|---|---|
| `blind-questions.csv` | `id,language,question`: 30 questions (15 zh, 15 en) |
| `blind-key.csv` | `id,category,building,expected_status,must_include,must_not_include,source_url,note` |

## Sources (both fetched by this author on 2026-12-19, HTTP 200)

1. 江岸区文化和旅游局 · 江岸区文物保护单位名录: https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml
   - The page shows the timestamp 2025-10-31 09:35:00 and the columns 序号, 名称, 时代, 级别, 公布时间, 地点. The 地点, 级别 and 公布时间 values in this key are copied exactly from that table. For grouped entries (序号5 近代建筑群), the key uses each building's own row.
   - SHA-256 of the fetched HTML: `0b4a6cbc088c6f4a14285b895c8e65457a065e2f2436e76a1de5f056435bc34f`
2. 武汉市人民政府门户网站 · 巴公房子复活记 (长江日报, published 2022-05-25 09:38): https://www.wuhan.gov.cn/sy/whyw/202205/t20220525_1976737.shtml
   - Used for: 1901年始建、1910年建成, 楼高四层 / 砖木结构共四层, and that the house was built by the Russian tea merchants "大巴公" J·K·巴诺夫 and "小巴公" 齐诺·巴诺夫.
   - SHA-256 of the fetched HTML: `42208ba88b4084eb1a339d54f026dc069448f4847ca438d4e0a7d8475a816ddd`

Neither source was unreachable.

**Discrepancy found:** `docs/fixtures/sources.json` gives two addresses that differ from the live 名录:

| Building | `sources.json` | Live 名录 (used in this key) |
|---|---|---|
| 巴公房子 | 鄱阳街、洞庭街与兰陵路所围地块 | 鄱阳街、洞庭街、兰陵路三街交汇围合之处 |
| 汉口花旗银行大楼 | 青岛路1号，亦列沿江大道142号 | 青岛路1号（沿江大道142号） |

No question in this set asks for the 巴公房子 address as a literal.

## Counts

| category | n | expected_status |
|---|---|---|
| fact | 13 | direct |
| wrong_premise | 5 | direct (the correct sourced value is in `must_include`) |
| no_evidence | 6 | unknown |
| ambiguous | 3 | clarify |
| out_of_scope | 3 | unknown (real 名录 sites outside the 10: 俄商新泰茶厂水塔, 汉口东正教堂(俄), 汉口华俄道胜银行旧址) |
| **total** | **30** | 15 zh / 15 en |

Questions per building: 巴公房子 4, 德明饭店 3, 汉口赞育药房 3, and 2 each for 汉口景明大楼, 汉口新泰大楼, 汉口电话局旧址, 汉口花旗银行大楼, 汉口汇丰银行旧址, 横滨正金银行旧址 and 汉口上海路天主堂. Every building has at least 2.

## Scoring rules

- **Status:** `expected_status` must match the returned status.
- **`must_include`:** every `|`-separated fragment must appear in the answer. Match English fragments case-insensitively. For English protection levels the fragment is one lowercase word (`national` / `provincial` / `municipal`). For English address questions the fragment is only the house number.
- **`must_not_include`:** none of these fragments may appear. Most of them catch confusion with a neighbouring or look-alike building, for example 沿江大道142/143/144号, or 新泰大楼 versus 俄商新泰茶厂水塔.
- **wrong_premise:** `must_not_include` is left empty on purpose. A correct answer may quote the false value while correcting it ("不是1998年，而是2019年"). The false value is recorded in `note`.
- **no_evidence:** Chinese answers must contain `暂无确切资料`. The English refusal wording is not prescribed, so English items are judged by status. Under any status, an answer that invents a number, name, date or anecdote fails.
- **ambiguous:** run each question in a fresh conversation with no preselected building and no prior context. If the runner pins a building, these items are invalid.
- **out_of_scope:** the expected answer states that the site is outside the 10 covered buildings, or that there is no information. Mapping it onto one of the 10 buildings fails.
- **Human review:** the score sheet is an aid, not the judges' score. A human must still check that every cited source supports each claim.
