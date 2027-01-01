"""Three looks, one structure: Lac (calm, light), Soir (warm, dark), Jardin (large, round)."""

MOOD_BY_MODE = {"independent": "lac", "guided": "soir", "play": "jardin"}

CSS = """
body[data-mood="lac"]    { --bk-bg:#eef4f7; --bk-card:#ffffff; --bk-ink:#15303d; --bk-mute:#4f6675; --bk-acc:#1f6f8b; --bk-acc2:#d7ebf2; --bk-line:#cfdfe6; --bk-ok:#1f7a4d; --bk-warn:#855800; --bk-bad:#b0392f; --bk-rad:12px; --bk-fs:16px; }
body[data-mood="soir"]   { --bk-bg:#2a2230; --bk-card:#382d40; --bk-ink:#f4e9dc; --bk-mute:#c2b0b9; --bk-acc:#e8a45c; --bk-acc2:#4a3a52; --bk-line:#54445c; --bk-ok:#8fd19e; --bk-warn:#f0c46a; --bk-bad:#f08a80; --bk-rad:14px; --bk-fs:16px; }
body[data-mood="jardin"] { --bk-bg:#f1f8e8; --bk-card:#ffffff; --bk-ink:#2b3a1f; --bk-mute:#54684a; --bk-acc:#3a7d1e; --bk-acc2:#dff0cc; --bk-line:#b9d49a; --bk-ok:#27733a; --bk-warn:#8c5b00; --bk-bad:#c0442f; --bk-rad:24px; --bk-fs:19px; }
body { background: var(--bk-bg) !important; color: var(--bk-ink); font-size: var(--bk-fs); font-family: system-ui, -apple-system, "Segoe UI", "Noto Sans", "Noto Sans Kannada", sans-serif; transition: background .25s, color .25s; }
.gradio-container { background: var(--bk-bg) !important; color: var(--bk-ink) !important; max-width: 1000px !important; }
.gradio-container .block, .gradio-container .form { background: var(--bk-card) !important; border-color: var(--bk-line) !important; border-radius: var(--bk-rad) !important; }
.gradio-container label, .gradio-container .prose, .gradio-container span, .gradio-container p { color: var(--bk-ink); }
.gradio-container textarea, .gradio-container input { background: var(--bk-bg) !important; color: var(--bk-ink) !important; font-size: var(--bk-fs) !important; }
.gradio-container button { border-radius: var(--bk-rad) !important; font-size: var(--bk-fs) !important; }
/* iPad: every control is at least 44px tall */
.gradio-container button, .gradio-container input[type="text"], .gradio-container textarea, .gradio-container [role="tab"] { min-height: 44px !important; }
.gradio-container button:focus-visible, .gradio-container [role="tab"]:focus-visible, .bk summary:focus-visible { outline: 3px solid var(--bk-acc) !important; outline-offset: 2px; }
.gradio-container [role="tab"][aria-selected="true"] { color: var(--bk-acc) !important; border-color: var(--bk-acc) !important; font-weight: 600; }
.gradio-container button { white-space: normal !important; line-height: 1.25; height: auto !important; }
.gradio-container button.secondary { background: var(--bk-card) !important; color: var(--bk-ink) !important; border: 1px solid var(--bk-line) !important; }
.gradio-container [role="tab"] { color: var(--bk-ink) !important; font-size: var(--bk-fs) !important; }
.gradio-container .wrap, .gradio-container ul.options { background: var(--bk-card) !important; color: var(--bk-ink) !important; }
.gradio-container ul.options li { min-height: 44px; display: flex; align-items: center; }
.gradio-container button.primary { background: var(--bk-acc) !important; color: #fff !important; border-color: var(--bk-acc) !important; }
body[data-mood="soir"] .gradio-container button.primary { color: #2a2230 !important; }
.bk { color: var(--bk-ink); } .gradio-container .bk * { color: inherit; } .gradio-container .bk h1, .gradio-container .bk h2 { color: var(--bk-ink) !important; }
.bk h1 { font-size: 1.5em; margin: .2em 0; } .bk h2 { font-size: 1.25em; margin: .3em 0; }
.bk .mute { color: var(--bk-mute); } .bk .small { font-size: .88em; }
.bk .card { background: var(--bk-card); border: 1px solid var(--bk-line); border-radius: var(--bk-rad); padding: 14px 18px; margin: 8px 0; }
.bk .chip { display:inline-block; padding:2px 10px; border-radius:99px; font-size:.8em; border:1px solid var(--bk-line); background: var(--bk-acc2); margin:2px 4px 2px 0; }
.bk .chip.warn { color: var(--bk-warn); background: transparent; border-color: var(--bk-warn); }
.bk .chip.ok { color: var(--bk-ok); background: transparent; border-color: var(--bk-ok); }
.bk .chip.fail { color: var(--bk-bad); background: transparent; border-color: var(--bk-bad); }
.bk .chip.tutor-chip { display:inline-flex; align-items:center; gap:6px; padding:2px 12px 2px 4px; font-size:.9em; }
.bk .mini { width:34px; height:34px; border-radius:50%; background: var(--bk-card); overflow:hidden; display:inline-block; }
.bk .mini svg { width:100%; height:100%; display:block; transform: scale(1.9); transform-origin: 50% 24%; }
.bk .tutor { display:flex; align-items:flex-end; gap:16px; margin:12px 0; }
.bk .tutor .face { flex:0 0 auto; width:130px; }
.bk .tutor .face svg { width:100%; height:auto; display:block; }
.bk .bubble { --bc: var(--bk-line); position:relative; flex:1; min-width:0; background: var(--bk-card); border:2px solid var(--bc); border-radius: var(--bk-rad); padding:12px 18px; margin:6px 0; }
.bk .tutor .bubble::before { content:""; position:absolute; left:-9px; bottom:26px; width:14px; height:14px; background: var(--bk-card); border-left:2px solid var(--bc); border-bottom:2px solid var(--bc); transform: rotate(45deg); }
.bk .bubble.correct { --bc: var(--bk-ok); } .bk .bubble.incorrect { --bc: var(--bk-bad); } .bk .bubble.uncertain, .bk .bubble.partial { --bc: var(--bk-warn); }
.bk .bubble h2 { margin:.1em 0; } .bk .bubble b { display:block; }
/* The face slides in from the side when a new step appears; the bubble fades in after it. */
@keyframes bk-slide { from { opacity:0; transform: translateX(-40px); } to { opacity:1; transform:none; } }
@keyframes bk-fade { from { opacity:0; } to { opacity:1; } }
.bk .tutor.enter .face { animation: bk-slide .5s ease-out both; }
.bk .tutor.enter .bubble { animation: bk-fade .4s ease-out .25s both; }
@media (prefers-reduced-motion: reduce) { .bk .tutor .face, .bk .tutor .bubble { animation: none !important; } body { transition: none; } }
@media (max-width: 600px) {
  .bk .tutor { gap:12px; } .bk .tutor .face { width:76px; }
  .bk .bubble { padding:10px 14px; } .bk h1 { font-size:1.35em; }
  .gradio-container { padding-left:8px !important; padding-right:8px !important; }
}
.bk summary { cursor:pointer; min-height:44px; display:flex; align-items:center; }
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
