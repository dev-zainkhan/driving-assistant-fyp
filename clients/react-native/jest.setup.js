// Native modules are not there in tests: simple stand-ins.
jest.mock('react-native-tts', () => ({
  getInitStatus: jest.fn(() => Promise.resolve()),
  addEventListener: jest.fn(),
  setDefaultRate: jest.fn(),
  speak: jest.fn(),
}));
jest.mock('@react-native-async-storage/async-storage', () =>
  require('@react-native-async-storage/async-storage/jest/async-storage-mock'),
);
// SafeAreaProvider waits for the device's screen insets, which tests do not have.
jest.mock('react-native-safe-area-context', () => require('react-native-safe-area-context/jest/mock').default);
