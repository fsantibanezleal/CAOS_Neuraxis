import { describe, expect, it } from 'vitest';
import { validateExecutive } from '@fasl-work/caos-app-shell';
import executive from '../../../content/executive.json';
import product from '../../../product.json';

describe('executive introduction', () => {
  it('matches the shared shell contract and cites its evidence', () => {
    expect(validateExecutive(executive)).toEqual([]);
    expect(executive.sources.length).toBeGreaterThanOrEqual(3);
    expect(executive.headline_figures.length).toBeGreaterThanOrEqual(3);
  });

  it('attributes the benchmark source to the current product release in both languages', () => {
    const source = executive.sources.find(({ id }) => id === 'study');
    expect(source).toBeDefined();
    expect(source?.note.en).toContain(product.version);
    expect(source?.note.es).toContain(product.version);
  });
});
