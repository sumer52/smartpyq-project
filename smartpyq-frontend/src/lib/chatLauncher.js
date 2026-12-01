// One source of truth for "is the assistant open", shared by ChatWidget (which
// renders the panel) and the phone tab bar (which hosts the launcher inside its
// reserved bar instead of floating a button over page content).
//
// A module-level store keeps the two in sync without threading a provider
// through the whole tree, and it survives route changes because neither
// component owns the state.

import { useEffect, useState } from 'react';

let open = false;
const listeners = new Set();

const emit = () => {
  for (const listener of listeners) listener(open);
};

export const getChatOpen = () => open;

export const setChatOpen = (next) => {
  const value = Boolean(next);
  if (value === open) return;
  open = value;
  emit();
};

export const toggleChat = () => setChatOpen(!open);

/** Ask for the panel to open/close from anywhere (tab bar, header, tests). */
export const requestChatToggle = toggleChat;

export const subscribeChatOpen = (listener) => {
  listeners.add(listener);
  return () => listeners.delete(listener);
};

export const useChatOpen = () => {
  const [isOpen, setIsOpen] = useState(getChatOpen);
  useEffect(() => subscribeChatOpen(setIsOpen), []);
  return isOpen;
};
