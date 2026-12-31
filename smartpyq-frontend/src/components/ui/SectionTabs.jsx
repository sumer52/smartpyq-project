import { useSlidingNavPill } from '../../lib/useSlidingNavPill';

export default function SectionTabs({ items, value, onChange, id, label, className = '' }) {
  const ref = useSlidingNavPill(value, items.length);
  function onKeyDown(event, index) {
    let next;
    if (event.key === 'ArrowRight') next = (index + 1) % items.length;
    if (event.key === 'ArrowLeft') next = (index - 1 + items.length) % items.length;
    if (event.key === 'Home') next = 0;
    if (event.key === 'End') next = items.length - 1;
    if (next === undefined) return;
    event.preventDefault();
    onChange(items[next].id);
    ref.current?.querySelectorAll('[role="tab"]')[next]?.focus();
  }
  return (
    <div ref={ref} role="tablist" aria-label={label} className={`premium-tabs sliding-nav ${className}`}>
      <span className="sliding-nav__pill" aria-hidden="true" />
      {items.map(({ id: key, icon: Icon, label: text }, index) => (
        <button key={key} type="button" role="tab" id={`${id}-tab-${key}`}
          aria-controls={key===value?`${id}-panel-${key}`:undefined} aria-selected={key === value}
          tabIndex={key === value ? 0 : -1} onClick={() => onChange(key)}
          onKeyDown={event => onKeyDown(event, index)}>
          {Icon && <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />}{text}
        </button>
      ))}
    </div>
  );
}
