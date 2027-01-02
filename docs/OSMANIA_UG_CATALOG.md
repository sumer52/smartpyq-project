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
