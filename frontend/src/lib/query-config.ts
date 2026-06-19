/** TanStack Query cache presets */

export const LIVE_POLL_INTERVAL_MS = 45_000;

/** Dashboard / analytics — refresh on interval */
export const liveQueryOptions = {
  staleTime: 30_000,
  gcTime: 5 * 60_000,
  refetchInterval: LIVE_POLL_INTERVAL_MS,
  refetchIntervalInBackground: false,
} as const;

/** Lists that change occasionally */
export const listQueryOptions = {
  staleTime: 2 * 60_000,
  gcTime: 10 * 60_000,
} as const;

/** Settings, team, billing — stable */
export const staticQueryOptions = {
  staleTime: 5 * 60_000,
  gcTime: 30 * 60_000,
} as const;
