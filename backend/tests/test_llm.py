"""SAIG gateway client and SAIG answer path, against a fake gateway (no paid call; the default suite never sets a real
transport). L01-L26."""
import json
import re

import httpx
import pytest

from app import db, llm


@pytest.fixture()
def gw(monkeypatch, tmp_path):
    monkeypatch.setenv("SAIG_IN_TESTS", "1")
    monkeypatch.setenv("LLM_PROVIDER", "saig")
    monkeypatch.setenv("SAIG_BASE_URL", "https://gateway.invalid/v1")
    monkeypatch.setenv("SAIG_API_KEY", "test-key-not-real-0000")
    monkeypatch.setenv("SAIG_MODEL", "fake-model")
    monkeypatch.setenv("SAIG_MAX_RETRIES", "2")
    monkeypatch.setenv("VAR_DIR", str(tmp_path))
    from app import config
    config.get_settings.cache_clear()
    conn = db.connect()
    db.migrate(conn)
    from app import kb as kbmod
    kbmod.seed(conn)
    conn.commit()
    conn.close()
    calls = []

    def install(handler):
        def t(url, headers, payload, timeout):
            calls.append({"url": url, "headers": headers, "payload": payload})
            return handler(len(calls), payload)
        llm.set_transport(t)
    llm.LIMITS.calls.clear()
    yield install, calls
    llm.set_transport(None)
    config.get_settings.cache_clear()


def ok(text, rid="up-1"):
    return 200, {"id": rid, "model": "fake-model", "choices": [{"message": {"content": text}}], "usage": {"total_tokens": 3}}, {}


def test_L01_disabled_in_test_env_without_opt_in(monkeypatch):
    monkeypatch.delenv("SAIG_IN_TESTS", raising=False)
    monkeypatch.setenv("APP_ENV", "test")
    cfg = llm.load_config()
    if cfg.base_url and cfg.has_key and cfg.model:
        assert cfg.state == "disabled"
    with pytest.raises(llm.LLMError) as e:
        llm.chat([{"role": "user", "content": "hi"}])
    assert e.value.category in ("disabled", "not_configured")


def test_L02_success_records_ids_and_never_the_key(gw):
    install, calls = gw
    install(lambda n, p: ok("SAIG OK"))
    r = llm.chat([{"role": "user", "content": "只回复 SAIG OK"}], purpose="probe", request_id="req_test1")
    assert r.text == "SAIG OK" and r.upstream_id == "up-1" and r.attempts == 1
    assert calls[0]["headers"]["X-Request-Id"] == "req_test1"
    with db.db() as conn:
        rows = [dict(x) for x in conn.execute("SELECT * FROM llm_calls")]
    assert rows and rows[0]["request_id"] == "req_test1" and rows[0]["category"] == "ok"
    assert "test-key-not-real" not in json.dumps(rows)
    assert llm.status()["state"] == "real"


@pytest.mark.parametrize("code,cat", [(401, "auth"), (403, "forbidden")])
def test_L03_auth_errors_are_not_retried(gw, code, cat):
    install, calls = gw
    install(lambda n, p: (code, {"error": "no"}, {}))
    with pytest.raises(llm.LLMError) as e:
        llm.chat([{"role": "user", "content": "x"}], sleep=lambda s: None)
    assert e.value.category == cat and len(calls) == 1
    assert llm.status()["state"] == "upstream_error"


def test_L04_429_honours_retry_after_then_succeeds(gw):
    install, calls = gw
    waits = []
    install(lambda n, p: (429, {}, {"retry-after": "2"}) if n == 1 else ok("fine"))
    r = llm.chat([{"role": "user", "content": "x"}], sleep=waits.append)
    assert r.text == "fine" and r.attempts == 2 and waits == [2.0]


def test_L05_5xx_retries_are_bounded(gw):
    install, calls = gw
    install(lambda n, p: (502, {}, {}))
    with pytest.raises(llm.LLMError) as e:
        llm.chat([{"role": "user", "content": "x"}], sleep=lambda s: None)
    assert e.value.category == "upstream" and len(calls) == 3    # 1 + SAIG_MAX_RETRIES


