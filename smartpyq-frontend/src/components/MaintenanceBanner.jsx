import React, { useState, useEffect } from "react";
import { Wrench as WrenchIcon, X as XMarkIcon } from 'lucide-react';

const MAINTENANCE_KEY = "smartpyq_maintenance_dismissed";

const MaintenanceBanner = () => {
  const [visible, setVisible] = useState(false);
  const [message, setMessage] = useState("");

  useEffect(() => {
    const isMaintenance = import.meta.env.VITE_MAINTENANCE_MODE === "true";
    const msg = import.meta.env.VITE_MAINTENANCE_MESSAGE || "SmartPYQ is currently undergoing scheduled maintenance. Some features may be temporarily unavailable.";
    if (isMaintenance && !localStorage.getItem(MAINTENANCE_KEY)) {
      setVisible(true);
      setMessage(msg);
    }
  }, []);

  const dismiss = () => {
    setVisible(false);
    try { localStorage.setItem(MAINTENANCE_KEY, "true"); } catch(e) {}
  };

  return (
    <>
      {visible && (
        <div className="bg-amber-500/10 border-b border-amber-500/20 px-4 py-3 relative z-50">
          <div className="max-w-7xl mx-auto flex items-center justify-between">
            <div className="flex items-center gap-3">
              <WrenchIcon className="h-5 w-5 text-amber-400 shrink-0" />
              <p className="text-sm text-amber-200">{message}</p>
            </div>
            <button onClick={dismiss} className="text-amber-400 hover:text-amber-300 p-2 rounded-lg hover:bg-[#FFF6E8] transition-colors" aria-label="Dismiss maintenance notice">
              <XMarkIcon className="h-5 w-5" />
            </button>
          </div>
        </div>
      )}
    </>
  );
};

export default MaintenanceBanner;
