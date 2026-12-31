import PYQNavigator from '../components/PYQNavigator';

// The router already provides a view transition. Don't fade in the entire
// page again: it delays text, reduces contrast during entry, and repaints.
export default function PYQPage() {
  return <PYQNavigator />;
}
