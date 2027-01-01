"""Tutor characters as inline SVG: original designs, no external images, fonts or network.

The names are provisional placeholders for the owner to replace (docs/design/TUTORS.md). Each face
has four expressions so the feedback tone can change it. Tutors are original characters (CR-02).
"""

from collections.abc import Callable
from typing import NamedTuple

EXPRESSIONS = ("neutral", "encouraging", "thinking", "uncertain")
FEEDBACK_EXPRESSION = {
    "correct": "encouraging",
    "incorrect": "thinking",
    "partial": "uncertain",
    "uncertain": "uncertain",
}
_SAYS = {
    "neutral": "looking calm",
    "encouraging": "smiling, pleased",
    "thinking": "thinking it over",
    "uncertain": "looking unsure",
}


def _f(*nums: float) -> tuple[str, ...]:
    return tuple(f"{n:.1f}" for n in nums)


def _face(
    ex: str, x1: float, x2: float, ey: float, my: float, r: float, ink: str, up: float = 0
) -> str:
    """Eyes, brows and mouth for one expression. `up` lifts the brows clear of glasses."""
    cx, w, by = (x1 + x2) / 2, (x2 - x1) * 0.3, ey - r * 2.6 - up
    line = (
        f'fill="none" stroke="{ink}" stroke-linecap="round" stroke-width="{max(2.2, r * 0.7):.1f}"'
    )

    def eye(x: float, dx: float = 0, dy: float = 0) -> str:
        a, b, c = _f(x + dx, ey + dy, r)
        hx, hy, hr = _f(x + dx + r * 0.35, ey + dy - r * 0.35, r * 0.3)
        return f'<circle cx="{a}" cy="{b}" r="{c}" fill="{ink}"/><circle cx="{hx}" cy="{hy}" r="{hr}" fill="#fff"/>'

    def brow(xa: float, ya: float, xb: float, yb: float, bend: float = 0) -> str:
        qa, qb = _f((xa + xb) / 2, (ya + yb) / 2 - bend)
        a, b, c, d = _f(xa, ya, xb, yb)
        return f'<path d="M{a} {b}Q{qa} {qb} {c} {d}" {line}/>'

    k = r * 1.7
    if ex == "encouraging":
        eyes = "".join(
            f'<path d="M{x - r * 1.2:.1f} {ey + r * 0.6:.1f}Q{x:.1f} {ey - r * 1.5:.1f} {x + r * 1.2:.1f} {ey + r * 0.6:.1f}" {line}/>'
            for x in (x1, x2)
        )
        brows = brow(x1 - k, by - 1, x1 + k, by - 1, 2.5) + brow(
            x2 - k, by - 1, x2 + k, by - 1, 2.5
        )
        m = _f(cx - w, my, cx, my + w * 1.5, cx + w)
        mouth = f'<path d="M{m[0]} {m[1]}Q{m[2]} {m[3]} {m[4]} {m[1]}Z" fill="{ink}" stroke="{ink}" stroke-width="2" stroke-linejoin="round"/>'
    elif ex == "thinking":
        eyes = eye(x1, r * 0.5, -r * 0.4) + eye(x2, r * 0.5, -r * 0.4)
        brows = brow(x1 - k, by + 1, x1 + k, by + 1) + brow(x2 - k, by - 2, x2 + k, by - 4, 2.5)
        m = _f(cx - w * 0.4, my + 1, cx + w * 0.7, my - 1)
        mouth = f'<path d="M{m[0]} {m[1]}L{m[2]} {m[3]}" {line}/>'
    elif ex == "uncertain":
        eyes = eye(x1) + eye(x2)
        brows = brow(x1 - k, by + 1, x1 + k, by - 3) + brow(x2 - k, by - 3, x2 + k, by + 1)
        m = _f(cx - w, my, cx - w / 2, my - w * 0.5, cx, my, cx + w, my)
        mouth = f'<path d="M{m[0]} {m[1]}Q{m[2]} {m[3]} {m[4]} {m[1]}T{m[5]} {m[1]}" {line}/>'
    else:
        eyes = eye(x1) + eye(x2)
        brows = brow(x1 - k, by, x1 + k, by, 1.5) + brow(x2 - k, by, x2 + k, by, 1.5)
        m = _f(cx - w * 0.8, my, cx, my + w * 0.6, cx + w * 0.8)
        mouth = f'<path d="M{m[0]} {m[1]}Q{m[2]} {m[3]} {m[4]} {m[1]}" {line}/>'
    return brows + eyes + mouth


def _titan(ex: str) -> str:
    """Calm, towering teacher: purple-grey skin, soft grey beard, saffron scarf."""
    ink, skin, shade = "#2e2540", "#9b8fb5", "#7f7399"
    return (
        '<path d="M4 200C4 152 30 128 60 124H100C130 128 156 152 156 200Z" fill="#4d4a73"/>'
        f'<rect x="62" y="104" width="36" height="30" rx="10" fill="{shade}"/>'
        f'<circle cx="37" cy="72" r="9" fill="{skin}"/><circle cx="123" cy="72" r="9" fill="{skin}"/>'
        f'<rect x="36" y="14" width="88" height="112" rx="42" fill="{skin}"/>'
        f'<path d="M80 70q-7 13-3 17q4 2 9 0" fill="none" stroke="{shade}" stroke-width="3" stroke-linecap="round"/>'
        '<path d="M44 88Q48 130 80 134Q112 130 116 88Q104 102 80 100Q56 102 44 88Z" fill="#dcd8e6"/>'
        + _face(ex, 62, 98, 58, 110, 4.2, ink)
        + '<path d="M50 120Q80 142 110 120L116 138Q80 158 44 138Z" fill="#e0912f"/>'
        '<path d="M96 142L122 142L128 192L102 188Z" fill="#e0912f"/>'
        '<path d="M100 162L126 163M101 174L127 176" stroke="#fff1d0" stroke-width="3" stroke-linecap="round"/>'
    )


