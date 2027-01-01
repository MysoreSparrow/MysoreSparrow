# Tutor characters (provisional)

All three are original drawings (inline SVG in `src/bhaashekali/ui/tutors.py`). None is based on a
real person or an existing film, comic or cartoon character (CLAUDE.md, CR-02). **The names are
placeholders: the owner chooses the final ones** (a display-name change in one place).

| Stored id | Placeholder name | Character | Default for |
|---|---|---|---|
| `prakash_sir`, `arjun` | Parvata ("mountain") | Calm, towering, deep-voiced teacher: purple-grey skin, soft grey beard, saffron scarf, plain tunic. No armour, helmet or gauntlet. | Guided (Soir) |
| `meera` | Meera Ajji ("grandmother") | Warm storyteller: white bun, round glasses, wine-red sari with a gold border | Independent (Lac) |
| `gubbi` | Gubbi ("sparrow") | Round little sparrow with a chestnut cap, for the child | Play (Jardin) |

Each has four expressions (neutral, encouraging, thinking, uncertain). The feedback tone picks one:
correct, encouraging; incorrect, thinking; partial or uncertain, uncertain. On Learn and Review the face
slides in from the side when a new step appears, with a speech bubble carrying the prompt or the
feedback wording. CSS only; `prefers-reduced-motion` turns the motion off. Stored tutor ids are unchanged.
