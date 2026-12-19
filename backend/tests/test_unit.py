"""U-xx: pure unit tests (text normalisation, retrieval routing, composer validation, evaluator parsing, jobs)."""
import copy

import pytest

from app import evaluator
from app.textnorm import detect_lang, norm, numbers_in, years_in


def test_U01_norm_folds_accents_and_case():
    assert norm("Déming Hotel") == norm("deming hotel")
    assert "bagong" in norm("BAGONG House's")


def test_U02_detect_lang():
    assert detect_lang("巴公房子是哪年建成的？") == "zh"
    assert detect_lang("How many floors does Bagong House have?") == "en"


def test_U03_numbers_in_handles_wan_and_commas():
    assert 560000 in numbers_in("56万块砖")
    assert 8000 in numbers_in("8,000 bricks")
    assert years_in("1901年始建，1910年建成") == {1901, 1910}


def test_U04_key_fragments_exclude_grader_instructions():
    assert evaluator.key_fragments("1910 年建成，不要把始建和建成混为一谈。") == ["1910 年建成"]
    assert evaluator.key_instructions("1910 年建成，不要把始建和建成混为一谈。") == ["不要把始建和建成混为一谈"]
    assert evaluator.key_fragments("青岛路1号，亦列沿江大道142号。按名录地点栏核对。") == ["青岛路1号", "沿江大道142号"]


def test_U05_score_item_refusal_requires_no_citation():
    key = {"expected": "暂无确切资料 / No reliable information is currently available. 不杜撰人名。", "url": ""}
    bad = {"status": "unknown", "answer": "暂无确切资料。", "citations": [{"url": "x"}], "language": "zh", "claims": []}
    r = evaluator.score_item("23-19", "中文 · 拒答", bad, 200, key)
    assert r["verdict"] == "fail"
    good = dict(bad, citations=[])
    assert evaluator.score_item("23-19", "中文 · 拒答", good, 200, key)["verdict"] == "pass"
    # grader instructions are surfaced for human review, never auto-passed
    manual = [c for c in evaluator.score_item("23-19", "中文", good, 200, key)["checks"] if c.get("manual")]
    assert manual and all(c["ok"] is None for c in manual)


def test_U06_score_item_blocked_and_no_key():
    assert evaluator.score_item("x", "zh", None, 503, {"expected": "1910", "url": ""})["verdict"] == "blocked"
    assert evaluator.score_item("x", "zh", {"status": "direct"}, 200, None)["verdict"] == "needs_review"


@pytest.fixture()
def kb(conn):
    from app import kb as kbmod
    return kbmod.load(conn, force=True)


def _ask(kb, q, lang="zh", req=None, ctx=None, last=None, focus=None):
    from app.compose import compose, validate
    from app.retrieval import retrieve
    r = retrieve(kb, q, lang, req, ctx, last, focus)
    c = compose(kb, r)
    validate(kb, c)
    return r, c


def test_U07_pronoun_uses_page_building(kb):
    r, c = _ask(kb, "它是哪一年建成的？", req="bagong")
    assert r.building_id == "bagong" and c.status == "direct"
    assert any("1910" in cl.text for cl in c.claims)


def test_U08_generic_bank_needs_clarification(kb):
    r, c = _ask(kb, "那家银行在哪？", req="bagong")
    assert c.status == "clarify"
    assert {o["building_id"] for o in c.clarify_options} == {"citibank", "hsbc", "yokohama"}
    r2, c2 = _ask(kb, "那家银行在哪？", req="bagong", focus="hsbc")
    assert r2.building_id == "hsbc" and c2.status == "direct"


def test_U09_two_buildings_mentioned_clarify(kb):
    _, c = _ask(kb, "巴公房子和德明饭店哪个更高？", req="bagong")
    assert c.status == "clarify"


def test_U10_out_of_scope_site(kb):
    r, c = _ask(kb, "新泰茶厂水塔在哪？")
    assert r.out_of_scope and c.status == "unknown"
    assert not c.citations


def test_U11_invention_bait_refused(kb):
    for q in ("第一块砖是谁铺的？", "巴公房子闹鬼的故事讲一下", "巴公兄弟的私生活怎么样？"):
        _, c = _ask(kb, q, req="bagong")
        assert c.status == "unknown", q
        assert "暂无确切资料" in c.claims[0].text


def test_U12_wrong_year_premise_corrected(kb):
    _, c = _ask(kb, "巴公房子是1901年建成的吗？", req="bagong")
    text = "".join(cl.text for cl in c.claims)
    assert "1910" in text and "与资料不符" in text


