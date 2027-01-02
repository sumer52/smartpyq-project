import {
  Atom, Dna, Calculator, MonitorSmartphone, Landmark, BarChart3,
  BookOpen, Briefcase, PieChart, Code2, PencilRuler, Pill,
  FlaskConical, Banknote, GraduationCap,
} from 'lucide-react';

/**
 * Distinct icon per course, kept in one place so the PYQ wizard and the
 * home "Browse by Course" grid always show the same symbol.
 * Keys are normalized course names (lowercase, alphanumeric only).
 */
export const STREAM_ICONS = {
  bscphysicalscience: Atom,
  bsclifescience: Dna,
  bcomgeneral: Calculator,
  bcomcomputerapplications: MonitorSmartphone,
  bcomhonours: Landmark,
  bcombusinessanalytics: BarChart3,
  ba: BookOpen,
  bba: Briefcase,
  bbabusinessanalytics: PieChart,
  bca: Code2,
  bed: PencilRuler,
  bpharmacy: Pill,
  // Legacy stream ids/names
  bsc: FlaskConical,
  bcom: Banknote,
};

// Accepts a catalog id ('bsc'), a stored stream name ('B.Sc'), or a full
// course name ('B.Sc Physical Science'). Exact match first, then the
// longest known prefix, so course names never fall back to the cap.
const normalizeKey = (key) => String(key || '').toLowerCase().replace(/[^a-z0-9]/g, '');

export const getStreamIcon = (key) => {
  const normalized = normalizeKey(key);
  if (STREAM_ICONS[normalized]) return STREAM_ICONS[normalized];
  const prefix = Object.keys(STREAM_ICONS)
    .filter((known) => normalized.startsWith(known))
    .sort((a, b) => b.length - a.length)[0];
  return prefix ? STREAM_ICONS[prefix] : GraduationCap;
};
