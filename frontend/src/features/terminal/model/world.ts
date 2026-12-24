/**
 * The simulated market terminal's world: crude and product prices, a futures
 * curve driven by inventories, freight rates, tankers on shipping lanes,
 * chokepoint congestion, scheduled market events, headlines and a desk chat.
 *
 * Everything is generated from one seed by a small PRNG whose state lives in
 * the world, so the same seed and the same number of steps give the same world
 * on every machine. Nothing here is market data: the instruments, vessels,
 * events and people are fictional (labs PRD §12.3, research integrity).
 */
import {
  CHOKEPOINTS,
  LANES,
  chokepointMark,
  cumulative,
  pointAt,
  type Lane,
  type LonLat,
} from "./geo";

export const LABEL =
  "Simulated terminal: every price, vessel, headline and chat message is generated from the seed. It is not market data and not investment advice.";

/** Simulated minutes per step. */
export const STEP_MINUTES = 15;
const DT = STEP_MINUTES / 1440; // in days
const HISTORY = 288; // three simulated days of steps
export const SPEEDS = [1, 4, 16, 64];

export type Group = "energy" | "freight" | "macro";

export type Instrument = {
  symbol: string;
  name: string;
  unit: string;
  group: Group;
  decimals: number;
  last: number;
  open: number;
  history: number[];
};

export type VesselKind =
  "VLCC" | "Suezmax" | "Aframax" | "MR tanker" | "LNG carrier";
export type VesselStatus = "underway" | "queued" | "loading" | "discharging";

export type Vessel = {
  id: string;
  name: string;
  kind: VesselKind;
  lane: string;
  distance: number; // nautical miles from the lane's start
  laden: boolean;
  heading: 1 | -1; // +1 toward the lane's end
  speed: number; // knots
  status: VesselStatus;
  until: number; // minute a port call ends
  queuedAt: string | null; // chokepoint id while queued
  passed: string[]; // chokepoints cleared on this voyage
};

export type Disruption = {
  chokepoint: string;
  severity: number;
  until: number;
};

export type Headline = {
  t: number;
  text: string;
  tone: "up" | "down" | "neutral";
  tags: string[];
};

export type ChatKind = "desk" | "you" | "system";
export type ChatMessage = {
  t: number;
  from: string;
  text: string;
  kind: ChatKind;
};

export type World = {
  seed: number;
  rng: number;
  minute: number;
  steps: number;
  speed: number;
  paused: boolean;
  inventory: number; // million barrels
  supplyShock: number; // million barrels a day, decaying
  crack: { gasoline: number; diesel: number };
  spread: number; // North Sea premium over light sweet, as a fraction
  storm: number; // minute a Gulf storm ends (0: none)
  diversion: number; // minute a Suez diversion advisory ends (0: none)
  instruments: Record<string, Instrument>;
  vessels: Vessel[];
  disruptions: Disruption[];
  nextEvent: number;
  nextChatter: number;
  headlines: Headline[];
  chat: ChatMessage[];
};

const INVENTORY_NORM = 430;
const MAX_HEADLINES = 60;
const MAX_CHAT = 120;

export const FREIGHT: Record<string, string> = {
  td3: "TD3",
  suezmax: "SUEZMAX",
  aframax: "AFRAMAX",
  mr: "MR",
  lng: "LNG",
};

