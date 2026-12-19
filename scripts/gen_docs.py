#!/usr/bin/env python3
"""Generate docs that must stay in step with the code/data:
  docs/sources-list.md  出处清单 (from backend/data/knowledge.json + source-verification.json)
  docs/openapi.json     OpenAPI document exported from the FastAPI app
  docs/API.md           endpoint table + error codes + runnable curl examples
Run: backend/.venv/bin/python scripts/gen_docs.py"""
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
os.environ.setdefault("VAR_DIR", str(ROOT / "var" / "docs-gen"))
kb = json.loads((ROOT / "backend/data/knowledge.json").read_text(encoding="utf-8"))
ver = json.loads((ROOT / "backend/data/source-verification.json").read_text(encoding="utf-8"))
vev = {e["id"]: e for e in ver["evidence"]}
vsrc = {s["id"]: s for s in ver["sources"]}
names = {b["id"]: b["name_zh"] for b in kb["buildings"]}

# ---------------- 出处清单
ev_by_src = defaultdict(list)
for e in kb["evidence"]:
    ev_by_src[e["source_id"]].append(e)
facts_by_ev = defaultdict(list)
for f in kb["facts"]:
    for eid in f["evidence_ids"]:
        facts_by_ev[eid].append(f["id"])
L = ["# 出处清单 · 江岸听街（SAIG #23）", "",
     f"知识库版本 `{kb['kb_version']}` · 来源 {len(kb['sources'])} 个 · 证据摘录 {len(kb['evidence'])} 条 · 事实 {len(kb['facts'])} 条 · "
     f"在线逐字核验时间 {ver['checked_at']}（`scripts/verify_sources.py`）。", "",
     "只收录政府门户、文保名录与政府转载的公开资料；仅保存定位所需的短摘（表格单行或单句），不转存全文或照片。",
     "英文名称为检索别名，不是官方译名。名录“时代”栏不等于建成年份，地址、级别、公布时间、时代分别存储。", "",
     "## 来源", "", "| ID | 标题 | 机构 / 平台 | 发布日期 | 原文 | 在线核验 |", "|---|---|---|---|---|---|"]
for s in kb["sources"]:
    v = vsrc.get(s["id"], {})
    L.append(f"| {s['id']} | {s['title']} | {s['org']} / {s.get('platform', '')} | {s.get('published_at') or '页面未标注'} | [链接]({s['url']}) | "
             f"{'HTTP ' + str(v.get('http_status')) + ' ✓' if v.get('ok') else '未通过'} |")
L += ["", "## 证据摘录（逐字，可定位）", ""]
for s in kb["sources"]:
    L += [f"### {s['id']} · {s['title']}", "", f"原文：{s['url']}", ""]
    if s.get("published_note"):
        L += [f"> 日期说明：{s['published_note']}", ""]
    L += ["| 证据 ID | 定位 | 摘录 | 支撑事实 | 核验 |", "|---|---|---|---|---|"]
    for e in ev_by_src[s["id"]]:
        ex = e["excerpt"].replace("|", "｜").replace("\n", " ")
        L.append(f"| {e['id']} | {e['locator']} | {ex} | {', '.join(facts_by_ev[e['id']])} | {'✓' if vev.get(e['id'], {}).get('ok') else '✗'} |")
    L.append("")
L += ["## 每栋建筑的事实与证据", ""]
fb = defaultdict(list)
for f in kb["facts"]:
    fb[f["building_id"]].append(f)
for b in kb["buildings"]:
    L += [f"### {b['name_zh']}（{b['search_alias_en']}，检索别名）", "", "| 事实 ID | 中文表述 | 证据 |", "|---|---|---|"]
    for f in fb[b["id"]]:
        L.append(f"| {f['id']} | {f['statement_zh'].replace('|', '｜')} | {', '.join(f['evidence_ids'])} |")
    L.append("")
(ROOT / "docs/sources-list.md").write_text("\n".join(L) + "\n", encoding="utf-8")

# ---------------- OpenAPI + API.md
from app.main import app  # noqa: E402
from app.errors import ERROR_CODES  # noqa: E402

spec = app.openapi()
(ROOT / "docs/openapi.json").write_text(json.dumps(spec, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
A = ["# API 说明（/api/v1）", "",
     "运行中可看交互文档：http://127.0.0.1:8123/api/v1/docs ，机器可读：`docs/openapi.json`（由 `scripts/gen_docs.py` 从代码导出）。",
     "所有响应带 `X-Request-Id`；错误统一为 `{\"error\": {\"code\", \"message\", \"requestId\", \"details\"}}`。", "",
     "## 接口", "", "| 方法 | 路径 | 说明 |", "|---|---|---|"]
for path, ops in spec["paths"].items():
    for method, op in ops.items():
        A.append(f"| {method.upper()} | `{path}` | {(op.get('summary') or op.get('description') or '').splitlines()[0] if (op.get('summary') or op.get('description')) else ''} |")
A += ["", "## 错误码", "", "| HTTP | code | 含义 |", "|---|---|---|"]
for code, (status, msg) in ERROR_CODES.items():
    A.append(f"| {status} | `{code}` | {msg} |")
A += ["", "## 角色与凭据", "",
      "- 公开：建筑、讲解、出处、健康检查、评委概览与测试材料。",
      "- 对话令牌：`POST /questions` 首次返回 `conversationToken`，之后读取/删除该对话需带 `X-Conversation-Token`，他人令牌返回 403。",
      "- 演示令牌：`POST /judge/demos` 返回演示 ID 与 `X-Demo-Token`（12 小时）；评测批次、人工复核、导入材料、重置只作用于本演示。",
      "- 管理令牌：`X-Admin-Token`（`.env` 的 `ADMIN_TOKEN`，未设置则管理接口关闭）；前端不暴露管理入口。", "",
      "## 可运行示例（开发端口 8123）", "", "```bash",
      "curl -s http://127.0.0.1:8123/api/v1/health",
      "curl -s http://127.0.0.1:8123/api/v1/ready",
      "curl -s 'http://127.0.0.1:8123/api/v1/buildings?q=Yokohama'",
      "curl -s -X POST http://127.0.0.1:8123/api/v1/questions -H 'Content-Type: application/json' \\",
      "  -H 'Idempotency-Key: demo-1' -d '{\"question\":\"巴公房子是哪年建成的？\",\"building_id\":\"bagong\",\"lang\":\"zh\"}'",
      "curl -s http://127.0.0.1:8123/api/v1/sources/S-WH-BAGONG",
      "curl -s -X POST http://127.0.0.1:8123/api/v1/speech/synthesize -H 'Content-Type: application/json' \\",
      "  -d '{\"kind\":\"narration\",\"building_id\":\"bagong\",\"lang\":\"zh\"}'   # 返回 audioId；GET /api/v1/audio/<audioId> 取 WAV",
      "curl -s -X POST http://127.0.0.1:8123/api/v1/speech/transcribe -F 'file=@question.wav' -F 'lang=auto'",
      "```", ""]
(ROOT / "docs/API.md").write_text("\n".join(A) + "\n", encoding="utf-8")
print("wrote docs/sources-list.md, docs/openapi.json, docs/API.md")
