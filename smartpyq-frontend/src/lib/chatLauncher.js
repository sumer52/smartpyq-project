// One source of truth for "is the assistant open", shared by ChatWidget (which
// renders the panel) and the phone tab bar (which hosts the launcher inside its
// reserved bar instead of floating a button over page content).
//
// The store lives on window so every bundle copy agrees, and it survives route
// changes because neither component owns the state.

import { useEffect, useState } from 'react';

const STORE_KEY = '__smartpyqChatStore';

const getStore = () => {
  if (!window[STORE_KEY]) {
    window[STORE_KEY] = { open: false, listeners: new Set() };
  }
  return window[STORE_KEY];
};

const emit = () => {
  const store = getStore();
  for (const listener of store.listeners) listener(store.open);
};

export const getChatOpen = () => getStore().open;

export const setChatOpen = (next) => {
  const store = getStore();
  const value = Boolean(next);
  if (value === store.open) return;
  store.open = value;
  emit();
};

export const toggleChat = () => setChatOpen(!getChatOpen());

/** Ask for the panel to open/close from anywhere (tab bar, header, tests). */
export const requestChatToggle = toggleChat;

export const subscribeChatOpen = (listener) => {
  const store = getStore();
  store.listeners.add(listener);
  // Sync a late subscriber with the current state.
  listener(store.open);
  return () => store.listeners.delete(listener);
};

export const useChatOpen = () => {
  const [isOpen, setIsOpen] = useState(getChatOpen);
  useEffect(() => subscribeChatOpen(setIsOpen), []);
  return isOpen;
};
