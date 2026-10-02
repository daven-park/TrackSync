---
name: Modern Audio Tech Light
colors:
  surface: '#f8f9ff'
  surface-dim: '#cbdbf5'
  surface-bright: '#f8f9ff'
  surface-container-lowest: '#ffffff'
  surface-container-low: '#eff4ff'
  surface-container: '#e5eeff'
  surface-container-high: '#dce9ff'
  surface-container-highest: '#d3e4fe'
  on-surface: '#0b1c30'
  on-surface-variant: '#4a4455'
  inverse-surface: '#213145'
  inverse-on-surface: '#eaf1ff'
  outline: '#7b7487'
  outline-variant: '#ccc3d8'
  surface-tint: '#732ee4'
  primary: '#630ed4'
  on-primary: '#ffffff'
  primary-container: '#7c3aed'
  on-primary-container: '#ede0ff'
  inverse-primary: '#d2bbff'
  secondary: '#00687a'
  on-secondary: '#ffffff'
  secondary-container: '#57dffe'
  on-secondary-container: '#006172'
  tertiary: '#005b3d'
  on-tertiary: '#ffffff'
  tertiary-container: '#007650'
  on-tertiary-container: '#76ffc2'
  error: '#ba1a1a'
  on-error: '#ffffff'
  error-container: '#ffdad6'
  on-error-container: '#93000a'
  primary-fixed: '#eaddff'
  primary-fixed-dim: '#d2bbff'
  on-primary-fixed: '#25005a'
  on-primary-fixed-variant: '#5a00c6'
  secondary-fixed: '#acedff'
  secondary-fixed-dim: '#4cd7f6'
  on-secondary-fixed: '#001f26'
  on-secondary-fixed-variant: '#004e5c'
  tertiary-fixed: '#6ffbbe'
  tertiary-fixed-dim: '#4edea3'
  on-tertiary-fixed: '#002113'
  on-tertiary-fixed-variant: '#005236'
  background: '#f8f9ff'
  on-background: '#0b1c30'
  surface-variant: '#d3e4fe'
  surface-pure: '#ffffff'
  surface-subtle: '#f8fafc'
  surface-muted: '#f1f5f9'
  border-subtle: '#e2e8f0'
  border-strong: '#cbd5e1'
  text-primary: '#0f172a'
  text-secondary: '#334155'
  text-muted: '#64748b'
  accent-indigo: '#6366f1'
  accent-electric: '#0ea5e9'
typography:
  display:
    fontFamily: Plus Jakarta Sans
    fontSize: 48px
    fontWeight: '700'
    lineHeight: 56px
    letterSpacing: -0.02em
  display-mobile:
    fontFamily: Plus Jakarta Sans
    fontSize: 32px
    fontWeight: '700'
    lineHeight: 40px
    letterSpacing: -0.01em
  headline-lg:
    fontFamily: Plus Jakarta Sans
    fontSize: 32px
    fontWeight: '600'
    lineHeight: 40px
    letterSpacing: -0.015em
  headline-lg-mobile:
    fontFamily: Plus Jakarta Sans
    fontSize: 24px
    fontWeight: '600'
    lineHeight: 32px
    letterSpacing: -0.01em
  headline-md:
    fontFamily: Plus Jakarta Sans
    fontSize: 24px
    fontWeight: '600'
    lineHeight: 32px
    letterSpacing: -0.01em
  headline-sm:
    fontFamily: Plus Jakarta Sans
    fontSize: 20px
    fontWeight: '600'
    lineHeight: 28px
  body-lg:
    fontFamily: Plus Jakarta Sans
    fontSize: 16px
    fontWeight: '400'
    lineHeight: 24px
  body-md:
    fontFamily: Plus Jakarta Sans
    fontSize: 14px
    fontWeight: '400'
    lineHeight: 20px
  body-sm:
    fontFamily: Plus Jakarta Sans
    fontSize: 12px
    fontWeight: '400'
    lineHeight: 16px
  label-md:
    fontFamily: Plus Jakarta Sans
    fontSize: 13px
    fontWeight: '600'
    lineHeight: 18px
    letterSpacing: 0.01em
  label-sm:
    fontFamily: Plus Jakarta Sans
    fontSize: 11px
    fontWeight: '500'
    lineHeight: 14px
    letterSpacing: 0.02em
  mono-metric:
    fontFamily: JetBrains Mono
    fontSize: 14px
    fontWeight: '500'
    lineHeight: 20px
    letterSpacing: -0.02em
  mono-timestamp:
    fontFamily: JetBrains Mono
    fontSize: 12px
    fontWeight: '400'
    lineHeight: 16px
