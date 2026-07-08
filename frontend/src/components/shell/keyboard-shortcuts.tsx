"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
} from "react";
import { useRouter } from "next/navigation";
import { useCommandPalette } from "./command-palette";
import { ShortcutsSheet } from "./shortcuts-sheet";

type ShortcutsContextValue = {
  openHelp: () => void;
  toggleHelp: () => void;
};

const ShortcutsContext = createContext<ShortcutsContextValue>({
  openHelp: () => {},
  toggleHelp: () => {},
});

export function useShortcutsHelp() {
  return useContext(ShortcutsContext);
}

type GoKey = "d" | "c" | "p" | "s" | "a";

const GO_ROUTES: Record<GoKey, string> = {
  d: "/",
  c: "/contacts",
  p: "/deals",
  s: "/strategist",
  a: "/approvals",
};

/** Global keyboard shortcuts — ⌘K palette, ⌘/ help, g+key navigation, ⌘⇧N create. */
export function KeyboardShortcutsProvider({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const { setOpen: setPaletteOpen } = useCommandPalette();
  const [helpOpen, setHelpOpen] = useState(false);
  const goPending = useRef(false);
  const goTimer = useRef<ReturnType<typeof setTimeout>>();

  const openHelp = useCallback(() => setHelpOpen(true), []);
  const toggleHelp = useCallback(() => setHelpOpen((o) => !o), []);

  const emitQuickCreate = useCallback(() => {
    window.dispatchEvent(new CustomEvent("novaro:quick-create"));
  }, []);

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      const mod = e.metaKey || e.ctrlKey;
      const target = e.target as HTMLElement | null;
      const typing =
        target?.tagName === "INPUT" ||
        target?.tagName === "TEXTAREA" ||
        target?.tagName === "SELECT" ||
        target?.isContentEditable;

      if (mod && e.key === "/") {
        e.preventDefault();
        toggleHelp();
        return;
      }

      if (mod && e.shiftKey && e.key.toLowerCase() === "n") {
        e.preventDefault();
        emitQuickCreate();
        return;
      }

      if (typing && !mod) return;

      if (e.key === "?" && !mod && !e.shiftKey) {
        e.preventDefault();
        openHelp();
        return;
      }

      if (goPending.current && !mod) {
        const k = e.key.toLowerCase() as GoKey;
        if (GO_ROUTES[k]) {
          e.preventDefault();
          router.push(GO_ROUTES[k]);
        }
        goPending.current = false;
        if (goTimer.current) clearTimeout(goTimer.current);
        return;
      }

      if (!mod && e.key === "g") {
        goPending.current = true;
        if (goTimer.current) clearTimeout(goTimer.current);
        goTimer.current = setTimeout(() => {
          goPending.current = false;
        }, 1200);
      }
    }

    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("keydown", onKey);
      if (goTimer.current) clearTimeout(goTimer.current);
    };
  }, [router, emitQuickCreate, toggleHelp, openHelp]);

  return (
    <ShortcutsContext.Provider value={{ openHelp, toggleHelp }}>
      {children}
      <ShortcutsSheet
        open={helpOpen}
        onClose={() => setHelpOpen(false)}
        onOpenPalette={() => {
          setHelpOpen(false);
          setPaletteOpen(true);
        }}
      />
    </ShortcutsContext.Provider>
  );
}
