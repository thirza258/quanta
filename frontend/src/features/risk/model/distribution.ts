// Monte Carlo distributions. The server sends the simulated horizon returns as
// a 40-bin histogram (edges and counts); the loss distribution is the same
// histogram read through L = −r.

export type Bin = {
  from: number;
  to: number;
  mid: number;
  count: number;
  /** The bin's share of all simulated outcomes. */
  share: number;
};

export type TailBin = Bin & { tail: boolean };

/** Bins from histogram edges (n + 1) and counts (n); [] when they do not match. */
export function histogramBins(edges: number[], counts: number[]): Bin[] {
  if (!counts.length || edges.length !== counts.length + 1) return [];
  const total = counts.reduce((sum, n) => sum + n, 0);
  return counts.map((n, i) => ({
    from: edges[i],
    to: edges[i + 1],
    mid: (edges[i] + edges[i + 1]) / 2,
    count: n,
    share: total ? n / total : 0,
  }));
}

/** The loss histogram of a return histogram: each bin negated, smallest loss first. */
export function lossBins(bins: Bin[]): Bin[] {
  return bins
    .map((bin) => ({
      ...bin,
      from: -bin.to + 0,
      to: -bin.from + 0,
      mid: -bin.mid + 0,
    }))
    .sort((a, b) => a.mid - b.mid);
}

/**
 * Flag the loss bins at or beyond a VaR. A bin that straddles the VaR counts as
 * tail, so the shaded area never understates it.
 */
export function markTail(losses: Bin[], varLoss: number | null): TailBin[] {
  return losses.map((bin) => ({
    ...bin,
    tail: varLoss !== null && Number.isFinite(varLoss) && bin.to > varLoss,
  }));
}

/** The share of outcomes in the flagged tail bins. */
export function tailMass(bins: TailBin[]): number {
  return bins.reduce((sum, bin) => sum + (bin.tail ? bin.share : 0), 0);
}
