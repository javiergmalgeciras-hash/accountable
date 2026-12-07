## name: brand
description: Use this skill for any user interface (UI) work in the Pilates MVP project. Follow its typography, color, surface, accessibility, calendar, avoidance, and tone guidelines for both Administrator and Student experiences.

# Brand

## Product roles and experiences

The application has exactly two roles: Administrator and Student. Preserve the existing visual identity across both experiences while keeping their available information and actions distinct.

### Administrator experience

The Administrator manages students and accounts, groups, schedules, classes, absences, recoveries, studio settings, search, corrections, backups and exports.

- Support daily and weekly studio operations.
- Keep global student and group search and the quick absence action easy to find.
- Show the participant and booking details needed to manage the studio.
- Make policy settings, audit information and administrative actions clear and easy to review.
- Keep backup and JSON export actions available only to Administrators.

### Student experience

A signed-in Student can see their own classes and recovery bookings, report absences and book eligible recoveries.

- Show total capacity, reserved places and available places for each class.
- Never show another student's name, phone number or individual booking.
- Keep account creation Administrator-only; there is no public sign-up.
- A Student account is linked to its student record by an immutable internal identifier, independent of name, phone number and email.
- Deactivating a Student disables application access, including protected requests made with an existing session, while preserving the student's record and historical business records.

### Account and sign-in experience

- Administrators create Student accounts and communicate initial credentials privately.
- Require the Student to change the initial password on first sign-in.
- Do not expose passwords in business records, logs or API responses.
- Do not add public registration or automated password recovery.

## Visual identity

Belén Pilates uses an elegant, minimalist visual identity inspired by the classic Gratz Pilates reformer in Regimental Blue.

Reference image:
assets/brand/Gratz_catalogue_REGIMENTALBLUE_2022_copy_5000x.webp

The design should communicate calm, precision, professionalism, quality and simplicity.

Use the photograph as a visual reference for the color palette and aesthetic direction.

Do not use the Gratz logo as the application's identity or imply any commercial association with Gratz.

## Fonts

Use fonts that work reliably offline.

- Headings and body: System sans-serif (system-ui, Arial, sans-serif).
- Accent (optional): A locally bundled serif font or Georgia, used sparingly.
- Code, numbers and identifiers: System monospace (ui-monospace, monospace).

Prefer clear, readable typography over decorative fonts.

Do not load Google Fonts or other external font resources at runtime.

## Colors

The color scheme is inspired by the Regimental Blue reformer.

These colors are approximate visual references derived from the supplied photograph, not official Gratz brand specifications.

| Role | Color | Hex | Usage |
|---|---|---|---|
| Primary | Regimental Blue | #426282 | Navigation, primary buttons, selected elements |
| Primary Dark | Deep Blue | #295178 | Headings, emphasis, active states |
| Secondary | Muted Blue | #5C7998 | Secondary controls and supporting elements |
| Background | Warm White | #F5F1F0 | Main application background |
| Surface | White | #FFFFFF | Cards, forms and calendar panels |
| Ink | Graphite | #252525 | Main text |
| Border | Soft Grey | #D7D9DB | Input borders, dividers and subtle outlines |

### Color usage

- Use Regimental Blue as the dominant brand color.
- Use warm white and white for most interface surfaces.
- Use Graphite for primary text.
- Use Deep Blue for selected states and important headings.
- Use Muted Blue for secondary interface elements.
- Avoid large areas of saturated color.
- Maintain sufficient contrast between text and backgrounds.

### Functional status colors

Use semantic colors when they improve operational clarity.

- Available: muted green, accompanied by a label or icon.
- Full: neutral grey, accompanied by a clear “Completa” label.
- Absence: muted amber, accompanied by an “Ausencia” label.
- Recovery booked: blue, accompanied by a “Recuperación” label.
- Error or destructive action: accessible red, accompanied by an explanatory message.

Never communicate a status through color alone.

## Surfaces and themes

### Light mode

- Page background: #F5F1F0.
- Cards and panels: #FFFFFF.
- Main text: #252525.
- Primary interactive elements: #426282.
- Subtle dividers and borders: #D7D9DB.

Use softly rounded cards, consistent spacing and restrained shadows.

The interface should feel clean, calm and professional.

### Dark mode

Dark mode uses a complete accessible palette inspired by Regimental Blue and the metallic tones of the visual identity. Do not automatically invert the light colors. Keep color roles in shared central tokens rather than scattered overrides.

| Role | Color |
|---|---|
| Page background | #151B21 |
| Surface | #202A33 |
| Elevated surface | #263440 |
| Primary text | #F5F1F0 |
| Secondary text | #C5CDD5 |
| Borders and dividers | #72808C |
| Primary Regimental Blue control | #426282 with light text |
| Accent, selection and focus | #96B1C9 |
| Available | #8FC5A6 |
| Full | #B4BBC2 |
| Absence | #EFC37E |
| Recovery | #94B2D0 |
| Error or destructive action | #F39A9A |