const SPEC: Omit<Instrument, "last" | "open" | "history">[] = [
  {
    symbol: "CRUDE",
    name: "Light sweet crude",
    unit: "USD/bbl",
    group: "energy",
    decimals: 2,
  },
  {
    symbol: "NSEA",
    name: "North Sea crude",
    unit: "USD/bbl",
    group: "energy",
    decimals: 2,
  },
  {
    symbol: "GASOL",
    name: "Gasoline",
    unit: "USD/gal",
    group: "energy",
    decimals: 3,
  },
  {
    symbol: "DIESEL",
    name: "Diesel",
    unit: "USD/gal",
    group: "energy",
    decimals: 3,
  },
  {
    symbol: "NATGAS",
    name: "Natural gas",
    unit: "USD/MMBtu",
    group: "energy",
    decimals: 3,
  },
  {
    symbol: "TD3",
    name: "VLCC Gulf to North Asia",
    unit: "USD k/day",
    group: "freight",
    decimals: 1,
  },
  {
    symbol: "SUEZMAX",
    name: "Suezmax to Europe",
    unit: "USD k/day",
    group: "freight",
    decimals: 1,
  },
  {
    symbol: "AFRAMAX",
    name: "Aframax Baltic and Med",
    unit: "USD k/day",
    group: "freight",
    decimals: 1,
  },
  {
    symbol: "MR",
    name: "MR products, US Gulf to Europe",
    unit: "USD k/day",
    group: "freight",
    decimals: 1,
  },
  {
    symbol: "LNG",
    name: "LNG carrier spot",
    unit: "USD k/day",
    group: "freight",
    decimals: 1,
  },
  {
    symbol: "USDIDR",
    name: "US dollar in rupiah",
    unit: "IDR",
    group: "macro",
    decimals: 0,
  },
  {
    symbol: "UST10",
    name: "10-year yield",
    unit: "%",
    group: "macro",
    decimals: 2,
  },
];

const START: Record<string, number> = {
  CRUDE: 78,
  NSEA: 81.2,
  GASOL: 2.42,
  DIESEL: 2.6,
  NATGAS: 3.1,
  TD3: 45,
  SUEZMAX: 38,
  AFRAMAX: 33,
  MR: 22,
  LNG: 60,
  USDIDR: 16200,
  UST10: 4.2,
};

const BASE_FREIGHT: Record<string, number> = {
  TD3: 45,
  SUEZMAX: 38,
  AFRAMAX: 33,
  MR: 22,
  LNG: 60,
};

// How much a disruption at each chokepoint tightens crude.
const CRUDE_WEIGHT: Record<string, number> = {
  hormuz: 1,
  bab: 0.5,
  suez: 0.4,
  malacca: 0.4,
  bosphorus: 0.3,
  danish: 0.2,
  gibraltar: 0.1,
  cape: 0.1,
  florida: 0.15,
};

const lanes = new Map(LANES.map((lane) => [lane.id, lane]));
const marks = new Map(LANES.map((lane) => [lane.id, cumulative(lane.points)]));
const chokepoints = new Map(CHOKEPOINTS.map((c) => [c.id, c]));
const chokeMarks = new Map(
  LANES.map((lane) => [
    lane.id,
    lane.through.map((id) => ({
      id,
      at: chokepointMark(lane, marks.get(lane.id)!, chokepoints.get(id)!),
    })),
  ]),
);

export function laneLength(id: string): number {
  const m = marks.get(id)!;
  return m[m.length - 1];
}

// ---------------------------------------------------------------- randomness

/** mulberry32, with its state in the world. */
export function random(world: World): number {
  world.rng = (world.rng + 0x6d2b79f5) >>> 0;
  let t = world.rng;
  t = Math.imul(t ^ (t >>> 15), t | 1);
  t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
}

function gauss(world: World): number {
  const u = 1 - random(world);
  const v = random(world);
  return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v);
}

const between = (world: World, low: number, high: number) =>
  low + (high - low) * random(world);

function pick<T>(world: World, items: T[]): T {
  return items[Math.floor(random(world) * items.length) % items.length];
}

// ---------------------------------------------------------------- creation

const FIRST = [
  "Cedar",
  "Nusantara",
  "Coral",
  "Monsoon",
  "Harbour",
  "Lumen",
  "Borealis",
  "Teak",
  "Atlas",
  "Kestrel",
  "Selat",
  "Orchid",
];
const SECOND = [
  "Spirit",
  "Star",
  "Venture",
  "Pioneer",
  "Dawn",
  "Grace",
  "Horizon",
  "Trader",
  "Glory",
  "Wind",
  "Crest",
  "Voyager",
];

