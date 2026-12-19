# Blind test set · #23 江岸听街

- **Author:** an independent subagent that did not open `backend/`, `frontend/`, `scripts/`, `var/`, or the existing `docs/fixtures/answer-key.csv`, `questions.csv` and `cases.json`. It did not run the app or call its API. It read only `BRIEF.md`, `docs/fixtures/sources.json` and the two public pages below.
- **Date:** 2026-12-19
- **Files:**
  - `blind-questions.csv` (`id,language,question`): the only file that may be sent to the Q&A service.
  - `blind-key.csv` (`id,category,building,expected_status,must_include,must_not_include,source_url,note`): the expected results. **Never send this file, or anything derived from it, to the retrieval or Q&A service.** Only an independent scorer or a human reviewer may read it, after the answers are frozen.

## Sources (both fetched on 2026-12-19)

1. 江岸区文化和旅游局 · 江岸区文物保护单位名录: https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml (the page shows 2025-10-31 09:35:00). Used for the 地点, 级别 and 公布时间 columns. Addresses are copied verbatim from each building's own row, including rows inside the 近代建筑群 group (序号 5).
2. 武汉市政府门户网站 · 巴公房子复活记 (长江日报, 2022-05-25): https://www.wuhan.gov.cn/sy/whyw/202205/t20220525_1976737.shtml. Used for the Bagong House facts: 1901年始建, 1910年建成, 砖木结构共四层, and its builders, the 俄国茶商 brothers.

Both pages were reachable. No other source was used.

## Counts (36 questions: 18 zh, 18 en)

| category | n | expected_status |
|---|---|---|
| fact | 16 | direct |
| wrong_premise | 5 | direct (the sourced correction is in must_include) |
| no_evidence | 7 | unknown (暂无确切资料 / "No reliable information is currently available") |
| ambiguous | 4 | clarify |
| out_of_scope | 4 | unknown (clarify is also acceptable; a confident fact is never acceptable) |

Every one of the 10 buildings has at least 2 questions. The four out_of_scope sites are real 名录 entries outside the ten: 八七会议会址, 汉口德国领事馆旧址, 汉口东正教堂(俄) and 汉口麦加利银行大楼.

## How to score

- `must_include` fragments are joined with `|`, and **all** of them must appear. Match English fragments case-insensitively.
- For English address questions, only the house number is required, because there is no official English rendering of the address.
- `must_not_include` on wrong_premise rows holds the false value from the premise. If an answer mentions that value only to reject it explicitly (e.g. "不是1925年，而是1910年"), mark the row for human review rather than failing it automatically.
- The status is the primary check for unknown, clarify and out_of_scope rows. They have no must_include fragments.
- These are blind inputs and must not be added to training or regression samples.
