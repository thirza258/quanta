/**
 * The terminal's schematic geography: ports, chokepoints and shipping lanes as
 * longitude/latitude waypoints, and stylised land masses for the map.
 *
 * The coastlines are deliberately rough: the map is a schematic for a simulated
 * market, not a navigation chart. Lanes are drawn over the land with a wide
 * stroke in the sea colour, so every strait a lane uses reads as open water.
 */

export type LonLat = [number, number];

export type Chokepoint = {
  id: string;
  name: string;
  at: LonLat;
};

export type Lane = {
  id: string;
  name: string;
  /** What usually sails it; decides the vessel classes placed on it. */
  cargo: "crude" | "products" | "lng";
  /** The freight route its rates feed (see world.ts FREIGHT). */
  route: string;
  points: LonLat[];
  /** Chokepoints the lane passes, by id. */
  through: string[];
};

export const CHOKEPOINTS: Chokepoint[] = [
  { id: "hormuz", name: "Strait of Hormuz", at: [56.4, 26.5] },
  { id: "bab", name: "Bab-el-Mandeb", at: [43.4, 12.6] },
  { id: "suez", name: "Suez Canal", at: [32.5, 30.2] },
  { id: "malacca", name: "Strait of Malacca", at: [100.6, 2.8] },
  { id: "gibraltar", name: "Strait of Gibraltar", at: [-5.6, 35.95] },
  { id: "danish", name: "Danish straits", at: [11.2, 56.2] },
  { id: "bosphorus", name: "Bosphorus", at: [29.0, 41.1] },
  { id: "cape", name: "Cape of Good Hope", at: [18.5, -34.6] },
  { id: "florida", name: "Florida Strait", at: [-80.5, 24.3] },
];

const GULF: LonLat = [50.2, 26.7];
const ROTTERDAM: LonLat = [4.0, 51.95];
const NORTH_EUROPE_APPROACH: LonLat[] = [
  [-10.0, 40.0],
  [-9.0, 45.0],
  [-5.5, 48.5],
  [-1.0, 50.2],
  ROTTERDAM,
];

export const LANES: Lane[] = [
  {
    id: "meg-asia",
    name: "Gulf to North Asia",
    cargo: "crude",
    route: "td3",
    through: ["hormuz", "malacca"],
    points: [
      GULF,
      [56.4, 26.5],
      [60.0, 22.0],
      [70.0, 12.0],
      [80.5, 5.5],
      [95.0, 6.0],
      [100.6, 2.8],
      [103.8, 1.2],
      [110.0, 8.0],
      [117.0, 20.0],
      [121.9, 29.9],
    ],
  },
  {
    id: "meg-europe-suez",
    name: "Gulf to Europe via Suez",
    cargo: "crude",
    route: "suezmax",
    through: ["hormuz", "bab", "suez", "gibraltar"],
    points: [
      GULF,
      [56.4, 26.5],
      [58.5, 22.0],
      [52.0, 13.5],
      [43.4, 12.6],
      [38.5, 20.0],
      [34.0, 27.5],
      [32.5, 30.2],
      [30.0, 32.5],
      [20.0, 34.0],
      [10.5, 37.5],
      [-5.6, 35.95],
      ...NORTH_EUROPE_APPROACH,
    ],
  },
  {
    id: "meg-europe-cape",
    name: "Gulf to Europe via the Cape",
    cargo: "crude",
    route: "suezmax",
    through: ["hormuz", "cape"],
    points: [
      GULF,
      [56.4, 26.5],
      [61.0, 15.0],
      [55.0, 0.0],
      [45.0, -15.0],
      [36.0, -30.0],
      [18.5, -34.6],
      [10.0, -20.0],
      [0.0, -2.0],
      [-15.0, 12.0],
      [-19.0, 22.0],
      [-13.0, 34.0],
      ...NORTH_EUROPE_APPROACH,
    ],
  },
  {
    id: "waf-europe",
    name: "West Africa to Europe",
    cargo: "crude",
    route: "suezmax",
    through: [],
    points: [
      [4.5, 3.8],
      [-4.0, 3.5],
      [-15.0, 12.0],
      [-19.0, 22.0],
      [-13.0, 34.0],
      ...NORTH_EUROPE_APPROACH,
    ],
  },
  {
    id: "usg-europe",
    name: "US Gulf to Europe",
    cargo: "products",
    route: "mr",
    through: ["florida"],
    points: [
      [-94.8, 29.3],
      [-88.0, 25.5],
      [-80.5, 24.3],
      [-74.0, 31.0],
      [-50.0, 41.0],
      [-25.0, 46.0],
      [-8.0, 48.5],
      [-1.0, 50.2],
      ROTTERDAM,
    ],
  },
  {
    id: "baltic-europe",
    name: "Baltic to North Sea",
    cargo: "crude",
    route: "aframax",
    through: ["danish"],
    points: [
      [28.7, 60.3],
      [22.0, 58.6],
      [16.5, 55.6],
      [11.2, 56.2],
      [8.0, 55.0],
      [6.0, 53.8],
      ROTTERDAM,
    ],
  },
  {
    id: "blacksea-med",
    name: "Black Sea to the Mediterranean",
    cargo: "crude",
    route: "aframax",
    through: ["bosphorus"],
    points: [
      [37.8, 44.7],
      [33.0, 43.0],
      [29.0, 41.1],
      [26.3, 40.0],
      [25.0, 37.5],
      [20.0, 35.5],
      [15.2, 37.2],
    ],
  },
  {
    id: "aus-japan",
    name: "Australia to Japan (LNG)",
    cargo: "lng",
    route: "lng",
    through: [],
    points: [
      [116.5, -20.3],
      [120.0, -11.0],
      [126.0, 0.0],
      [131.0, 15.0],
      [136.0, 30.0],
      [139.8, 35.0],
    ],
  },
];

