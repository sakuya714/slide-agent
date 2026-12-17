// deck.html のチェック。[{slide, level:'error'|'warn', msg, where}] を返す。
(() => {
  const issues = [];
  const px = (v) => parseFloat(v) || 0;
  const label = (el) => {
    const t = (el.textContent || '').trim().replace(/\s+/g, ' ');
    const cls = el.classList.length ? '.' + [...el.classList].join('.') : '';
    return `<${el.tagName.toLowerCase()}${cls}>` + (t ? `「${t.slice(0, 18)}${t.length > 18 ? '…' : ''}」` : '');
  };
  const hasText = (el) => [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim());
  const RASTER = new Set(['svg', 'canvas', 'iframe', 'table']);

  const slides = [...document.querySelectorAll('section.slide')];
  if (!slides.length) issues.push({ slide: 0, level: 'error', msg: '<section class="slide"> が1枚も無い', where: '' });

  slides.forEach((slide, i) => {
    const n = i + 1;
    const sr = slide.getBoundingClientRect();
    const seen = new Set();
    const push = (level, msg, el) => {
      const key = msg + label(el);
      if (seen.has(key)) return;
      seen.add(key);
      issues.push({ slide: n, level, msg, where: label(el) });
    };
    for (const el of slide.querySelectorAll('*')) {
      if (el.closest('aside.notes, script, style')) continue;
      const cs = getComputedStyle(el);
      if (cs.display === 'none' || cs.visibility === 'hidden') continue;
      const r = el.getBoundingClientRect();
      const tag = el.tagName.toLowerCase();

      if (r.width > 0 && r.height > 0 && !el.matches('.bg, .shade') &&
          (r.left < sr.left - 1 || r.right > sr.right + 1 || r.top < sr.top - 1 || r.bottom > sr.bottom + 1)) {
        // 親がもうはみ出しているなら、親だけ言う
        const p = el.parentElement;
        const pr = p.getBoundingClientRect();
        if (p === slide || !(pr.left < sr.left - 1 || pr.right > sr.right + 1 || pr.top < sr.top - 1 || pr.bottom > sr.bottom + 1)) {
          push('error', 'スライドの外にはみ出している（文字を減らすか小さくする）', el);
        }
      }
      if (hasText(el) && el.scrollWidth > el.clientWidth + 2 && cs.display !== 'inline') {
        push('error', '文字が箱の横からはみ出している', el);
      }
      if (tag === 'img' && (!el.complete || !el.naturalWidth)) {
        push('error', `画像が見つからない: ${el.getAttribute('src')}`, el);
      }
      if (tag === 'video') {
        const src = el.getAttribute('src') || '';
        if (!src || el.error || el.networkState === 3) push('error', `動画が見つからない・読めない: ${src}`, el);
        else if (!/\.(mp4|m4v)(\?|#|$)/i.test(src)) push('warn', 'MP4 以外の動画は、PowerPoint で再生できないことがある（MP4 にする）', el);
        if (!el.getAttribute('poster')) push('warn', '動画に表紙（poster）が無い。PDF・PPTX で最初の場面が出ないことがある', el);
      }
      if (hasText(el) && px(cs.fontSize) < 14) {
        push('warn', `文字が小さい（${px(cs.fontSize)}px。14px 以上に）`, el);
      }
      if (RASTER.has(tag) || cs.transform !== 'none' || cs.filter !== 'none' || /gradient/.test(cs.backgroundImage)) {
        if (!el.closest('svg') || tag === 'svg') push('warn', 'PPTX ではこの部分が画像になる（PowerPoint で文字を直せない）', el);
      }
      const st = el.getAttribute('style') || '';
      if (/#[0-9a-f]{3,8}\b|rgba?\(|hsla?\(/i.test(st)) {
        push('warn', '色を直書きしている（var(--accent) などテーマ色を使う）', el);
      }
    }

    // 下の帯（.footer）との重なり。中身の下端と下の帯の上端のあいだを 12px 以上あける
    const foot = slide.querySelector(':scope > .footer');
    if (foot) {
      const ft = foot.getBoundingClientRect().top;
      let low = null;
      for (const el of slide.querySelectorAll('*')) {
        if (el.closest('.footer, aside.notes, .logo, script, style') || el.matches('.spacer, .bg, .shade')) continue;
        const cs = getComputedStyle(el);
        if (cs.display === 'none' || cs.visibility === 'hidden') continue;
        const r = el.getBoundingClientRect();
        if (r.height > 0 && (!low || r.bottom > low.r.bottom)) low = { el, r };
      }
      if (low) {
        const gap = Math.round(ft - low.r.bottom);
        if (gap < 0) push('error', `下の帯（©・ページ番号）に ${-gap}px 重なっている`, low.el);
        else if (gap < 12) push('warn', `下の帯（©・ページ番号）とのあいだが ${gap}px（12px 以上あける）`, low.el);
      }
    }
  });
  return issues;
})()
