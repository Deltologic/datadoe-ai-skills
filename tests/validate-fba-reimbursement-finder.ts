import { spawnSync } from 'node:child_process';
import path from 'node:path';

/**
 * The fba-reimbursement-finder skill ships a Python calculator that decides which FBA units
 * are listed as claim candidates. Its own self-test covers the rules that keep the list
 * honest: closed shipments only, mix-ups netted, paid units and reversals, shipments dated
 * by the ledger or by their plan, claim windows per store, missing or cut-off reads
 * blocking a check, and the three other checks (fulfillment center, customer returns,
 * removals). Run it here so a change to the script cannot land untested.
 *
 * In CI a missing python3 fails the test: a runner image without Python must not remove
 * this coverage silently. A local run without python3 is skipped with a warning.
 */

const script = path.resolve(
  __dirname,
  '..',
  'skills',
  'fba-reimbursement-finder',
  'scripts',
  'fba_reimbursement_finder.py',
);

describe('fba-reimbursement-finder calculator', () => {
  test('passes its own self-test', () => {
    const run = spawnSync('python3', [script, '--selftest'], { encoding: 'utf8' });

    if (run.error && (run.error as NodeJS.ErrnoException).code === 'ENOENT') {
      if (process.env.CI) {
        throw new Error(
          'python3 was not found on this CI runner, so the calculator self-test did not run. Install Python 3 on the runner or add a setup step to the workflow.',
        );
      }
      console.warn(
        'validate-fba-reimbursement-finder: python3 not found; skipping the calculator self-test.',
      );
      return;
    }

    expect(run.stderr).toBe('');
    expect(run.status).toBe(0);
    expect(run.stdout).toContain('cases passed');
  });
});
