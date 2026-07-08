"use client";

import { createContext, useCallback, useContext, useState } from "react";
import { MobileMenu } from "./mobile-menu";

type Ctx = { open: boolean; openMenu: () => void; closeMenu: () => void };

const MobileMenuContext = createContext<Ctx>({
  open: false,
  openMenu: () => {},
  closeMenu: () => {},
});

export function MobileMenuProvider({ children }: { children: React.ReactNode }) {
  const [open, setOpen] = useState(false);
  const openMenu = useCallback(() => setOpen(true), []);
  const closeMenu = useCallback(() => setOpen(false), []);

  return (
    <MobileMenuContext.Provider value={{ open, openMenu, closeMenu }}>
      {children}
      <MobileMenu open={open} onClose={closeMenu} />
    </MobileMenuContext.Provider>
  );
}

export function useMobileMenu() {
  return useContext(MobileMenuContext);
}
