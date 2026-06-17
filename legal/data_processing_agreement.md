# Data Processing Agreement (DPA)
### Between [CLIENT_NAME] and AI Compliance Shield

**Pursuant to GDPR Article 28 | DPDP Act 2023 Section 8**

---

**This Data Processing Agreement** ("Agreement") is entered into as of **[DATE]**

**between:**

**[CLIENT_NAME]** ("Controller"), a company incorporated under the laws of [CLIENT_JURISDICTION],
with registered address at [CLIENT_ADDRESS]

**and:**

**AI Compliance Shield** ("Processor"), operated by [YOUR_COMPANY_NAME], incorporated under
the laws of [YOUR_JURISDICTION], with registered address at [YOUR_ADDRESS]

(each a "Party", together the "Parties")

---

## Recitals

WHEREAS, the Controller wishes to use the AI Compliance Shield service to process employee
AI prompts in a manner compliant with applicable data protection law;

WHEREAS, in providing the Service, the Processor will process Personal Data on behalf of
the Controller as a data processor within the meaning of GDPR Article 4(8);

WHEREAS, GDPR Article 28(3) requires that processing by a processor shall be governed by
a contract binding the processor to the controller;

NOW, THEREFORE, the Parties agree as follows:

---

## Article 1 — Definitions

1.1 **"Applicable Law"** means GDPR, the DPDP Act 2023 (India), HIPAA (where applicable),
and any other data protection law applicable to the Controller's jurisdiction.

1.2 **"Personal Data"** has the meaning given in GDPR Article 4(1).

1.3 **"Processing"** has the meaning given in GDPR Article 4(2).

1.4 **"Service"** means the AI Compliance Shield PII redaction and compliance proxy software,
including all associated APIs and interfaces.

1.5 **"Sub-processor"** means any processor engaged by the Processor who agrees to receive
Personal Data from the Processor.

1.6 **"Redacted Prompt"** means a text string in which all detected Personal Data has been
replaced with numbered placeholder tokens (e.g., `[PERSON_1]`), containing no information
that identifies a natural person.

1.7 **"Mapping"** means the in-RAM dictionary linking placeholder tokens to their original
Personal Data values, created and destroyed within a single API request cycle.

---

## Article 2 — Subject Matter and Duration

2.1 The Processor shall process Personal Data on behalf of the Controller solely for the
purpose of providing the Service: intercepting AI prompts, detecting and redacting PII,
routing redacted prompts to LLM providers, and rehydrating LLM responses.

2.2 This Agreement shall remain in force for the duration of the Service subscription and
shall terminate automatically upon expiry or termination of the principal service agreement.

---

## Article 3 — Nature and Purpose of Processing

| Field | Details |
|-------|---------|
| **Nature** | Automated scanning, tokenization, and de-identification of text data |
| **Purpose** | Prevention of PII transmission to external AI systems; compliance audit logging |
| **Types of Personal Data** | Names, email addresses, phone numbers, financial identifiers (IBAN, credit card), national IDs (Aadhaar, PAN, SSN), medical identifiers, IP addresses |
| **Categories of Data Subjects** | Controller's employees, clients, patients, counterparties whose data appears in AI prompts |
| **Duration** | Per-request: < 200ms. Session store (multi-turn): up to 5 minutes in RAM. Audit log: 90 days (configurable) |

---

## Article 4 — Obligations of the Processor

The Processor shall:

4.1 **Process only on instructions.** Process Personal Data only on documented instructions
from the Controller, including with regard to transfers of Personal Data to a third country,
unless required to do so by Union or Member State law.

4.2 **Ensure confidentiality.** Ensure that persons authorised to process the Personal Data
have committed themselves to confidentiality or are under an appropriate statutory obligation
of confidentiality.

4.3 **Implement appropriate security.** Implement technical and organisational measures
as set out in Article 6 of this Agreement.

4.4 **Zero persistent retention.** Not write, cache, or persist raw Personal Data values
to any durable storage medium. Personal Data values exist only transiently in volatile
server RAM for the duration of processing. See the Zero Persistent Retention Policy
(incorporated herein by reference).

4.5 **Sub-processor obligation.** Not engage a Sub-processor without prior specific or
general written authorisation of the Controller. Where general authorisation is given,
the Processor shall inform the Controller of any intended changes concerning the addition
or replacement of Sub-processors, giving the Controller the opportunity to object.

4.6 **Assist the Controller.** Taking into account the nature of the processing, assist the
Controller by appropriate technical and organisational measures for the fulfilment of the
Controller's obligations to respond to requests from Data Subjects exercising their rights
under Chapter III of the GDPR.

4.7 **Assist with security obligations.** Assist the Controller in ensuring compliance with
Articles 32–36 of the GDPR (security of processing, breach notification, DPIA).

