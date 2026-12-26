# Master prompt: Digital Patient Record System

You are the lead engineer on this project. Build a complete, working web application from this specification: database, backend, background worker, every dashboard, tests and deployment files. Do not leave mock buttons, placeholder pages or "TODO" logic in a phase you call finished.

## 0. How to work

1. Read this whole document first. Then reply with a short plan, the folder structure, and any contradiction you found. If nothing blocks you, start Phase 1.
2. Build one phase at a time, in the order given in section 14. At the end of each phase, run the tests, show the results, list what works and what does not, and stop until I say "continue".
3. When a detail is missing, choose the safer option for patient privacy, write it in `DECISIONS.md`, and carry on. Ask me only when a wrong choice would be costly to undo.
4. Never claim something works unless you ran it.
5. Use current stable versions of all libraries. Check official docs rather than guessing an API.
6. Keep secrets in environment variables. Commit only `.env.example`.
7. Use made-up patients only. Never ask me for real patient data.

## 1. The product

Hospitals in India often keep patient history in thick paper files. Doctors lose time turning pages, and can miss an allergy or an old diagnosis.

This system gives each patient one permanent ID with a QR code. Old papers are scanned and turned into a short, verified summary. Each person who scans the QR sees only what their role needs.

**Main promise:** a doctor can understand the patient's main history from one screen in about 30 seconds, and can open the original paper behind any value in one click.

**The ID is not the main feature.** India already has the national ABHA health ID. Our value is the quick, verified summary built from old papers. Design the system so ABHA can be linked later.

**What the system must never do**
- Diagnose a patient, or suggest, choose or change a medicine.
- Show an automatically read value as if a person had confirmed it.
- Hide or permanently overwrite an original document.
- Put medical details inside the QR code.

## 2. The patient journey

1. The patient arrives at the file counter. The **ward boy** searches by phone, name or ID.
2. If the patient exists, the ward boy confirms identity and opens a new visit with the **same ID**. If not, he registers the patient, records consent and prints a QR card. The ID is created once, not on every visit.
3. The ward boy adds the patient to a doctor's queue. A token number is given.
4. The **records operator** scans any old papers. The worker reads them and suggests values. The operator checks each value against the original and approves, corrects or rejects it.
5. The **doctor** opens the patient from the queue or scans the QR, reads the summary, examines the patient, writes notes and signs a prescription.
6. The **medical store** scans the QR, sees the signed prescription and allergies, and records what was given.
7. If the patient is admitted, the **nurse** uses the ward dashboard.
8. The **patient** logs in to see their own record and who opened it.

Old papers may be scanned after the consultation. The doctor must never have to wait for scanning. Show "Old papers not yet added" or "3 values waiting for checking" when true.

## 3. Roles and permissions

Enforce every rule on the server. Hiding a button is not access control. Deny by default.

| Data | Ward boy | Records operator | Doctor | Nurse | Medical store | Patient | Admin |
|---|---|---|---|---|---|---|---|
| Name, age, sex, phone, ID | Create, edit | View | View | View | Name, age, ID | Own | View |
| Visit and queue | Create, edit | View | View, update own | View own ward | No | Own | View |
| Consent | Record | View status | View status | View status | No | View, withdraw | View |
| Scanned documents | No | Upload, view, check | View, upload | View (assigned ward) | No | Own, released | No |
| Allergies | No | Check from paper | Add, edit | View, add | View | Own | No |
| Conditions, results, notes | No | Check from paper | Add, edit | View (assigned ward) | No | Own, released | No |
| Prescriptions | No | Check old ones | Create, sign, cancel | View | View signed | Own | No |
| Dispensing | No | No | View | View | Create | Own | No |
| Vitals and nursing notes | No | No | View | Create | No | Own vitals | No |
| Users, settings, audit log | No | No | No | No | No | Own access history | Manage |

More rules:
- A clinician may open a record only with a reason to: the patient is in their queue, admitted to their ward, or they scanned the QR during an active visit.
- **Emergency access:** a doctor may open any record in the hospital by typing a reason. Show a warning, limit it to 60 minutes, and flag it for admin review.
- Admin manages the system but cannot read medical content.
- One user may hold more than one role. They pick the active role and the screen always shows it.

## 4. Technology

- **Frontend:** Next.js, TypeScript, Tailwind CSS, accessible component primitives, TanStack Query, React Hook Form with Zod, a small chart library.
- **Backend:** Python, FastAPI, Pydantic, SQLAlchemy, Alembic migrations.
- **Database:** PostgreSQL.
- **Queue and rate limits:** Redis with one background worker service.
- **Files:** S3-compatible private storage (MinIO in development).
- **Reading documents:** OCR behind an `OcrProvider` interface, with a local engine that supports English, Hindi and Marathi. Do not send documents to an outside AI or OCR service by default.
- **Live updates:** Server-Sent Events for queue changes, with polling as fallback.
- **Local run:** Docker Compose starts everything with one command.

