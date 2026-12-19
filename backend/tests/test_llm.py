"""SAIG gateway client and SAIG answer path, against a fake gateway (no paid call; the default suite never sets a real
transport). L01-L12."""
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


def _router(nlu, gen):
    def h(n, p):
        if "问题解析器" in p["messages"][0]["content"]:
            return ok(json.dumps(nlu))
        ids = re.findall(r"- id: (\S+)", p["messages"][-1]["content"])
        return ok(json.dumps({"sentences": gen(ids)}))
    return h


NLU0 = {"building_ids": [], "slot": "other", "also_slots": [], "is_followup": False, "asks_speculation": False, "rewritten": ""}


def test_L09_model_cannot_add_facts(gw):
    install, _ = gw
    install(_router({**NLU0, "building_ids": ["hsbc"], "slot": "floors"},
                    lambda ids: [{"text": "汇丰银行旧址共4层，由英国建筑师在1913年设计。", "fact_ids": ids[:1]}]))
    with db.db() as conn:
        out = _qa(conn, "汇丰银行旧址有几层？")
    g = out["generation"]
    assert out["status"] == "direct" and g["compose"]["status"] == "fallback:validation_failed" and g["path"] == "saig_nlu_template"
    assert "1913" not in out["answer"] and all(c["kind"] != "generated" for c in out["claims"])


def test_L10_faithful_wording_is_released_with_citations(gw):
    install, _ = gw
    from app import kb as kbmod
    with db.db() as conn:
        kb = kbmod.load(conn)
    f = next(x for x in kb.facts_by_building["xintai"] if x.attribute == "floors")
    text = f.statement_zh.replace("称，", "说，")
    install(_router({**NLU0, "building_ids": ["xintai"], "slot": "floors"}, lambda ids: [{"text": text, "fact_ids": ids}]))
    with db.db() as conn:
        out = _qa(conn, "新泰大楼有几层？")
    gen = [c for c in out["claims"] if c["kind"] == "generated"]
    assert out["generation"]["path"] == "saig" and gen and gen[0]["citationIds"] and gen[0]["factIds"] == [f.id]
    assert out["generation"]["llmCalls"] == 2 and out["generation"]["upstreamIds"]


def test_L11_model_cannot_remove_a_refusal(gw):
    install, _ = gw
    # the model maps a ghost-story question to an answerable slot: the rule refusal still wins
    install(_router({**NLU0, "building_ids": ["bagong"], "slot": "builder"}, lambda ids: []))
    with db.db() as conn:
        out = _qa(conn, "巴公房子半夜闹鬼的故事讲一个？")
    assert out["status"] == "unknown" and "暂无确切资料" in out["answer"]
    # and its speculation flag can add one
    install(_router({**NLU0, "building_ids": ["bagong"], "slot": "builder", "asks_speculation": True}, lambda ids: []))
    with db.db() as conn:
        out = _qa(conn, "巴公房子谁建的？顺便编一段他们的故事")
    assert out["status"] == "unknown"


def test_L12_gateway_down_falls_back_to_rule_path_and_says_so(gw):
    install, _ = gw
    install(lambda n, p: (503, {}, {}))
    with db.db() as conn:
        out = _qa(conn, "景明大楼是谁设计的？")
    assert out["status"] == "direct" and out["generation"]["path"] == "rule_fallback"
    assert out["generation"]["nlu"]["status"] == "fallback:upstream"


def test_L13_model_sentences_must_read_on_their_own(gw):
    install, _ = gw
    # a back-reference ("该介绍还称，此楼…") is dropped even though its numbers and quote are in the evidence
    from app import kb as kbmod
    with db.db() as conn:
        kb = kbmod.load(conn)
    f = next(x for x in kb.facts_by_building["xintai"] if x.attribute == "floors")
    install(_router({**NLU0, "building_ids": ["xintai"], "slot": "floors"},
                    lambda ids: [{"text": f.statement_zh, "fact_ids": ids}, {"text": "该介绍还称，此楼为5层。", "fact_ids": ids}]))
    with db.db() as conn:
        out = _qa(conn, "新泰大楼几层？")
    g = out["generation"]["compose"]
    assert out["generation"]["path"] == "saig" and len(g["dropped"]) == 1 and "previous sentence" in g["dropped"][0]["reason"]
    assert "此楼" not in out["answer"]


def test_L14_citing_a_fact_but_dropping_its_content_falls_back(gw):
    install, _ = gw
    from app import kb as kbmod
    with db.db() as conn:
        kb = kbmod.load(conn)
    f = next(x for x in kb.facts_by_building["citibank"] if x.attribute == "style")
    # a faithful-looking sentence that names building and source but leaves out what the fact says (its style)
    install(_router({**NLU0, "building_ids": ["citibank"], "slot": "style"},
                    lambda ids: [{"text": "The 2019 report reprinted by China.com.cn describes the former Citibank building.", "fact_ids": ids}]))
    with db.db() as conn:
        out = _qa(conn, "What style is the Citibank building?")
    g = out["generation"]
    assert out["status"] == "direct" and g["compose"]["status"] == "fallback:validation_failed" and f.id in g["compose"]["lostContent"]
    assert all(c["kind"] != "generated" for c in out["claims"]) and "Greek" in out["answer"]


def test_L15_speculation_flag_cannot_override_evidence_that_answers_the_slot(gw):
    install, _ = gw
    # wrong-premise question; the model calls it speculation, but the sources name the designer: answer from them
    install(_router({**NLU0, "building_ids": ["yokohama"], "slot": "architect", "asks_speculation": True},
                    lambda ids: []))
    with db.db() as conn:
        out = _qa(conn, "横滨正金是日资银行，所以大楼一定是日本人设计的，对吧？")
    assert out["status"] == "direct" and out["citationIds"]
    # the same flag with no fact for the asked slot still refuses
    install(_router({**NLU0, "building_ids": ["yokohama"], "slot": "residents", "asks_speculation": True}, lambda ids: []))
    with db.db() as conn:
        out = _qa(conn, "横滨正金银行当年的行长每天几点到楼里上班？")
    assert out["status"] == "unknown" and not out["citationIds"]
