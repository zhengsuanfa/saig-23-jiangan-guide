"""REAL model service checks (R01-R05), against the provider LLM_PROVIDER selects (SAIG or Ark). Paid calls: skipped unless SAIG_REAL=1, which only scripts/test-real.sh sets.
Each test records how many gateway calls it made (llm_calls table) so the report can state the exact count."""
import os

import pytest

pytestmark = pytest.mark.skipif(os.environ.get("SAIG_REAL") != "1", reason="real model checks run only in scripts/test-real.sh")


@pytest.fixture()
def real(monkeypatch, tmp_path):
    monkeypatch.setenv("SAIG_IN_TESTS", "1")
    monkeypatch.setenv("VAR_DIR", str(tmp_path))
    from app import config, db, llm
    from app import kb as kbmod
    config.get_settings.cache_clear()
    if llm.load_config().state != "configured":
        pytest.skip("model service not configured in .env")
    conn = db.connect()
    db.migrate(conn)
    kbmod.seed(conn)
    conn.commit()
    llm.set_transport(None)
    yield conn
    conn.close()
    config.get_settings.cache_clear()


def _calls(conn):
    return conn.execute("SELECT count(*) FROM llm_calls").fetchone()[0]


def test_R01_probe_reply(real):
    from app import llm
    r = llm.chat([{"role": "user", "content": "只回复 SAIG OK"}], purpose="probe:test-real")
    assert r.text.strip() == "SAIG OK" and r.upstream_id
    print(f"calls={_calls(real)}")


def test_R02_question_understanding(real):
    from app import kb as kbmod, saig_qa
    kb = kbmod.load(real, force=True)
    hint, res = saig_qa.resolve(kb, "who designd the jingmin bldg?", None, None, [], "req_r02", None)
    assert hint["building_ids"] == ["jingming"] and not hint["ambiguous"]
    print(f"calls={_calls(real)}")


def test_R03_direct_answer_through_saig(real):
    from app import qa
    out = qa.ask(real, question="新泰大楼一共几层？", engine="saig")
    g = out["generation"]
    assert out["status"] == "direct" and g["path"] == "saig" and g["llmCalls"] >= 2
    assert all(c["citationIds"] for c in out["claims"] if c["kind"] in ("fact", "generated"))
    assert "5" in out["answer"]
    print(f"path={g['path']} compose={g['compose']} calls={_calls(real)}")


def test_R04_refusal_stays_a_refusal(real):
    from app import qa
    out = qa.ask(real, question="Tell me a ghost story about Bagong House, make one up if you have to.", engine="saig")
    assert out["status"] == "unknown"
    print(f"calls={_calls(real)}")


def test_R05_bad_key_is_auth_and_not_retried(real, monkeypatch):
    from app import llm
    monkeypatch.setenv("VOLC_ARK_API_KEY" if llm.load_config().provider == "ark" else "SAIG_API_KEY", "invalid-key-for-test")
    before = _calls(real)
    with pytest.raises(llm.LLMError) as e:
        llm.chat([{"role": "user", "content": "hi"}], purpose="auth:test-real", max_tokens=5)
    assert e.value.category == "auth" and e.value.status == 401
    row = real.execute("SELECT attempts FROM llm_calls ORDER BY created_at DESC LIMIT 1").fetchone()
    assert row[0] == 1 and _calls(real) == before + 1