/** Stylised land masses; see the module comment. */
export const LAND: LonLat[][] = [
  // North America
  [
    [-166, 68],
    [-140, 70],
    [-110, 72],
    [-85, 70],
    [-80, 62],
    [-62, 58],
    [-55, 50],
    [-66, 44],
    [-71, 41],
    [-76, 35],
    [-80, 31],
    [-81, 25.5],
    [-83, 29],
    [-90, 29.5],
    [-97, 27],
    [-97, 21],
    [-92, 18.5],
    [-87, 21.5],
    [-88, 15.5],
    [-83, 10],
    [-79, 8.5],
    [-82, 8],
    [-86, 12],
    [-92, 14.5],
    [-105, 20],
    [-110, 24],
    [-115, 30],
    [-120, 34],
    [-124, 40],
    [-124.5, 48],
    [-131, 55],
    [-140, 60],
    [-152, 59],
    [-160, 57],
    [-166, 62],
  ],
  // South America
  [
    [-79, 8.5],
    [-72, 12],
    [-62, 11],
    [-52, 5],
    [-44, -2],
    [-35, -6],
    [-38, -13],
    [-41, -22],
    [-48, -27],
    [-53, -34],
    [-58, -38],
    [-65, -42],
    [-68, -50],
    [-70, -55],
    [-74, -50],
    [-73, -40],
    [-71, -30],
    [-70, -18],
    [-76, -14],
    [-81, -6],
    [-80, 0],
    [-77, 4],
  ],
  // Africa
  [
    [-17, 21],
    [-16, 28],
    [-10, 30],
    [-6, 35.6],
    [0, 35.6],
    [10, 37],
    [11, 33.5],
    [20, 31],
    [25, 31.6],
    [32, 31.2],
    [33.6, 28.3],
    [35.5, 24],
    [38.5, 18],
    [43, 12.4],
    [51.2, 11.8],
    [48, 5],
    [41, -2],
    [40, -11],
    [35, -20],
    [33, -26],
    [28, -33],
    [20, -34.9],
    [18, -32],
    [14, -23],
    [12, -13],
    [13, -5],
    [9, -1],
    [9, 4],
    [4, 6],
    [-2, 5],
    [-8, 4.5],
    [-13, 8],
    [-17, 14],
  ],
  // Arabian peninsula and the Levant
  [
    [34.4, 29.5],
    [35, 32.6],
    [35.9, 36.6],
    [43, 37.2],
    [47.8, 31],
    [48.2, 29.8],
    [50, 26.4],
    [51.5, 24.2],
    [55.8, 24.3],
    [56.3, 26.1],
    [59.8, 22.6],
    [57.2, 18.8],
    [52.4, 16],
    [45, 13.1],
    [43.3, 12.9],
    [42.6, 15.5],
    [39.2, 21.4],
    [36.6, 25.8],
    [34.9, 28.1],
  ],
  // Europe and Asia
  [
    [-9.5, 37],
    [-9, 43.2],
    [-1.6, 43.5],
    [-1.3, 46.2],
    [-4.6, 48.3],
    [-1.6, 49.6],
    [2, 51],
    [4.5, 52.6],
    [7.5, 53.6],
    [8.4, 55.6],
    [10.4, 57.6],
    [12.2, 56.1],
    [12.9, 55.4],
    [14.3, 55.6],
    [18, 54.8],
    [21, 55.6],
    [21.2, 57.2],
    [24.2, 57.5],
    [23.6, 59.3],
    [28, 59.6],
    [30.2, 60],
    [26.5, 60.6],
    [22.6, 60.2],
    [21.4, 61.5],
    [25.2, 65],
    [22.4, 65.8],
    [17.6, 62.6],
    [18.8, 59.6],
    [16.6, 57],
    [14.6, 56.2],
    [12.6, 57.2],
    [11.2, 59],
    [8.6, 58.2],
    [5.6, 58.6],
    [5, 61.6],
    [8.6, 63.6],
    [13, 66.4],
    [17, 69],
    [22, 70.4],
    [28.6, 71],
    [41, 68],
    [60, 70],
    [80, 73],
    [104, 77.5],
    [130, 72],
    [160, 70],
    [179, 66],
    [170, 60],
    [162, 57.5],
    [156, 51],
    [141, 46],
    [135, 43.5],
    [129.5, 42.5],
    [129.4, 36.2],
    [126.4, 34.6],
    [126.6, 37.6],
    [122.2, 40.4],
    [121.2, 37.6],
    [119.4, 34.6],
    [122, 31.4],
    [121.6, 28.2],
    [119.4, 25.2],
    [114, 22.2],
    [108.6, 21.6],
    [106.6, 18.6],
    [109.4, 12.2],
    [105.4, 8.8],
    [103, 11.2],
    [100.8, 13.4],
    [99.4, 9.4],
    [100.6, 6.4],
    [103.4, 4.2],
    [104.2, 1.6],
    [101.4, 2.4],
    [98.6, 7.6],
    [98.2, 12.6],
    [97.4, 16.6],
    [94.4, 16.4],
    [91.6, 22.6],
    [88.6, 21.8],
    [86.6, 20.2],
    [80.4, 15.6],
    [80.2, 10.4],
    [77.6, 8.2],
    [76, 11.2],
    [73, 18.6],
    [70.4, 21],
    [68.6, 23.4],
    [66.8, 25.2],
    [61.6, 25.2],
    [57.4, 25.6],
    [54.4, 26.6],
    [51.4, 27.8],
    [50, 30],
    [48.4, 30.4],
    [47.6, 33],
    [44, 37.4],
    [40, 41],
    [36.2, 41.6],
    [31, 41.2],
    [29.6, 40.6],
    [26.6, 40.4],
    [26.4, 38.6],
    [27.4, 37],
    [28.6, 36.6],
    [30.6, 36.4],
    [32.6, 36.2],
    [35.4, 36.6],
    [35.9, 36.6],
    [35, 32.6],
    [34.4, 29.5],
    [32.6, 29.9],
    [32.2, 31.4],
    [30, 31.2],
    [25.4, 40.8],
    [23.6, 38],
    [22.6, 36.4],
    [21.2, 37.8],
    [19.4, 41.8],
    [15.6, 44.6],
    [13.6, 45.6],
    [12.4, 44.2],
    [16, 41.4],
    [18.4, 40],
    [16, 38],
    [15.6, 40],
    [12, 41.8],
    [10.4, 43.6],
    [8.6, 44.4],
    [6.6, 43.2],
    [3.2, 43.2],
    [3.2, 41.8],
    [0.6, 40.6],
    [-0.4, 39.2],
    [0.2, 38.6],
    [-2.2, 36.8],
    [-5.4, 36.1],
  ],
  // Black Sea is drawn as water over the land mass
  // Great Britain
  [
    [-5.6, 50],
    [1.4, 51.2],
    [1.6, 52.8],
    [0, 53.6],
    [-1.6, 55.6],
    [-2, 57.6],
    [-4, 58.6],
    [-5.4, 57.8],
    [-5, 55.4],
    [-3, 54],
    [-4.6, 53.2],
    [-5, 51.6],
  ],
  // Australia
  [
    [114, -22],
    [113.6, -26],
    [115, -34],
    [118, -35],
    [124, -33.6],
    [131, -31.6],
    [135.6, -34.8],
    [138, -35.6],
    [140.6, -38],
    [146, -39],
    [150, -37.4],
    [153.6, -28],
    [153, -25],
    [146, -19],
    [145.2, -15],
    [142.4, -10.8],
    [141.6, -16.6],
    [136.6, -12],
    [132, -11.2],
    [129.6, -15],
    [126.2, -14],
    [122, -18],
    [117.4, -20.6],
  ],
  // Sumatra, Borneo, Japan (rough)
  [
    [95.4, 5.6],
    [98.6, 3.6],
    [104.6, -2.4],
    [106, -5.8],
    [102, -4.4],
    [96.4, 2.4],
  ],
  [
    [109, 1.6],
    [111, -3],
    [116, -4],
    [119, 1],
    [117.6, 7],
    [113, 3.2],
  ],
  [
    [130.6, 31.4],
    [133, 34.4],
    [136.8, 34.2],
    [140, 35.2],
    [141.6, 38.4],
    [141.4, 41.4],
    [139.8, 40],
    [138.8, 37.4],
    [136.4, 36.8],
    [132.6, 35.4],
  ],
];