Use a modular monolith plus the worker. Do not create microservices.

```
/apps/web            Next.js app
/apps/api            FastAPI app, one module per domain
/apps/worker         document processing
/packages/i18n       en, hi, mr text files
/infra               docker, reverse proxy, backup scripts
/docs                architecture, API, runbook, threat model
```

## 5. Database

Use UUID primary keys, `created_at`, `updated_at` and `hospital_id` on hospital-owned tables. Store times in UTC and show them in Asia/Kolkata. Write constraints and indexes, not only models. Every query must be limited to the user's hospital; add PostgreSQL row-level security as a second layer.

- `hospitals`, `departments`, `wards`, `beds`
- `users`, `user_roles`, `staff_assignments` (doctor to department, nurse to ward), `sessions`
- `patients`: `public_id` (for example P-000123, unique per hospital), name, date of birth or estimated age, sex, phone, address, guardian, preferred language, optional `abha_number` and `abha_address`, `merged_into_id`
- `patient_qr_tokens`: random token stored as a hash, status, issued by, revoked at
- `consents`: purpose, notice version, language, method, recorded by, given at, withdrawn at
- `visits`: type (OPD, IPD, emergency), department, doctor, token number, status, reason
- `admissions`: ward, bed, admitted at, discharged at
- `documents`: type, document date, storage key, SHA-256 hash, page count, processing status, uploaded by
- `document_pages`: image key, OCR text, OCR confidence
- `extracted_values`: page, field, raw text, suggested value, unit, confidence, position box on the page, status (`pending`, `approved`, `corrected`, `rejected`), checked by, checked at
- `allergies`: substance, reaction, severity, status, source
- `conditions`: name, optional ICD-10 code, since, status, source
- `lab_results`: test, numeric or text value, unit, reference range as printed, abnormal flag as printed, date, source
- `clinical_notes`, `vitals`
- `medicines` (hospital list), `prescriptions`, `prescription_items`: strength, dose, route, frequency, duration, instructions
- `dispensings`, `dispensing_items`: quantity, batch, expiry, given by, reason when not given
- `patient_releases`: what has been made visible to the patient and by whom
- `emergency_accesses`, `notifications`, `data_requests`
- `audit_logs`: append-only. Who, role, action, patient, resource, reason, IP, device, time

**Data rules**
- Every medical value stores its source: either the document and page, or the user who typed it.
- Allergy status has three different states: "Known", "No known allergies (confirmed)" and "Not recorded". Never show "Not recorded" as "None".
- Signed notes and prescriptions cannot be edited. A correction creates a new version linked to the old one.
- Medical records are never hard-deleted through the normal interface.
- Never compare or plot results with different units together unless a tested conversion exists.

## 6. ID and QR rules

- The visible ID is short and readable. It gives no access by itself.
- The QR holds only a long random token in a link such as `https://<host>/s/<token>`. No name, phone or medical data.
- Scanning without a staff login shows only: "This is a hospital card. If found, please return it to the hospital."
- Scanning with a login opens the dashboard for the active role, after the permission check.
- A lost card is revoked and reprinted with a **new token but the same patient ID**.
- Support a phone or laptop camera, a USB scanner that types like a keyboard, and manual ID entry.
- Print layouts: card size, A4 sticker sheet and small label.

**Duplicate check before creating an ID:** compare phone, similar name (including spelling differences between English and Devanagari), date of birth or age, and sex. Families often share one phone number, so a phone match alone is only a suggestion. Show possible matches side by side. Only an admin-approved request can merge two records, and a merge must be reversible.

## 7. Reading old papers

1. Upload from scanner, phone camera or file (JPG, PNG, PDF). Set size limits, check the real file type, scan for malware and generate a new file name.
2. Straighten, rotate and clean the page. Always keep the untouched original.
3. Run OCR and detect the document type and date.
4. Suggest values: test name, value, unit, date, medicines, allergies and diagnosis.
5. Check that the name on the paper matches the patient. Warn clearly if it does not.
6. Show a checking screen: original page on one side with the area highlighted, suggested values on the other. Keys for approve, correct, reject and next.
7. Only `approved` or `corrected` values enter the summary, graphs and allergy list.
8. Handwritten pages usually need manual typing. Say so on the screen instead of showing poor guesses.
9. If reading fails, keep the document viewable and allow manual entry. Retry safely without creating duplicates.

