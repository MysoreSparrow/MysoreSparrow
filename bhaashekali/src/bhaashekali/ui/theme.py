"""Three looks, one structure: Lac (calm, light), Soir (warm, dark), Jardin (large, round)."""

MOOD_BY_MODE = {"independent": "lac", "guided": "soir", "play": "jardin"}

CSS = """
body[data-mood="lac"]    { --bk-bg:#eef4f7; --bk-card:#ffffff; --bk-ink:#15303d; --bk-mute:#5c7482; --bk-acc:#1f6f8b; --bk-acc2:#d7ebf2; --bk-line:#cfdfe6; --bk-ok:#1f7a4d; --bk-warn:#9a6a00; --bk-bad:#b0392f; --bk-rad:12px; --bk-fs:16px; }
body[data-mood="soir"]   { --bk-bg:#2a2230; --bk-card:#382d40; --bk-ink:#f4e9dc; --bk-mute:#c2b0b9; --bk-acc:#e8a45c; --bk-acc2:#4a3a52; --bk-line:#54445c; --bk-ok:#8fd19e; --bk-warn:#f0c46a; --bk-bad:#f08a80; --bk-rad:14px; --bk-fs:16px; }
body[data-mood="jardin"] { --bk-bg:#f1f8e8; --bk-card:#ffffff; --bk-ink:#2b3a1f; --bk-mute:#5f7350; --bk-acc:#4c9a2a; --bk-acc2:#dff0cc; --bk-line:#cfe4b6; --bk-ok:#2f8a3c; --bk-warn:#a56a00; --bk-bad:#c0442f; --bk-rad:24px; --bk-fs:19px; }
body { background: var(--bk-bg) !important; color: var(--bk-ink); font-size: var(--bk-fs); }
.gradio-container { background: var(--bk-bg) !important; color: var(--bk-ink) !important; max-width: 1000px !important; }
.gradio-container .block, .gradio-container .form { background: var(--bk-card) !important; border-color: var(--bk-line) !important; border-radius: var(--bk-rad) !important; }
.gradio-container label, .gradio-container .prose, .gradio-container span, .gradio-container p { color: var(--bk-ink); }
.gradio-container textarea, .gradio-container input { background: var(--bk-bg) !important; color: var(--bk-ink) !important; font-size: var(--bk-fs) !important; }
.gradio-container button { border-radius: var(--bk-rad) !important; font-size: var(--bk-fs) !important; }
.gradio-container button.primary { background: var(--bk-acc) !important; color: #fff !important; border-color: var(--bk-acc) !important; }
body[data-mood="soir"] .gradio-container button.primary { color: #2a2230 !important; }
.bk h1 { font-size: 1.5em; margin: .2em 0; } .bk h2 { font-size: 1.25em; margin: .3em 0; }
.bk .mute { color: var(--bk-mute); } .bk .small { font-size: .88em; }
.bk .card { background: var(--bk-card); border: 1px solid var(--bk-line); border-radius: var(--bk-rad); padding: 14px 18px; margin: 8px 0; }
.bk .chip { display:inline-block; padding:2px 10px; border-radius:99px; font-size:.8em; border:1px solid var(--bk-line); background: var(--bk-acc2); margin:2px 4px 2px 0; }
.bk .chip.warn { color: var(--bk-warn); background: transparent; border-color: var(--bk-warn); }
.bk .chip.ok { color: var(--bk-ok); background: transparent; border-color: var(--bk-ok); }
.bk .chip.fail { color: var(--bk-bad); background: transparent; border-color: var(--bk-bad); }
.bk .fr { font-size: 1.15em; padding: 10px 14px; background: var(--bk-acc2); border-radius: var(--bk-rad); margin: 8px 0; }
.bk .fb { border-radius: var(--bk-rad); padding: 10px 14px; margin: 10px 0; border: 2px solid var(--bk-line); }
.bk .fb.correct { border-color: var(--bk-ok); } .bk .fb.incorrect { border-color: var(--bk-bad); } .bk .fb.uncertain, .bk .fb.partial { border-color: var(--bk-warn); }
.bk .fb b { display:block; }
.bk .help { border: 1px dashed var(--bk-line); border-radius: var(--bk-rad); padding: 8px 12px; margin: 8px 0; }
.bk .locked { color: var(--bk-mute); font-style: italic; }
.bk .bar { display:flex; gap:6px; margin: 6px 0 10px; } .bk .bar i { flex:1; height:6px; border-radius:6px; background: var(--bk-line); } .bk .bar i.done { background: var(--bk-acc); } .bk .bar i.cur { background: var(--bk-acc2); outline: 2px solid var(--bk-acc); }
.bk table { width:100%; border-collapse: collapse; } .bk th, .bk td { text-align:left; padding:6px 8px; border-bottom:1px solid var(--bk-line); }
"""

# Runs in the browser when the learner changes profile: switches the look.
SET_MOOD_JS = """(profile_id) => {
  const moods = __MOODS__;
  document.body.dataset.mood = moods[profile_id] || "lac";
  return profile_id;
}"""