/** Water drawn over the land mass: the Black Sea and the Caspian. */
export const INLAND_SEAS: LonLat[][] = [
  [
    [28, 41.4],
    [30, 43],
    [28.6, 44.6],
    [30.6, 46.6],
    [33.6, 46.2],
    [35, 45.2],
    [38.6, 47],
    [39.8, 44.2],
    [41.6, 41.6],
    [36, 41.6],
    [33, 42],
  ],
  [
    [47, 45],
    [49, 46.6],
    [53, 45.6],
    [52.6, 42],
    [54, 40],
    [53.8, 37.4],
    [50.4, 37],
    [49.4, 40],
    [47.6, 42.6],
  ],
];

/** The map's window: longitudes and latitudes outside it are cropped. */
export const VIEW = { west: -110, east: 160, north: 72, south: -48 };

/** Equirectangular projection into a `width` × `height` box. */
export function project(
  [lon, lat]: LonLat,
  width: number,
  height: number,
): [number, number] {
  const x = ((lon - VIEW.west) / (VIEW.east - VIEW.west)) * width;
  const y = ((VIEW.north - lat) / (VIEW.north - VIEW.south)) * height;
  return [x, y];
}

const EARTH_NM = 3440.065;
const rad = (deg: number) => (deg * Math.PI) / 180;

