// Native select controls keep the OS picker and keyboard behavior. Vibrate
// only when a value was committed, and only on coarse-pointer devices.
export function tickSelection() {
  try {
    if(typeof navigator.vibrate==='function' && window.matchMedia('(pointer: coarse)').matches)
      navigator.vibrate(8);
  } catch { /* Optional capability, including Safari's absence. */ }
}
export function zoomDetent(value) {
  return Math.max(.5,Math.min(4,Math.round(value*4)/4));
}