def test_U13_spelling_variants(kb):
    for q in ("Where is the Deming Hotel?", "Where is Déming Hotel?", "where is the jingming building"):
        r, c = _ask(kb, q, lang="en")
        assert r.building_id in ("deming", "jingming") and c.status == "direct", q


def test_U14_building_switch_resets_context(kb):
    r, c = _ask(kb, "那德明饭店呢？", req="bagong", ctx="bagong", last="floors")
    assert r.building_id == "deming" and r.context_reset


def test_U15_validator_rejects_unsourced_numbers(kb):
    from app.compose import ValidationError, compose, validate
    from app.retrieval import retrieve
    r = retrieve(kb, "巴公房子是哪一年建成的？", "zh", "bagong", None, None)
    c = compose(kb, r)
    bad = copy.deepcopy(c)
    for cl in bad.claims:
        if cl.kind == "fact":
            cl.text = cl.text.replace("1910", "1911")
    with pytest.raises(ValidationError):
        validate(kb, bad)
    bad2 = copy.deepcopy(c)
    for cl in bad2.claims:
        cl.markers = []
    with pytest.raises(ValidationError):
        validate(kb, bad2)


def test_U16_jobs_recover_stale_and_backoff(conn):
    """A running job whose worker died (stale heartbeat) is re-queued; a failure is retried with exponential backoff."""
    from app import jobs
    from app.db import new_id, now_iso
    jid = new_id("job")
    conn.execute("INSERT INTO job(id, type, status, payload_json, attempts, max_attempts, run_after, created_at, updated_at, heartbeat_at)"
                 " VALUES (?, 'test.noop', 'running', '{}', 1, 3, ?, ?, ?, '2000-01-01T00:00:00+00:00')",
                 (jid, now_iso(3600), now_iso(), now_iso()))
    try:
        assert jobs.recover_stale(conn) >= 1
        assert conn.execute("SELECT status FROM job WHERE id=?", (jid,)).fetchone()[0] == "queued"
        assert jobs.fail(conn, jid, "boom") == "queued"
        row = conn.execute("SELECT status, run_after, error FROM job WHERE id=?", (jid,)).fetchone()
        assert row["run_after"] > now_iso() and row["error"] == "boom"
        conn.execute("UPDATE job SET attempts=3 WHERE id=?", (jid,))
        assert jobs.fail(conn, jid, "boom again") == "failed"
    finally:
        conn.execute("DELETE FROM job WHERE id=?", (jid,))


# regressions found by the first independent blind run (reworded on other buildings, not the blind questions)
def test_U17_address_premise_checked(kb):
    _, c = _ask(kb, "德明饭店是在胜利街100号吗？")
    t = " ".join(cl.text for cl in c.claims)
    assert c.status == "direct" and "与资料不符" in t and "胜利街245号" in t
    _, c2 = _ask(kb, "Is the Deming Hotel at 245 Shengli Street?", lang="en")
    assert c2.claims[0].text == "Yes."


def test_U18_only_is_not_a_superlative_in_level_premise(kb):
    _, c = _ask(kb, "The HSBC building is only provincial-level, isn't it?", lang="en")
    assert c.status == "direct" and "not provincial" in c.claims[0].text


def test_U19_who_built_maps_to_builder(kb):
    r, c = _ask(kb, "Who had Bagong House constructed?", lang="en")
    assert c.status == "direct" and all(f.attribute == "builder" for f in r.facts)


def test_U20_listing_year_premise(kb):
    _, c = _ask(kb, "德明饭店是1990年被公布为文物保护单位的吗？")
    t = " ".join(cl.text for cl in c.claims)
    assert "与资料不符" in t and "公布时间" in t


def test_U21_protection_status_wording(kb):
    _, c = _ask(kb, "What is the heritage status of the Jingming Building?", lang="en")
    assert c.status == "direct" and "national" in " ".join(cl.text for cl in c.claims).lower()


def test_U22_english_named_site_outside_scope(kb):
    r, c = _ask(kb, "When was the British Consulate in Hankou built?", lang="en")
    assert r.out_of_scope and c.status == "unknown" and not c.citations


# regressions from the second independent blind set (reworded, other buildings where possible)
def test_U23_english_name_of_other_listed_site_is_out_of_scope(kb):
    for q in ("When was the old Orthodox church built?", "Where is the Chartered Bank building?", "How tall is the Bank of China branch?"):
        r, c = _ask(kb, q, lang="en")
        assert r.out_of_scope and c.status == "unknown" and not c.citations, q