/** Great-circle distance in nautical miles. */
export function nauticalMiles(a: LonLat, b: LonLat): number {
  const dLat = rad(b[1] - a[1]);
  const dLon = rad(b[0] - a[0]);
  const h =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(rad(a[1])) * Math.cos(rad(b[1])) * Math.sin(dLon / 2) ** 2;
  return 2 * EARTH_NM * Math.asin(Math.min(1, Math.sqrt(h)));
}

/** Cumulative distance at each waypoint, starting at 0. */
export function cumulative(points: LonLat[]): number[] {
  const out = [0];
  for (let i = 1; i < points.length; i += 1)
    out.push(out[i - 1] + nauticalMiles(points[i - 1], points[i]));
  return out;
}

/** The point `distance` nautical miles along a lane (linear between waypoints). */
export function pointAt(
  points: LonLat[],
  marks: number[],
  distance: number,
): LonLat {
  const total = marks[marks.length - 1];
  const d = Math.max(0, Math.min(total, distance));
  let i = 1;
  while (i < marks.length - 1 && marks[i] < d) i += 1;
  const span = marks[i] - marks[i - 1] || 1;
  const t = (d - marks[i - 1]) / span;
  const [a, b] = [points[i - 1], points[i]];
  return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
}

/** Distance along a lane to its waypoint nearest a chokepoint. */
export function chokepointMark(
  lane: Lane,
  marks: number[],
  chokepoint: Chokepoint,
): number {
  let best = 0;
  let bestGap = Infinity;
  lane.points.forEach((p, i) => {
    const gap = nauticalMiles(p, chokepoint.at);
    if (gap < bestGap) {
      bestGap = gap;
      best = marks[i];
    }
  });
  return best;
}
