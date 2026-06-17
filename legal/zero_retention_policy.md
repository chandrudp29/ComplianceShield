# Zero Persistent Retention Policy
### AI Compliance Shield — Technical Data Handling Statement

**Version:** 1.0
**Effective Date:** [DATE]
**Jurisdiction:** Global (GDPR, DPDP Act 2023, HIPAA compliant)

---

> **IMPORTANT — LEGAL PRECISION NOTICE**
>
> This document uses the term **"zero PERSISTENT retention"** — not "zero retention."
> During active API request processing (~200ms), raw PII temporarily exists in server RAM.
> This is technically unavoidable for any processing system. What we guarantee is that
> this data is **never written to disk, never transmitted to a third party, and is not
> recoverable after the request completes.** This distinction is critical for GDPR
> Article 5(1)(e) compliance and survives regulatory audit.

---

## 1. Scope

This policy applies to all Personal Data processed by the AI Compliance Shield software
("the Service") when deployed in any configuration: on-premises, private cloud, or
SaaS-hosted.

"Personal Data" has the meaning given in GDPR Article 4(1), the DPDP Act 2023 Section 2(t),
and any equivalent definition in applicable local law.

---

## 2. The Data Lifecycle — What Happens to Your Data

### Stage 1: Receipt (< 1ms)
The user's prompt arrives at the API endpoint over TLS-encrypted transport.
The raw prompt is loaded into server RAM (volatile memory only).

### Stage 2: PII Detection and Redaction (< 50ms)
The PII engine (Microsoft Presidio + custom recognizers) scans the text.
Each detected PII element is replaced with a numbered token: `[PERSON_1]`, `[CREDIT_CARD_1]`, etc.

A **mapping dictionary** is created: `{"[PERSON_1]": "John Doe", "[CREDIT_CARD_1]": "4532-7891-2034-6621"}`

**This mapping exists ONLY in server RAM.** It is never written to any persistent storage.

### Stage 3: LLM Transmission (50–200ms)
Only the **redacted prompt** (containing no raw PII) is transmitted to the LLM provider
(OpenAI, Anthropic, or equivalent). The mapping is never transmitted.

**What the LLM provider receives:** `"Draft a fraud alert for [PERSON_1], card [CREDIT_CARD_1]."`

Under GDPR Article 4(1), `[PERSON_1]` is **not personal data** — it does not identify a
natural person without the mapping, which never leaves the client's network perimeter.

### Stage 4: Rehydration (< 10ms)
The LLM response (containing placeholders) is received. The mapping dictionary is used
to restore original values in the response text. This operation occurs entirely in RAM.

### Stage 5: Request Completion and Garbage Collection
The function returns. The mapping dictionary in local scope goes out of scope and is
**garbage collected by the Python runtime.** It is not recoverable.

For multi-turn sessions only: the mapping is held in a **RAM-only session store** with a
configurable TTL (default: 5 minutes). It is never written to disk. Server restart
clears all sessions permanently.

### Stage 6: Audit Log Writing
The audit log record contains:
- ✅ `pii_entity_types`: e.g., `["PERSON", "CREDIT_CARD"]` — type labels only
- ✅ `pii_entity_count`: integer count
- ✅ `redacted_prompt`: the safe version with `[PLACEHOLDER]` tokens only
- ✅ `risk_score`, `risk_level`
- ✅ `user_id`, `department`, `timestamp_utc`, `tenant_id`

The audit log record does **NOT** contain:
- ❌ Original PII values (names, numbers, codes)
- ❌ The placeholder→value mapping
- ❌ The rehydrated LLM response (which contains restored original values)
- ❌ Any data that identifies the natural person behind a placeholder

---

## 3. Storage Architecture

| Storage Layer | Contains PII? | Justification |
|--------------|-------------|---------------|
| Server RAM (active request) | YES — transiently | Required for processing; < 200ms; not recoverable after GC |
| Server RAM (session store) | YES — temporarily | Multi-turn support; RAM only; TTL = 5 min; cleared on restart |
| SQLite / PostgreSQL audit DB | **NO** | Only placeholders and metadata stored (see §2 Stage 6) |
| Application logs | **NO** | Log statements contain only entity types and counts, never values |
| LLM provider network | **NO** | Only redacted prompts transmitted; mapping never sent |
| Backup / snapshots | **NO** | DB contains no PII; RAM is not backed up |

---

## 4. Sub-Processor Disclosure

When using cloud-hosted deployment or when the LLM provider is called:

| Sub-Processor | Role | Data Received | DPA Link |
|--------------|------|--------------|---------|
| Anthropic PBC | LLM inference | Redacted prompts only (no PII) | anthropic.com/legal/privacy |
| OpenAI LLC | LLM inference | Redacted prompts only (no PII) | openai.com/policies/privacy-policy |
| [CLOUD_PROVIDER] | Infrastructure hosting | Encrypted traffic, audit DB (no PII) | [DPA_URL] |

**Key legal argument:** Because we transmit only tokenized, de-identified text to LLM providers,
we argue under GDPR Article 4(1) that LLM providers do not process "personal data" and therefore
the standard sub-processor notification requirements of Article 28(2) may not apply to the LLM
transmission step. Clients should obtain independent legal advice on this point for their
specific jurisdiction.

---

## 5. Retention Schedule

| Data Type | Retention Period | Deletion Method |
|-----------|----------------|----------------|
| Audit log records | 90 days (configurable) | Automated hard-delete via `purge_expired_records()` |
| Session mappings (RAM) | 5 minutes from last activity | Automatic TTL expiry + garbage collection |
| GDPR erasure request records | 3 years | Manual deletion per legal hold schedule |

---

## 6. Data Subject Rights

| GDPR Right | Article | Implementation |
|-----------|---------|---------------|
| Right to Erasure | Art. 17 | `DELETE /api/v1/users/{user_id}/data` — soft-deletes all records |
| Right to Portability | Art. 20 | `GET /api/v1/export/csv` — full audit log export |
| Right of Access | Art. 15 | Audit log query by user_id |
| Right to Rectification | Art. 16 | Not applicable — no PII values stored |

---

## 7. Verification

This policy is **technically verifiable** by any qualified engineer:

1. Review `compliance_shield/pii_engine.py` — `redact()` function returns mapping as a local
   variable, never writes to disk
2. Review `compliance_shield/session_store.py` — `_store` is a module-level dict (RAM only)
3. Review `compliance_shield/audit_log.py` — SQL schema contains no column for raw PII values
4. Review `compliance_shield/llm_client.py` — `send_prompt()` receives only the redacted string
5. Run `grep -r "mapping" compliance_shield/audit_log.py` — returns zero results

---

## 8. Governing Law

This policy is interpreted under the laws of [JURISDICTION]. Any dispute shall be resolved
in [COURT/ARBITRATION_VENUE].

---

*Drafted by: [ANU_FULL_NAME], Co-Founder & Chief Compliance Officer*
*Technical review by: [CHANDRASHEKAR_FULL_NAME], Co-Founder & CTO*
*Last reviewed: [DATE]*

> This document is a template. It must be reviewed by qualified legal counsel
> before use in client contracts or regulatory submissions.
