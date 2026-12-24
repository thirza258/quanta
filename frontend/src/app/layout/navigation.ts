import {
  Archive,
  Award,
  BookOpen,
  Boxes,
  CandlestickChart,
  ChartNoAxesCombined,
  CircleHelp,
  Database,
  FileText,
  FlaskConical,
  FolderOpen,
  GraduationCap,
  LayoutDashboard,
  Library,
  ListChecks,
  Microscope,
  Network,
  ShieldAlert,
  Ship,
  type LucideIcon,
} from "lucide-react";

/**
 * The whole of the main navigation, as data.
 *
 * It used to be half a model and half hand-written markup: four groups came
 * from here and a "RESOURCES" block was pasted into the sidebar underneath
 * them, so those entries had their own spacing, their own labelling and no
 * group semantics. Everything is in one list now, which is what lets the
 * sidebar, the breadcrumb trail and the command palette agree.
 *
 * The groups follow the information architecture in §5.2, and the research
 * platform group lists the advanced labs in the order of the labs PRD §11.2
 * (docs/ADVANCED_LABS_PRD.md). Existing routes are unchanged: this reorganises
 * how features are presented, not what exists.
 */

/**
 * `crumb` is the group's breadcrumb label: sentence case, because a
 * breadcrumb is read as prose, not shouted. It is written out rather than
 * derived so that it is a message the locale files can translate.
 */
export const navGroups = [
  { id: "overview", label: "OVERVIEW", crumb: "Overview" },
  // PRD §11.2: the research platform, in the PRD's order.
  { id: "platform", label: "RESEARCH PLATFORM", crumb: "Research platform" },
  { id: "workspace", label: "WORKSPACE", crumb: "Workspace" },
  { id: "knowledge", label: "KNOWLEDGE", crumb: "Knowledge" },
] as const;

export type NavGroup = (typeof navGroups)[number]["id"];

export type NavItem = {
  path: string;
  label: string;
  icon: LucideIcon;
  group: NavGroup;
  /** Show the "leaves the workflow" arrow, as the reference library does. */
  trailing?: boolean;
  /** Also claim these path prefixes when working out where the reader is. */
  owns?: string[];
  /**
   * The entry this one is filed under. The sidebar indents it below its parent
   * and the breadcrumb names the parent first.
   */
  parent?: string;
  /** Labels of the pages below this path, by their first path segment. */
  sections?: readonly (readonly [string, string])[];
};

/** The Financial Data Lab's pages, by path below /data-lab ("" is the catalogue). */
export const dataLabSections = [
  ["", "Catalog"],
  ["explorer", "Explorer"],
  ["ingestion", "Ingestion"],
  ["versions", "Versions & diff"],
  ["lineage", "Lineage"],
  ["quality", "Quality"],
  ["actions", "Corporate actions"],
  ["point-in-time", "Point in time"],
  ["pipelines", "Pipeline designer"],
  ["streams", "Streaming monitor"],
] as const;

/** The Risk Management Lab's panels (PRD §7.3), by path below /risk. */
export const riskSections = [
  ["", "Portfolio"],
  ["summary", "Risk summary"],
  ["factors", "Factor analysis"],
  ["stress", "Stress testing"],
  ["monte-carlo", "Monte Carlo"],
  ["liquidity", "Liquidity"],
  ["counterparty", "Counterparty"],
  ["reports", "Reports"],
] as const;

/**
 * The Research Workbench hub's tabs (labs M15B), by path below /workbench
 * ("" is the overview). Title case, as page names: they are the trail's last
 * crumb and the tab title. The sandbox is the strategy lab that used to be
 * all of /lab.
 */
export const workbenchSections = [
  ["", "Overview"],
  ["studies", "Studies"],
  ["walk-forward", "Walk-Forward"],
  ["comparisons", "Comparisons"],
  ["models", "Models"],
  ["artifacts", "Artifacts"],
  ["sandbox", "Sandbox"],
] as const;

/**
 * Where an old `/lab` link lands: the workbench's Sandbox tab, keeping the
 * query (`?tool=`, `?experiment=`) and hash that lessons and saved
 * experiments put on it.
 */
export const legacyLabTarget = (search: string, hash: string) =>
  `/workbench/sandbox${search}${hash}`;