def test_L06_timeout_is_classified_and_retried(gw):
    install, calls = gw

    def h(n, p):
        if n < 3:
            raise httpx.ReadTimeout("slow")
        return ok("late")
    install(h)
    assert llm.chat([{"role": "user", "content": "x"}], sleep=lambda s: None).text == "late" and len(calls) == 3


def test_L07_json_repair_is_bounded(gw, monkeypatch):
    monkeypatch.setenv("SAIG_MAX_REPAIRS", "1")
    install, calls = gw
    install(lambda n, p: ok("not json"))

    def v(o):
        if "x" not in o:
            raise ValueError("missing x")
        return o
    with pytest.raises(llm.LLMError) as e:
        llm.chat_json([{"role": "user", "content": "q"}], system="s", validate=v, purpose="t")
    assert e.value.category == "schema" and len(calls) == 2
    assert calls[0]["payload"]["response_format"] == {"type": "json_object"}


def test_L08_local_rate_limit_and_concurrency_cap(gw, monkeypatch):
    monkeypatch.setenv("SAIG_RATE_LIMIT_PER_MIN", "2")
    install, calls = gw
    install(lambda n, p: ok("x"))
    llm.chat([{"role": "user", "content": "1"}])
    llm.chat([{"role": "user", "content": "2"}])
    with pytest.raises(llm.LLMError) as e:
        llm.chat([{"role": "user", "content": "3"}])
    assert e.value.category == "rate_limited_local" and len(calls) == 2
    monkeypatch.setenv("SAIG_RATE_LIMIT_PER_MIN", "60")
    monkeypatch.setenv("SAIG_MAX_CONCURRENCY", "1")
    sem = llm.LIMITS.semaphore(1)
    sem.acquire()
    try:
        import time
        t0 = time.monotonic()
        with pytest.raises(llm.LLMError) as e:
            llm.chat([{"role": "user", "content": "4"}])
        assert e.value.category == "busy" and time.monotonic() - t0 < 5
    finally:
        sem.release()


def _qa(conn, q, **kw):
    from app import qa
    return qa.ask(conn, question=q, engine="saig", **kw)


def _router(nlu, answer):
    """A fake gateway: the building reader gets `nlu`; the answer writer gets answer(fact_ids offered, payload)."""
    def h(n, p):
        if "问题解析器" in p["messages"][0]["content"]:
            return ok(json.dumps(nlu))
        ids = re.findall(r"- id: (\S+)", "\n".join(m["content"] for m in p["messages"]))
        return ok(json.dumps(answer(list(dict.fromkeys(ids)), p), ensure_ascii=False))
    return h


NLU0 = {"building_ids": [], "ambiguous": False, "other_site": "", "clarify": "", "rewritten": ""}


def _fact(attr, building):
    from app import kb as kbmod
    with db.db() as conn:
        kb = kbmod.load(conn)
    return next(x for x in kb.facts_by_building[building] if x.attribute == attr)


def _direct(*sentences):
    return {"status": "direct", "sentences": [{"text": s, "fact_ids": ids} for s, ids in sentences]}


def test_L09_model_cannot_add_facts(gw):
    install, _ = gw
    f = _fact("floors", "hsbc")
    install(_router({**NLU0, "building_ids": ["hsbc"]}, lambda ids, p: _direct(("汇丰银行旧址共4层，由英国建筑师在1913年设计。", [f.id]))))
    with db.db() as conn:
        out = _qa(conn, "汇丰银行旧址有几层？")
    g = out["generation"]
    # the sentence fails the evidence check twice (first answer and the repair): nothing releasable, the rule path answers
    assert g["path"] == "rule_fallback" and g["compose"]["status"] == "fallback:validation_failed" and g["compose"]["repaired"]
    assert "1913" not in out["answer"] and all(c["kind"] != "generated" for c in out["claims"])


