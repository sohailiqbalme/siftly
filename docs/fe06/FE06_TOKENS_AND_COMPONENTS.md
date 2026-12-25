# Siftly FE-06 Design Tokens, Assets & Component Architecture

## 1. Design Token System
Defined across [tokens.ts](file:///Users/canopus/FYP/siftly/frontend/src/theme/tokens.ts), [applyTheme.ts](file:///Users/canopus/FYP/siftly/frontend/src/theme/applyTheme.ts), and [index.css](file:///Users/canopus/FYP/siftly/frontend/src/index.css) with default `data-theme="dark"` and full light theme support (`data-theme="light"`).

| Role | CSS Custom Property | Dark Mode (`#` / Value) | Light Mode (`#` / Value) |
|---|---|---|---|
| Outer viewport | `--viewport` | `#000000` | `#dadbd6` |
| Page canvas | `--canvas` | `#0a0a0a` | `#ebebe8` |
| Rounded shell surface | `--shell` | `#0c0c0c` | `#fcfbf9` |
| Card panel | `--panel` | `#151616` | `#ffffff` |
| Raised control / table alt | `--raised` | `#202122` | `#eeefea` |
| Primary ink | `--ink` | `#ebebeb` | `#18181b` |
| Muted / secondary ink | `--secondary` | `#adafac` | `#525958` |
| Hairline divider | `--line` | `rgb(255 255 255 / 0.1)` | `rgb(24 24 27 / 0.15)` |
| Control outline | `--control-border` | `#757976` | `#737776` |
| Glass overlay | `--glass` | `rgb(255 255 255 / 0.03)` | `rgb(255 255 255 / 0.7)` |
| Primary CTA fill | `--lime` | `#ccff00` | `#ccff00` |
| Primary CTA text | `--on-lime` | `#101400` | `#101400` |
| Accent link / text | `--action-text` | `#ccff00` | `#475900` |
| Positive / above median | `--positive` | `#62daba` | `#00624f` |
| Negative / risk / error | `--negative` | `#ff9aab` | `#ae2448` |
| Warning / caution | `--warning` | `#ffd24a` | `#815000` |
| Evidence / peer median | `--evidence` | `#aca7ff` | `#4338ca` |
| Focus outline | `--focus` | `#ccff00` | `#4338ca` |
| Evidence trace line | `--trace-line` | `#ccff00` | `#475900` |
| Methodology section band | `--cream` | `#ebebe8` | `#ebebe8` |
| Editorial indigo highlight | `--editorial` | `#4338ca` | `#4338ca` |

## 2. Typography & Self-Hosted Web Assets
- **Fonts** stored locally in `frontend/public/fonts/` with license notices in [LICENSES.txt](file:///Users/canopus/FYP/siftly/frontend/public/fonts/LICENSES.txt):
  - Display: `"Space Grotesk"` (`/fonts/space-grotesk.woff2`)
  - Body / Reading: `"Inter"` (`/fonts/inter.woff2`)
  - Monospace / Numeric: `"JetBrains Mono"` (`/fonts/jetbrains-mono.woff2`)
  - Editorial Italic Accent: `"Playfair Display"` italic (`/fonts/playfair-display-italic.woff2`)
  - Urdu / RTL Stack: `"Noto Sans Arabic", "Noto Nastaliq Urdu", system-ui, sans-serif` (plus Google Fonts link in `frontend/index.html` when online)
- **Visual Assets**:
  - Folded S lime favicon: [favicon.svg](file:///Users/canopus/FYP/siftly/frontend/public/favicon.svg)
  - Subtle hero film-grain overlay: [grain.svg](file:///Users/canopus/FYP/siftly/frontend/public/assets/grain.svg)
  - Obsolete `ribbon.webp` deleted when Concept A replaced the 3D ring.

## 3. Navigation, Shell & Core Components
- **Shell layout** ([App.tsx](file:///Users/canopus/FYP/siftly/frontend/src/App.tsx), [AppScreen.tsx](file:///Users/canopus/FYP/siftly/frontend/src/features/shell/AppScreen.tsx)): Replaced permanent FE-05 left `<Sidebar />` with `.site-shell` containing sticky translucent [SiteHeader.tsx](file:///Users/canopus/FYP/siftly/frontend/src/features/shell/SiteHeader.tsx), scrollable [TickerTape.tsx](file:///Users/canopus/FYP/siftly/frontend/src/features/shell/TickerTape.tsx) (no auto-scrolling marquee), main route viewport, [AppFooter.tsx](file:///Users/canopus/FYP/siftly/frontend/src/features/shell/AppFooter.tsx) (`marketing` vs `compact`), [CommandPalette.tsx](file:///Users/canopus/FYP/siftly/frontend/src/features/shell/CommandPalette.tsx) (`/` and `⌘K`), and signed-in mobile [BottomNav.tsx](file:///Users/canopus/FYP/siftly/frontend/src/features/shell/BottomNav.tsx).
- **Mega-menu controller** ([useHeaderMenu.ts](file:///Users/canopus/FYP/siftly/frontend/src/features/shell/useHeaderMenu.ts), [menuData.ts](file:///Users/canopus/FYP/siftly/frontend/src/features/shell/menuData.ts)): 135ms hover intent, 200ms pointer-bridge leave delay, click pin/toggle, `ArrowDown` entry, `Escape` close restoring trigger focus, outside dismissal, and mobile nested disclosure drawer at `<= 930px`.
- **Brand & Icons**: [BrandMark.tsx](file:///Users/canopus/FYP/siftly/frontend/src/features/shell/BrandMark.tsx) and [NavSvg.tsx](file:///Users/canopus/FYP/siftly/frontend/src/features/shell/NavSvg.tsx) (kept separate from [Icon.tsx](file:///Users/canopus/FYP/siftly/frontend/src/components/Icon.tsx) so `ICON_NAMES` stays compatible with existing icon constraints).
- **Provenance & Evidence Drawer**: [EvidenceDrawer.tsx](file:///Users/canopus/FYP/siftly/frontend/src/components/EvidenceDrawer.tsx) and [CompanyEvidenceModal.tsx](file:///Users/canopus/FYP/siftly/frontend/src/features/company/CompanyEvidenceModal.tsx) provide focus-trapped inspection of metric values, units, period end, source, filing/field, deterministic formula, inputs (D99 `share_price` redacted), and limitations.

## 4. Reference Screens & Accessibility Safeguards
- [LandingPage.tsx](file:///Users/canopus/FYP/siftly/frontend/src/features/landing/LandingPage.tsx), [HeroTraceFigure.tsx](file:///Users/canopus/FYP/siftly/frontend/src/features/landing/HeroTraceFigure.tsx), and [heroTraceModel.ts](file:///Users/canopus/FYP/siftly/frontend/src/features/landing/heroTraceModel.ts): Concept A ("Trace the numbers.") obsidian/lime hero with 60px technical grid, lime + indigo glows, 4% grain, semantic HTML statement excerpt on warm off-white paper with two offset edges, ResizeObserver-driven SVG connector (`pathLength="1"`), dark glass calculation card opening [EvidenceDrawer.tsx](file:///Users/canopus/FYP/siftly/frontend/src/components/EvidenceDrawer.tsx) (`substitution` + `restatedNote`), metric switcher for multi-metric reports, withheld-calculation reporting, and an explicitly labeled educational guide fallback. Rest of landing includes 4-track bento, concave `#ebebe8` methodology band with sticky left column, and searchable FAQ.
- [MarketScreen.tsx](file:///Users/canopus/FYP/siftly/frontend/src/features/market/MarketScreen.tsx): Market selector (`Global`, `United States`, `Pakistan`), real `Macro numbers` table first, inline disclosures, and combined unavailable-feeds `<details class="coverage-disclosure">`.
- [CompanyFinancialsTab.tsx](file:///Users/canopus/FYP/siftly/frontend/src/features/company/CompanyFinancialsTab.tsx), [CompanyKeyFigures.tsx](file:///Users/canopus/FYP/siftly/frontend/src/features/company/CompanyKeyFigures.tsx), [PeersScreen.tsx](file:///Users/canopus/FYP/siftly/frontend/src/features/peers/PeersScreen.tsx), [AssistantChatScreen.tsx](file:///Users/canopus/FYP/siftly/frontend/src/features/assistant/AssistantChatScreen.tsx), [AuthSplitScreen.tsx](file:///Users/canopus/FYP/siftly/frontend/src/features/auth/AuthSplitScreen.tsx), [SurfaceShell.tsx](file:///Users/canopus/FYP/siftly/frontend/src/features/shell/workspace/SurfaceShell.tsx), [AdminScreen.tsx](file:///Users/canopus/FYP/siftly/frontend/src/features/admin/AdminScreen.tsx): Restyled under the FE-06 token system while keeping all fail-closed states, `bdi`/`data-numeric` RTL protections, `prefers-reduced-motion: reduce`, and `forced-colors: active` borders.
- **i18n**: [en.json](file:///Users/canopus/FYP/siftly/packages/i18n/src/en.json) and [ur.json](file:///Users/canopus/FYP/siftly/packages/i18n/src/ur.json) maintain 1:1 flat-key parity (1,805 keys) across English and Urdu RTL.