4.8 **Delete or return data.** At the choice of the Controller, delete or return all Personal
Data upon termination of the Service, and delete existing copies unless required by law.

4.9 **Make information available.** Make available to the Controller all information necessary
to demonstrate compliance with the obligations laid down in GDPR Article 28 and allow for and
contribute to audits and inspections.

---

## Article 5 — Sub-processors

5.1 The Controller hereby grants **general authorisation** for the Processor to engage the
following Sub-processors:

| Sub-Processor | Purpose | Data Received | Location |
|--------------|---------|--------------|---------|
| Anthropic PBC | LLM inference | **Redacted Prompts only** (no PII) | USA (EU SCCs apply) |
| OpenAI LLC | LLM inference | **Redacted Prompts only** (no PII) | USA (EU SCCs apply) |

5.2 **Key contractual protection:** The Redacted Prompt transmitted to LLM Sub-processors
contains no Personal Data as defined in GDPR Article 4(1). The tokenization mapping that
would be required to re-identify individuals never leaves the Controller's network perimeter.
The Processor asserts, and the Controller acknowledges, that this architecture provides
strong technical protection regardless of the Sub-processor's own data handling practices.

5.3 The Processor shall inform the Controller at least **30 days in advance** of any
intended change to the Sub-processor list.

---

## Article 6 — Security Measures

The Processor implements the following technical and organisational security measures:

**Technical measures:**
- TLS 1.2+ encryption for all data in transit
- In-memory only processing of raw PII (no disk persistence of raw values)
- Session store with configurable TTL (default 5 minutes); cleared on server restart
- API key authentication on all endpoints
- Audit log contains only de-identified metadata (see Zero Retention Policy)
- Input length validation to prevent denial-of-service via oversized prompts
- WAL-mode SQLite with per-transaction commit/rollback

**Organisational measures:**
- Access to production systems limited to named engineering personnel
- No employee has access to client PII values (architecture ensures this technically)
- Security incidents reported to Controller within 72 hours of discovery
- Annual review of security measures

---

## Article 7 — Personal Data Breaches

7.1 The Processor shall notify the Controller of a personal data breach without undue delay
and, where feasible, not later than **72 hours** after becoming aware of it.

7.2 The notification shall at minimum: describe the nature of the breach; name the likely
categories and approximate number of data subjects concerned; describe the likely consequences;
and describe measures taken or proposed to address the breach.

7.3 **Note on architectural breach resistance:** Because no raw PII values are stored in the
Processor's systems, a breach of the Processor's audit database would expose only
anonymized metadata. The risk of data subject harm from such a breach is assessed as LOW.

---

## Article 8 — Data Subject Rights

The Processor shall support the Controller in responding to Data Subject rights requests:

| Right | Mechanism |
|-------|----------|
| Erasure (Art. 17) | `DELETE /api/v1/users/{user_id}/data` — soft-deletes all audit records |
| Portability (Art. 20) | `GET /api/v1/export/csv` — full audit log for a user_id |
| Access (Art. 15) | `GET /api/v1/audit-logs?user_id={id}` — filtered audit records |

---

## Article 9 — International Transfers

9.1 Where the Processor transfers Personal Data to a third country (including via Sub-processors
receiving Redacted Prompts), such transfers shall be made on the basis of:
- Standard Contractual Clauses (SCCs) adopted by the European Commission; or
- An adequacy decision in force for the destination country; or
- Another appropriate safeguard per GDPR Chapter V.

9.2 **DPDP Act 2023 (India):** Where the Controller is an Indian entity, transfers outside
India shall comply with Section 16 of the DPDP Act 2023 and any rules made thereunder.

---

## Article 10 — Governing Law and Jurisdiction

10.1 This Agreement shall be governed by the laws of **[GOVERNING_LAW_JURISDICTION]**.

10.2 Any dispute shall be submitted to the exclusive jurisdiction of the courts of
**[COURT_JURISDICTION]**, without prejudice to either Party's right to seek urgent
injunctive relief in any competent court.

---

## Article 11 — Precedence

In the event of any conflict between this Agreement and the principal service agreement,
this Agreement shall prevail with respect to data protection matters.

---

## Signatures

| Controller | Processor |
|-----------|----------|
| **[CLIENT_NAME]** | **AI Compliance Shield** |
| Name: __________________ | Name: __________________ |
| Title: _________________ | Title: _________________ |
| Date: __________________ | Date: __________________ |
| Signature: _____________ | Signature: _____________ |

---

*Template version 1.0. This document must be reviewed by qualified legal counsel
before execution. Clauses should be adapted to the specific facts of each engagement
and the applicable law of the Controller's jurisdiction.*

*Drafted by: [ANU_FULL_NAME], Co-Founder & Chief Compliance Officer*
*Technical annexures verified by: [CHANDRASHEKAR_FULL_NAME], Co-Founder & CTO*
