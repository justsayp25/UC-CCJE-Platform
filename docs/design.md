# Design

Mockup canvas (private, owner only): https://claude.ai/artifact/KfE8ZBzDbGH3JxWoAmdK36

Source files for the screens are in [design/screens/](design/screens/). The logos are in [../assets/logos/](../assets/logos/).

## Screens
The canvas has six sections and 33 screens. Source files are in [design/screens/](design/screens/). Every screen links to the others (use Play on the canvas): sidebar items, buttons, table rows, cards, and the pinned Ask Sarge button all open a screen.
1. **Sign in, Dean overview, and the pinned AI:** `Signin`, `Create-Account`, `Sarge-Panel` (the AI panel, see [ai-assistant.md](ai-assistant.md)), and `Overview`.
2. **Dean and admin screens:** `Approvals` (waiting items and change requests), `Reports` (filing status by committee), `Report` (one report with its approval steps), `Users-Roles`, `Audit-Log`.
3. **Program workspace:** `Main` (Criminology), `Main-Forensic`, and `Workspace` (a Key Result Area folder).
4. **Research committee:** built from the existing Research app (`committees/01-research/standalone-v1`): `Research-Home`, `Research-Records`, `Research-Record` (drawer), `Research-Faculty`, `Research-Defense`, `Research-Tasks`, `Research-Grants` (empty state), `Research-DataQuality`, `Research-AskAI`.
5. **Other committees, home screens:** `<Committee>-Home`.
6. **Other committees, record lists:** `<Committee>-Records`. One list per committee. The record types (for example Alumni list, Tracer study) are tabs on it. Each committee session decides its own columns and sidebar.

Sidebar rules: keep it short. Home, the committee's records, Approvals, Reports, Program workspace. Change requests live inside Approvals, not in the sidebar. Sarge is not in the sidebar.

The Research overview uses the same patterns as the Dean overview: stat cards with rings, donuts, bars, approval flow, activity. Research figures are real counts from the spreadsheet (81 student, 36 faculty research, 69 completed, 32 with a full-paper link, 25 defense entries, 0 abstracts). Titles, names, and rows are placeholders. Everything on the other screens is sample data.

Each committee shapes its own sidebar to its needs. Keep the same style (grouped labels, icons, green active item). The record drawer shows "Send change request" for non-admins, because only admins add, delete, and approve.

Home screens differ by role:
- Dean and admin: everything across the college (`Overview`).
- Program Chair: only the committees under them (`Main`).
- Committee head and faculty: their own committee.

Faculty training moved from Research to Faculty Development, so it is not in the Research sidebar.

Still to draw: a faculty view and the Forensic Science workspace. The structure is in [decisions.md](decisions.md).

**Overview is the base screen.** Every committee session starts from `design/screens/Overview.dc.html` and the tokens in [../platform/design/tokens.css](../platform/design/tokens.css). A preview image is at [design/overview.png](design/overview.png).

## Design philosophy
- **Calm and clear.** Pale green background, frosted white cards, lots of space. The college is the star, not the software.
- **Numbers first.** Big number, then a chart, then the table. One idea per card.
- **Role decides the view.** Same look for everyone. What is shown depends on the role.
- **Honest data.** Sample figures are always tagged "Sample". Real data and sample data use different colors in charts. Never show a made-up number as real.
- **Same colors mean the same thing everywhere.** Dark green is published or real. Mid green is Program Chair. Light green is committee head or faculty. Gold is waiting for the Dean or needs attention. Orange is returned. No red.
- **Motion is short and useful.** Cards rise once on load, bars and charts fill, the flow arrows move. Nothing loops except the live dots and arrows. Respect reduced motion.
- **Plain words.** Short labels. No filler text.
- **Readable.** Text contrast 4.5:1 or better, real buttons and links, icons are simple 2px line icons, no emoji.

## Layout
- Page width 1280. Left sidebar 232px with both seals, then Workspace and Admin links.
- Top bar: search, notifications, user and role.
- Page header: title, subtitle, filters (program, academic year and trimester).
- Then stat cards, then a table and a chart, then donuts and lists, then the approval flow, then bars and activity.
- Cards: radius 20, padding 20, soft shadow, lift 3px on hover.

## Parts to reuse
Stat card with trend line, table with progress bars, status pill, line chart, donut with legend, approval flow strip, bar chart, activity feed, "waiting" list.

## Rules for committee sessions
- Reuse the parts above. Do not invent new styles, colors, or fonts.
- Design screens on the shared canvas, only on your own artboards. Name them `<committee>-<screen>.dc.html`, for example `Alumni-Home.dc.html`. Do not edit another committee's artboards.
- Re-read the canvas before each publish. If the version moved, merge, do not overwrite.
- Code your screens with the tokens in `platform/design/tokens.css`.

## Look
- Logos: University of the Cordilleras seal and CCJE seal ("We Serve and Protect"). Always show both together in the header, on white.
- Colors: deep green `#0F3D2E`, green `#145A3F`, gold `#C9A227`, pale green `#EEF3EF`, border `#D6E0DA`, text `#14201B`, muted text `#4A5A52`.
- Fonts: Space Grotesk for headings, Inter for body.
- Text on green or gold must keep enough contrast. Use white on green and dark text on gold.
