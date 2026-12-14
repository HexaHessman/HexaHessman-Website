/* Photos and videos changed in the website editor (/admin). Written by tools/cms/cms.py: do not edit by hand. */
(() => {
  const M = {"*": {"/assets/about/tl-2023-seminar.jpg": "/assets/cms/1796987376850-gemini-generated-image-oxigg7oxigg7oxig11.jpeg", "/assets/about/tl-refinery.jpg": "/assets/cms/1797239175169-gemini-generated-image-lb8orulb8orulb8o.jpeg", "/assets/about/tl-sulphur-talk.jpg": "/assets/cms/1796997993858-gemini-generated-image-y7sk2uy7sk2uy7sk.jpeg", "/assets/contact-office.jpg": "/assets/cms/1797250700052-img-6375.png", "/assets/partners/burgaz.png": "/assets/cms/1797217033701-gemini-generated-image-918zct918zct918z.jpeg", "/assets/products/resources/dap-photo.jpg": "/assets/cms/1796965418241-gemini-generated-image-3bihuj3bihuj3bih.jpeg", "/assets/products/resources/map-photo.jpg": "/assets/cms/1796987085426-gemini-generated-image-v0dgdev0dgdev0dg.jpeg", "/assets/products/resources/methanol-photo.jpg": "/assets/cms/1797218530386-gemini-generated-image-7jw5vx7jw5vx7jw5.jpeg", "/assets/products/types/as-granular.jpg": "/assets/cms/1797216866356-gemini-generated-image-txc68vtxc68vtxc6.jpeg", "/assets/products/types/bitumen-bags.jpg": "/assets/cms/1797123665950-img-6352.jpeg", "/assets/products/types/map-granular.jpg": "/assets/cms/1796964224301-gemini-generated-image-yapj5vyapj5vyapj.jpeg", "/assets/products/types/methanol-2.jpg": "/assets/cms/1797217370480-gemini-generated-image-shun1vshun1vshun.jpeg"}};
  const here = Object.assign({}, M['*'], M[location.pathname]);
  if (!Object.keys(here).length) return;
  const isVid = u => /\.(mp4|webm|mov|m4v)$/i.test(u.split('?')[0]);
  const find = u => {
    if (!u || u.startsWith('data:') || u.startsWith('blob:')) return null;
    let p; try { const x = new URL(u, location.href); if (x.origin !== location.origin) return null; p = x.pathname; } catch (e) { return null; }
    return here[p] || here[p.replace(/-(m|hd)(\.\w+)$/, '$2')] || null;   // the phone and HD copies follow the main file
  };
  const fix = el => {
    if (el.nodeType !== 1 || !/^(IMG|VIDEO|SOURCE)$/.test(el.tagName)) return;
    for (const a of ['src', 'poster']) {
      const v = el.getAttribute(a), n = find(v); if (!n || v === n) continue;
      if (a === 'poster' && isVid(n)) continue;
      if (el.tagName === 'IMG' && isVid(n)) {   // a photo swapped for a video: the same spot, playing muted on a loop
        const vd = document.createElement('video'); vd.className = (el.className + ' cms-vid').trim(); vd.style.cssText = el.style.cssText;
        vd.muted = true; vd.loop = true; vd.autoplay = true; vd.playsInline = true; vd.setAttribute('muted', ''); vd.setAttribute('playsinline', ''); vd.preload = 'metadata';
        if (el.alt) vd.setAttribute('aria-label', el.alt); else vd.setAttribute('aria-hidden', 'true');
        vd.src = n; el.replaceWith(vd); return;
      }
      if (el.tagName !== 'IMG' && a === 'src' && !isVid(n)) continue;   // a video spot takes only a video
      if (el.tagName === 'IMG') { el.removeAttribute('srcset'); el.removeAttribute('sizes'); }
      el.setAttribute(a, n);
      if (el.tagName === 'SOURCE' && el.parentElement && el.parentElement.load) el.parentElement.load();
    }
  };
  const walk = r => { if (r.nodeType !== 1) return; fix(r); r.querySelectorAll('img,video,source').forEach(fix); };
  walk(document.documentElement);
  new MutationObserver(ms => ms.forEach(m => { if (m.type === 'attributes') fix(m.target); else m.addedNodes.forEach(walk); }))
    .observe(document.documentElement, { subtree: true, childList: true, attributes: true, attributeFilter: ['src', 'poster'] });
})();
