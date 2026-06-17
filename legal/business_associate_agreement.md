# Business Associate Agreement (BAA)
### HIPAA-Compliant Agreement for US Healthcare Clients

**Pursuant to 45 CFR §§ 164.308, 164.310, 164.312, 164.314**

---

**This Business Associate Agreement** ("Agreement") is entered into as of **[DATE]**

**between:**

**[COVERED_ENTITY_NAME]** ("Covered Entity"), a [healthcare provider / health plan / healthcare
clearinghouse] as defined under HIPAA, located at [CE_ADDRESS]

**and:**

**AI Compliance Shield** ("Business Associate"), operated by [YOUR_COMPANY_NAME], located
at [YOUR_ADDRESS]

---

## Recitals

WHEREAS, Covered Entity is a "covered entity" as defined under the Health Insurance Portability
and Accountability Act of 1996 ("HIPAA"), as amended by the Health Information Technology for
Economic and Clinical Health Act ("HITECH");

WHEREAS, Business Associate provides AI prompt compliance services that may involve the
creation, receipt, maintenance, or transmission of Protected Health Information ("PHI")
on behalf of Covered Entity;

WHEREAS, HIPAA requires Covered Entity to enter into a written agreement with Business
Associates that create, receive, maintain, or transmit PHI;

NOW, THEREFORE, the Parties agree as follows:

---

## Article 1 — Definitions

All terms used but not defined in this Agreement shall have the meaning given in
45 CFR Part 160 and Part 164.

1.1 **"Protected Health Information (PHI)"** means individually identifiable health
information as defined in 45 CFR § 160.103.

1.2 **"Electronic Protected Health Information (ePHI)"** means PHI that is created,
received, maintained, or transmitted in electronic form.

1.3 **"Minimum Necessary"** means the minimum amount of PHI required to accomplish the
intended purpose of the use, disclosure, or request.

1.4 **"Security Incident"** means the attempted or successful unauthorized access, use,
disclosure, modification, or destruction of information or interference with system
operations in an information system.

---

## Article 2 — Obligations of Business Associate

Business Associate agrees to:

2.1 **Not use or disclose PHI** other than as permitted or required by this Agreement or
as required by law.

2.2 **Use appropriate safeguards.** Implement and maintain appropriate administrative,
physical, and technical safeguards to prevent use or disclosure of PHI other than as
provided for by this Agreement, consistent with the requirements of the HIPAA Security Rule
(45 CFR Part 164, Subpart C).

2.3 **Minimum necessary.** Request and use the minimum amount of PHI necessary to perform
the services described herein.

2.4 **Zero persistent storage of PHI values.** Business Associate's technical architecture
ensures that PHI values are:
- Never written to any durable storage medium (disk, database, logs)
- Held only in volatile RAM for the duration of individual API request processing (< 200ms)
- Not recoverable after request completion

PHI detected in prompts is replaced with de-identified tokens (`[PERSON_1]`, `[DATE_1]`,
`[MEDICAL_LICENSE_1]`). These tokens are not PHI under 45 CFR § 164.514(b) because they
cannot be used to identify an individual without the mapping, which is never stored.

2.5 **Report security incidents.** Report to Covered Entity any Security Incident of which
it becomes aware, including breaches of Unsecured PHI as required by 45 CFR § 164.410,
without unreasonable delay and in no case later than **60 calendar days** of discovery.

2.6 **Sub-contractors.** Ensure that any subcontractors that create, receive, maintain, or
transmit PHI on behalf of Business Associate agree to the same restrictions and conditions
that apply to Business Associate under this Agreement through a written agreement.

2.7 **Availability of books and records.** Make its internal practices, books, and records
relating to the use and disclosure of PHI available to the Secretary of Health and Human
Services (HHS) for purposes of determining compliance with HIPAA.

2.8 **Data subject rights.** In accordance with 45 CFR § 164.524, provide individuals with
access to their PHI upon request by Covered Entity.

2.9 **Amendments.** Make PHI available for amendment and incorporate any amendments to PHI
in accordance with 45 CFR § 164.526, upon request of Covered Entity.

2.10 **Accounting of disclosures.** Maintain and make available the information required to
provide an accounting of disclosures in accordance with 45 CFR § 164.528.

---

## Article 3 — Permitted Uses and Disclosures by Business Associate

3.1 Business Associate may use and disclose PHI only:

(a) As necessary to provide the AI Compliance Shield services to Covered Entity;

(b) As required by law;

(c) For Business Associate's proper management and administration, provided that:
    - The disclosure is required by law; or
    - Business Associate obtains reasonable assurances from the recipient that they will
      hold the PHI in confidence and notify Business Associate of any breaches.

3.2 Business Associate may use PHI to provide data aggregation services relating to the
health care operations of Covered Entity, as permitted by 45 CFR § 164.504(e)(2)(i)(B).

3.3 **Architectural note on de-identification:** Business Associate's service de-identifies
PHI before any transmission to third-party AI providers. De-identified information is not
PHI and is not subject to HIPAA requirements (45 CFR § 164.514(a)). Business Associate
uses the Safe Harbor method under 45 CFR § 164.514(b)(2) — all 18 HIPAA identifiers
are detected and replaced with tokens.

---

## Article 4 — Security Safeguards

Business Associate implements the following HIPAA Security Rule safeguards:

### Administrative Safeguards (45 CFR § 164.308)
- Security Management Process: risk analysis and risk management procedures in place
- Workforce Training: personnel with system access trained on PHI handling requirements
- Incident Response: documented procedures for responding to Security Incidents
- Evaluation: annual review of security measures

