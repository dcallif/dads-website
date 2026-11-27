# Manual release review

Independent identity verification is intentionally **not automated**. A trained staff reviewer makes the decision using the checklist below, records the evidence reviewed, and approves or denies the request in Django admin.

## Before approving

1. Open the release request in Django admin. Confirm it is **Pending review** and the release plan is still armed.
2. Confirm the requester matches a designated person on the account, including the email address recorded for them. Do not rely on the request email alone.
3. Independently verify the owner's death or incapacity using the uploaded evidence and at least one outside source:
   - death certificate or obituary
   - funeral home or cemetery
   - the verification contact named in the release plan
   - a lawyer, physician, or other professional where appropriate
4. Confirm the requester's identity and relationship through a separate channel if possible.
5. Review every supporting document for consistency with the owner and requester.
6. Check that the drawers selected for this person are the ones the owner intended.
7. Record a verification reference (certificate number, contact name, date/time, or case number) and encrypted review notes.

## Approval checklist in admin

- **Identity verified** — the requester is who they claim to be.
- **Evidence reviewed** — every uploaded supporting document has been examined.
- **Verification reference** — enough detail to reconstruct the check later.
- **Review notes** — what was checked, who was contacted, and any concerns.

Approval is blocked until identity is marked verified and, when evidence exists, evidence is marked reviewed.

## After approval

- The system emails a signed, time-limited access link to the requester.
- If email fails, copy the link from the admin message and deliver it through a verified channel.
- The link expires after `RELEASE_ACCESS_DAYS` and is limited to that person's drawers and files.
- Disarming the release plan cancels pending and approved access.
- Deny the request if verification is incomplete or disputed. Do not approve and plan to verify later.

## Escalate instead of approving when

- identity or relationship is uncertain
- documents conflict
- the owner's instructions are ambiguous
- there is a dispute between family members
- the request looks fraudulent or coerced

Escalate to the verification contact or legal counsel. A denied request can be resubmitted with better evidence.

## Audit expectations

Approval, denial, access, downloads, and expiry are all recorded. Review notes are encrypted at rest. Do not paste full document contents into notes; record the reference and conclusion instead.
