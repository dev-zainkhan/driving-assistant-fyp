const path = require('path');
const { getDefaultConfig, mergeConfig } = require('@react-native/metro-config');

// The protocol and WebSocket client are shared with the React and Next.js apps
// (clients/shared, package "@da/client"); Metro reads it from there, not from a copy.
const shared = path.resolve(__dirname, '../shared');

/**
 * Metro configuration
 * https://reactnative.dev/docs/metro
 *
 * @type {import('@react-native/metro-config').MetroConfig}
 */
const config = {
  watchFolders: [shared],
  resolver: {
    extraNodeModules: { '@da/client': shared },
    nodeModulesPaths: [path.resolve(__dirname, 'node_modules')],
  },
};

module.exports = mergeConfig(getDefaultConfig(__dirname), config);