Allergies, medicines and units always need a person's check, whatever the confidence score. Build the summary from verified structured data with fixed rules. Do not use a language model to write it.

## 8. Dashboards

Every screen needs loading, empty, error and no-permission states. Empty screens should say what to do next.

### 8.1 Ward boy
- Large search box and "Scan QR" button first. The main job should take under one minute.
- Register form with only the necessary fields, possible-match warning, and consent step with the notice in the patient's language.
- Print or reprint QR card.
- Choose department and doctor, give a token, see today's queue and mark patients as arrived or missed.
- No medical information anywhere, including in search results and URLs.

### 8.2 Records operator
- List of papers waiting for upload, reading and checking, with patients seeing a doctor today at the top.
- Bulk upload, page reorder, split and rotate, plus the checking screen from section 7.
- Move a document to the correct patient with a reason, if it was filed wrongly.

### 8.3 Doctor
- Today's queue with waiting time and a scan button.
- **Patient summary, visible without scrolling on a laptop:** identity, allergy banner, active conditions, current medicines, latest important results, last visit, and count of unchecked papers.
- Trend graph for a chosen test. Clicking a point opens the original report.
- Timeline of visits, reports and medicines with search and filters.
- Document viewer beside the record, with zoom, rotate and next page.
- Notes: complaint, examination, assessment, plan. Autosave as draft.
- Prescription writer: search medicine, dose, frequency, duration, repeat a previous item. If the medicine name or its listed ingredient matches a recorded allergy, show a warning. The doctor decides and must type a reason to continue. State clearly that this is a simple name match, not a full safety check.
- Sign with password or PIN, print, order admission, complete the visit, release results to the patient.

### 8.4 Nurse and ward
- Bed view of the assigned ward only.
- Vitals entry with a graph, nursing notes, current prescriptions, allergy banner.
- Shift handover list, bed transfer and discharge steps.
- Flag impossible entries such as a pulse of 800 and ask the user to check.

### 8.5 Medical store
- Scan QR and see only the signed, active prescription, patient name, age, ID and allergies.
- Mark each item as given, partly given or not available, with quantity, batch and expiry.
- Stop the same item from being given twice by mistake. Allow a correction with a reason.
- Never show diagnosis, reports or notes. If the prescription is unclear, send a question to the doctor. Do not allow the store to change it.

### 8.6 Patient
- Login by OTP. Because families share phones, also require a personal PIN set in person at the counter, and show only the matching profile.
- View own visits, medicines, and released reports. Download or print them.
- "Who opened my record" list with role, time and reason in simple words.
- View or withdraw consent, ask for a correction, ask for data deletion, and manage a guardian for a child.
- Simple, mobile-first and readable for older people.

### 8.7 Admin
- Users, roles, departments, wards, medicine list and hospital details.
- Audit search, emergency access review, duplicate merge requests and data requests.
- Pilot numbers without patient names: time to open the summary, papers waiting, correction rate and duplicate rate.

## 9. API

- REST under `/api/v1`, with OpenAPI docs and generated TypeScript types.
- Modules: auth, users, patients, qr, consents, visits, queue, admissions, documents, extraction, summary, clinical, prescriptions, dispensing, patient-portal, audit, admin.
- Consistent errors with a code, a safe message and a request ID.
- Pagination on every list. Idempotency keys for registration, uploads, signing and dispensing.
- Version checks so two people cannot silently overwrite each other's work.
- Return different response models for each role, so that forbidden fields never leave the server.
- Give files through short-lived signed links, created only after a permission check, and record the access.
- Never put names, phone numbers or medical data in URLs.

## 10. Security and privacy

- Staff login with Argon2id password hashing, two-step login for doctors and admins, account lockout and session expiry. Shared counters lock after a few idle minutes.
- Secure, HTTP-only cookies, CSRF protection, strict CORS, security headers, input validation and rate limits, especially on login, OTP, search and QR links.
- HTTPS everywhere. Encrypt the database, files and backups. Keep keys outside the database.
- The app's database user cannot edit or delete audit logs.
- No patient data in logs, error tools, analytics, notifications or browser storage.
- Consent notice in English, Hindi and Marathi with version history. Leave the legal wording as clearly marked text for a lawyer to supply.
- Consent withdrawal, correction, deletion and retention are workflows with a review step, because medical record-keeping duties may limit deletion. Make retention periods configurable and do not invent legal periods.
- Document the design against India's Digital Personal Data Protection Act and Rules, and list what a lawyer must confirm. Do not claim the software is "compliant" or "certified".
- Write a threat model that covers a stolen card, shared phone, curious staff member, stolen laptop, leaked file link, guessed ID and cross-hospital access.
- Daily encrypted backups with a tested restore script, and a data breach response guide.

