# Threat model

First version, for Phase 1. It is updated in each phase and reviewed as a whole in Phase 7. An independent security test is still required before real data is used.

| Threat | Protection today | Still open |
|---|---|---|
| **Stolen or lost QR card** | No QR codes exist yet. The page address holds no patient data. | Phase 2: random tokens, a neutral public page, and replacing a card without changing the ID. |
| **Shared family phone** | The one-time code proves the phone and a 6-digit PIN proves the person. Wrong guesses are limited, and the error does not say which part was wrong. | A relative who watches the PIN being typed can use it. Phase 2: staff explain this and can reset a PIN. |
| **Curious staff member** | Only the active role counts. Refused attempts are recorded, and the record cannot be changed. | Phase 3: opening a patient needs a reason. Phase 6: tools for reviewing access. |
| **Unattended computer** | The screen locks after 5 or 10 minutes and the page is removed. | Until then, anyone nearby can read it. Staff must lock Windows when they leave. |
| **Stolen laptop** | No patient data is kept in the browser. Sessions end after 12 hours. | Administrators cannot yet end someone's sessions with a button (Phase 6). Disk encryption is the hospital's task. |
| **Guessed password** | Argon2id, a lock after 5 failures, limits per user and per address, and a second step for doctors and administrators. | Someone who knows a username can lock that person out for 15 minutes on purpose. Other roles have no second step. |
| **Reused two-step code** | Each code works once, even when sent twice at the same moment. | A fake login page could still trick someone into giving a code. Passkeys would prevent this. |
| **Guessed ID** | The patient ID gives no access. Internal IDs are not used in any address yet. | Tested again for every endpoint that opens one patient (from Phase 2). |
| **Leaked file link** | No files exist yet. | Phase 4: links that expire quickly, made only after a permission check. |
| **Access to another hospital** | Row-level security, links that include the hospital, and tests for both. | Everyone in one installation shares the same server. |
| **Another website acting for the user** | Origin check, CSRF token, strict content policy, and no framing. | – |
| **Stolen database copy** | Passwords, PINs and session tokens are hashed. Two-step secrets are encrypted with a key kept outside the database. | Names and phone numbers are readable in a copy. Encrypting the disk and backups comes with deployment (Phase 7). |
| **Someone hiding their tracks** | The app cannot change or delete audit records, and a trigger stops the table owner. | A database superuser could still do it. Phase 7: send copies to a separate place. |
| **Faulty or malicious library** | Exact versions are locked, containers run without special rights, and the private network has no internet access. | Automatic checks for known weaknesses (Phase 7). |
