# Osmania UG catalog (real data, 2027-01-02)

`app/data/osmania_ug_catalog.json` holds the verified Osmania University UG
structure collected for SmartPYQ: 89 semester pages, 811 subject
listings across B.Sc (Physical/Life Science), B.Com (General/CA/Honours/
Business Analytics), BA, BBA, BBA Business Analytics, BCA, B.Ed, B.Pharmacy.

Regulation = admission-batch syllabus version. Example: B.Com Honours Sem I
has 7 subjects under the 2019-2020 to 2024-2025 regulation and 5 under
2026-2027; subjects, syllabus and PYQs were updated for the new batch.

Status: structure + counts + structure are in. Subject-title rows per page
and free-PYQ paper metadata are the next import phase; the demo taxonomy
(`demo_taxonomy.json` / `pyqData.js`, generic subjects) stays untouched until
real subject rows replace it. No production change without explicit approval.

## Course -> Stream -> Subject structure (2027-01-02, preview branch)

Browse/picker flow is now Course -> Stream -> Batch Year -> Semester ->
Subject for every course. Collected entries keep their names and routes;
`smartpyq-frontend/src/data/combinationStreams.js` annotates each with its
course/stream and derives B.Sc combination streams by filtering the subjects
already collected under B.Sc Physical Science / Life Science to the
combination's subject families plus language/skill subjects. No subject is
invented; combination paper lookup/counts point at the source entry papers
are filed under.

Streams by course: B.Sc — Physical Science (all subjects), Life Science
(all subjects), MSCS, MPC, MSDS, MPCS, MECS, BZC; B.Com — General, Computer
Applications, Honours, Business Analytics; BA — all subjects in catalog;
BBA — General, Business Analytics; BCA — General; B.Ed — General;
B.Pharmacy — General (R17/R26 are Batch Years).

Combination subject counts (listings with repeats across Batch Years /
unique titles; per-semester listings are in the PR description):
MSCS 102/86, MPC 91/72, MSDS 97/80, MPCS 96/79, MECS 96/78, BZC 83/69.
Collected catalog basis unchanged: 809 listings / 364 unique subjects.

Not added (no subject-level evidence in the collected catalog): B.Sc MSCA,
B.Sc BiPC, named BA combinations, BCA Data Science/Cloud/Cyber Security
specializations, B.Ed/B.Pharmacy sub-streams. See `SKIPPED_STREAMS` in
combinationStreams.js.