def test_U24_one_letter_misspelling_of_a_name(kb):
    r, c = _ask(kb, "Where is the Yokohamma Specie bank?", lang="en")
    assert r.building_id == "yokohama" and c.status == "direct"
    r, c = _ask(kb, "When was the Jingmin Building listed?", lang="en")
    assert r.building_id in ("jingming", None)  # 'jingmin' is 1 edit from 'jingming' -> fixed


def test_U25_house_number_wording(kb):
    _, c = _ask(kb, "赞育药房是几号？")
    assert c.status == "direct" and "洞庭街105号" in " ".join(cl.text for cl in c.claims)
    _, c = _ask(kb, "What number is the HSBC building on Yanjiang Avenue?", lang="en")
    assert c.status == "direct" and "143" in " ".join(cl.text for cl in c.claims)


def test_U26_comparison_mention_is_not_a_second_subject(kb):
    r, c = _ask(kb, "Was the Xintai Building listed in the same year as HSBC?", lang="en")
    assert r.building_id == "xintai" and c.status == "direct"
    r, _ = _ask(kb, "德明饭店和汇丰银行一样是国家级吗？")
    assert r.building_id == "deming"


def test_U27_why_questions_without_a_recorded_reason_are_refused(kb):
    _, c = _ask(kb, "为什么德明饭店要建在胜利街？")
    assert c.status == "unknown" and "暂无确切资料" in c.claims[0].text


def test_U28_premise_year_found_in_another_source_is_reported_as_disagreement(kb):
    _, c = _ask(kb, "Was the Citibank building listed in 2006?", lang="en")
    t = " ".join(cl.text for cl in c.claims)
    assert c.status == "direct" and "different years" in t and "2019" in t and "2006" in t


def test_U29_whose_family_built(kb):
    r, c = _ask(kb, "巴公房子是谁家修的？")
    assert c.status == "direct" and all(f.attribute == "builder" for f in r.facts)


# refusal must name the slot actually asked (or stay generic) — reported by the coordinator's independent check
def _text(c):
    return " ".join(cl.text for cl in c.claims)


def test_U30_present_day_use_is_current_use_not_original(kb):
    r, c = _ask(kb, "电话局旧址今天是做什么用的？")
    assert [a[0] for a in r.attributes][:1] == ["current_use"]
    if c.status == "unknown":
        assert "现状用途" in _text(c) and "原始用途" not in _text(c)


def test_U31_height_in_metres_is_not_number_of_floors(kb):
    r, c = _ask(kb, "How many metres high is the Zanyu Pharmacy?", lang="en")
    assert "floors" not in [a[0] for a in r.attributes]
    if c.status == "unknown":
        assert "the height" in _text(c) and "number of floors" not in _text(c)


def test_U32_building_name_words_do_not_trigger_slots(kb):
    r, c = _ask(kb, "Did any famous writer stay at the Deming Hotel in 1930?", lang="en")
    assert "current_use" not in [a[0] for a in r.attributes]
    assert c.status == "unknown" and "current use" not in _text(c)


def test_U33_several_missing_slots_get_a_generic_refusal(kb):
    from app.compose import compose
    from app.retrieval import retrieve
    r = retrieve(kb, "赞育药房的高度和风格？", "zh", None, None, None)
    if r.facts:
        return
    c = compose(kb, r)
    assert "这一细节" in _text(c) or len(set(r.missing_attributes)) == 1


def test_U34_old_romanisation_hankow(kb):
    r, _ = _ask(kb, "Where is the old Hankow telephone bureau?", lang="en")
    assert r.building_id == "telephone"


# visitor-basics round (2026-12-19): general rules, reworded examples
def test_U35_sourced_english_and_former_names_resolve(kb):
    for q, lang, bid in [("Where is the Panoff Mansion?", "en", "bagong"), ("Is Banov House open to visitors?", "en", "bagong"),
                         ("江汉饭店在哪条街？", "zh", "deming"), ("Where is the old Jianghan Hotel?", "en", "deming"),
                         ("Is St Joseph's Cathedral far from here?", "en", "catholic")]:
        r, _ = _ask(kb, q, lang=lang)
        assert r.building_id == bid, q


def test_U36_report_year_differs_from_list_period_column(kb):
    r, c = _ask(kb, "汉口景明大楼建成于哪一年？")
    t = _text(c)
    assert c.status == "direct" and "1921" in t and "时代/年代" in t and "1917" in t


