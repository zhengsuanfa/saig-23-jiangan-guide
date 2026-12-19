# Blind test set 3 (D01–D30)

- **Author:** an independent subagent that never saw the implementation (backend/, frontend/, scripts/, var/, evidence/) or the earlier test sets (tests/blind/, tests/blind2/, docs/fixtures/answer-key.csv, questions.csv, cases.json). The only project files it read were BRIEF.md and docs/fixtures/sources.json. It did not run the app or call any local port.
- **Date:** 2026-12-19
- **Files:**
  - `blind-questions.csv`: `id,language,question`. This is the only file the system under test may receive.
  - `blind-key.csv`: `id,category,building,expected_status,must_include,must_not_include,source_url,note`
  - `README.md`: this file.

## Hard rule

**`blind-key.csv` must never be sent to the retrieval or Q&A service.** Don't put it in the knowledge base, prompts, retrieval index, alias tables or fixtures, and don't let anyone who changes the business logic read it. Run every question first and freeze the raw answers, citations and retrieved evidence. Only then may a separate scoring program or a human reviewer compare the frozen output with the key. If a failure is found, do not tune the system on these 30 questions and then report this set as a blind result again. A new set is needed for that.

## Running

- Send each question exactly as written; typos (e.g. 横宾, joesph) and colloquialisms are intentional.
- Send every question with no building ID or page context, as a fresh conversation. This matters most for the two `ambiguous` items: the building must not be identifiable.
- Language: answer in the question's language (`zh` / `en`).

## Scoring conventions

- `expected_status`: `direct` | `unknown` | `clarify` (out_of_scope → `unknown`; wrong_premise → `direct` with the corrected value).
- `must_include`: every `|`-separated fragment must appear in the answer (AND). For English answers, match case-insensitively. Fragments are minimal: a year, a house number, one word, or a Chinese name exactly as the source writes it. Notes list acceptable alternative spellings.
- `must_not_include`: none of the fragments may appear. It is empty for wrong_premise items, because a correct reply may repeat the false premise while rejecting it.
- Chinese `unknown` items require the phrase 暂无确切资料, which BRIEF.md requires. English `unknown` items need an explicit no-reliable-information refusal in any wording, with no invented specifics.
- Citations still need human review: every factual claim in a `direct` answer should cite a source that actually supports it.

## Category counts (30 total; 15 zh + 15 en)

| category | count | expected_status |
|---|---|---|
| fact (basic visitor questions: designer, builder, completion, original use, current use, style, former name, address, protection level/year) | 18 | direct |
| wrong_premise | 4 | direct |
| no_evidence (ghost story, exact hour/minute, invented anecdote about a real person, trivia not in public records) | 5 | unknown |
| ambiguous (building not identifiable) | 2 | clarify |
| out_of_scope (a real Jiang'an heritage entry that is not one of the 10) | 1 | unknown |

## Questions per building (ambiguous and out-of-scope items excluded)

| building | questions |
|---|---|
| 巴公房子 | 3 |
| 德明饭店 | 3 |
| 汉口景明大楼 | 3 |
| 汉口新泰大楼 | 2 |
| 汉口赞育药房 | 2 |
| 汉口电话局旧址 | 3 |
| 汉口花旗银行大楼 | 3 |
| 汉口汇丰银行旧址 | 2 |
| 横滨正金银行旧址 | 3 |
| 汉口上海路天主堂 | 3 |

## Sources used for the key (all fetched and read on 2026-12-19)

Only government sites and official media were used.

- 江岸区人民政府 · 江岸区文物保护单位名录: https://www.jiangan.gov.cn/jaxxw/zfxxgk/fdzdgk/shgysy_41394/ggwhtyly/ggwhtyfw/202312/t20231215_2320835.shtml (address, level and publication-year columns; its 时代 column was not used as a completion year)
- 武汉市人民政府门户网站 (repost of 长江日报), 2022-05-25: https://www.wuhan.gov.cn/sy/whyw/202205/t20220525_1976737.shtml
- 武汉市人民政府门户网站 (中共江岸区委宣传部 / 长江网), 2025-08-01: https://www.wuhan.gov.cn/sy/whyw/202508/t20250801_2628418.shtml
- 武汉文明网 (run by 中央文明办 and 武汉市文明办; repost of 楚天都市报), 2019-11-06: http://hbwh.wenming.cn/sense_wh/201911/t20191108_6140219.html
- 中国新闻网, 2019-07-15: https://www.chinanews.com.cn/m/sh/2019/07-15/8894959.shtml
- 人民网 (repost of 中新社), 2015-12-21: http://culture.people.com.cn/n1/2015/1221/c172318-27957682.html
- Hubei Provincial People's Government English portal, 2016-03-09: http://en.hubei.gov.cn/news/newslist/201603/t20160309_801117.shtml
- Hubei Provincial People's Government English portal, 2016-08-02: http://en.hubei.gov.cn/photo_gallery/architecture/201608/t20160802_874490.shtml
- China Daily, 2026-07-02: http://global.chinadaily.com.cn/a/202607/02/WS6a43a016a310986e2b462bcc.html

The following sources were consulted but not cited in the key:

- 武汉市人民政府门户网站, 2025-04-16: https://www.wuhan.gov.cn/sy/whyw/202504/t20250416_2567415.shtml
- 湖北省文化和旅游厅, 2019-12-26: http://wlt.hubei.gov.cn/bmdt/ztzl/zshb/201912/t20191226_1799427.shtml
- Hubei English portal page on the Hankou HSBC building, 2016-08-02: http://en.hubei.gov.cn/photo_gallery/architecture/201608/t20160802_874482.shtml

## Limits and notes

- During authoring, the Wuhan local-gazetteer site (szfzg.wuhan.gov.cn) returned 502 and m.cnhubei.com returned 504. Facts that only appeared in search snippets from those sites were not used as answers.
- Some dates conflict between authoritative sources. Examples are hotel opening years, the HSBC branch-opening and completion years, and one church's house number. Questions were deliberately written to avoid those conflicts. If a system cites a conflicting value with a proper source and flags the conflict, a human reviewer should judge it rather than auto-fail it.
- The `no_evidence` items reflect what this author could find in public records. If a reviewer later finds an authoritative source that answers one of them, re-classify that item; do not count it against the system.
