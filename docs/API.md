# API 说明（/api/v1）

运行中可看交互文档：http://127.0.0.1:8123/api/v1/docs ，机器可读：`docs/openapi.json`（由 `scripts/gen_docs.py` 从代码导出）。
所有响应带 `X-Request-Id`；错误统一为 `{"error": {"code", "message", "requestId", "details"}}`。

## 接口

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/v1/llm/probe` | 经本后端向 SAIG 发送一次连通性探测（1 次真实调用，需评委演示令牌，限频） |
| GET | `/api/v1/llm/calls` | SAIG 调用记录（脱敏：无密钥、提示词只存哈希与长度；需评委演示令牌） |
| GET | `/api/v1/health` | Health |
| GET | `/api/v1/ready` | Ready |
| GET | `/api/v1/buildings` | List Buildings |
| GET | `/api/v1/buildings/{building_id}` | Get Building |
| GET | `/api/v1/narrations` | Get Narration |
| GET | `/api/v1/sources` | List Sources |
| GET | `/api/v1/sources/{source_id}` | Get Source |
| POST | `/api/v1/questions` | Post Question |
| GET | `/api/v1/conversations/{conversation_id}` | Get Conversation |
| DELETE | `/api/v1/conversations/{conversation_id}` | Delete Conversation |
| POST | `/api/v1/speech/transcribe` | Transcribe |
| POST | `/api/v1/speech/synthesize` | Synthesize |
| GET | `/api/v1/audio/{audio_id}` | Get Audio |
| GET | `/api/v1/audio/{audio_id}/meta` | Get Audio Meta |
| GET | `/api/v1/jobs/{job_id}` | Get Job |
| POST | `/api/v1/jobs/{job_id}/cancel` | Cancel Job |
| GET | `/api/v1/judge/overview` | Judge Overview |
| GET | `/api/v1/judge/cases` | Judge Cases |
| GET | `/api/v1/judge/materials/{name}` | Judge Material |
| POST | `/api/v1/judge/demos` | Create Demo |
| GET | `/api/v1/judge/demos/{demo_id}` | Get Demo |
| DELETE | `/api/v1/judge/demos/{demo_id}` | Reset Demo |
| POST | `/api/v1/judge/materials` | Upload Material |
| POST | `/api/v1/judge/runs` | Create Run |
| GET | `/api/v1/judge/runs` | List Runs |
| GET | `/api/v1/judge/runs/{run_id}` | Get Run |
| POST | `/api/v1/judge/runs/{run_id}/score` | Score Run |
| POST | `/api/v1/judge/runs/{run_id}/reviews` | Review Run |
| GET | `/api/v1/judge/runs/{run_id}/report` | Run Report |
| POST | `/api/v1/admin/cleanup` | Admin Cleanup |
| POST | `/api/v1/admin/prewarm` | Admin Prewarm |

## 错误码

| HTTP | code | 含义 |
|---|---|---|
| 422 | `VALIDATION_ERROR` | 请求参数不合法 / invalid request |
| 401 | `UNAUTHORIZED` | 缺少或无效的凭据 / missing or invalid credentials |
| 403 | `FORBIDDEN` | 无权访问该资源 / not allowed for this resource |
| 404 | `NOT_FOUND` | 资源不存在 / resource not found |
| 409 | `CONFLICT` | 状态冲突 / conflicting state |
| 413 | `PAYLOAD_TOO_LARGE` | 上传过大 / upload too large |
| 415 | `UNSUPPORTED_MEDIA_TYPE` | 文件类型不支持 / unsupported file type |
| 429 | `RATE_LIMITED` | 请求过于频繁 / too many requests |
| 500 | `INTERNAL` | 服务内部错误 / internal error |
| 502 | `UPSTREAM_FAILED` | 外部能力调用失败 / upstream service failed |
| 503 | `SERVICE_UNAVAILABLE` | 服务未就绪或未配置 / service unavailable or not configured |
| 504 | `UPSTREAM_TIMEOUT` | 外部能力超时 / upstream timeout |

## 角色与凭据

- 公开：建筑、讲解、出处、健康检查、评委概览与测试材料。
- 对话令牌：`POST /questions` 首次返回 `conversationToken`，之后读取/删除该对话需带 `X-Conversation-Token`，他人令牌返回 403。
- 演示令牌：`POST /judge/demos` 返回演示 ID 与 `X-Demo-Token`（12 小时）；评测批次、人工复核、导入材料、重置只作用于本演示。
- 管理令牌：`X-Admin-Token`（`.env` 的 `ADMIN_TOKEN`，未设置则管理接口关闭）；前端不暴露管理入口。

## 可运行示例（开发端口 8123）

```bash
curl -s http://127.0.0.1:8123/api/v1/health
curl -s http://127.0.0.1:8123/api/v1/ready
curl -s 'http://127.0.0.1:8123/api/v1/buildings?q=Yokohama'
curl -s -X POST http://127.0.0.1:8123/api/v1/questions -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: demo-1' -d '{"question":"巴公房子是哪年建成的？","building_id":"bagong","lang":"zh"}'
curl -s http://127.0.0.1:8123/api/v1/sources/S-WH-BAGONG
curl -s -X POST http://127.0.0.1:8123/api/v1/speech/synthesize -H 'Content-Type: application/json' \
  -d '{"kind":"narration","building_id":"bagong","lang":"zh"}'   # 返回 audioId；GET /api/v1/audio/<audioId> 取 WAV
curl -s -X POST http://127.0.0.1:8123/api/v1/speech/transcribe -F 'file=@question.wav' -F 'lang=auto'
```

