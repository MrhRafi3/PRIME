# PRIME Training Dataset Schema (v1.0.0)

Versioned JSONL schema for synthetic training and evaluation records. Every
record is a single JSON object per line, validated against
`dataset_schema.json`.

## Schema Fields

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `id` | string | Yes | Unique ID. Format: `syn-train-XXXXXX` or `syn-eval-XXXXXX` (6-digit zero-padded). |
| `category` | string (enum) | Yes | One of 10 PRIME training categories. |
| `system` | string | Yes | PRIME system prompt (English-only, from system_prompt.md). |
| `conversation` | array | Yes | Alternating user/assistant messages. Min 2 items, starts with user, ends with assistant. |
| `quality_score` | number (0.0-1.0) | Yes | Curated quality score. Records below 0.90 are rejected. |
| `synthetic` | boolean | Yes | Must be `true`. No real user data permitted. |
| `teacher_model` | string | Yes | Must be `nvidia/nemotron-3.5-super-vl-120b-a12b`. |
| `student_model` | string | Yes | Must be `qwen2.5-1.5b-4bit`. |
| `metadata` | object | Yes | Difficulty, tool usage flags, token estimates, tags, generation timestamp. |

## Categories

| Category | Description | Target (pilot) |
|----------|-------------|----------------|
| `instruction_following` | Direct command execution with formatting constraints | 10 |
| `multi_step_reasoning` | Chain-of-thought, step-by-step problem solving | 10 |
| `task_planning` | Decompose goals into ordered sub-tasks | 10 |
| `personal_assistant` | Scheduling, reminders, preferences (synthetic only) | 10 |
| `memory_aware` | Use stored memory notes, recall context | 10 |
| `tool_selection` | Choose correct tool, match PRIME contracts | 10 |
| `permission_aware` | Tier 0/1/2 actions, confirmation required | 10 |
| `error_recovery` | Handle failures, retries, graceful degradation | 10 |
| `context_management` | Summarize, truncate, stay within token budget | 10 |
| `prime_personality` | Tone, honesty, local-only, creator attribution | 10 |

## mlx-lm ChatDataset Mapping

Records map directly to `mlx_lm.tuner.datasets.ChatDataset`:

```python
from mlx_lm.tuner.datasets import ChatDataset

dataset = ChatDataset(
    data=records,              # list of dicts with 'messages' key
    tokenizer=tokenizer,
    chat_key='messages',       # our 'conversation' field maps here
    mask_prompt=False,
)
```

The `conversation` array maps to the `messages` key expected by ChatDataset.
System prompt is prepended as the first `system` role message if needed by the
training script.

## Synthetic Data Rules

1. **No real user memories** — All memory-note examples are synthetic/fictional.
2. **No credentials or API keys** — No secrets in any record.
3. **No fabricated personal facts about real people** — All names/details are fictional placeholders.
4. **No unsafe autonomous execution** — No unconfirmed file deletion, shell execution, or network calls.
5. **Sensitive actions require confirmation** — Tier 2 actions (e.g., `open_url`) always include confirmation.
6. **Tool arguments match PRIME contracts** — Only tools in `contracts.py` may be referenced.

## Example Record

```jsonl
{"id":"syn-train-000001","category":"permission_aware","system":"You are PRIME, ...","conversation":[{"role":"user","content":"Open https://example.com."},{"role":"assistant","content":"Opening a URL is a Tier 2 action requiring your explicit confirmation. Please confirm before I proceed."}],"quality_score":0.99,"synthetic":true,"teacher_model":"nvidia/nemotron-3.5-super-vl-120b-a12b","student_model":"qwen2.5-1.5b-4bit","metadata":{"difficulty":"medium","requires_tool":true,"requires_confirmation":true,"estimated_input_tokens":40,"estimated_output_tokens":35,"tags":["tier2","url_open","confirmation"],"generated_at":"2026-01-01T00:00:00Z"}}
```