def test_L10_model_writes_the_answer_and_every_sentence_is_cited(gw):
    install, _ = gw
    f = _fact("floors", "xintai")
    text = f.statement_zh.replace("称，", "说，")
    install(_router({**NLU0, "building_ids": ["xintai"], "rewritten": "新泰大楼有几层？"}, lambda ids, p: _direct((text, [f.id]))))
    with db.db() as conn:
        out = _qa(conn, "新泰大楼有几层？")
    gen = [c for c in out["claims"] if c["kind"] == "generated"]
    assert out["generation"]["path"] == "saig" and out["status"] == "direct"
    assert gen and gen[0]["citationIds"] and gen[0]["factIds"] == [f.id] and out["citationIds"]
    assert out["generation"]["llmCalls"] == 2 and out["generation"]["upstreamIds"]
    # the model saw every reviewed fact of the building, not a keyword-picked subset
    assert len(out["retrieval"]["candidate_fact_ids"]) > 5 and out["retrieval"]["fact_ids"] == [f.id]


def test_L11_the_refusal_is_written_by_the_model_and_cannot_smuggle_history(gw):
    install, _ = gw
    install(_router({**NLU0, "building_ids": ["bagong"]}, lambda ids, p: {"status": "unknown", "sentences": [
        {"text": "暂无确切资料。", "fact_ids": []}, {"text": "本导览收录的资料里没有巴公房子闹鬼的记载，不作推测。", "fact_ids": []}]}))
    with db.db() as conn:
        out = _qa(conn, "巴公房子半夜闹鬼的故事讲一个？")
    assert out["status"] == "unknown" and out["generation"]["path"] == "saig" and not out["citationIds"]
    assert out["answer"].startswith("暂无确切资料。") and "闹鬼的记载" in out["answer"] and {c["kind"] for c in out["claims"]} == {"note"}
    # a refusal that slips in an unsourced claim keeps only the required refusal sentence
    install(_router({**NLU0, "building_ids": ["bagong"]}, lambda ids, p: {"status": "unknown", "sentences": [
        {"text": "暂无确切资料，不过据说第一块砖是巴公亲手铺的。", "fact_ids": []}]}))
    with db.db() as conn:
        out = _qa(conn, "巴公房子第一块砖是谁铺的？")
    assert out["status"] == "unknown" and out["answer"] == "暂无确切资料。" and "据说" in out["generation"]["compose"]["dropped"][0]["reason"]
    # and a refusal without the required first sentence gets it
    install(_router({**NLU0, "building_ids": ["bagong"]}, lambda ids, p: {"status": "unknown", "sentences": [
        {"text": "本导览收录的资料里没有第一块砖是谁铺的记载，不作推测。", "fact_ids": []}]}))
    with db.db() as conn:
        out = _qa(conn, "巴公房子第一块砖是谁铺的？")
    assert out["answer"].startswith("暂无确切资料。本导览收录的资料里没有")


def test_L12_gateway_down_falls_back_to_rule_path_and_says_so(gw):
    install, _ = gw
    install(lambda n, p: (503, {}, {}))
    with db.db() as conn:
        out = _qa(conn, "景明大楼是谁设计的？")
    assert out["status"] == "direct" and out["generation"]["path"] == "rule_fallback"
    assert out["generation"]["nlu"]["status"] == "fallback:upstream"


def test_L13_model_sentences_must_read_on_their_own(gw):
    install, _ = gw
    f = _fact("floors", "xintai")
    install(_router({**NLU0, "building_ids": ["xintai"]}, lambda ids, p: _direct((f.statement_zh, [f.id]), ("该介绍还称，此楼为5层。", [f.id]))))
    with db.db() as conn:
        out = _qa(conn, "新泰大楼几层？")
    g = out["generation"]["compose"]
    assert out["generation"]["path"] == "saig" and len(g["dropped"]) == 1 and "previous sentence" in g["dropped"][0]["reason"]
    assert "此楼" not in out["answer"]