const FLEET: {
  lane: string;
  kind: VesselKind;
  count: number;
  speed: number;
}[] = [
  { lane: "meg-asia", kind: "VLCC", count: 8, speed: 12.5 },
  { lane: "meg-europe-suez", kind: "Suezmax", count: 6, speed: 13 },
  { lane: "meg-europe-cape", kind: "Suezmax", count: 2, speed: 13 },
  { lane: "waf-europe", kind: "Suezmax", count: 5, speed: 13 },
  { lane: "usg-europe", kind: "MR tanker", count: 5, speed: 13.5 },
  { lane: "baltic-europe", kind: "Aframax", count: 4, speed: 13 },
  { lane: "blacksea-med", kind: "Aframax", count: 3, speed: 13 },
  { lane: "aus-japan", kind: "LNG carrier", count: 4, speed: 17 },
];

export function createWorld(seed: number): World {
  const world: World = {
    seed,
    rng: seed >>> 0,
    minute: 6 * 60,
    steps: 0,
    speed: 4,
    paused: false,
    inventory: INVENTORY_NORM,
    supplyShock: 0,
    crack: { gasoline: 1.3, diesel: 1.4 },
    spread: 0.04,
    storm: 0,
    diversion: 0,
    instruments: {},
    vessels: [],
    disruptions: [],
    nextEvent: 0,
    nextChatter: 0,
    headlines: [],
    chat: [],
  };
  for (const spec of SPEC) {
    const last = START[spec.symbol];
    world.instruments[spec.symbol] = {
      ...spec,
      last,
      open: last,
      history: [last],
    };
  }
  const names = new Set<string>();
  for (const group of FLEET) {
    for (let i = 0; i < group.count; i += 1) {
      let name = `${pick(world, FIRST)} ${pick(world, SECOND)}`;
      for (let n = 2; names.has(name); n += 1)
        name = `${name.split(" ").slice(0, 2).join(" ")} ${n}`;
      names.add(name);
      const laden = random(world) < 0.55;
      world.vessels.push({
        id: `v${world.vessels.length + 1}`,
        name,
        kind: group.kind,
        lane: group.lane,
        distance: between(world, 0.05, 0.95) * laneLength(group.lane),
        laden,
        heading: laden ? 1 : -1,
        speed: group.speed + between(world, -0.8, 0.8),
        status: "underway",
        until: 0,
        queuedAt: null,
        passed: [],
      });
    }
  }
  world.nextEvent = world.minute + Math.round(between(world, 2, 6) * 60);
  world.nextChatter = world.minute + 90;
  post(
    world,
    "system",
    "Desk bot",
    "Simulated session opened. Type /help for commands.",
  );
  return world;
}

// ---------------------------------------------------------------- reading

export const instrument = (world: World, symbol: string) =>
  world.instruments[symbol];

export function change(i: Instrument): { abs: number; pct: number } {
  return {
    abs: i.last - i.open,
    pct: i.open ? ((i.last - i.open) / i.open) * 100 : 0,
  };
}

export function format(i: Instrument, value = i.last): string {
  return value.toLocaleString("en-US", {
    minimumFractionDigits: i.decimals,
    maximumFractionDigits: i.decimals,
  });
}

export function clock(minute: number): string {
  const day = Math.floor(minute / 1440) + 1;
  const hh = Math.floor((minute % 1440) / 60);
  const mm = minute % 60;
  return `Day ${day} ${String(hh).padStart(2, "0")}:${String(mm).padStart(2, "0")}`;
}

export function severityAt(world: World, chokepoint: string): number {
  return world.disruptions
    .filter((d) => d.chokepoint === chokepoint)
    .reduce((s, d) => Math.max(s, d.severity), 0);
}

export function queueAt(world: World, chokepoint: string): number {
  return world.vessels.filter((v) => v.queuedAt === chokepoint).length;
}

