import NumberRoll from './NumberRoll';

/** Shimmer skeleton block — size it with Tailwind classes. */
export const Skeleton = ({ className = '' }) => (
  <div className={`skeleton ${className}`} aria-hidden="true" />
);

/** Card-shaped skeleton for list/dashboard loading states. */
export const SkeletonCard = ({ lines = 2 }) => (
  <div className="bg-white/5 rounded-xl border border-white/10 p-4" aria-hidden="true">
    <Skeleton className="h-4 w-3/4 mb-3" />
    {Array.from({ length: lines - 1 }, (_, i) => (
      <Skeleton key={i} className="h-3 w-1/2 mb-2 last:mb-0" />
    ))}
  </div>
);

export const Counter = ({ value, className = '' }) => <NumberRoll value={value} className={`stat-number ${className}`} />;
