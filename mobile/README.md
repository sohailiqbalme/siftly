# Mobile app (M9)

Objective O8. React Native mobile app with the same features and backend as the web app.

Inputs: backend API responses. Outputs: mobile screens in English and Urdu, no AI icons.

## Status (honest, 2026-12-22)

- The JavaScript/TypeScript app is here: screens, EN+UR i18n, black-and-white
  theme, unit tests (`npm test`), lint, typecheck and Prettier all run from
  this folder. `index.js` registers the component named in `app.json`
  (`fyp-mobile`); `App.tsx` is the root component.
- Metro bundling of `index.js` works from this folder
  (`npx metro build index.js --platform android --dev true --out /tmp/bundle`).
  `metro.config.js` watches the workspace root and resolves modules from
  both `mobile/node_modules` and the hoisted root `node_modules`; without
  that, bundling fails with "Unable to resolve module react-native".
- The native `android/` and `ios/` projects are **not** in this folder yet,
  and `@react-native-community/cli` is **not** in `package.json`
  devDependencies, so `npm start`, `npm run android` and `npm run ios`
  cannot run yet (the `react-native` binary prints exactly that error).
- **Not verified on a real phone.** Nothing below has been run on a
  physical device. Do not claim native verification until the checklist
  at the end is completed and recorded.

Repo rule (unchanged): do not hand-write native code. The native projects
are generated with the React Native CLI for the pinned version in
`package.json` (react-native 0.88.1) when the mobile build starts.

## Decisions needed before native generation

1. Android application id / iOS bundle id (not chosen yet).
2. Keep the registered component name `fyp-mobile` from `app.json`, or
   rename it everywhere together (`app.json`, Android
   `MainActivity.getMainComponentName()`, iOS `moduleName`). A mismatch
   shows "component not registered" on launch.
3. The exact `@react-native-community/cli` version that matches the
   react-native 0.88.1 template; pin it exactly like every other
   dependency and commit `package.json` + root `package-lock.json`
   together.
4. Production API base URL (D58, TODO(supervisor)). Development uses the
   LAN/USB steps below; release builds must use HTTPS, never cleartext.
5. Native voice-recording library (D55, not chosen). Recording stays
   honestly unavailable on mobile until then.

## Commands that work today

- `npm ci` — from the **repo root** (npm workspaces; needs the pinned
  root `package-lock.json`).
- `npm test --workspace=mobile` — Vitest unit tests.
- `npm run lint --workspace=mobile` — ESLint.
  `npm run typecheck --workspace=mobile` — TypeScript strict.
  `npm run fmt:check --workspace=mobile` — Prettier check.

## Real-phone verification steps (exact)

### 1. Prerequisites

- Node 24 (repo `.nvmrc`), repo-root `npm ci` done.
- Android: Android Studio with SDK + platform tools (`adb` on PATH),
  JDK 17, a physical phone with USB debugging enabled.
- iOS (Mac only): Xcode, CocoaPods (`pod --version`), an Apple ID/team
  for signing, a physical iPhone trusted by the Mac.

### 2. Add the React Native CLI (one-time, needs decision 3 above)

```sh
npm install --save-dev --save-exact @react-native-community/cli@<pinned-version> --workspace=mobile
npx react-native --version
```

### 3. Generate the native projects (one-time, needs decisions 1-2)

Generate a throwaway template app at the pinned version and copy only
the native folders in; never hand-write them and never let `init`
overwrite this folder:

```sh
cd /tmp
npx @react-native-community/cli init FypMobileTemplate --version 0.88.1 --skip-git-init
cp -R FypMobileTemplate/android FypMobileTemplate/ios <repo>/mobile/
```

Then, in the copied projects: set the chosen application/bundle id,
set the display name to "Investment Analysis", and make the registered
component name match `app.json` (`fyp-mobile`) in Android
`MainActivity` and the iOS app delegate. For iOS run
`cd mobile/ios && pod install` and open the generated `.xcworkspace`
(not the `.xcodeproj`) to pick the signing team.

### 4. Make the backend reachable from the phone

The default `API_BASE_URL` in `src/api/config.ts` is
`http://127.0.0.1:8000`, which on a real phone is the phone itself.
Pick one:

- **Same Wi-Fi (LAN):** start the backend bound to all interfaces,
  `cd backend && uv run uvicorn app.main:create_app --factory --host 0.0.0.0 --port 8000`,
  find the computer's LAN IP, allow inbound TCP 8000 in the computer's
  firewall (private network only), and open
  `http://<LAN-IP>:8000/health` in the phone browser first — it must
  return the health JSON. Then temporarily set `API_BASE_URL` in
  `src/api/config.ts` to `http://<LAN-IP>:8000` (local change; do not
  commit a personal IP). Debug builds may use cleartext HTTP on the
  LAN (check the generated debug Android manifest /
  `NSAllowsLocalNetworking` on iOS); release builds must not.
- **USB (Android):** keep `API_BASE_URL` as `http://127.0.0.1:8000` and
  forward both ports: `adb reverse tcp:8000 tcp:8000` and
  `adb reverse tcp:8081 tcp:8081`.

### 5. Run on the phone

```sh
# terminal 1: Metro
npm start --workspace=mobile
# terminal 2: install + launch (Android)
adb devices
npm run android --workspace=mobile -- --deviceId <device-id-from-adb>
# iOS instead:
npm run ios --workspace=mobile -- --device "<iPhone name>"
```

If Metro serves a stale bundle, restart it with
`npm start --workspace=mobile -- --reset-cache`.

### 6. Verification checklist (record pass/fail for each)

Record device model, OS version, repo commit, and screenshots. Only
after every line passes may anyone say "verified on a real phone".

1. Cold start reaches the cover screen; no red-box, no
   "component not registered".
2. Language switch English to Urdu and back; Urdu screens are
   right-to-left.
3. Search finds a company; analysis screen loads metrics from the
   backend (not sample data).
4. Price-dependent figures say Not available with a clear reason while
   no price provider is configured; no raw price is shown anywhere.
5. Risk findings show threshold-not-set wording (thresholds are still
   supervisor-pending), never a fired judgement on a null threshold.
6. Evidence screen opens for a figure; sources screen shows the price
   source state honestly.
7. Login, saved analyses, assistant and settings (black-and-white
   theme) all open; voice recording shows its honest unavailable state.
8. Backend stopped: screens show the error state with retry, and
   recover when the backend is back.
9. Background/foreground and rotation do not crash or lose the screen.

### Troubleshooting

- "Unable to resolve module react-native" — install was not done from
  the repo root, or `metro.config.js` lost its workspace-root
  `watchFolders`/`nodeModulesPaths`.
- "`react-native` depends on `@react-native-community/cli`" — step 2
  not done yet.
- "Network request failed" on the phone only — wrong LAN IP, firewall,
  access-point isolation on the Wi-Fi, or cleartext blocked; re-check
  step 4 in the phone browser before debugging the app.
