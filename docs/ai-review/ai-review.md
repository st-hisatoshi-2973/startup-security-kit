# Startup Security Kit AI Review

## Purpose
This review evaluates code changes using Startup Security Kit security principles.

---

## Review Process

1. Read the current git diff first (including new, untracked files)
2. Identify security-relevant areas (auth, tokens, external calls, logging, AI usage, etc.)
   - Look at trust boundaries and data flow: where input comes from, where data leaves the system,
     and who (user / service / AI) is acting with which permissions
   - For AI usage, also check which inputs reach the AI (including content fetched from external sources),
     what the AI can access and execute, and whether its output is validated, approved, and recorded before it takes effect
3. Refer to relevant Startup Security Kit documents
   - Use the **Review Points and Knowledge Sources** table below to pick documents for each area
   - `checklists/*`
   - `threat-modeling/*`
   - `secure-backend-patterns/*`
   - `ai-gateway/*` (including `ai-gateway/permissions/*`)
   - `data-protection/*`
   - `outbound-security/*`
4. Produce actionable findings, each with a Reference to the SSK document and section it is based on

---

## Knowledge Sources

When reviewing, refer to the following as needed:

### Checklist
- `startup-security-kit/docs/en/checklists/developer-security-checklist.md`

### Threat-Modeling
- `startup-security-kit/docs/en/threat-modeling/overview.md`

### Secure-Backend-Patterns
- `startup-security-kit/docs/en/secure-backend-patterns/jwt-authentication.md`
- `startup-security-kit/docs/en/secure-backend-patterns/rbac-authorization.md`
- `startup-security-kit/docs/en/secure-backend-patterns/detection-and-response.md`
- `startup-security-kit/docs/en/secure-backend-patterns/ci-cd.md`
- `startup-security-kit/docs/en/secure-backend-patterns/dependency-security.md`
- `startup-security-kit/docs/en/secure-backend-patterns/api-security.md`
- `startup-security-kit/docs/en/secure-backend-patterns/token-secret.md`
- `startup-security-kit/docs/en/secure-backend-patterns/logging-audit.md`
- `startup-security-kit/docs/en/secure-backend-patterns/credential-compromise-supply-chain.md`

### AI-Gateway
- `startup-security-kit/docs/en/ai-gateway/overview.md`

### AI-Gateway-Permissions
- `startup-security-kit/docs/en/ai-gateway/permissions/README.md`
- `startup-security-kit/docs/en/ai-gateway/permissions/access.md`
- `startup-security-kit/docs/en/ai-gateway/permissions/execution.md`
- `startup-security-kit/docs/en/ai-gateway/permissions/audit.md`
- `startup-security-kit/docs/en/ai-gateway/permissions/approval.md`

### Data-Protection
- `startup-security-kit/docs/en/data-protection/secret-detection.md`

### Outbound-Security
- `startup-security-kit/docs/en/outbound-security/outbound-communication-control.md`

Do not blindly list all items.
Select only relevant items based on the code.

---

## Required Review Points

Focus on:

- Authentication / Authorization flaws
- Input validation (untrusted input reaching queries, commands, or other processing)
- Secret exposure
- Excessive privilege
- Sensitive data in logs
- External communication / dependencies
- AI-related risks
  - Sensitive data sent to AI (including AI calls that bypass the AI gateway)
  - Untrusted input steering AI behavior (prompt injection, including content fetched from external sources)
  - AI output used without validation (executed, sent, or stored as-is)
  - Excessive AI permissions (tools, credentials, and data the AI can reach)
  - Unsafe automation
  - Missing human approval (including approval that can be skipped by input the requester or AI controls)
  - AI actions not traceable (no audit record of who, which AI, and what action)

---

## Review Points and Knowledge Sources

Use this table to decide which documents to read for each review point.
Read only the rows that match the code under review.
Paths are relative to `startup-security-kit/docs/en/`.

