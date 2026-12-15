# Program Structure

Source: handwritten note "Criminology Program". Each program (Criminology and Forensic Science) gets one workspace with these six sections. The sections sit on top of the committees, so a program workspace pulls from committee records instead of copying them.

## Diagram

![Criminology Program flow](diagrams/program-flow.png)

Source: [diagrams/program-flow.mmd](diagrams/program-flow.mmd) (Mermaid). Edit it and re-render if the structure changes.

## Sections

### 1. Academic Concerns
- Academic Year (AY ____-____)
  - 1st Trimester
  - 2nd Trimester
  - 3rd Trimester
    - School Calendar

### 2. Documentation
- Minutes of Meetings
- Others

### 3. Endterm Requirements
- One folder for each Criminology faculty member

### 4. Forms and Templates
- Portfolio Templates
- Others

### 5. Key Result Areas (KRA)
- Alumni
- Community and Linkages
- Faculty Development Program
- Internship
- Library
- Quality Assurance
- Research and Publication
- Student Development Program
- Tracer *(handwriting unclear, read as "Tracer")*

Each KRA is organized by Academic Year (example: AY 2026-2027), then by trimester:

- 1st Trimester
- 2nd Trimester
- 3rd Trimester

Each trimester holds:
- Program of Action
- AAR (After Activity Report)
- Endterm Report
- Communication Letter
- Others

### 6. PC's Corner (Program Chair's Corner)
- Program Chair's Report, by AY then trimester
- Course Offerings, by AY then trimester
- Faculty Loadings, by AY then trimester
- Memo

## How the KRAs map to committees

| KRA | Committee |
|-----|-----------|
| Research and Publication | 1. Research |
| Community and Linkages | 2. Community Extension |
| Alumni | 3. Alumni |
| Tracer | 3. Alumni  |
| Student Development Program | 4. Student Development |
| Faculty Development Program | 5. Faculty Development |
| Quality Assurance | 6. Quality Assurance |
| Internship | 7. Other Programs  |
| Library | 7. Other Programs  |

## Confirmed (2026-12-15)

- The trimester folders (Program of Action, AAR, Endterm Report, Communication Letter, Others) apply to every KRA.
- Tracer belongs with Alumni. Internship and Library go under Other Programs.
- Faculty training belongs to Faculty Development, not Research.
- Committee tasks in the Research app are treated as the Program of Action for now.
- Endterm Requirements are submitted by each faculty member and checked by the Program Chair.

## Notes for building

- The AY and trimester levels are the same everywhere, so build them once in `platform/` as a shared structure.
- Documents are files. Records (faculty loadings, course offerings, KRA reports) are database entries with attached files.
- Each program has its own Program Chair, so access is set per program. A Program Chair only sees the committees under them.
- The Dean and admin see every program and committee.
