module.exports = {
  testEnvironment: 'node',
  testMatch: [
    '<rootDir>/tests/validate-skills.ts',
    '<rootDir>/tests/validate-scheme.ts',
    '<rootDir>/tests/validate-fifo-lot-costs.ts',
    '<rootDir>/tests/validate-fba-reimbursement-finder.ts',
  ],
  transform: {
    '^.+\\.ts$': ['ts-jest', { tsconfig: 'tsconfig.json' }],
  },
  moduleFileExtensions: ['ts', 'js', 'cjs', 'json'],
};
