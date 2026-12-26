# Decisions

Choices made where the specification was silent, unclear or contradicted itself. When in doubt, the option that protects patient privacy better was chosen.

## Contradictions in the specification

| # | Problem | Decision |
|---|---|---|
| 1 | Patient login is built in Phase 5, but Phase 1 is done only when *every* role can log in. | The real patient login (one-time code and PIN) is built now. The counter screen for setting a PIN comes in Phase 2, and the patient's own pages in Phase 5. |
| 2 | MinIO is named for file storage. Its project was archived in 2026 and its Docker image was removed. | Nothing is stored in Phase 1, so no storage runs yet. A maintained S3-compatible store is chosen in Phase 4. The code will use only the standard S3 interface. |
| 3 | A visit has a "reason", which is medical. The ward boy creates visits but must see nothing medical. | Phase 2: the ward boy picks from a fixed, non-medical list (new visit, follow-up, emergency). The complaint is written by the doctor. A department name can also hint at an illness; this cannot be avoided at a counter and is listed as a known limit. |
| 4 | Phase 3 needs rules about wards and admissions, but these are built in Phase 6. | A permission whose rule cannot be checked yet always answers "no" (`NOT_BUILT_YET` in `permissions.py`). |
| 5 | Only the patient can withdraw consent, through the patient login. A patient without a phone could not. | Phase 2: a withdrawal request can also be recorded at the counter. |
| 6 | `PILOT_MODE` is "off by default and shows a banner". It is unclear which state shows it. | Off means sample data, and the banner is on every page. On means real use, without a banner. |
| 7 | "Use current stable versions." TypeScript 7 is current, but the linter and the API type generator do not support it yet. | TypeScript 5.9 until they do. |
| 8 | Admin must not read medical content, but reviews emergency access, whose typed reason may contain some. | Phase 3: the screen asks doctors not to write medical details there, and suggests common reasons to pick from. |
| 9 | Section 5 lists no tables for patient logins, questions from the store, merge requests or shift handover. | Added in the phase that needs them. `patient_accounts` is added now. |

## Phase 1

**Database**
- Each phase creates only the tables it uses. An unused table cannot be tested.
- Three database roles: a superuser for the first start, `dprs_owner` for migrations, and `dprs_app` for the running app. `dprs_app` owns nothing, so it cannot switch off row-level security.
- Links between tables include the hospital, so a row can never point to another hospital's row.
- The audit log refuses changes in two ways: `dprs_app` has no right to change it, and a trigger stops the owner too.

**Login**
- One installation's login page belongs to one hospital (`HOSPITAL_CODE`). Staff do not have to type a hospital code.
- A wrong password, an unknown user, a locked account and a disabled account all give the same answer.
- An unknown username is not written to the audit log, because people sometimes type a password there.
- Anyone who holds the doctor or administrator role needs the second step, whichever role they choose afterwards.
- Doctors and administrators set up their authenticator app at the first login. Whoever has the first password could do this before them, so hand it over in person.
- Shared counters lock after 5 idle minutes, and doctors and administrators after 10. Automatic refreshes do not count as use. All times are settings.
- A locked screen removes the page from the browser instead of covering it.
- If Redis is down, nobody can log in. Working without limits on guessing would be less safe.
- Session cookies use `SameSite=Lax` and not `Strict`. With `Strict`, opening a patient's QR link from another app could look like being logged out. Changes are protected by a CSRF token and an origin check.

**Patient login**
- The PIN has 6 digits. A relative who holds the shared phone receives the one-time code, so the PIN is the only thing in their way. Four digits would be too easy to guess.
- Ten wrong PINs in a day lock every profile on that phone for 24 hours. The system cannot know whose PIN was being guessed.
- When a PIN is set (Phase 2), it must differ from the other PINs on the same phone.
- The page never says whether a phone number is registered.

**Interface**
- The access log and the numbers on the administrator's page go beyond an "empty dashboard". They show that the audit log works.
- Browser tab titles never contain a patient's name, because they stay in the browser history.
- Digits are 0–9 in all three languages, so a number always looks the same.
- The Hindi and Marathi texts were written by an AI. **A fluent speaker who knows hospitals must review them before a pilot.**

**Sample data**
- Sample phone numbers start with `00000`, which no real Indian mobile number does. They are refused when `PILOT_MODE` is on.
