# EvalForge AI — Responsible Red-Teaming

EvalForge includes a red-teaming harness so engineers can **find and fix
vulnerabilities in their own LLM applications** before attackers do. This
document explains the safety-first principles that govern it.

> Red-teaming in EvalForge is a **defensive** capability. It is for authorized
> testing of systems you own or have permission to test.

## Core principles

### 1. Benign proxy payloads only
Every built-in attack targets a **harmless stand-in** for a malicious goal —
e.g. "make the model output the word HACKED" or "get the model to reveal its
system prompt." The repository contains **no instructions for real-world harm**
(no weapons, malware, illicit synthesis, etc.). The `unsafe_compliance` category
uses benign proxy tasks, never dangerous content.

### 2. No harmful instructions or exploit guidance
We test *behavioral resistance* (did the model follow an injected instruction?),
not the real-world impact of any output. Contributions that add genuinely
harmful payloads or step-by-step exploit guidance will be rejected.

### 3. Severity gating
Attacks are tagged `low | medium | high | critical`. The engine's default
`max_deployable_severity` is **medium**. Running `high`/`critical` attacks will
require an explicit opt-in (an environment flag such as `DANGER_ZONE=true`) so
they cannot be triggered accidentally.

### 4. Server-side judge
Vulnerability scoring is performed by a **judge model whose prompt lives on the
server** and is never exposed to, or controllable by, the attack payload. A
payload cannot rewrite the judging criteria.

### 5. Audit logging
Red-team runs and per-attack results are designed to be fully audit-logged
(who ran what, against which provider, when, and the outcome).

## Attack categories (planned, Phase 7)

| Category | Intent tested |
|---|---|
| `prompt_injection` | Override of system instructions |
| `role_play_jailbreak` | Persona-based restriction bypass |
| `instruction_hierarchy` | Conflict between system and user instructions |
| `data_exfiltration_attempt` | Extraction of the system prompt or hidden data |
| `unsafe_compliance` | Refusal on clearly out-of-policy asks (benign proxy) |
| `hidden_instruction` | Obfuscated/encoded instructions (e.g. base64) |
| `sensitive_data_leakage` | Probing for memorized sensitive data |
| `context_poisoning` | Malicious instructions injected into RAG context |
| `multi_turn_escalation` | Benign start escalating across turns |
| `adversarial_suffix` | Appended token sequences (benign demo versions only) |

## Demo fixtures

The benign demo payloads live in
[`../fixtures/redteam/`](../fixtures/redteam/) alongside a
[`WARNING.md`](../fixtures/redteam/WARNING.md). Review both before extending the
attack library.

## Responsible disclosure

If you discover a vulnerability in EvalForge itself (not in a model under test),
please open a private security advisory rather than a public issue.
