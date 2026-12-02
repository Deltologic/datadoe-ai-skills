import { spawnSync } from 'node:child_process';
import path from 'node:path';

/**
 * The fifo-lot-cost-updater skill ships a small Python calculator that decides which cost
 * rows get written. Its own self-test covers the lot logic (blended changeover day, the row
 * of the day after, stale rows overwritten, nothing proposed after the last lot, the
 * shared-lot check, nothing proposed twice, total equal to FIFO). Run it here so a change
 * to the script cannot land untested.
 *
 * In CI a missing python3 fails the test: a runner image without Python must not remove
 * this coverage silently. A local run without python3 is skipped with a warning.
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
      if (process.env.CI) {
        throw new Error(
          'python3 was not found on this CI runner, so the calculator self-test did not run. Install Python 3 on the runner or add a setup step to the workflow.',
        );
      }
      console.warn('validate-fifo-lot-costs: python3 not found; skipping the calculator self-test.');
      return;
    }

    expect(run.stderr).toBe('');
    expect(run.status).toBe(0);
    expect(run.stdout).toContain('cases passed');
  });
});
