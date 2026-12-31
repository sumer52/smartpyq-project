// The original component name is retained for existing callers. Cursor chasing
// is distracting in a study workspace; all feedback now follows the press.
import React from 'react';
export default function MagneticButton({children, className = '', strength: _strength, ...props}) {
  return <button className={className} {...props}>{children}</button>;
}