/** How tight crude is: low inventories and disrupted chokepoints raise it. */
export function tightness(world: World): number {
  const stocks = (INVENTORY_NORM - world.inventory) / 40;
  const disruption = CHOKEPOINTS.reduce(
    (s, c) => s + severityAt(world, c.id) * CRUDE_WEIGHT[c.id],
    0,
  );
  return stocks + 0.6 * disruption;
}

/** The crude futures curve: F(T) = S exp((r + u - y) T), with a convenience
 * yield y that rises as inventories fall, so a tight market is backwardated. */
export function curve(world: World): { month: number; price: number }[] {
  const spot = world.instruments.CRUDE.last;
  const r = world.instruments.UST10.last / 100;
  const storage = 0.06;
  const convenience = 0.1 + 0.35 * ((INVENTORY_NORM - world.inventory) / 40);
  return Array.from({ length: 12 }, (_, k) => {
    const years = (k + 1) / 12;
    return {
      month: k + 1,
      price: spot * Math.exp((r + storage - convenience) * years),
    };
  });
}

export function position(vessel: Vessel): LonLat {
  const lane = lanes.get(vessel.lane)!;
  return pointAt(lane.points, marks.get(vessel.lane)!, vessel.distance);
}

export const laneOf = (id: string): Lane => lanes.get(id)!;

// ---------------------------------------------------------------- stepping

function move(world: World, symbol: string, logReturn: number) {
  const i = world.instruments[symbol];
  i.last = i.last * Math.exp(logReturn);
}

function revert(
  world: World,
  symbol: string,
  fair: number,
  kappa: number,
  sigma: number,
) {
  const i = world.instruments[symbol];
  const x = Math.log(i.last);
  const next =
    x +
    kappa * (Math.log(fair) - x) * DT +
    sigma * Math.sqrt(DT) * gauss(world);
  i.last = Math.exp(next);
}

function vesselsOn(world: World, route: string) {
  return world.vessels.filter((v) => laneOf(v.lane).route === route);
}

function prices(world: World) {
  world.supplyShock *= Math.exp(-DT / 5);
  world.inventory += (world.supplyShock + 0.6 * gauss(world)) * DT;
  world.inventory += (INVENTORY_NORM - world.inventory) * 0.02 * DT;
  const tight = tightness(world);
  revert(world, "CRUDE", 75 * Math.exp(0.12 * tight), 2, 0.025);
  const crude = world.instruments.CRUDE.last;
  const suezStress =
    severityAt(world, "suez") +
    severityAt(world, "bab") +
    (world.diversion ? 0.5 : 0);
  world.spread +=
    (0.04 + 0.02 * suezStress - world.spread) * 1.5 * DT +
    0.004 * Math.sqrt(DT) * gauss(world);
  world.instruments.NSEA.last = crude * (1 + world.spread);
  for (const [key, mean] of [
    ["gasoline", 1.3],
    ["diesel", 1.4],
  ] as const) {
    world.crack[key] +=
      (mean - world.crack[key]) * 0.8 * DT +
      0.02 * Math.sqrt(DT) * gauss(world);
  }
  world.instruments.GASOL.last = (crude / 42) * world.crack.gasoline;
  world.instruments.DIESEL.last = (crude / 42) * world.crack.diesel;
  revert(world, "NATGAS", world.storm ? 3.6 : 3.0, 1.2, 0.045);
  for (const lane of new Set(LANES.map((l) => l.route))) {
    const symbol = FREIGHT[lane];
    const fleet = vesselsOn(world, lane);
    const queued =
      fleet.filter((v) => v.status === "queued").length /
      Math.max(1, fleet.length);
    const through = LANES.filter((l) => l.route === lane).flatMap(
      (l) => l.through,
    );
    const stress = through.reduce(
      (s, id) => Math.max(s, severityAt(world, id)),
      0,
    );
    const detour = lane === "suezmax" && world.diversion ? 0.45 : 0;
    const storm = lane === "mr" && world.storm ? 0.15 : 0;
    const fair =
      BASE_FREIGHT[symbol] * (1 + 0.9 * queued + 0.6 * stress + detour + storm);
    revert(world, symbol, fair, 1, 0.03);
  }
  const crudeMove = Math.log(crude / START.CRUDE);
  revert(world, "USDIDR", 16200 * Math.exp(0.02 * crudeMove), 0.8, 0.003);
  const y = world.instruments.UST10;
  y.last += (4.2 - y.last) * 0.3 * DT + 0.05 * Math.sqrt(DT) * gauss(world);
}