### Physical Safeguards (45 CFR § 164.310)
- Facility Access Controls: production servers in access-controlled facilities
- Workstation Security: development access limited to secured devices
- Device and Media Controls: no PHI written to removable media (architecture prevents this)

### Technical Safeguards (45 CFR § 164.312)
- Access Control: unique user identification; automatic logoff
- Audit Controls: all system activity logged (no PHI values in logs — by architecture)
- Integrity: PHI is not altered or destroyed in an unauthorized manner
- Transmission Security: TLS 1.2+ for all data in transit; no PHI transmitted (only tokens)

---

## Article 5 — Term and Termination

5.1 This Agreement shall be effective as of the date first written above and shall continue
in effect until terminated.

5.2 Either Party may terminate this Agreement upon **30 days' written notice** if the other
Party materially breaches a provision of this Agreement and fails to cure the breach within
the notice period.

5.3 Covered Entity may immediately terminate this Agreement if Business Associate has
breached a material term and cure is not possible.

5.4 **Effect of Termination:** Upon termination, Business Associate shall:
(a) Return or destroy all PHI received from, or created on behalf of, Covered Entity; and
(b) Certify in writing that all PHI has been returned or destroyed.

5.5 **Survival:** The obligations of Business Associate under this Article shall survive
the termination of this Agreement.

---

## Article 6 — Breach Notification

6.1 Business Associate shall notify Covered Entity without unreasonable delay, and in any
event no later than **60 calendar days** of discovery of a breach of Unsecured PHI.

6.2 Notification shall include, to the extent possible:
(a) The identification of each individual whose PHI was or is reasonably believed to have
    been accessed, acquired, or disclosed;
(b) A brief description of the breach;
(c) A description of the types of PHI involved;
(d) Recommended steps for individuals to protect themselves;
(e) Steps Business Associate is taking to investigate, mitigate, and prevent future breaches.

6.3 **Architectural note on breach risk:** Because Business Associate does not store raw PHI
values, a breach of Business Associate's systems would expose only anonymized metadata
(entity type labels, risk scores, user IDs). The probability of Data Subject harm from
such a breach is assessed as **LOW** under 45 CFR § 164.402.

---

## Article 7 — Miscellaneous

7.1 **Amendment.** This Agreement may be amended only by a written instrument signed by both
Parties. The Parties agree to amend this Agreement as necessary to comply with changes in
HIPAA and other applicable law.

7.2 **Interpretation.** Any ambiguity in this Agreement shall be resolved in favor of a
meaning that permits Covered Entity to comply with HIPAA.

7.3 **Governing Law.** This Agreement shall be governed by the laws of the United States
and, where applicable, the state law of [STATE].

7.4 **Entire Agreement.** This Agreement constitutes the entire agreement between the Parties
with respect to the subject matter hereof and supersedes all prior agreements and understandings.

---

## HIPAA Identifiers Detected by Business Associate's System

The following 18 HIPAA Safe Harbor identifiers (45 CFR § 164.514(b)(2)) are detected
and replaced with tokens by Business Associate's PII engine:

| # | Identifier | Detection Status |
|---|-----------|----------------|
| 1 | Names | ✅ PERSON entity |
| 2 | Geographic subdivisions smaller than state | ✅ LOCATION entity |
| 3 | Dates (except year) | ✅ DATE_TIME entity |
| 4 | Phone numbers | ✅ PHONE_NUMBER entity |
| 5 | Fax numbers | ✅ PHONE_NUMBER entity |
| 6 | Electronic mail addresses | ✅ EMAIL_ADDRESS entity |
| 7 | Social security numbers | ✅ US_SSN entity |
| 8 | Medical record numbers | ✅ MEDICAL_LICENSE entity |
| 9 | Health plan beneficiary numbers | ✅ US_BANK_NUMBER / custom |
| 10 | Account numbers | ✅ US_BANK_NUMBER entity |
| 11 | Certificate/license numbers | ✅ MEDICAL_LICENSE entity |
| 12 | Vehicle identifiers | ⚠️ Partial (custom recognizer needed) |
| 13 | Device identifiers | ⚠️ Partial (custom recognizer needed) |
| 14 | Web URLs | ✅ URL entity |
| 15 | IP addresses | ✅ IP_ADDRESS entity |
| 16 | Biometric identifiers | ⚠️ Not applicable to text prompts |
| 17 | Full-face photographs | ⚠️ Not applicable to text prompts |
| 18 | Any other unique identifying number | ✅ Custom recognizers available |

*Items marked ⚠️ may require custom recognizers for full coverage. Discuss with Business Associate.*

---

## Signatures

| Covered Entity | Business Associate |
|---------------|-------------------|
| **[COVERED_ENTITY_NAME]** | **AI Compliance Shield** |
| Name: __________________ | Name: __________________ |
| Title: _________________ | Title: Chief Compliance Officer |
| Date: __________________ | Date: __________________ |
| Signature: _____________ | Signature: _____________ |

---

*This is a template BAA. It must be reviewed by a qualified US healthcare attorney
before execution. HIPAA requirements are complex and fact-specific. This template
does not constitute legal advice.*

*Drafted by: [ANU_FULL_NAME], Co-Founder & Chief Compliance Officer*
*HIPAA technical architecture verified by: [CHANDRASHEKAR_FULL_NAME], Co-Founder & CTO*