rounded:
  sm: 0.25rem
  DEFAULT: 0.5rem
  md: 0.75rem
  lg: 1rem
  xl: 1.5rem
  full: 9999px
spacing:
  gutter: 1.25rem
  gutter-desktop: 1.5rem
  margin: 1rem
  margin-tablet: 1.5rem
  margin-desktop: 2.5rem
  space-xs: 0.25rem
  space-sm: 0.5rem
  space-md: 1rem
  space-lg: 1.5rem
  space-xl: 2.5rem
---

> 출처: Stitch 와이어프레임 `modern_audio_tech_light/DESIGN.md` 원본 그대로(라이트 테마). 이 프로젝트에서
> 어떤 화면·요소를 쓰고 빼는지는 [DESIGN.md 11장](../../DESIGN.md#11-ui-설계)이 기준이다.

## Brand & Style

This design system translates the surgical precision and high-performance workflow of modern digital audio workstations and AI synthesis platforms into an impeccably clean, sunlit aesthetic. Created for music producers, streaming engineers, and sound designers who demand clarity, it replaces dim neon-lit dark rooms with an airy, high-contrast, distraction-free environment.

The visual style embraces **Technical Minimalism** combined with **Modern High-Contrast Precision**:
- **Atmosphere:** Clean pure white backdrops and cool slate-tinted surfaces evoke laboratory-grade acoustic hardware and contemporary architectural workspaces.
- **Energy:** Intense, radiant violet/indigo serves as the primary intelligence driver, accented by piercing electric cyan highlights for real-time telemetry, pitch tracking, and live streams.
- **Emotion:** Surgical, confident, effortless, and hyper-legible under broad daylight or bright studio setups.

## Colors

The color system is calibrated for razor-sharp daylight contrast and decisive visual hierarchy across dense data grids, audio envelopes, and waveform visualizers:

- **Primary (`#7C3AED` - Vibrant Violet):** Anchors core actions, timeline playheads, active channels, and AI copilot interactions. Can smoothly gradient toward `#6366F1` (Electric Indigo) across primary hero moments or prominent interactive controls.
- **Secondary (`#06B6D4` - Electric Cyan):** Designates real-time audio streams, pitch tracking, monitor meters, and synchronized hardware clocks.
- **Tertiary (`#10B981` - Emerald Signal):** Conveys active stream health, low-latency sync locks, buffer safety, and nominal gain levels.
- **Neutrals & Surfaces:**
  - `surface-pure` (`#FFFFFF`): Main canvas and elevated foreground cards.
  - `surface-subtle` (`#F8FAFC`): Workstation backgrounds, mixer bays, and track well panels.
  - `surface-muted` (`#F1F5F9`): Unselected channel strips, inactive fader wells, and input boxes.
  - `border-subtle` (`#E2E8F0`): Hairline boundary lines between tracks, grids, and modular bays.
  - `border-strong` (`#CBD5E1`): Interactive control borders, focus outlines, and column splitters.
  - `text-primary` (`#0F172A`): Maximum-contrast headlines, active track titles, and critical numeric values.
  - `text-secondary` (`#334155`): Navigation labels, secondary parameters, and inactive headers.
  - `text-muted` (`#64748b`): Timecode labels, unit suffixes, and subtle metadata.

## Typography

The typographic hierarchy couples geometric legibility with rigorous data stability:

- **Editorial and Navigation (`Plus Jakarta Sans`):** Soft curves and wide apertures optimize rapid recognition of labels, channels, and control groups across high-density light surfaces.
- **Metrics, Latency, and Timestamps (`JetBrains Mono`):** Precision monospaced type ensures decibel scales, buffer latencies, SMPTE timecodes, and frequency values never fluctuate in physical width during live playback.
- **Tabular Figures:** Always apply `font-variant-numeric: tabular-nums` to every numerical output.

## Layout & Spacing

The layout is structured around an adaptive multi-tier studio workspace configured to keep critical playback controls accessible at all times:

- **Desktop (1280px+):** Pinned persistent sidebar/rack (280px to 320px) housing channel gain stages and master levels, operating side-by-side with a flexible 12-column track arrangement. Employs `margin-desktop` (2.5rem) and `gutter-desktop` (1.5rem).
- **Tablet (768px - 1279px):** Transitions to an 8-column layout with an off-canvas drawer for channel FX inserts and hardware routing. Canvas padding scales down to `margin-tablet` (1.5rem).
- **Mobile (< 768px):** Stacks all content into a single-column telemetry stream focused on stream health, transport controls, and essential level clipping. Uses `margin` (1rem).
- Spacing strictly follows an 8px architectural scale (`space-xs` through `space-xl`) to preserve vertical rhythm across modular racks and fader banks.

## Elevation & Depth

In light mode, visual hierarchy replaces dark luminous outer glows with crisp tonal layering, refined hairline borders, and subtle diffused ambient drop shadows:

- **Level 0 (Canvas Base):** Flat `#F8FAFC` slate background providing gentle separation from white cards.
- **Level 1 (Cards, Modules, Track Bays):** Pure `#FFFFFF` surfaces bounded by a sharp `1px solid #E2E8F0` border and an ultra-subtle ambient shadow: `0 1px 3px 0 rgba(15, 23, 42, 0.04), 0 1px 2px -1px rgba(15, 23, 42, 0.04)`.
- **Level 2 (Hovered Cards, Dropdowns, Flyouts):** Pure `#FFFFFF` elevated with `0 10px 15px -3px rgba(15, 23, 42, 0.08), 0 4px 6px -4px rgba(15, 23, 42, 0.04)` and `1px solid #CBD5E1`.
- **Level 3 (Modals, Overlays, Floating Toolbars):** `#FFFFFF` paired with an expanded shadow: `0 20px 25px -5px rgba(15, 23, 42, 0.1), 0 8px 10px -6px rgba(15, 23, 42, 0.06)`.
- **Interactive Focus & Active Accents:** Focus rings utilize violet tinting (`box-shadow: 0 0 0 3px rgba(124, 58, 237, 0.18)`), eliminating harsh edge artifacts.

## Shapes

The interface balances ergonomic tactility with structural discipline:

- **Cards & Waveform Containers:** Built with `rounded-xl` (`1.5rem` / 24px) for expansive, modern framing of complex data modules.
- **Secondary Containers & Group Boxes:** Use `rounded-lg` (`1rem` / 16px) to nest logically within master cards.
- **Interactive Controls (Buttons, Inputs, Knobs):** Follow standard `0.5rem` (8px) rounding to maintain tight hardware alignment.
- **Badges, Status Indicators, & Transport Pills:** Use fully rounded pill geometry (`9999px`) to immediately distinguish live telemetry from structural containers.

## Components

- **Buttons:**
  - *Primary Action:* Solid `#7C3AED` background (or linear gradient from `#7C3AED` to `#6366F1`) with pure white text, transitioning to `#6D28D9` on hover, accompanied by a soft violet shadow (`0 4px 12px rgba(124, 58, 237, 0.25)`).
  - *Secondary / Utility:* Pure white `#FFFFFF` surface with `#334155` text and a crisp `1px solid #E2E8F0` border. Hover transitions to `#F8FAFC` background and `#CBD5E1` border.
  - *Ghost / Transport Controls:* Transparent background, `#334155` iconography, shifting to `#F1F5F9` on hover.
- **Chips & Badges:**
  - Tinted translucent fills on light backgrounds: Violet badge (`rgba(124, 58, 237, 0.08)` fill, `#7C3AED` text, `1px solid rgba(124, 58, 237, 0.2)`), Cyan badge (`rgba(6, 182, 212, 0.08)` fill, `#0891B2` text).
  - Integrated with a 6px solid circular pulse indicator for stream status and clock locks.
- **Input Fields & Audio Knobs:**
  - Crisp white `#FFFFFF` or muted `#F8FAFC` fills with `1px solid #E2E8F0` boundaries and `#0F172A` text.
  - Focus state transitions the border to `#7C3AED` with a soft `3px rgba(124, 58, 237, 0.15)` outer ring.
- **Cards & Waveform Visualizers:**
  - Encased in `rounded-xl` `#FFFFFF` containers with hairline `#E2E8F0` borders.
  - Audio waveform canvas sits on a subdued `#F8FAFC` bed with `#CBD5E1` amplitude grid lines, electric cyan visualizer bars, and a sharp vibrant violet playhead needle.
- **Lists & Track Queues:**
  - Separated by `1px solid #F1F5F9` dividers, transitioning smoothly to `#F8FAFC` on hover.
  - The actively selected track features a 3px left border accent in `#7C3AED` and a faint violet wash (`rgba(124, 58, 237, 0.03)`).
- **Specialized Audio Components:**
  - *VU Meters & Faders:* Light slate track troughs (`#F1F5F9`) holding vibrant multi-step segments transitioning from `#06B6D4` through `#7C3AED` to an alert red (`#EF4444`) at peak clipping.
  - *Latency & Buffer Pills:* Monospaced numeric badges (`JetBrains Mono`) with high-contrast `#0F172A` text on `#F1F5F9` surfaces, tagged with green or cyan micro-indicators.