/** Flat and in sidebar order; a child follows its parent. */
export const nav: NavItem[] = [
  {
    path: "/",
    label: "Overview",
    icon: LayoutDashboard,
    group: "overview",
  },
  {
    path: "/curriculum",
    label: "Curriculum",
    icon: BookOpen,
    group: "platform",
    owns: ["/learn", "/exams"],
  },
  {
    path: "/course-map",
    label: "Course map",
    icon: Network,
    group: "platform",
    parent: "/curriculum",
  },
  {
    // Seven academic tracks and career paths over the shared catalogue.
    path: "/specializations",
    label: "Specializations",
    icon: GraduationCap,
    group: "platform",
    parent: "/curriculum",
  },
  {
    // PRD §16: the labs' exercises are practical modules attached to the
    // curriculum, so they sit with it rather than beside the labs of §11.2.
    path: "/labs/exercises",
    label: "Lab exercises",
    icon: ListChecks,
    group: "platform",
    parent: "/curriculum",
  },
  {
    path: "/simulator",
    label: "Trading Simulator",
    icon: ChartNoAxesCombined,
    group: "platform",
  },
  {
    // A page of its own beside the paper-trading terminal, which is unchanged.
    path: "/simulator/markets",
    label: "Market Simulator",
    icon: CandlestickChart,
    group: "platform",
    parent: "/simulator",
  },
  {
    // A terminal-style screen over a simulated energy and shipping market:
    // crude and freight quotes, tankers on lanes, headlines and a desk chat.
    path: "/simulator/terminal",
    label: "Market terminal",
    icon: Ship,
    group: "platform",
    parent: "/simulator",
  },
  {
    path: "/data-lab",
    label: "Financial Data Lab",
    icon: Database,
    group: "platform",
    sections: dataLabSections,
  },
  {
    // A hub of studies, walk-forward results, comparisons, models and
    // artifacts across experiments (labs M15B). The strategy sandbox that
    // /lab opened is its Sandbox tab, and /lab redirects there.
    path: "/workbench",
    label: "Research Workbench",
    icon: FlaskConical,
    group: "platform",
    owns: ["/lab"],
    sections: workbenchSections,
  },
  {
    path: "/risk",
    label: "Risk Management Lab",
    icon: ShieldAlert,
    group: "platform",
    sections: riskSections,
  },
  {
    path: "/research",
    label: "Research Registry",
    icon: Microscope,
    group: "platform",
  },
  {
    // PRD §6.3: every output artifact, with its SHA-256 and provenance.
    path: "/research/artifacts",
    label: "Artifact Explorer",
    icon: Archive,
    group: "platform",
    parent: "/research",
  },
  {
    path: "/models",
    label: "Model Registry",
    icon: Boxes,
    group: "platform",
  },
  {
    path: "/experiments",
    label: "Saved experiments",
    icon: FolderOpen,
    group: "workspace",
  },
  {
    path: "/notebook",
    label: "My notebook",
    icon: FileText,
    group: "workspace",
  },
  {
    path: "/certifications",
    label: "Certifications",
    icon: Award,
    group: "knowledge",
  },
  {
    path: "/resources",
    label: "Learning resources",
    icon: GraduationCap,
    group: "knowledge",
  },
  {
    path: "/library",
    label: "Reference library",
    icon: Library,
    group: "knowledge",
    trailing: true,
  },
  {
    path: "/methodology",
    label: "How Quanta works",
    icon: CircleHelp,
    group: "knowledge",
  },
];

const groupCrumbs = new Map<NavGroup, string>(
  navGroups.map((group) => [group.id, group.crumb]),
);

/**
 * Sentence case, because a breadcrumb is read as prose, not shouted: a path's
 * "point-in-time" starts with a capital.
 */
function readable(label: string): string {
  return label.charAt(0).toUpperCase() + label.slice(1).toLowerCase();
}

function under(pathname: string, prefix: string): boolean {
  return pathname === prefix || pathname.startsWith(`${prefix}/`);
}

export type Crumb = { label: string; path?: string };

/**
 * The trail for a path: the group it belongs to, the page within it, and the
 * sub-page where there is one.
 *
 * A route the sidebar does not list still resolves, through `owns`, so a
 * lesson reads "Learning · Curriculum · Lesson" rather than falling back to
 * something generic.
 */
export function breadcrumbsFor(pathname: string): Crumb[] {
  // The longest matching path wins, so /simulator/markets is the market
  // simulator and not the trading simulator it is filed under.
  const item =
    nav
      .filter((entry) =>
        entry.path === "/" ? pathname === "/" : under(pathname, entry.path),
      )
      .sort((a, b) => b.path.length - a.path.length)[0] ??
    nav.find((entry) => entry.owns?.some((prefix) => under(pathname, prefix)));

  if (!item) {
    // Legal pages and anything else outside the product's main structure.
    const tail = pathname.split("/").filter(Boolean).pop();
    return [
      { label: "Workspace", path: "/" },
      { label: tail ? readable(tail.replace(/-/g, " ")) : "Not found" },
    ];
  }

  const crumbs: Crumb[] = [
    { label: groupCrumbs.get(item.group) ?? "Workspace" },
  ];
  if (item.path === "/") return [{ label: "Overview" }];
  const parent = item.parent
    ? nav.find((entry) => entry.path === item.parent)
    : undefined;
  if (parent) crumbs.push({ label: parent.label, path: parent.path });
  crumbs.push({ label: item.label, path: item.path });

  const sub = subPageFor(pathname, item);
  if (sub) crumbs.push({ label: sub });
  return crumbs;
}

function subPageFor(pathname: string, item: NavItem): string | null {
  if (pathname.startsWith("/learn/")) return "Lesson";
  if (pathname.startsWith("/exams/")) return "Assessment";
  if (pathname.startsWith("/curriculum/")) return "Track";
  if (pathname === "/research/new") return "New experiment";
  if (pathname === "/research/compare") return "Compare";
  if (pathname === "/research/artifacts") return null;
  if (/^\/research\/runs\/[^/]+\/report$/.test(pathname))
    return "Reproducibility Report";
  if (pathname.startsWith("/research/")) return "Experiment";
  if (/^\/models\/[^/]+\/compare$/.test(pathname)) return "Compare versions";
  if (pathname.startsWith("/models/")) return "Model";
  if (pathname.startsWith("/certifications/")) return "Certificate";
  if (pathname === "/simulator/markets/compare") return "Compare";
  if (pathname.startsWith("/simulator/markets/")) return "Simulation";
  if (pathname.startsWith("/labs/exercises/")) return "Exercise";
  if (pathname !== item.path && pathname.startsWith(`${item.path}/`)) {
    const tail = pathname.slice(item.path.length + 1).split("/")[0];
    const declared = item.sections?.find(([path]) => path === tail);
    if (declared) return declared[1];
    return tail ? readable(tail.replace(/-/g, " ")) : null;
  }
  return null;
}

/** The label for the current page, for the document title and the topbar. */
export function pageTitleFor(pathname: string): string {
  const crumbs = breadcrumbsFor(pathname);
  return crumbs[crumbs.length - 1]?.label ?? "Workspace";
}