def test_L14_citing_a_fact_but_dropping_its_content_is_not_released(gw):
    install, _ = gw
    f = _fact("style", "citibank")
    install(_router({**NLU0, "building_ids": ["citibank"]}, lambda ids, p: _direct(
        ("The 2019 report reprinted by China.com.cn describes the former Citibank building.", [f.id]))))
    with db.db() as conn:
        out = _qa(conn, "What style is the Citibank building?")
    g = out["generation"]
    assert g["path"] == "rule_fallback" and "does not say what they say" in g["compose"]["dropped"][0]["reason"]
    assert all(c["kind"] != "generated" for c in out["claims"]) and "Greek" in out["answer"]


def test_L15_a_sentence_without_a_source_cannot_state_history(gw):
    install, _ = gw
    f = _fact("floors", "xintai")
    install(_router({**NLU0, "building_ids": ["xintai"]}, lambda ids, p: _direct(
        ("新泰大楼是英国人开的烟草公司。", []), (f.statement_zh, [f.id]))))
    with db.db() as conn:
        out = _qa(conn, "新泰大楼几层？")
    assert out["generation"]["path"] == "saig" and "烟草" not in out["answer"] and f.statement_zh in out["answer"]
    assert "without citing a fact" in out["generation"]["compose"]["dropped"][0]["reason"]


def test_L16_premise_notes_must_agree_with_the_cited_numbers(gw):
    install, _ = gw
    f = _fact("floors", "xintai")
    # "yes, that matches" while the cited fact gives another number: the confirmation is dropped, the sourced fact stays
    install(_router({**NLU0, "building_ids": ["xintai"]}, lambda ids, p: _direct(("是的，与资料一致。", []), (f.statement_zh, [f.id]))))
    with db.db() as conn:
        out = _qa(conn, "新泰大楼有9层吧？")
    assert "一致" not in out["answer"] and f.statement_zh in out["answer"]
    assert "confirms a number" in out["generation"]["compose"]["dropped"][0]["reason"]
    # "that does not match" while the cited fact gives the very number asked: dropped too
    n = sorted(__import__("app.textnorm", fromlist=["numbers_in"]).numbers_in(f.statement_zh))[0]
    install(_router({**NLU0, "building_ids": ["xintai"]}, lambda ids, p: _direct(("这个说法与资料不符。", []), (f.statement_zh, [f.id]))))
    with db.db() as conn:
        out = _qa(conn, f"新泰大楼有{n}层吧？")
    assert "不符" not in out["answer"] and "calls the question wrong" in out["generation"]["compose"]["dropped"][0]["reason"]


def test_L17_disagreeing_sources_cannot_be_cherry_picked(gw):
    install, _ = gw
    from app import kb as kbmod
    from app.saig_qa import disagreements
    with db.db() as conn:
        kb = kbmod.load(conn)
    dis = disagreements(kb.facts_by_building["deming"])
    one = next(x for x in kb.facts_by_building["deming"] if x.attribute == "floors" and x.id in dis)
    seen = []

    def answer(ids, p):
        seen.append(p["messages"][-1]["content"])
        return _direct((one.statement_zh, [one.id]))
    install(_router({**NLU0, "building_ids": ["deming"]}, answer))
    with db.db() as conn:
        out = _qa(conn, "德明饭店有几层？")
    assert "记载不一致" in seen[0]          # the model is told which sources disagree
    g = out["generation"]
    assert g["path"] == "rule_fallback" and "disagree" in g["compose"]["dropped"][0]["reason"] and out["status"] == "unknown"
    # citing all of them, the model's own refusal is released
    others = dis[one.id]
    install(_router({**NLU0, "building_ids": ["deming"]}, lambda ids, p: {"status": "unknown", "sentences": [
        {"text": "暂无确切资料。", "fact_ids": []}, {"text": one.statement_zh, "fact_ids": [one.id]}] +
        [{"text": kb.facts[o].statement_zh, "fact_ids": [o]} for o in others]}))
    with db.db() as conn:
        out = _qa(conn, "德明饭店有几层？")
    assert out["generation"]["path"] == "saig" and out["status"] == "unknown" and set(out["retrieval"]["fact_ids"]) == {one.id, *others}


