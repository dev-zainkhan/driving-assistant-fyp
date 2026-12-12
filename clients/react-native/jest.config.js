const preset = require('@react-native/jest-preset');

module.exports = {
  preset: '@react-native/jest-preset',
  // the preset compiles .js/.ts/.tsx only; our screens are .jsx (plain JavaScript, no TypeScript)
  transform: { ...preset.transform, '^.+\\.jsx$': require.resolve('babel-jest') },
  moduleNameMapper: { '^@da/client$': '<rootDir>/../shared/src/index.js' },
  // the shared client lives outside this folder and is ES modules: let Babel compile it
  transformIgnorePatterns: ['node_modules/(?!(@react-native|react-native|react-native-svg|@react-native-async-storage)/)'],
  setupFiles: ['<rootDir>/jest.setup.js'],
  // ../shared has no node_modules of its own: Babel's helpers come from this app's node_modules
  modulePaths: ['<rootDir>/node_modules'],
};
