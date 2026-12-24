# BhaasheKali: status and laundry list (24 Dec 2026)

## Decisions recorded today (owner)
- **Model downloads: approved** for a small starter set once the owner's Linux laptop is connected: Ollama, one small language model, one small faster-whisper model, one French voice (Kokoro or Piper). Estimate 5-8 GB, unverified. Check free disk and hardware first; report before pulling anything larger. Anything beyond the starter set needs fresh approval.
- **Cloud: local only for now.** No cloud voice or language service. Revisit after local trials. Child profile is always local.
- **Tests: stay paused.** Log untested changes in `docs/TEST_DEBT.md` (to be recreated).
- **First after code restore: hardware and model trials.**

## State
| Area | State |
|---|---|
| Planning docs (brief, CRs, TODO, progress log) | Lost with the old container; only the original docx survives. Recreate from the backup zip. |
| Engine (storage, lessons, grading, schedule, services, web app, doctor) | Built earlier, about 290 checks passed on Linux in the lost container. Exists only in `BhaasheKali-backup-5.zip`. Never run on Windows. |
| Screen logic (presenters), answer-leak fix, `SupportState` | Built after backup 5, lost. Rebuild from conversation notes. |
| This branch | Partial rebuild (domain, config, fakes) plus HTML mock-up. Not the original code. |
| Design canvas | Intact (13 boards). |

## Laundry list
1. Push `BhaasheKali-backup-5.zip` contents to the private repo `MysoreSparrow/BhaasheKali` (owner, or Claude via a connected laptop).
2. Restore the real code in a session; rerun existing checks; rebuild the newer work; produce backup 6.
3. Connect the Linux laptop (Claude desktop: Settings, Claude Code, Remote Control, add a folder).
4. Hardware inventory: CPU, RAM, GPU, free disk.
5. Install Ollama; pull one small language model; measure speed and lesson quality in French.
6. faster-whisper: small model first; test French accuracy on family voices.
7. French TTS voice (Kokoro or Piper); test naturalness. Check Kannada speech separately; do not assume it.
8. Write the real provider adapters behind the existing interfaces; configured-but-missing provider stays a visible error.
9. Screens: Home, Library, Learn, Review; then Speak, Settings, parent lock, first-run, error states, phone and portrait layouts.
10. iPad access over trusted HTTPS (microphone requirement).
11. Tests for everything written during the pause, when the owner lifts it.
12. Open decisions: UI direction (Lac / Soir / Jardin), tutor names, source sharing between profiles, how the child profile gets lessons, second adult's bridge language and level, child's age and reading level.
13. ADRs pending: ADR-09 (laptop first, cloud opt-in) and ADR-10 (cloud voice: now parked).
