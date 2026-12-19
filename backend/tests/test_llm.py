"""SAIG gateway client and SAIG answer path, against a fake gateway (no paid call; the default suite never sets a real
transport). L01-L19."""
import json
import re

import httpx
import pytest

from app import db, llm


@pytest.fixture()
def gw(monkeypatch, tmp_path):
    monkeypatch.setenv("SAIG_IN_TESTS", "1")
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
        {"text": "暂无确切资料。", "fact_ids": []}, {"text": "现有公开资料没有记载巴公房子闹鬼的事，本导览不作推测。", "fact_ids": []}]}))
    with db.db() as conn:
        out = _qa(conn, "巴公房子半夜闹鬼的故事讲一个？")
    assert out["status"] == "unknown" and out["generation"]["path"] == "saig" and not out["citationIds"]
    assert out["answer"].startswith("暂无确切资料。") and "闹鬼的事" in out["answer"] and {c["kind"] for c in out["claims"]} == {"note"}
    # a refusal that slips in an unsourced claim keeps only the required refusal sentence
    install(_router({**NLU0, "building_ids": ["bagong"]}, lambda ids, p: {"status": "unknown", "sentences": [
        {"text": "暂无确切资料，不过据说第一块砖是巴公亲手铺的。", "fact_ids": []}]}))
    with db.db() as conn:
        out = _qa(conn, "巴公房子第一块砖是谁铺的？")
    assert out["status"] == "unknown" and out["answer"] == "暂无确切资料。" and "据说" in out["generation"]["compose"]["dropped"][0]["reason"]
    # and a refusal without the required first sentence gets it
    install(_router({**NLU0, "building_ids": ["bagong"]}, lambda ids, p: {"status": "unknown", "sentences": [
        {"text": "现有公开资料没有记载第一块砖是谁铺的，本导览不作推测。", "fact_ids": []}]}))
    with db.db() as conn:
        out = _qa(conn, "巴公房子第一块砖是谁铺的？")
    assert out["answer"].startswith("暂无确切资料。现有公开资料没有记载")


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