function nextChokepoint(vessel: Vessel): { id: string; at: number } | null {
  const ahead = chokeMarks
    .get(vessel.lane)!
    .filter((c) => !vessel.passed.includes(c.id))
    .filter((c) =>
      vessel.heading === 1 ? c.at >= vessel.distance : c.at <= vessel.distance,
    )
    .sort((a, b) => vessel.heading * (a.at - b.at));
  return ahead[0] ?? null;
}

function sail(world: World, vessel: Vessel) {
  const length = laneLength(vessel.lane);
  if (vessel.status === "loading" || vessel.status === "discharging") {
    if (world.minute < vessel.until) return;
    vessel.laden = vessel.status === "loading";
    vessel.heading = vessel.laden ? 1 : -1;
    vessel.status = "underway";
    vessel.passed = [];
    // A diversion advisory sends newly loaded Suez-route cargoes round the Cape;
    // once it ends, most return to the Suez route.
    if (vessel.laden && vessel.lane === "meg-europe-suez" && world.diversion)
      vessel.lane = "meg-europe-cape";
    else if (
      vessel.laden &&
      vessel.lane === "meg-europe-cape" &&
      !world.diversion &&
      random(world) < 0.7
    )
      vessel.lane = "meg-europe-suez";
    return;
  }
  if (vessel.status === "queued") {
    // The expected wait is about 4 + 60 s^2 hours at severity s (s = 0 lifts it).
    const severity = severityAt(world, vessel.queuedAt!);
    const release =
      severity > 0 ? STEP_MINUTES / (60 * (4 + 60 * severity ** 2)) : 1;
    if (random(world) < release) {
      vessel.passed.push(vessel.queuedAt!);
      vessel.queuedAt = null;
      vessel.status = "underway";
    }
    return;
  }
  const slow = vessel.lane === "usg-europe" && world.storm ? 0.5 : 1;
  const step = vessel.speed * slow * (STEP_MINUTES / 60);
  const next = nextChokepoint(vessel);
  if (next && Math.abs(next.at - vessel.distance) <= step) {
    const severity = severityAt(world, next.id);
    vessel.distance = next.at;
    if (severity > 0 && random(world) < severity) {
      vessel.status = "queued";
      vessel.queuedAt = next.id;
    } else vessel.passed.push(next.id);
    return;
  }
  vessel.distance += vessel.heading * step;
  if (vessel.heading === 1 && vessel.distance >= length) {
    vessel.distance = length;
    vessel.status = "discharging";
    vessel.until = world.minute + Math.round(between(world, 18, 30) * 60);
  } else if (vessel.heading === -1 && vessel.distance <= 0) {
    vessel.distance = 0;
    vessel.status = "loading";
    vessel.until = world.minute + Math.round(between(world, 20, 36) * 60);
  }
}

// ---------------------------------------------------------------- events

const pct = (x: number) => `${x >= 0 ? "+" : ""}${x.toFixed(2)}%`;

function headline(
  world: World,
  text: string,
  tone: Headline["tone"],
  tags: string[],
) {
  world.headlines.unshift({
    t: world.minute,
    text: `${text} (simulated)`,
    tone,
    tags,
  });
  world.headlines.length = Math.min(world.headlines.length, MAX_HEADLINES);
}

function post(world: World, kind: ChatKind, from: string, text: string) {
  world.chat.push({ t: world.minute, from, text, kind });
  if (world.chat.length > MAX_CHAT)
    world.chat.splice(0, world.chat.length - MAX_CHAT);
}

const quote = (world: World, symbol: string) => {
  const i = world.instruments[symbol];
  return `${symbol} ${format(i)} (${pct(change(i).pct)})`;
};

