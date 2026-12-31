import { MotionConfig } from 'framer-motion';

// Keep the preference provider in animation-bearing chunks only.
export function withMotionPreference(Component) {
  function MotionPreference(props) {
    return <MotionConfig reducedMotion="user"><Component {...props} /></MotionConfig>;
  }
  return MotionPreference;
}