Charts, dialogs, forms, calendars, confirmations, informational messages and errors use the active theme tokens. Statuses retain text labels or icons as well as color.

### Theme menu

The menu under the signed-in user's initials offers light, dark and system themes, and sign-out.

- Remember the selected theme.
- System mode follows the device preference.
- Communicate the current theme accessibly.
- Keep visible keyboard focus and keyboard navigation.

## Calendar and class management

The calendar is the main operational interface for the Administrator. Keep calendar behavior and visual language consistent across both roles.

### Administrator calendar

- Prioritize a mobile-friendly daily and weekly calendar.
- Display class time, group, level, modality and available capacity.
- Make available spaces immediately visible.
- Clearly distinguish scheduled classes, absences, recovery bookings, one-off classes and holidays.
- Provide easy navigation between dates.
- Keep the interface usable on a vertical Android smartphone screen.
- Show participant and booking details needed for studio management.

### Student class view

- Show the student's own classes and recovery bookings.
- Show total capacity, reserved places and available places for each class.
- Do not reveal other students' names, phone numbers or individual bookings.
- Keep the view readable on narrow mobile screens.

### Students and accounts

- Display the student's full name prominently and phone number as secondary contact information.
- Full name and phone number are required; student names may be duplicated.
- Phone numbers are normalized before uniqueness validation.
- Use the immutable internal student identifier for relationships and account linking, not the name, phone number or email.
- Students are authenticated application users. Only Administrators create Student accounts; do not add public sign-up.
- Present the required initial-password change clearly during the Student's first sign-in.

### Absences and recoveries

- Provide clear actions for registering an absence and booking a recovery, appropriate to each role.
- Show compatible classes and available places.
- Recovery compatibility depends only on class type: individual classes recover into individual classes, and group classes into group classes. Do not imply that level or modality restricts compatibility.
- Clearly communicate the applicable recovery deadline.
- Show the current booking and entitlement status.
- Show confirmation before irreversible operations.
- Do not offer Students a way to cancel confirmed recovery bookings.

### Capacity and holidays

- Display occupied and available spaces numerically.
- Clearly identify fully booked classes.
- Individual classes have capacity 1; group classes have capacity greater than 1.
- Never rely only on colors to communicate availability.
- Holidays are informational: recurring classes continue, holidays do not cancel classes or prevent bookings, and holidays remain visually distinguishable.

## Mobile-first design

- Optimize layouts for portrait orientation.
- Prefer single-column layouts on narrow screens.
- Use large, comfortable touch targets, preferably at least 44 × 44 CSS pixels.
- Keep primary actions visible and easy to reach.
- Avoid unnecessary navigation levels.
- Use concise forms and clear field labels.
- Minimize typing and repetitive administrative work.
- Keep navigation consistent across screens.
- Support responsive desktop and mobile layouts, with particular attention to Android phones.
- Do not require PWA installation or offline operation.

## Technical compatibility

The visual design must follow the architecture and development stages defined in docs/TECH_STACK.md.

- Support the React, Vite and TypeScript frontend used in the course.
- Support Administrator and Student authentication during the Supabase Auth stage.
- Keep students as authenticated portal users linked to student records by an immutable internal identifier.
- Support role-based access without public Student registration.
- Use responsive, mobile-first layouts without requiring PWA installation or offline operation.
- Preserve the Regimental Blue visual identity.
- Do not introduce technical restrictions that conflict with the course architecture.

## Accessibility

- Aim for WCAG AA contrast requirements in light and dark themes.
- Use readable font sizes and adequate line spacing.
- Provide visible focus indicators.
- Use sufficiently large interactive elements.
- Do not rely exclusively on color to indicate status.
- Make error messages specific and understandable.
- Maintain readable layouts on smaller Android screens.
- Do not expose other students' personal details in Student views.

## Avoid

- Avoid the bright Sea Green, Marigold and Coral palette inherited from Accountable.
- Avoid excessive gradients and saturated backgrounds.
- Avoid unnecessary decorative elements.
- Avoid borders on only one edge of panels or single-line borders at the top of a page.
- Avoid overly complex dashboards.
- Avoid dense desktop-oriented tables on mobile screens.
- Avoid small buttons and crowded touch targets.
- Avoid decorative animations that interfere with usability.
- Avoid visual elements that imply an official relationship with Gratz Pilates.

## Tone

Use plain, professional Spanish for all user-facing text.

- Use short, clear labels.
- Avoid unnecessary jargon and exclamation marks.
- Prefer operational clarity over marketing language.
- Use consistent terminology for alumnos, grupos, clases, ausencias, plazas and recuperaciones.
- Make confirmations and error messages specific and actionable.
- Avoid generic AI-generated marketing phrases.

The overall experience should feel calm, precise, practical and trustworthy.