def _grandma(ex: str) -> str:
    """Warm storyteller: white hair bun, round glasses, wine-red sari with a gold border."""
    ink, skin = "#3a2418", "#c08860"
    return (
        '<path d="M8 200C10 152 36 132 62 128H98C124 132 150 152 152 200Z" fill="#a6324f"/>'
        '<path d="M98 128C122 140 132 170 128 200H144C148 160 132 138 98 128Z" fill="#e3b04b"/>'
        f'<rect x="68" y="104" width="24" height="28" rx="8" fill="#a8744f"/>'
        '<circle cx="80" cy="24" r="17" fill="#ece8ee"/>'
        f'<ellipse cx="80" cy="78" rx="37" ry="42" fill="{skin}"/>'
        '<path d="M42 76Q40 32 80 32Q120 32 118 76Q108 52 80 52Q52 52 42 76Z" fill="#ece8ee"/>'
        '<circle cx="80" cy="60" r="2.8" fill="#b3202f"/>'
        '<circle cx="43" cy="88" r="3.4" fill="#e3b04b"/><circle cx="117" cy="88" r="3.4" fill="#e3b04b"/>'
        '<circle cx="56" cy="92" r="6" fill="#d9786c" opacity=".35"/><circle cx="104" cy="92" r="6" fill="#d9786c" opacity=".35"/>'
        '<path d="M80 80q-3 7 0 9q3 1 5 0" fill="none" stroke="#a8744f" stroke-width="2.4" stroke-linecap="round"/>'
        + _face(ex, 63, 97, 74, 100, 3.4, ink, up=4)
        + '<g fill="#fff" fill-opacity=".25" stroke="#6b3f2a" stroke-width="2.4">'
        '<circle cx="63" cy="74" r="11"/><circle cx="97" cy="74" r="11"/></g>'
        '<path d="M74 74H86" stroke="#6b3f2a" stroke-width="2.4"/>'
    )


def _sparrow(ex: str) -> str:
    """Gubbi, a round little sparrow (gubbi is Kannada for sparrow) for the child's profile."""
    ink, pale = "#3a2418", "#f6e7cf"
    return (
        '<path d="M68 168V188M92 168V188M60 190H76M84 190H100" stroke="#e09a3c" stroke-width="4" stroke-linecap="round"/>'
        '<ellipse cx="24" cy="124" rx="13" ry="28" transform="rotate(14 24 124)" fill="#8b5a35"/>'
        '<ellipse cx="136" cy="124" rx="13" ry="28" transform="rotate(-14 136 124)" fill="#8b5a35"/>'
        '<ellipse cx="80" cy="112" rx="60" ry="62" fill="#ad7a4b"/>'
        f'<ellipse cx="80" cy="136" rx="40" ry="38" fill="{pale}"/>'
        '<path d="M28 96Q30 46 80 46Q130 46 132 96Q106 68 80 70Q54 68 28 96Z" fill="#7b4a2b"/>'
        '<path d="M70 48L66 34M80 46L80 30M90 48L96 35" stroke="#7b4a2b" stroke-width="4" stroke-linecap="round"/>'
        f'<ellipse cx="54" cy="100" rx="17" ry="15" fill="{pale}"/><ellipse cx="106" cy="100" rx="17" ry="15" fill="{pale}"/>'
        '<circle cx="50" cy="110" r="5" fill="#ee9a8a" opacity=".55"/><circle cx="110" cy="110" r="5" fill="#ee9a8a" opacity=".55"/>'
        '<path d="M71 101L89 101L80 114Z" fill="#f0a83a" stroke="#d9862a" stroke-width="2" stroke-linejoin="round"/>'
        + _face(ex, 58, 102, 92, 124, 5.6, ink)
    )


class Tutor(NamedTuple):
    name: str  # provisional display name
    role: str
    look: str  # for the alt text
    draw: Callable[[str], str]


_TITAN = Tutor(
    "Parvata",
    "calm teacher",
    "a tall, calm teacher with purple-grey skin, a grey beard and a saffron scarf",
    _titan,
)
_GRANDMA = Tutor(
    "Meera Ajji",
    "storyteller",
    "a warm grandmother with white hair, round glasses and a wine-red sari",
    _grandma,
)
_SPARROW = Tutor("Gubbi", "little sparrow", "a round little sparrow with a chestnut cap", _sparrow)

# Keyed by the stored TutorCharacter values, so existing profiles keep working.
TUTORS: dict[str, Tutor] = {
    "prakash_sir": _TITAN,
    "arjun": _TITAN,
    "meera": _GRANDMA,
    "gubbi": _SPARROW,
}


def expression_for(tone: str | None) -> str:
    return FEEDBACK_EXPRESSION.get(tone or "", "neutral")


def display_name(tutor_id: str) -> str:
    tutor = TUTORS.get(tutor_id)
    return tutor.name if tutor else tutor_id.replace("_", " ").title()


def svg(tutor_id: str, expression: str = "neutral") -> str:
    """The tutor's face as an inline SVG with a meaningful label. Empty for an unknown tutor."""
    tutor = TUTORS.get(tutor_id)
    if tutor is None:
        return ""
    label = f"{tutor.name}, {tutor.look}, {_SAYS.get(expression, _SAYS['neutral'])}"
    return (
        f'<svg viewBox="0 0 160 200" role="img" aria-label="{label}" xmlns="http://www.w3.org/2000/svg">'
        f"{tutor.draw(expression)}</svg>"
    )
