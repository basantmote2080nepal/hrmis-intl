// Monorepo Metro config — REQUIRED with pnpm workspaces (hoisted node_modules).
const { getDefaultConfig } = require('expo/metro-config');
const path = require('path');

const projectRoot = __dirname;
const workspaceRoot = path.resolve(projectRoot, '../..');

const config = getDefaultConfig(projectRoot);

// Watch the whole workspace so @app/contracts changes hot-reload
// (EXTEND Expo's defaults — replacing them breaks expo-doctor)
config.watchFolders = [...(config.watchFolders ?? []), workspaceRoot];
// Resolve modules from the app first, then the workspace root
config.resolver.nodeModulesPaths = [
  path.resolve(projectRoot, 'node_modules'),
  path.resolve(workspaceRoot, 'node_modules'),
];

module.exports = config;
