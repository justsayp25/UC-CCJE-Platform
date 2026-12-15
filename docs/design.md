# Design

Mockup canvas (private, owner only): https://claude.ai/artifact/KfE8ZBzDbGH3JxWoAmdK36

Source files for the screens are in [design/screens/](design/screens/). The logos are in [../assets/logos/](../assets/logos/).

## Screens so far
- **Overview:** the Dean and admin home. Shows every program and committee, what is waiting for the Dean, and an admin system check.
- **Main:** the committee head view of a program workspace, with the six sections and an approval panel.
- **Workspace:** a Key Result Area page (Alumni, 1st Trimester) with the approval steps.
- **Signin:** create account with a UC email and a code.

Statuses and names on the screens are samples only.

## Status
Home screens differ by role:
- Dean and admin: see everything across the college (Overview screen).
- Program Chair: sees only the committees under them.
- Committee head and faculty: see their own committee and program workspace.

Still to draw: the Program Chair view, a faculty view, and the Forensic Science workspace. The structure is in [decisions.md](decisions.md).

## Look
- Logos: University of the Cordilleras seal and CCJE seal ("We Serve and Protect"). Always show both together in the header, on white.
- Colors: deep green `#0F3D2E`, green `#145A3F`, gold `#C9A227`, pale green `#EEF3EF`, border `#D6E0DA`, text `#14201B`, muted text `#4A5A52`.
- Fonts: Space Grotesk for headings, Inter for body.
- Text on green or gold must keep enough contrast. Use white on green and dark text on gold.