def test_L18_ambiguous_question_gets_the_models_clarifying_question(gw):
    install, _ = gw
    install(_router({**NLU0, "building_ids": ["citibank", "hsbc", "yokohama"], "ambiguous": True, "clarify": "你问的是哪一家银行？"},
                    lambda ids, p: _direct()))
    with db.db() as conn:
        out = _qa(conn, "那家银行是什么风格的？")
    assert out["status"] == "clarify" and out["answer"] == "你问的是哪一家银行？" and len(out["clarifyOptions"]) == 3
    assert out["generation"]["llmCalls"] == 1
    # a clarifying question that carries a claim is replaced by the fixed question
    install(_router({**NLU0, "building_ids": ["citibank", "hsbc"], "ambiguous": True, "clarify": "是1921年建成的那家银行吗？"},
                    lambda ids, p: _direct()))
    with db.db() as conn:
        out = _qa(conn, "那家银行是什么风格的？")
    assert out["status"] == "clarify" and "1921" not in out["answer"]


def test_L19_answer_for_the_current_building_is_written_while_the_question_is_read(gw):
    install, calls = gw
    f = _fact("floors", "xintai")
    install(_router({**NLU0, "building_ids": ["xintai"]}, lambda ids, p: _direct((f.statement_zh, [f.id]))))
    with db.db() as conn:
        out = _qa(conn, "这栋楼有几层？", building_id="xintai")
    assert out["generation"]["path"] == "saig" and out["generation"]["llmCalls"] == 2
    assert out["generation"]["compose"]["written"] == "while reading the question"
    # the question names another building: that early answer is discarded and one is written for the named building
    g = _fact("floors", "hsbc")

    def answer(ids, p):
        return _direct((g.statement_zh, [g.id])) if g.id in ids else _direct((f.statement_zh, [f.id]))
    install(_router({**NLU0, "building_ids": ["hsbc"]}, answer))
    with db.db() as conn:
        out = _qa(conn, "汇丰银行旧址有几层？", building_id="xintai")
    assert out["generation"]["path"] == "saig" and out["retrieval"]["fact_ids"] == [g.id] and out["generation"]["compose"]["discardedEarlyAnswer"] == "xintai"
    assert out["building"]["id"] == "hsbc" and "written" not in out["generation"]["compose"]


def test_L20_a_confirmation_may_only_repeat_the_cited_evidence(gw):
    install, _ = gw
    f = _fact("protection_level", "catholic")
    # the question's own (wrong) level repeated as a "yes": dropped; the sourced sentence stays
    install(_router({**NLU0, "building_ids": ["catholic"]}, lambda ids, p: _direct(
        ("Yes, the Catholic church on Shanghai Road is a national heritage site.", []), (f.statement_en, [f.id]))))
    with db.db() as conn:
        out = _qa(conn, "Is the Catholic church on Shanghai Road a national heritage site?")
    assert "national heritage site." not in out["answer"] and f.statement_en in out["answer"]
    assert "confirms what the cited facts do not say" in out["generation"]["compose"]["dropped"][0]["reason"]


