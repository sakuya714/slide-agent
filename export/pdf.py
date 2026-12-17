"""deck.html → PDF（画面と同じ見た目。フォントも埋め込まれる）。"""
from __future__ import annotations
from pathlib import Path

from .render import open_deck

SHADOW_TO_FILTER = r"""() => {
    const re = /((?:rgba?|color|hsla?)\([^)]*\)|#[0-9a-f]+|[a-z]+)\s+(-?[\d.]+)px\s+(-?[\d.]+)px(?:\s+([\d.]+)px)?(?:\s+(-?[\d.]+)px)?(\s+inset)?/gi;
    for (const el of document.querySelectorAll('section.slide *')) {
        const cs = getComputedStyle(el);
        if (cs.boxShadow === 'none') continue;
        const outer = [], inner = [];
        for (const m of cs.boxShadow.matchAll(re)) {
            if (m[6]) inner.push(m[0]);
            else outer.push(`drop-shadow(${m[2]}px ${m[3]}px ${(parseFloat(m[4] || 0) / 2)}px ${m[1]})`);
        }
        if (!outer.length) continue;
        el.style.setProperty('box-shadow', inner.length ? inner.join(', ') : 'none', 'important');
        el.style.setProperty('filter', [cs.filter === 'none' ? '' : cs.filter, ...outer].join(' ').trim(), 'important');
    }
}"""


def export(deck_dir: Path, out: Path) -> dict:
    with open_deck(deck_dir) as page:
        n = page.evaluate("document.querySelectorAll('section.slide').length")
        # Mac のプレビュー（Quartz）は、Chrome が PDF に書いた box-shadow の一部（絶対配置・overflow: hidden の箱など）を
        # 灰色の四角で描く。PDF のときだけ、外側の影を同じ見た目の filter: drop-shadow に置き換える
        page.evaluate(SHADOW_TO_FILTER)
        out.parent.mkdir(parents=True, exist_ok=True)
        page.pdf(path=str(out), width="1280px", height="720px", print_background=True,
                 prefer_css_page_size=True, margin={"top": "0", "right": "0", "bottom": "0", "left": "0"})
    return {"slides": n}