type Event = { weight: number; run: (world: World) => void };

const EVENTS: Event[] = [
  {
    weight: 3,
    run(world) {
      const id = pick(world, [
        "hormuz",
        "bab",
        "suez",
        "malacca",
        "bosphorus",
        "danish",
        "florida",
        "hormuz",
        "malacca",
      ]);
      const c = chokepoints.get(id)!;
      const severity = between(world, 0.3, 0.9);
      world.disruptions.push({
        chokepoint: id,
        severity,
        until: world.minute + Math.round(between(world, 12, 48) * 60),
      });
      move(world, "CRUDE", severity * CRUDE_WEIGHT[id] * 0.02);
      const words =
        severity > 0.7
          ? "long delays"
          : severity > 0.5
            ? "delays"
            : "slower transits";
      headline(world, `${c.name}: ${words} as tanker traffic backs up`, "up", [
        "shipping",
        id,
      ]);
      post(
        world,
        "desk",
        "Budi · freight",
        `${c.name} queue building. Owners asking more on every route through it.`,
      );
      post(
        world,
        "desk",
        "Ana · crude",
        `${quote(world, "CRUDE")}. Prompt spreads firming on the delay talk.`,
      );
    },
  },
  {
    weight: 3,
    run(world) {
      const size = between(world, 2, 8);
      const build = random(world) < 0.5;
      world.inventory += build ? size : -size;
      move(world, "CRUDE", (build ? -1 : 1) * size * 0.0025);
      headline(
        world,
        `Weekly stocks report: crude inventories ${build ? "rise" : "fall"} ${size.toFixed(1)} million barrels`,
        build ? "down" : "up",
        ["inventory"],
      );
      post(
        world,
        "desk",
        "Ana · crude",
        `${build ? "Build" : "Draw"} of ${size.toFixed(1)} mb. ${quote(world, "CRUDE")}. Curve ${curveShape(world)}.`,
      );
    },
  },
  {
    weight: 2,
    run(world) {
      const hit = between(world, 0.06, 0.12);
      const product = random(world) < 0.5 ? "gasoline" : "diesel";
      world.crack[product] *= 1 + hit;
      headline(
        world,
        `Refinery outage cuts runs at a coastal plant; ${product} cracks jump`,
        "up",
        ["refining"],
      );
      post(
        world,
        "desk",
        "Ana · crude",
        `${quote(world, product === "gasoline" ? "GASOL" : "DIESEL")}. Cracks doing the work, not crude.`,
      );
      post(
        world,
        "desk",
        "Chen · risk",
        "Product books: check the crack exposure against limits before the close.",
      );
    },
  },
  {
    weight: 2,
    run(world) {
      const cut = random(world) < 0.5;
      const size = between(world, 0.3, 1.2);
      world.supplyShock += cut ? -size : size;
      move(world, "CRUDE", (cut ? 1 : -1) * size * 0.02);
      headline(
        world,
        `Producer group signals an output ${cut ? "cut" : "increase"} of ${size.toFixed(1)} million barrels a day`,
        cut ? "up" : "down",
        ["supply"],
      );
      post(
        world,
        "desk",
        "Dewi · macro",
        `Supply headline. ${quote(world, "CRUDE")}; ${quote(world, "USDIDR")}.`,
      );
    },
  },
  {
    weight: 1,
    run(world) {
      world.storm = world.minute + Math.round(between(world, 24, 36) * 60);
      move(world, "NATGAS", between(world, 0.04, 0.1));
      headline(
        world,
        "Storm in the Gulf of Mexico slows tanker traffic and gas output",
        "up",
        ["weather", "florida"],
      );
      post(
        world,
        "desk",
        "Budi · freight",
        "US Gulf loadings slipping. MR rates bid.",
      );
      post(
        world,
        "desk",
        "Ana · crude",
        `${quote(world, "NATGAS")}. Gas reacting more than crude.`,
      );
    },
  },
  {
    weight: 1,
    run(world) {
      world.diversion = world.minute + Math.round(between(world, 72, 120) * 60);
      world.disruptions.push({
        chokepoint: "bab",
        severity: 0.5,
        until: world.diversion,
      });
      move(world, "SUEZMAX", between(world, 0.1, 0.2));
      headline(
        world,
        "Carriers route new tanker cargoes around the Cape after a security advisory",
        "up",
        ["shipping", "bab", "cape"],
      );
      post(
        world,
        "desk",
        "Budi · freight",
        `Longer voyages, fewer ships free: ${quote(world, "SUEZMAX")}.`,
      );
      post(
        world,
        "desk",
        "Chen · risk",
        "Delivery dates move out by about two weeks on Cape voyages. Update the cargo schedule.",
      );
    },
  },
];

