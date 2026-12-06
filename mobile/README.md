# Mobile app (M9)

Objective O8. React Native mobile app with the same features and backend as the web app.

Inputs: backend API responses. Outputs: mobile screens in English and Urdu, no AI icons.

## Status

Skeleton only (bootstrap). The JavaScript/TypeScript app code is here, with the same i18n setup
(English and Urdu) as the web app. The native `android/` and `ios/` projects are not in this
folder yet — they are generated when the mobile build starts (Section 7, Step 11) with the
React Native CLI for the pinned version in `package.json`. Do not hand-write native code
before then.

## Commands

- `npm ci` — install dependencies (needs the pinned `package-lock.json`).
- `npm start` — start Metro.
- `npm run android` / `npm run ios` — run on a device or emulator (needs the native projects).
- `npm run lint` — ESLint. `npm run typecheck` — TypeScript strict. `npm run fmt` — Prettier.
