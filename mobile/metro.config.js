const path = require("path");
const { getDefaultConfig } = require("@react-native/metro-config");

// Monorepo layout: npm workspaces hoist dependencies (including
// react-native itself) to the repo-root node_modules, and the app
// imports the workspace packages under ../packages. Metro must watch
// the workspace root and resolve modules from both node_modules
// folders, or bundling index.js fails with "Unable to resolve module
// react-native" even though the install is correct.
const workspaceRoot = path.resolve(__dirname, "..");
const defaultConfig = getDefaultConfig(__dirname);

module.exports = {
  ...defaultConfig,
  watchFolders: [workspaceRoot],
  resolver: {
    ...defaultConfig.resolver,
    nodeModulesPaths: [
      path.resolve(__dirname, "node_modules"),
      path.resolve(workspaceRoot, "node_modules"),
    ],
  },
};
