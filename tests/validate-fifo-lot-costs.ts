import { spawnSync } from 'node:child_process';
import path from 'node:path';

/**
 * The fifo-lot-cost-updater skill ships a small Python calculator that decides which cost
 * rows get written. Its own self-test covers the lot logic (blended changeover day, stale
 * rows overwritten, nothing proposed twice, total equal to exact FIFO). Run it here so a
 * change to the script cannot land untested. Skipped with a warning when python3 is missing.
 */

const script = path.resolve(
  __dirname,
  '..',
  'skills',
  'fifo-lot-cost-updater',
  'scripts',
  'fifo_lot_costs.py',
);

describe('fifo-lot-cost-updater calculator', () => {
  test('passes its own self-test', () => {
    const run = spawnSync('python3', [script, '--selftest'], { encoding: 'utf8' });

    if (run.error && (run.error as NodeJS.ErrnoException).code === 'ENOENT') {
      console.warn('validate-fifo-lot-costs: python3 not found; skipping the calculator self-test.');
      return;
    }

    expect(run.stderr).toBe('');
    expect(run.status).toBe(0);
    expect(run.stdout).toContain('cases passed');
  });
});