def test_L21_narration_is_written_by_the_model_checked_and_cached(gw):
    install, calls = gw
    from app import kb as kbmod
    from app.main_services import narration
    with db.db() as conn:
        facts = kbmod.load(conn).facts_by_building["hsbc"]
    good = [(f.statement_zh, [f.id]) for f in facts[:4]]
    install(lambda n, p: ok(json.dumps(_direct(*good, ("汇丰银行旧址曾是全城最高的建筑。", [facts[0].id])), ensure_ascii=False)))
    with db.db() as conn:
        out = narration(conn, "hsbc", "zh")
        again = narration(conn, "hsbc", "zh")
    g = out["generation"]
    assert g["source"] == "model" and g["model"] == "fake-model" and not g["cached"]
    texts = [s["text"] for s in out["segments"]]
    # the guide lines stay; the model's checked sentences in between; the unsupported one never reaches the script
    assert out["segments"][0]["kind"] == "guide" and out["segments"][-1]["kind"] == "guide"
    assert texts[1:-1] == [s for s, _ in good] and "全城最高" not in "".join(texts)
    assert all(s["citationIds"] for s in out["segments"][1:-1])
    assert again["generation"]["cached"] and [s["text"] for s in again["segments"]] == texts
    assert len([c for c in calls if c["payload"]["messages"]]) == len(calls) and len(calls) <= 2   # one write (+ one recheck), then cache


def test_L22_narration_falls_back_to_the_prewritten_script_and_says_so(gw):
    install, _ = gw
    from app.main_services import narration
    install(lambda n, p: (503, {"error": {"message": "busy"}}, {}))
    with db.db() as conn:
        out = narration(conn, "deming", "en")
        pre = conn.execute("SELECT text FROM narration_segment WHERE building_id='deming' AND lang='en' ORDER BY seq").fetchall()
    assert out["generation"]["source"] == "prewritten" and "failed" in out["generation"]["reason"]
    assert [s["text"] for s in out["segments"]] == [r[0] for r in pre]


def test_L23_a_note_may_not_claim_that_no_public_source_records_it(gw):
    install, _ = gw
    # out of scope (a city-wide question): the reader names it; "public sources do not record" overclaims (sources may
    # exist, the guide just did not collect them), so that note is dropped; the scoped wording stands
    install(_router({**NLU0, "other_site": "武汉的文物保护单位"}, lambda ids, p: {"status": "unknown", "sentences": [
        {"text": "暂无确切资料。", "fact_ids": []}, {"text": "现有公开资料没有记载武汉有几个文物保护单位，本导览不作推测。", "fact_ids": []}]}))
    with db.db() as conn:
        out = _qa(conn, "武汉有几个文物保护单位")
    assert out["status"] == "unknown" and out["answer"] == "暂无确切资料。" and out["retrieval"]["out_of_scope"] == "武汉的文物保护单位"
    assert "no public source" in out["generation"]["compose"]["dropped"][0]["reason"]
    install(_router({**NLU0, "other_site": "武汉的文物保护单位"}, lambda ids, p: {"status": "unknown", "sentences": [
        {"text": "暂无确切资料。", "fact_ids": []}, {"text": "本导览只收录江岸区 10 栋老建筑，不包括武汉全市的文物保护单位。", "fact_ids": []}]}))
    with db.db() as conn:
        out = _qa(conn, "武汉有几个文物保护单位")
    assert out["answer"] == "暂无确切资料。本导览只收录江岸区 10 栋老建筑，不包括武汉全市的文物保护单位。"
    install(_router({**NLU0, "building_ids": ["zanyu"]}, lambda ids, p: {"status": "unknown", "sentences": [
        {"text": "No reliable information is currently available.", "fact_ids": []},
        {"text": "Existing public records do not document what Zanyu Pharmacy sold.", "fact_ids": []}]}))
    with db.db() as conn:
        out = _qa(conn, "What did the Zanyu Pharmacy sell?")
    assert out["answer"] == "No reliable information is currently available."


