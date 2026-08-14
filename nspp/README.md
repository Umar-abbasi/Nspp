# NSPP — NUTECH Students Placement Portal

An Odoo 19 rebuild of NUTECH's legacy PHP placement-portal application. NSPP manages the
full student-to-employment pipeline: student profiling and CV generation, faculty advisory
and workshop sessions, employer interview selection, alumni tracking, and oversight by
NORIC, DoU, DSL, and Higher Authority — plus a public, unauthenticated project showcase
site for employers to browse student work.

## Who uses this

**Internal users** (Odoo backend, `/odoo`):
- **NORIC** — full administrator: creates/validates students, faculty, and employers;
  assigns advisors; resets logins; manages configuration; sees the full dashboard, audit
  log, and access review.
- **DoU** — views students and CVs, comments on employer feedback, tracks selection status.
- **DSL** — manages sessions/workshops, tracks registration and feedback completion.
- **Higher Authority** (Rector / Pro-Rector) — read-only executive summary: placement
  rates, student/alumni/employer counts, discipline and employment breakdowns.
- **Employer** — reviews validated candidates, selects students for interview, browses
  project inquiries.

**Portal users** (`/my/*`, self-service, no backend access):
- **Student** — profile/CV builder (education, work experience, skills, certificates,
  languages, projects), advisor messaging, session registration history, office-hour
  booking, notifications, peer/alumni/employer directories, job board.
- **Faculty** — manages advisees, registers them for sessions, gives feedback, validates
  profiles, bulk actions (register/assign), office hours, handover requests, a scoped
  dashboard.
- **Alumni** — self-service profile, career timeline, give-back log, success-story
  submissions, mentor opt-in, job referral postings, event RSVPs, alumni directory with
  batch/discipline filters.

**Public** (no login, `/projects`):
- Employer-facing showcase of student Final Year Projects, Semester Projects, and
  Personal Projects — searchable, filterable by discipline/type/tools, with a project
  detail page showing the full team, each member's CV, an inquiry form, and (for logged-in
  employers) a direct "select for interview" action.

## Key design decisions

- **FYP group-project deduplication**: a project is one shared record
  (`nspp.project.student_ids`, Many2many) rather than one row per team member, so a
  4-person Final Year Project appears exactly once in the showcase, not four times.
- **Server-authoritative dashboard roles**: because `group_nspp_noric` implies membership
  in `group_nspp_dsl`/`group_nspp_dou`/`group_nspp_higher_authority`, the dashboard never
  trusts a client-supplied role — it's resolved from actual group membership on the
  server, highest-privilege wins.
- **Scoped audit log**: rather than a generic ORM-wide audit trail, sensitive actions
  (validate, delete, password reset, bulk operations) explicitly log to `nspp.audit.log`,
  which is read-only even for NORIC.
- **Public CV sharing**: students can generate a revocable, token-based public link to
  their CV (`/cv/public/<token>`) without exposing their full profile or requiring the
  viewer to have an account.

## Tech stack

- Odoo 19 (Python 3.12, PostgreSQL)
- OWL 2 components for the interactive dashboard (no external chart library — CSS/HTML
  bars, donuts, and column charts)
- QWeb templates for the portal, public website (`website.layout`), and PDF reports
  (CV + project one-pager)
- Standard Odoo ACL/`ir.rule` security model throughout — no custom auth layer

## Module structure

```
nspp/
├── controllers/     # portal.py — /my/* portal routes, /projects public site, exports
├── models/          # core business objects (student, faculty, alumni, employer,
│                    #   session, project, notification, dashboard, audit log, etc.)
├── wizard/          # bulk actions (student upload, faculty assignment, broadcast,
│                    #   login creation, employer selection, DoU comments)
├── views/            # backend form/list views, portal templates, public site templates
├── report/          # QWeb PDF reports (student CV, project one-pager)
├── security/         # groups, ir.model.access.csv, ir.rule record rules
└── static/src/       # dashboard OWL component + portal CSS/JS
```

## Status

Actively developed and undergoing live QA against a local Odoo instance. Known open item:
`nspp.project.student_id → student_ids` was a schema-breaking migration with no migration
script written yet — see project notes before upgrading a database with pre-existing
project data.
