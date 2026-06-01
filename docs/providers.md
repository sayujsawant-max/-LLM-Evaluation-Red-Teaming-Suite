# EvalForge AI — Provider Integration

Phase 2 adds the **provider integration layer**: register, store, test, and
manage LLM provider connections. Providers are the models that EvalForge
evaluates and red-teams in later phases.

## Supported providers

| Provider | `provider` value | API key | Endpoint URL | litellm model string |
|---|---|---|---|---|
| OpenAI | `openai` | required | — | `gpt-4o` |
| Anthropic | `anthropic` | required | — | `anthropic/claude-3-5-sonnet-20241022` |
| Google Gemini | `gemini` | required | — | `gemini/gemini-1.5-pro` |
| Ollama (local) | `ollama` | optional | base URL (e.g. `http://localhost:11434`) | `ollama/llama3` |
| Custom (OpenAI-compatible) | `custom` | optional | **required** base URL | `openai/<model>` |

All providers are reached through a single [`litellm`](https://github.com/BerriAI/litellm)
abstraction (`app/services/llm_client.py`), so adding a provider is a matter of
mapping its model string and credentials.

## Provider config model

`provider_configs` columns used in Phase 2:

| Field | Notes |
|---|---|
| `name` | Display name, e.g. "Production GPT-4o" |
| `provider` | One of the values above |
| `model` | Provider model id |
| `endpoint_url` | Base URL (Ollama / custom) |
| `encrypted_key` | AES-256-GCM ciphertext — **never** the raw key |
| `default_params` | JSON, e.g. `{"temperature": 0.0, "max_tokens": 256}` |
| `is_active` | Inactive providers are excluded from run selection |
| `org_id` | Default local org until auth lands |

## Security model

- **Encryption at rest.** API keys are encrypted with **AES-256-GCM**
  (`app/services/encryption.py`) before they touch the database. A fresh random
  12-byte nonce is used per encryption, so identical keys produce different
  ciphertext.
- **Never returned.** API responses expose only a masked hint
  (`sk-p...wxyz`) via `masked_key`; the raw key is never serialized.
- **Decrypted only in memory** when a connection is tested or (later) used for an
  eval run.
- **Sanitized errors.** Connection-test failures are scrubbed so the API key can
  never appear in an error message or log line.
- **Update semantics.** On `PUT`, omit `api_key` to keep the existing key; send a
  new value to re-encrypt; send an empty string to clear it.
- The encryption key comes from `ENCRYPTION_KEY` (base64-encoded 32 bytes).

## API examples

Create an OpenAI provider:

```bash
curl -X POST http://localhost:8000/api/v1/providers \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Production GPT-4o",
    "provider": "openai",
    "model": "gpt-4o",
    "api_key": "sk-...",
    "default_params": {"temperature": 0.0, "max_tokens": 256}
  }'
```

Response (note the masked key, no raw key):

```json
{
  "id": "…",
  "name": "Production GPT-4o",
  "provider": "openai",
  "model": "gpt-4o",
  "endpoint_url": null,
  "masked_key": "sk-p...wxyz",
  "default_params": {"temperature": 0.0, "max_tokens": 256},
  "is_active": true,
  "created_at": "…"
}
```

List / get / update / delete:

```bash
curl http://localhost:8000/api/v1/providers
curl http://localhost:8000/api/v1/providers/{id}
curl -X PUT http://localhost:8000/api/v1/providers/{id} \
  -H "Content-Type: application/json" -d '{"name": "Renamed"}'   # keeps the key
curl -X DELETE http://localhost:8000/api/v1/providers/{id}
```

Test a connection (decrypts the key in memory and calls the provider):

```bash
curl -X POST http://localhost:8000/api/v1/providers/{id}/test -d '{}'
```

```json
{
  "success": true,
  "provider": "openai",
  "model": "gpt-4o",
  "response_text": "EvalForge provider connection OK",
  "latency_ms": 612,
  "prompt_tokens": 12,
  "completion_tokens": 7,
  "total_tokens": 19,
  "error": null
}
```

## Ollama / custom endpoint instructions

**Ollama (local):**
1. Install and run Ollama, then pull a model: `ollama pull llama3`.
2. Add a provider with `provider = ollama`, `model = llama3`, and
   `endpoint_url = http://localhost:11434` (no API key needed).
3. Click **Test** — EvalForge sends a minimal completion through litellm's
   Ollama adapter.

**Custom OpenAI-compatible endpoint:**
1. Set `provider = custom` and provide the base URL (required) plus an API key if
   the endpoint requires one.
2. The model is addressed as an OpenAI-compatible model behind your `endpoint_url`.

## What is intentionally deferred

- Real eval runs that *use* these providers (Phase 4+).
- Per-provider adaptive rate limiting and token-bucket throttling.
- Authentication / per-org isolation (currently a single default local org).