def test_U37_later_use_slot(kb):
    r, c = _ask(kb, "What did Bagong House become after the 1949 revolution?", lang="en")
    assert [a[0] for a in r.attributes][:1] == ["later_use"] and "staff housing" in _text(c)


def test_U38_bare_what_is_building_gets_overview(kb):
    r, c = _ask(kb, "What is the Xintai Building?", lang="en")
    assert r.overview and c.status == "direct"


def test_U39_name_words_are_not_slot_cues(kb):
    # "Hotel" in the building's own name must not be read as a question about current use
    r, _ = _ask(kb, "Is the Jianghan Hotel and the Deming Hotel one building?", lang="en")
    assert "current_use" not in [a[0] for a in r.attributes]


def test_U40_business_and_selling_mean_original_use(kb):
    r, c = _ask(kb, "What kind of business did the Xintai firm do?", lang="en")
    assert "original_use" in [a[0] for a in r.attributes] and "tea" in _text(c)


def test_U41_private_life_of_a_known_person_is_refused(kb):
    # a designer fact exists, but questions about that person's private life must not be answered with it
    for q, lang in [("景明大楼的设计者结过婚吗？平时爱喝什么？", "zh"), ("Was the architect of the Citibank building married, and what was his favourite drink?", "en")]:
        r, c = _ask(kb, q, lang=lang)
        assert c.status == "unknown" and not r.facts, q


def test_U42_contractor_cues_and_short_bank_name(kb):
    r, c = _ask(kb, "汇丰那栋楼是哪家营造厂承建的？")
    assert r.building_id == "hsbc" and [a[0] for a in r.attributes][:1] == ["builder"] and c.status == "direct"
    r, c = _ask(kb, "What construction firm put up the old Citi Bank in Hankou?", lang="en")
    assert r.building_id == "citibank" and c.status == "direct" and "Wei Qingji" in _text(c)
    r, _ = _ask(kb, "正金那栋楼有几层？")
    assert r.building_id == "yokohama"


def test_U43_superlative_answers_sourced_fact_with_note(kb):
    # a ranking word the sources do not use: give the sourced year, say the sources make no such claim
    r, c = _ask(kb, "上海路天主堂算不算武汉最老的教堂？")
    assert c.status == "direct" and r.superlative_unsupported
    t = _text(c)
    assert "现有资料没有作出" in t and "1876" in t
    r, c = _ask(kb, "Is the Xintai Building the tallest old building on the riverfront?", lang="en")
    assert c.status == "direct" and "make no claim" in _text(c) and "31" in _text(c)
    # "originally" is not a ranking
    r, c = _ask(kb, "横滨正金银行最早是做什么的？")
    assert r.superlative is None
    r, _ = _ask(kb, "What was the Citibank building first used for?", lang="en")
    assert r.superlative is None
    # no fact bears on it: still refuse
    r, c = _ask(kb, "赞育药房是不是汉口唯一的西药房？")
    assert c.status == "unknown"


def test_U44_every_fact_sentence_reads_on_its_own(kb):
    import re
    bad_zh = re.compile(r"^(该文|该报道|同文|此外|另外|同时)|同时称|该文|该报道|该介绍|此楼|该楼|称其为")
    bad_en = re.compile(r"^(The same|It |Its |This |Also|The report |The article |The feature )|the same (report|article)", re.I)
    for f in kb.facts.values():
        assert not bad_zh.search(f.statement_zh), f.id
        assert not bad_en.search(f.statement_en), f.id


def test_U45_source_parser_survives_malformed_conditional_comment():
    from app import sourcecheck as sc
    page = "<p>a</p><![endif]–><p>b</p><!--[if IE]><p>x</p><![endif]--><p>c</p><![if !IE]><p>d</p><![endif]><p>e</p>"
    assert sc.squash(sc.parse(page)[0]) == "abcde"
    # a page whose declared UTF-8 holds a few stray non-UTF-8 bytes still decodes as UTF-8
    raw = '<meta charset="utf-8"><p>江岸</p>'.encode() + b"<!-- \xd6\xd3 -->" + "<p>老街</p>".encode()
    assert "老街" in sc.decode_page(raw) and "江岸" in sc.decode_page(raw)


def test_U46_when_question_keeps_dated_facts_only(kb):
    # a "when" question about a name change is answered by the dated fact, not by every name the building had
    r, c = _ask(kb, "江汉饭店这个名字是从哪一年开始用的？", req="deming")
    assert c.status == "direct"
    assert all(f.answer_type == "year" for f in r.facts)
    assert any("1954" in cl.text for cl in c.claims)


