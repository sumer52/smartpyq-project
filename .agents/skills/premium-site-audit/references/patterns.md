# Patterns

## Base
```css
:root{--ease:cubic-bezier(.22,1,.36,1)}
@media (prefers-reduced-motion:reduce){
  *,*::before,*::after{animation-duration:.01ms!important;animation-iteration-count:1!important;transition-duration:.01ms!important;scroll-behavior:auto!important}
}
```

## 1. Press feedback
```css
button{transition:transform .12s var(--ease),filter .12s}
button:hover{filter:brightness(1.08)}
button:active{transform:scale(.97)}
:focus-visible{outline:2px solid currentColor;outline-offset:3px}
```

## 2. Skeleton
Give it the same size as the real content.
```css
.skeleton{position:relative;overflow:hidden;background:#ffffff14;border-radius:8px}
.skeleton::after{content:"";position:absolute;inset:0;transform:translateX(-100%);
  background:linear-gradient(90deg,transparent,#ffffff22,transparent);animation:shine 1.2s infinite}
@keyframes shine{to{transform:translateX(100%)}}
```

## 3. Button to progress to result
```js
async function run(btn, task){
  const label = btn.textContent;
  btn.disabled = true; btn.setAttribute('aria-busy','true'); btn.textContent = 'Working…';
  try { await task(); btn.textContent = 'Done ✓'; }
  catch { btn.textContent = 'Failed. Try again'; }
  finally { btn.disabled = false; btn.removeAttribute('aria-busy');
            setTimeout(() => btn.textContent = label, 1800); }
}
```

## 4. Undo toast
```js
function removeWithUndo(el){
  const parent = el.parentNode, next = el.nextSibling; el.remove();
  const t = document.createElement('div'); t.className = 'toast'; t.setAttribute('role','status');
  t.innerHTML = 'Removed <button>Undo</button>'; document.body.append(t);
  const timer = setTimeout(() => t.remove(), 6000);
  t.querySelector('button').onclick = () => { parent.insertBefore(el, next); clearTimeout(timer); t.remove(); };
}
```

## 5. Menu that grows from its trigger
```css
.menu{transform-origin:top right;transform:scale(.92);opacity:0;visibility:hidden;
  transition:transform .2s var(--ease),opacity .2s,visibility .2s}
.menu.open{transform:none;opacity:1;visibility:visible}
```

## 6. Sliding tab marker
```js
function moveMarker(marker, tab){
  marker.style.width = tab.offsetWidth + 'px';
  marker.style.transform = `translateX(${tab.offsetLeft}px)`;
}
```

## 7. Page change
```js
const swap = update => document.startViewTransition ? document.startViewTransition(update) : update();
```

## 8. List enter
```js
el.animate([{opacity:0,transform:'translateY(8px)'},{opacity:1,transform:'none'}],
  {duration:280,easing:'cubic-bezier(.22,1,.36,1)'});
```

## 9. Count to a new number
Add `font-variant-numeric:tabular-nums` to the element.
```js
function countTo(el, to, ms=350){
  const from = Number(el.dataset.v || 0), start = performance.now();
  el.dataset.v = to;
  if (matchMedia('(prefers-reduced-motion:reduce)').matches) return el.textContent = to;
  requestAnimationFrame(function f(now){
    const p = Math.min(1, (now - start) / ms);
    el.textContent = Math.round(from + (to - from) * (1 - (1 - p) ** 3));
    if (p < 1) requestAnimationFrame(f);
  });
}
```

## 10. Empty state
Say what is empty, why, and give one button that fixes it.
