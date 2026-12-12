export function legacyAppTarget(search: string, hash: string): string | null {
  if (!new URLSearchParams(search).has('mode')) return null;
  return `/app${search}${hash}`;
}
