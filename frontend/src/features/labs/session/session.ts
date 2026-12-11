// Lab sessions (PRD §11.3: multi-tab research sessions, keyboard shortcuts).
// Pinned pages and the single-key shortcut setting live in this browser's
// localStorage and are read defensively, like the page layouts.

/** The lab areas, where the pinned-pages strip and the lab shortcuts apply. */
const LAB_PREFIXES = [
  "/data-lab",
  "/risk",
  "/workbench",
  "/simulator/markets",
  "/labs",
  "/research",
  "/models",
];

export function isLabPath(pathname: string): boolean {
  return LAB_PREFIXES.some(
    (prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`),
  );
}

export type Pin = { to: string; label: string };

export const PINS_KEY = "quanta.labPins";
export const MAX_PINS = 8;
const PINS_VERSION = 1;

export function parsePins(raw: string | null): Pin[] {
  if (!raw) return [];
  let value: unknown;
  try {
    value = JSON.parse(raw);
  } catch {
    return [];
  }
  if (
    !value ||
    typeof value !== "object" ||
    (value as { v?: unknown }).v !== PINS_VERSION
  )
    return [];
  const list = (value as { pins?: unknown }).pins;
  if (!Array.isArray(list)) return [];
  const seen = new Set<string>();
  const pins: Pin[] = [];
  for (const item of list) {
    if (!item || typeof item !== "object") continue;
    const { to, label } = item as { to?: unknown; label?: unknown };
    if (typeof to !== "string" || typeof label !== "string") continue;
    // Only in-app paths: a stored link can never point off the site.
    if (!to.startsWith("/") || to.startsWith("//")) continue;
    if (seen.has(to)) continue;
    seen.add(to);
    pins.push({ to, label: label.slice(0, 80) });
    if (pins.length === MAX_PINS) break;
  }
  return pins;
}

/** The pins with `pin` added at the end, or removed when it is already there. */
export function toggled(pins: Pin[], pin: Pin): Pin[] {
  if (pins.some((item) => item.to === pin.to))
    return pins.filter((item) => item.to !== pin.to);
  // At the cap the oldest pin makes room.
  return [...pins, pin].slice(-MAX_PINS);
}

let cache: Pin[] | null = null;
const listeners = new Set<() => void>();

function load(): Pin[] {
  try {
    return parsePins(localStorage.getItem(PINS_KEY));
  } catch {
    return [];
  }
}

export function readPins(): Pin[] {
  if (cache === null) cache = load();
  return cache;
}

export function writePins(pins: Pin[]): void {
  cache = pins;
  try {
    if (pins.length)
      localStorage.setItem(PINS_KEY, JSON.stringify({ v: PINS_VERSION, pins }));
    else localStorage.removeItem(PINS_KEY);
  } catch {
    // Private mode or a full store: the pins last until the page reloads.
  }
  listeners.forEach((listener) => listener());
}

export function subscribePins(listener: () => void): () => void {
  listeners.add(listener);
  const sync = (event: StorageEvent) => {
    if (event.key !== PINS_KEY) return;
    cache = load();
    listener();
  };
  window.addEventListener("storage", sync);
  return () => {
    listeners.delete(listener);
    window.removeEventListener("storage", sync);
  };
}

// Single-key shortcuts can be turned off (WCAG 2.1.4); shortcuts with Ctrl or
// ⌘ always work.
export const SHORTCUTS_KEY = "quanta.labShortcuts";

export function singleKeysOn(): boolean {
  try {
    return localStorage.getItem(SHORTCUTS_KEY) !== "off";
  } catch {
    return true;
  }
}

export function setSingleKeys(on: boolean): void {
  try {
    if (on) localStorage.removeItem(SHORTCUTS_KEY);
    else localStorage.setItem(SHORTCUTS_KEY, "off");
  } catch {
    // Not kept; the choice lasts for this page.
  }
}

export type ShortcutAction = "previous-tab" | "next-tab" | "help";

export type KeyLike = {
  key: string;
  ctrlKey: boolean;
  metaKey: boolean;
  altKey: boolean;
  defaultPrevented: boolean;
  isComposing?: boolean;
};

/** The lab action a key press asks for, or null when it is not a lab shortcut. */
export function shortcutFor(
  event: KeyLike,
  { editing, dialogOpen }: { editing: boolean; dialogOpen: boolean },
): ShortcutAction | null {
  if (event.defaultPrevented || event.isComposing) return null;
  if (event.ctrlKey || event.metaKey || event.altKey) return null;
  if (editing || dialogOpen) return null;
  if (event.key === "[") return "previous-tab";
  if (event.key === "]") return "next-tab";
  if (event.key === "?") return "help";
  return null;
}

/** Whether a key press happens while typing, where single keys must type. */
export function isEditable(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  if (target.isContentEditable) return true;
  const tag = target.tagName;
  if (tag === "TEXTAREA" || tag === "SELECT") return true;
  if (tag !== "INPUT") return false;
  const type = (target as HTMLInputElement).type;
  return !["button", "checkbox", "radio", "range", "reset", "submit"].includes(
    type,
  );
}

/** The tab after (or before) the current one, wrapping, or null when there are none. */
export function neighbour(
  count: number,
  current: number,
  step: 1 | -1,
): number | null {
  if (count < 2) return null;
  if (current < 0) return step === 1 ? 0 : count - 1;
  return (current + step + count) % count;
}
