import { describe, expect, it } from 'vitest';
import { legacyAppTarget } from '../lib/legacyAppRoute';

describe('legacy application links', () => {
  it('leaves an ordinary root visit on the landing page', () => {
    expect(legacyAppTarget('', '')).toBeNull();
    expect(legacyAppTarget('?utm_source=bookmark', '#intro')).toBeNull();
  });

  it('forwards the old mode URL while preserving every query parameter and the hash', () => {
    expect(legacyAppTarget('?mode=investigations&incident=C07&filter=active', '#evidence')).toBe(
      '/app?mode=investigations&incident=C07&filter=active#evidence',
    );
  });
});