const CHATTER: [string, (w: World) => string][] = [
  [
    "Ana · crude",
    (w) =>
      `Quiet tape. ${quote(w, "CRUDE")}, North Sea premium ${(w.spread * 100).toFixed(1)}%.`,
  ],
  [
    "Budi · freight",
    (w) =>
      `${quote(w, "TD3")}. ${w.vessels.filter((v) => v.status === "queued").length} ships waiting at chokepoints.`,
  ],
  ["Dewi · macro", (w) => `${quote(w, "UST10")}; ${quote(w, "USDIDR")}.`],
  [
    "Chen · risk",
    () =>
      "Reminder: everything on this screen is simulated. Size nothing from it.",
  ],
  [
    "Ana · crude",
    (w) =>
      `Curve ${curveShape(w)}; M1 to M12 ${(curve(w)[11].price - curve(w)[0].price).toFixed(2)}.`,
  ],
];

export function curveShape(world: World): string {
  const c = curve(world);
  const slope = c[11].price - c[0].price;
  if (slope > 0.3) return "in contango";
  if (slope < -0.3) return "backwardated";
  return "flat";
}

function events(world: World) {
  world.disruptions = world.disruptions.filter((d) => d.until > world.minute);
  if (world.storm && world.storm <= world.minute) world.storm = 0;
  if (world.diversion && world.diversion <= world.minute) {
    world.diversion = 0;
    headline(
      world,
      "Security advisory lifted; carriers return to the Suez route",
      "down",
      ["shipping"],
    );
  }
  if (world.minute >= world.nextEvent) {
    const total = EVENTS.reduce((s, e) => s + e.weight, 0);
    let draw = random(world) * total;
    const event = EVENTS.find((e) => (draw -= e.weight) < 0) ?? EVENTS[0];
    event.run(world);
    world.nextEvent = world.minute + Math.round(between(world, 6, 18) * 60);
  }
  if (world.minute >= world.nextChatter) {
    const [from, say] = pick(world, CHATTER);
    post(world, "desk", from, say(world));
    world.nextChatter = world.minute + Math.round(between(world, 2, 5) * 60);
  }
}

/** One step of STEP_MINUTES simulated minutes. */
export function step(world: World): World {
  world.minute += STEP_MINUTES;
  world.steps += 1;
  if (world.minute % 1440 === 0)
    for (const i of Object.values(world.instruments)) i.open = i.last;
  events(world);
  prices(world);
  for (const vessel of world.vessels) sail(world, vessel);
  for (const i of Object.values(world.instruments)) {
    i.history.push(i.last);
    if (i.history.length > HISTORY) i.history.shift();
  }
  return world;
}

// ---------------------------------------------------------------- the chat

export const HELP = [
  "/quote SYMBOL: a price, e.g. /quote CRUDE",
  "/curve: the crude futures curve",
  "/choke ID: a chokepoint, e.g. /choke hormuz",
  "/lane ID: vessels on a lane, e.g. /lane meg-asia",
  "/speed N: steps per second (1, 4, 16, 64); /pause; /resume",
  "/clear: clear the chat",
];