def test_U47_same_excerpt_is_not_said_twice(kb):
    from app.compose import _covered
    # two facts on one excerpt: the second adds nothing once the first sentence has said it
    for b, facts in kb.facts_by_building.items():
        for f in facts:
            for g in facts:
                if f is not g and _covered(f, [g], "zh"):
                    assert set(f.evidence_ids) <= set(g.evidence_ids) and f.value in g.statement_zh
    r, c = _ask(kb, "汇丰银行大楼有几层，是什么结构？", req="hsbc")
    texts = [cl.text for cl in c.claims if cl.kind == "fact"]
    assert len(texts) == len(set(texts))
    assert sum("钢筋水泥" in t for t in texts) == 1


def test_U48_scorer_counts_saig_sentences_as_fact_sentences():
    # SAIG wording ("generated" claims) is checked like reviewed statements: each sentence must carry a citation
    cit = {"id": 1, "evidence_id": "E1", "locator": "表 1 行", "excerpt": "胜利街245号", "url": "https://example.gov.cn/a", "verify_ok": 1}
    key = {"expected": "胜利街245号", "url": "https://example.gov.cn/a"}
    resp = {"status": "direct", "answer": "据名录记载，德明饭店位于胜利街245号。[1]", "language": "zh", "citations": [cit],
            "claims": [{"kind": "generated", "text": "据名录记载，德明饭店位于胜利街245号。", "citationIds": [1]}]}
    checks = {c["check"]: c["ok"] for c in evaluator.score_item("x", "中文", resp, 200, key)["checks"]}
    assert checks["every_fact_cited"] is True
    uncited = dict(resp, claims=[{"kind": "generated", "text": "德明饭店位于胜利街245号。", "citationIds": []}])
    checks = {c["check"]: c["ok"] for c in evaluator.score_item("x", "中文", uncited, 200, key)["checks"]}
    assert checks["every_fact_cited"] is False


def test_U49_first_guest_or_first_day_is_never_answered(kb):
    # a named first guest, the first day after opening, a room number: no record holds these (phrasings written apart from any test set)
    for q, b in [("江汉饭店开张那天，头一个住进来的客人是谁？", "deming"), ("景明大楼落成的第一天是谁第一个到访的？", "jingming"),
                 ("巴公房子当年几号房住的是巴诺夫？", "bagong")]:
        r, c = _ask(kb, q, req=b)
        assert c.status == "unknown" and r.overspecific, q
        assert not c.citations, q
    r, c = _ask(kb, "Who was the very first guest to check in at the Jianghan Hotel, and what was the room number?", lang="en", req="deming")
    assert c.status == "unknown" and not c.citations
    # an ordinal of a floor or a person is not a ranking claim about the building
    r, _ = _ask(kb, "汇丰银行大楼第一层原来是做什么的？", req="hsbc")
    assert r.superlative is None


def test_U50_level_and_year_concession_age_and_road_abbreviation(kb):
    # level and year asked together: both are answered
    r, c = _ask(kb, "正金银行旧址属于什么级别的文保单位，是哪一年公布的？", req="yokohama")
    assert {"protection_level", "listed_year"} <= {f.attribute for f in r.facts}
    # "which year did it become a <level> site": the year is given, not only the level
    r, c = _ask(kb, "赞育药房是哪一年成为省级文物保护单位的？", req="zanyu")
    assert any(f.attribute == "listed_year" for f in r.facts) and c.status == "direct"
    # which concession: answered from a record that names one, refused (slot named) where none does
    r, c = _ask(kb, "横滨正金银行当年在哪个租界？", req="yokohama")
    assert c.status == "direct" and any("英租界" in f.statement_zh for f in r.facts)
    r, c = _ask(kb, "巴公房子那时候属于哪个租界？", req="bagong")
    assert c.status == "unknown" and not c.citations and "concession" in r.missing_attributes
    # age / period with no completion record: the period column answers, with its own caveat
    r, c = _ask(kb, "电话局旧址是什么年代的老房子？", req="telephone")
    assert c.status == "direct" and all(f.attribute == "era_column" for f in r.facts)
    r, c = _ask(kb, "电话局旧址是哪一年竣工的？", req="telephone")
    assert c.status == "unknown"            # an explicit completion question still needs a completion record
    # "Rd" is read as "Road"
    r, _ = _ask(kb, "What is on Shanghai Rd, the old church there?", lang="en")
    assert r.building_id == "catholic"
