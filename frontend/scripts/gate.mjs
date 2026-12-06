import { spawnSync } from 'node:child_process';
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { STANDARD_ROUTES } from '@fasl-work/caos-app-shell';

const here = dirname(fileURLToPath(import.meta.url));
const frontend = dirname(here);
const require = createRequire(import.meta.url);
const shell = require.resolve('@fasl-work/caos-app-shell/package.json');
const bin = join(dirname(shell), 'bin', 'caos-shell-gate.mjs');
const output = process.env.NEURAXIS_GATE_OUTPUT ?? join(tmpdir(), 'neuraxis-shell-gate');
const product = JSON.parse(readFileSync(join(frontend, '..', 'product.json'), 'utf8'));
const routes = [
  ...new Set([
    ...STANDARD_ROUTES.map((route) => route.path),
    ...(product.showcase?.story_routes ?? []),
  ]),
].join(',');
const args = [
  '--serve',
  join(frontend, 'dist'),
  '--spa-fallback',
  '--expect-brand',
  'Neuraxis',
  '--workbench',
  '',
  '--app-route',
  '/app',
  '--routes',
  routes,
  '--require-showcase',
  '--out',
  output,
  ...process.argv.slice(2),
];
const run = spawnSync(process.execPath, [bin, ...args], { stdio: 'inherit' });
process.exit(run.status ?? 1);