/** Handle what the user typed in the chat; mutates the world. */
export function say(world: World, text: string): void {
  const line = text.trim();
  if (!line) return;
  post(world, "you", "You", line);
  if (!line.startsWith("/")) return reply(world, line.toLowerCase());
  const [command, ...args] = line.slice(1).split(/\s+/);
  const arg = (args[0] ?? "").toLowerCase();
  switch (command.toLowerCase()) {
    case "help":
      return HELP.forEach((h) => post(world, "system", "Desk bot", h));
    case "quote": {
      const i = world.instruments[arg.toUpperCase()];
      return post(
        world,
        "system",
        "Desk bot",
        i
          ? `${quote(world, i.symbol)} ${i.unit}, ${i.name}`
          : `No symbol ${arg.toUpperCase() || "given"}. Symbols: ${Object.keys(world.instruments).join(", ")}.`,
      );
    }
    case "curve": {
      const c = curve(world);
      return post(
        world,
        "system",
        "Desk bot",
        `Crude curve ${curveShape(world)}: M1 ${c[0].price.toFixed(2)}, M6 ${c[5].price.toFixed(2)}, M12 ${c[11].price.toFixed(2)}.`,
      );
    }
    case "choke": {
      const c = chokepoints.get(arg);
      return post(
        world,
        "system",
        "Desk bot",
        c
          ? `${c.name}: ${queueAt(world, c.id)} queued, severity ${(severityAt(world, c.id) * 100).toFixed(0)}%.`
          : `Chokepoints: ${CHOKEPOINTS.map((x) => x.id).join(", ")}.`,
      );
    }
    case "lane": {
      const lane = lanes.get(arg);
      if (!lane)
        return post(
          world,
          "system",
          "Desk bot",
          `Lanes: ${LANES.map((l) => l.id).join(", ")}.`,
        );
      const fleet = world.vessels.filter((v) => v.lane === lane.id);
      const laden = fleet.filter((v) => v.laden).length;
      return post(
        world,
        "system",
        "Desk bot",
        `${lane.name}: ${fleet.length} vessels, ${laden} laden, ${fleet.filter((v) => v.status === "queued").length} queued. Freight ${quote(world, FREIGHT[lane.route])}.`,
      );
    }
    case "speed": {
      const n = Number(arg);
      if (!SPEEDS.includes(n))
        return post(
          world,
          "system",
          "Desk bot",
          `Speeds: ${SPEEDS.join(", ")} steps per second.`,
        );
      world.speed = n;
      return post(
        world,
        "system",
        "Desk bot",
        `Speed ${n} steps per second (${(n * STEP_MINUTES) / 60} simulated hours a second).`,
      );
    }
    case "pause":
      world.paused = true;
      return post(world, "system", "Desk bot", "Paused.");
    case "resume":
      world.paused = false;
      return post(world, "system", "Desk bot", "Running.");
    case "clear":
      world.chat = [];
      return;
    default:
      return post(
        world,
        "system",
        "Desk bot",
        `Unknown command /${command}. Type /help.`,
      );
  }
}

function reply(world: World, text: string) {
  if (/crude|oil|curve|brent|barrel/.test(text))
    return post(
      world,
      "desk",
      "Ana · crude",
      `${quote(world, "CRUDE")}, curve ${curveShape(world)}. Simulated, so no view from me.`,
    );
  if (/freight|ship|tanker|vessel|lane|route/.test(text))
    return post(
      world,
      "desk",
      "Budi · freight",
      `${quote(world, "TD3")}, ${quote(world, "SUEZMAX")}. ${world.vessels.filter((v) => v.status === "queued").length} ships queued.`,
    );
  if (/risk|var|limit|stress/.test(text))
    return post(
      world,
      "desk",
      "Chen · risk",
      "Run the scenario in the risk lab; this screen is a simulation, not a position.",
    );
  if (/rupiah|idr|fx|yield|rate/.test(text))
    return post(
      world,
      "desk",
      "Dewi · macro",
      `${quote(world, "USDIDR")}; ${quote(world, "UST10")}.`,
    );
}