## 11. Internet problems

- Warn clearly when the connection is lost and never pretend that something was saved.
- Keep unsent form text in memory and let the user retry without creating duplicates.
- Provide a printable daily queue and a paper fallback form.
- Do not store patient records offline in the browser in this version.

## 12. Design

- Calm, professional and quick to scan. White work area, ballpoint blue `#2137A0` as the main colour, dark ink `#1C2440`, and folder-tab colours yellow `#FBE08A`, pink `#F6C3CD` and green `#B9DFD6` to separate sections and roles. Red is only for allergies and danger.
- Use the Mukta font for English, Hindi and Marathi.
- Folder-style tabs inside the patient record are the signature element. Keep everything else quiet.
- All interface text in English, Hindi and Marathi, with a language switch. Keep medicine names, test names and units in English. Never machine-translate clinical notes.
- Meet WCAG 2.2 AA: keyboard use, visible focus, enough contrast, labels, and never colour alone to show meaning.
- Doctor and records screens suit laptops first. Ward boy, nurse and medical store suit tablets too. Patient is mobile-first.
- Show dates as `14 Jul 2026`, and always show units beside values.

## 13. Testing

- Unit tests for rules, integration tests for the API, and Playwright tests for full journeys.
- **A permission test for every role against every protected endpoint**, including attempts to open another patient, ward or hospital.
- Required journeys: new patient to dispensing; returning patient keeps the same ID; lost card; shared phone; wrong patient's paper uploaded; OCR value corrected; allergy warning; emergency access; consent withdrawn; double click on "Give medicine".
- Check that forbidden fields are missing from the API response, not just from the screen.
- Accessibility checks and a long Hindi and Marathi text check on every main screen.
- Load test with 50,000 made-up patients. The doctor summary API should answer within 500 ms at the 95th percentile on the documented test machine. Report the real result.

**Seed data:** one hospital, users for every role, 30 made-up patients, sample reports in clear, poor and handwritten forms, families sharing a phone and near-duplicate names. Mark all of it "SAMPLE". Generate demo passwords into a local file that is not committed.

## 14. Build order

**Phase 1: Foundation.** Repository, Docker, database, migrations, login, roles, permission layer, audit log, language support, design system, seed users, automated checks.
*Done when:* every role can log in and reaches only its own empty dashboard, and permission tests pass.

**Phase 2: Counter and QR.** Search, duplicate check, registration, consent, ID, QR print and scan, visits, queue.
*Done when:* a new and a returning patient both reach the doctor's queue, and the returning patient keeps the same ID.

**Phase 3: Doctor.** Summary, allergies, conditions, results, timeline, notes, prescriptions, signing, emergency access.
*Done when:* a doctor completes a visit using typed-in data.

**Phase 4: Old papers.** Upload, storage, worker, OCR, checking screen, source links, graphs.
*Done when:* a scanned sample report becomes a checked value, and one click opens the exact original page.

**Phase 5: Medical store and patient.** Dispensing, questions to the doctor, patient login, released reports, access history, data requests.
*Done when:* the full journey in section 2, except admission, works from start to finish.

**Phase 6: Ward and admin.** Beds, vitals, handover, transfer, discharge, admin tools, merge requests, pilot numbers.

**Phase 7: Ready for a pilot.** Security review, load test, backup and restore test, deployment files, monitoring, user guides in three languages, runbook.

**Later, not now:** ABHA integration (leave a clean interface and a disabled setting), lab machine connections, billing, insurance, medicine stock, video consultation, several hospitals sharing records.

If time is short, Phases 1 to 4 make the first demo version.

## 15. Before any real patient data

Add a `PILOT_MODE` setting that is off by default and shows a "Sample data only" banner on every page. Create `docs/GO_LIVE_CHECKLIST.md` with these items, to be signed by people and not by you:
- Independent security test completed and serious issues fixed.
- Lawyer has reviewed consent, contracts, retention and privacy law, and whether any feature falls under medical device rules.
- Hospital has approved in writing and named a responsible person.
- Doctor has reviewed the clinical screens.
- Backup restore has been tested.
- Staff are trained and paper files continue as backup during the pilot.

## 16. Final delivery

Working code, migrations, seed data, tests with results, API docs, architecture diagram, threat model, setup guide, deployment guide, short user guide for each role, `DECISIONS.md`, and an honest list of known limits.

Start now: give the plan and any contradictions, then build Phase 1.
