// The shell can use our existing spring constants without downloading the
// route animation runtime. Analytic damped-spring solution, no layout reads.
export function springStep(position, velocity, target, elapsed, config) {
  const { stiffness, damping, mass } = config;
  const a = damping / (2 * mass);
  const offset = position - target;
  const delta = a * a - stiffness / mass;
  const decay = Math.exp(-a * elapsed);
  if (delta > 1e-6) {
    const b = Math.sqrt(delta);
    const r1 = -a + b, r2 = -a - b;
    const c1 = (velocity - r2 * offset) / (r1 - r2);
    const c2 = offset - c1;
    const e1 = c1 * Math.exp(r1 * elapsed), e2 = c2 * Math.exp(r2 * elapsed);
    return [target + e1 + e2, r1 * e1 + r2 * e2];
  }
  if (delta < -1e-6) {
    const b = Math.sqrt(-delta);
    const c = (velocity + a * offset) / b;
    const x = offset * Math.cos(b * elapsed) + c * Math.sin(b * elapsed);
    const v = b * (-offset * Math.sin(b * elapsed) + c * Math.cos(b * elapsed));
    return [target + decay * x, decay * (v - a * x)];
  }
  const c = velocity + a * offset;
  return [target + decay * (offset + c * elapsed), decay * (c - a * (offset + c * elapsed))];
}