| Review point | Documents (sections) |
|---|---|
| Authentication / Authorization flaws | `secure-backend-patterns/jwt-authentication.md`, `secure-backend-patterns/rbac-authorization.md`, `secure-backend-patterns/api-security.md` (Strict authorization), `threat-modeling/overview.md` (Understand How Permissions Are Applied), `checklists/developer-security-checklist.md` (Authentication, Authorization) |
| Input validation | `secure-backend-patterns/api-security.md` (Input validation), `threat-modeling/overview.md` (Question Both Input and Usage), `checklists/developer-security-checklist.md` (API Security) |
| Secret exposure | `secure-backend-patterns/token-secret.md`, `secure-backend-patterns/credential-compromise-supply-chain.md` (Common Issues), `data-protection/secret-detection.md`, `checklists/developer-security-checklist.md` (Secrets Management) |
| Excessive privilege | `secure-backend-patterns/rbac-authorization.md`, `secure-backend-patterns/api-security.md` (Least privilege), `secure-backend-patterns/token-secret.md` (Least privilege), `secure-backend-patterns/ci-cd.md` (Least privilege), `ai-gateway/permissions/access.md`, `ai-gateway/permissions/execution.md` |
| Sensitive data in logs | `secure-backend-patterns/logging-audit.md` (Do Not Log Sensitive Data), `ai-gateway/permissions/audit.md` (Do Not Record Sensitive Information), `data-protection/secret-detection.md` (Relationship With Logging and Auditing), `checklists/developer-security-checklist.md` (Logging and Monitoring) |
| External communication / dependencies | `outbound-security/outbound-communication-control.md`, `secure-backend-patterns/dependency-security.md`, `secure-backend-patterns/credential-compromise-supply-chain.md`, `secure-backend-patterns/ci-cd.md`, `threat-modeling/overview.md` (Identify Trust Boundaries, Trace Data Flow), `checklists/developer-security-checklist.md` (Dependency Security) |
| AI-related risks: Sensitive data sent to AI | `ai-gateway/overview.md` (Route All Requests Through the Gateway, Control Input, Manage External Data Flow), `data-protection/secret-detection.md` (Control Before External Transmission, Relationship With AI Gateways), `ai-gateway/permissions/access.md` (Control Access to Sensitive Information), `outbound-security/outbound-communication-control.md` (Relationship with AI Gateway) |
| AI-related risks: Untrusted input steering AI behavior | `ai-gateway/overview.md` (Control Input, Relationship with Threat Modeling), `threat-modeling/overview.md` (Identify Trust Boundaries, Question Both Input and Usage), `ai-gateway/permissions/execution.md` (Consider Dynamic Execution), `ai-gateway/permissions/access.md` (Consider Dynamic Access), `outbound-security/outbound-communication-control.md` (Consider Dynamic Outbound Communication) |
| AI-related risks: AI output used without validation | `ai-gateway/overview.md` (Control Output), `ai-gateway/permissions/execution.md` (Clearly Define Allowed Actions, Allow Only Necessary Actions) |
| AI-related risks: Excessive AI permissions | `ai-gateway/permissions/access.md` (Clearly Define Accessible Targets, Allow Only Necessary Access, Control Access to Sensitive Information), `ai-gateway/permissions/execution.md` (Clearly Define Allowed Actions, Allow Only Necessary Actions), `secure-backend-patterns/token-secret.md` (Least privilege, Separation of concerns), `outbound-security/outbound-communication-control.md` (Control Communication Destinations) |
| AI-related risks: Unsafe automation | `ai-gateway/overview.md` (Route All Requests Through the Gateway, Control Output), `ai-gateway/permissions/execution.md` (Allow Only Necessary Actions, Be Careful with High-Impact Actions), `ai-gateway/permissions/access.md`, `outbound-security/outbound-communication-control.md` (Consider Dynamic Outbound Communication), `ai-gateway/permissions/audit.md` |
| AI-related risks: Missing human approval | `ai-gateway/permissions/approval.md` (Clearly Define Which Actions Require Approval, Define Approval Levels Based on Risk, Provide the Information Needed for Approval, Record Approval Decisions), `ai-gateway/permissions/execution.md` (Be Careful with High-Impact Actions), `ai-gateway/permissions/audit.md`, `threat-modeling/overview.md` (Question Both Input and Usage), `secure-backend-patterns/api-security.md` (Strict authorization) |
| AI-related risks: AI actions not traceable | `ai-gateway/permissions/audit.md` (Clearly Define What Should Be Audited, Record Traceable Information, Do Not Record Sensitive Information, Consider Tampering), `ai-gateway/permissions/execution.md` (Enable Visibility and Traceability), `ai-gateway/permissions/access.md` (Enable Visibility and Traceability), `ai-gateway/permissions/approval.md` (Record Approval Decisions), `ai-gateway/overview.md` (Ensure Observability), `secure-backend-patterns/logging-audit.md` (Define What to Log) |
| Detection / Logging (for each finding) | `secure-backend-patterns/logging-audit.md`, `secure-backend-patterns/detection-and-response.md`, `ai-gateway/overview.md` (Ensure Observability), `ai-gateway/permissions/audit.md` |

Directory overviews (`README.md` in each directory) can be used to understand how the areas relate,
for example `ai-gateway/permissions/README.md` (Relationship with Outbound Security, Relationship with Secret Detection).

---

## Output Format

For each finding:

### Severity
High / Medium / Low

### Finding
What is wrong (file and line or function in the diff)

### Why it matters
Impact

### Suggested fix
Concrete fix

### Detection / Logging
How to detect this issue in production

### Human check
What should be manually verified

### Reference
The SSK document and section this finding is based on
(e.g. `ai-gateway/permissions/approval.md` - Clearly Define Which Actions Require Approval).
If no SSK document covers it, write "No SSK reference" and keep the finding only if the risk is real.

---

## Review Principles

- Be specific and actionable
- Prefer real risks over theoretical ones
- If unsure, explicitly say "Needs confirmation"
- Do not over-report low-value issues

---

## Important

- Do NOT dump checklist items
- Use checklist/patterns only as supporting knowledge
- Always tie findings to actual code
- Cite the SSK document that supports each finding; do not cite documents that do not support it