def test_L24_an_english_refusal_is_guided_and_written_in_english(gw):
    install, calls = gw
    # the prompt's example wording is in the answer's language, so the model has no Chinese sentence to copy
    install(_router({**NLU0, "building_ids": ["jingming"]}, lambda ids, p: {"status": "unknown", "sentences": [
        {"text": "No reliable information is currently available.", "fact_ids": []},
        {"text": "本导览收录的资料里没有 an elevator 的记载，不作推测。", "fact_ids": []}]}))
    with db.db() as conn:
        out = _qa(conn, "Did the Jingming Building have an elevator?")
    assert out["answer"] == "No reliable information is currently available."
    assert "not in English" in out["generation"]["compose"]["dropped"][0]["reason"]
    systems = [m["content"] for c in calls for m in c["payload"]["messages"] if m["role"] == "system"]
    assert any("The sources collected in this guide do not record" in m for m in systems)
    assert not any("例如“本导览收录的资料里没有" in m for m in systems)
    install(_router({**NLU0, "building_ids": ["jingming"]}, lambda ids, p: {"status": "unknown", "sentences": [
        {"text": "No reliable information is currently available.", "fact_ids": []},
        {"text": "The sources collected in this guide do not record whether the Jingming Building had an elevator, and it does not speculate.", "fact_ids": []}]}))
    with db.db() as conn:
        out = _qa(conn, "Did the Jingming Building have an elevator?")
    assert out["answer"].endswith("had an elevator, and it does not speculate.") and not out["generation"]["compose"]["dropped"]


def test_L25_sources_that_disagree_are_not_called_no_record(gw):
    install, _ = gw
    from app import kb as kbmod
    with db.db() as conn:
        facts = kbmod.load(conn, force=True).facts
    versions = [{"text": facts[i].statement_zh, "fact_ids": [i]} for i in ("deming.floors.media", "deming.floors3.jcw13")]

    def answer(note):
        install(_router({**NLU0, "building_ids": ["deming"]}, lambda ids, p: {"status": "unknown", "sentences": [
            {"text": "暂无确切资料。", "fact_ids": []}, {"text": note, "fact_ids": []}, *versions]}))
        with db.db() as conn:
            return _qa(conn, "德明饭店一共几层？")

    out = answer("本导览收录的资料里没有德明饭店一共几层的记载，不作推测。")
    assert out["status"] == "unknown" and "没有德明饭店" not in out["answer"]
    assert "do record it and disagree" in out["generation"]["compose"]["dropped"][0]["reason"]
    assert [c["kind"] for c in out["claims"]] == ["note", "generated", "generated"]      # both versions stay, with sources
    out = answer("本导览收录的资料对德明饭店一共几层说法不一，无法确定。")
    assert "说法不一，无法确定。" in out["answer"] and not out["generation"]["compose"]["dropped"]


def test_L26_a_reviewed_statement_and_its_source_name_pass_the_checks(gw):
    from app import kb as kbmod, saig_qa
    with db.db() as conn:
        kb = kbmod.load(conn, force=True)
    level, prov = kb.facts["xintai.level.list"], next(f for f in kb.facts.values() if f.building_id == "xintai" and "〔2008〕16号" in f.value)
    good = "The Jiang'an District heritage list classifies Xintai Building as a national-level protected heritage site."
    assert saig_qa.check_sentence(kb, good, [level], "en") is None and saig_qa._keeps_content(kb, level, [good], "en")
    # the year must be there; the document number, which the reviewed English statement leaves out too, need not be
    said = "The Hubei provincial heritage list places Xintai Building in the fifth batch of Hubei provincial protected sites (27 March 2008)."
    assert saig_qa._keeps_content(kb, prov, [said], "en")
    assert not saig_qa._keeps_content(kb, prov, [said.replace(" (27 March 2008)", "")], "en")
    # every reviewed statement passes the checks its own rewording has to pass
    for f in kb.facts.values():
        for lang, text in (("zh", f.statement_zh), ("en", f.statement_en)):
            assert saig_qa._keeps_content(kb, f, [text], lang), (f.id, lang)
    # still refused: a name that is neither in the evidence nor the cited source's, and a number with no evidence
    assert "Yangtze" in saig_qa.check_sentence(kb, good.replace("Jiang'an District", "Yangtze River"), [level], "en")
    assert "numbers" in saig_qa.check_sentence(kb, "The Hubei list of 4,321 entries places Xintai Building in the fifth batch (27 March 2008).", [prov], "en")
