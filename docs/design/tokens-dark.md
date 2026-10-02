---
name: StreamTrack AI
colors:
  surface: '#0f131d'
  surface-dim: '#0f131d'
  surface-bright: '#353944'
  surface-container-lowest: '#0a0e18'
  surface-container-low: '#171b26'
  surface-container: '#1c1f2a'
  surface-container-high: '#262a35'
  surface-container-highest: '#313540'
  on-surface: '#dfe2f1'
  on-surface-variant: '#cbc3d7'
  inverse-surface: '#dfe2f1'
  inverse-on-surface: '#2c303b'
  outline: '#958ea0'
  outline-variant: '#494454'
  surface-tint: '#d0bcff'
  primary: '#d0bcff'
  on-primary: '#3c0091'
  primary-container: '#a078ff'
  on-primary-container: '#340080'
  inverse-primary: '#6d3bd7'
  secondary: '#4cd7f6'
  on-secondary: '#003640'
  secondary-container: '#03b5d3'
  on-secondary-container: '#00424e'
  tertiary: '#4edea3'
  on-tertiary: '#003824'
  tertiary-container: '#00a572'
  on-tertiary-container: '#00311f'
  error: '#ffb4ab'
  on-error: '#690005'
  error-container: '#93000a'
  on-error-container: '#ffdad6'
  primary-fixed: '#e9ddff'
  primary-fixed-dim: '#d0bcff'
  on-primary-fixed: '#23005c'
  on-primary-fixed-variant: '#5516be'
  secondary-fixed: '#acedff'
  secondary-fixed-dim: '#4cd7f6'
  on-secondary-fixed: '#001f26'
  on-secondary-fixed-variant: '#004e5c'
  tertiary-fixed: '#6ffbbe'
  tertiary-fixed-dim: '#4edea3'
  on-tertiary-fixed: '#002113'
  on-tertiary-fixed-variant: '#005236'
  background: '#0f131d'
  on-background: '#dfe2f1'
  surface-variant: '#313540'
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

> 출처: Stitch 와이어프레임 `streamtrack_ai/DESIGN.md` 원본 그대로(다크 테마). 이 프로젝트에서 어떤
> 화면·요소를 쓰고 빼는지는 [DESIGN.md 11장](../../DESIGN.md#11-ui-설계)이 기준이다.

## Brand & Style

This design system embodies the high-octane precision of professional Digital Audio Workstations (DAWs) fused with the sleek, frictionless velocity of modern creator SaaS. Built specifically for live vocal streamers, VTubers, and music creators, the interface delivers hyper-focused clarity under dim studio lighting while projecting an aura of cutting-edge intelligence.

The visual style blends **Technical Minimalism** with **Luminescent Dark Mode**:
- **Atmosphere:** Deep void blacks and slate tones preserve night-vision comfort and minimize screen glare during multi-hour streams.
- **Energy:** Precise, focused neon violet and electric cyan accents provide instant status readability and a futuristic, cyber-audio edge without visual fatigue.
- **Emotion:** High-fidelity, authoritative, effortless, and creatively empowering.

## Colors

The palette revolves around deep, multi-tier dark slate surfaces layered with calibrated luminescent emitters:

- **Primary (`#8B5CF6` - Neon Violet):** Directs the primary flow, key interactive triggers, active timeline playheads, and AI generation states. When heightened focus is needed, it gradients toward deep indigo (`#6366F1`).
- **Secondary (`#06B6D4` - Electric Cyan):** Designates live audio streams, pitch-correction trackers, synchronizer loops, and processing meters.
- **Tertiary (`#10B981` - Emerald Signal):** Signals active stream health, low-latency sync locks, and real-time audio input readiness.
- **Neutrals:**
  - Base Canvas: `#0B0F19` (Deep Abyss)
  - Surface Elevated: `#111827` (Card and panel backgrounds)
  - Surface Overlay: `#1E293B` (Dropdowns, modals, and hover states)
  - Border Subtle: `#1E293B`
  - Border Interactive: `#334155`
  - Text High Contrast: `#F8FAFC`
  - Text Muted / Meta: `#94A3B8`

## Typography

The type system prioritizes ergonomic reading during rapid performance scenarios:
- **Headlines and Body (`Plus Jakarta Sans`):** Balanced geometric geometry with sculpted terminals provides maximum legibility across dense dashboard widgets and low-light viewports.
- **Data, Timestamps, and Quantizers (`JetBrains Mono`):** Fixed-pitch tabular metrics prevent layout jitter during active audio metering, buffer tracking, and timecode incrementation.
- Numbers must always render with tabular figures (`font-variant-numeric: tabular-nums`).

## Layout & Spacing

The layout is built upon a hybrid DAW-SaaS model using a 12-column fluid grid on desktop and dynamic viewports on compact form factors:

- **Desktop (1280px+):** Fixed collapsible multi-track audio rack / sidebar (280px to 340px) pinned alongside a fluid 12-column live workspace. Margins standardise at `2.5rem` (`margin-desktop`) with a persistent `1.5rem` gutter (`gutter-desktop`).
- **Tablet (768px - 1279px):** Adapts to an 8-column grid with a collapsible flyout tray for channel strips and audio effects. Canvas margins compress to `1.5rem` (`margin-tablet`).
- **Mobile (< 768px):** Reflows into a single-column stacked hierarchy focusing on live status toggles, teleprompter/lyrics stream, and quick-gain adjustments. Outer canvas margins drop to `1rem` (`margin`).
- Spacing internally scales on a 4px base rhythm (`space-xs` through `space-xl`) to enforce alignment across audio track heights, input channel knobs, and parameter stacks.

## Elevation & Depth

Visual depth is achieved through **Tonal Stacking**, **Luminescent Outer Glows**, and **Ultra-fine Hairline Boundaries**:

- **Ground Level (Canvas):** `#0B0F19` flat background.
- **Level 1 (Cards, Mix Bays, Modules):** `#111827` surface framed with a 1px border of `#1E293B`.
- **Level 2 (Active Panels, Flyouts, Menus):** `#1E293B` with high-translucency backing (`backdrop-filter: blur(16px)` at 85% opacity) and 1px border of `#334155`.
- **Level 3 (Modals, Overlays):** `#0B0F19` with a subtle deep ambient shadow: `0 24px 48px -12px rgba(0, 0, 0, 0.7), 0 0 1px 1px #334155`.
- **Luminescence:** Interactive elements and streaming indicators use chromatic radial shadows instead of generic drop shadows:
  - Active Play/Stream: `0 0 20px -3px rgba(139, 92, 246, 0.45)`
  - Active Audio Signal/Sync: `0 0 16px -2px rgba(6, 182, 212, 0.4)`

## Shapes

The design uses balanced, modern radii (0.5rem base) to maintain structural order without harsh corners:
- Standard buttons, input fields, badges, and channel controls adopt `0.5rem` (8px).
- Main module panels, audio waveform enclosures, and track rows leverage `rounded-lg` (`1rem` / 16px).
- Status pills, dynamic live toggles, and transport scrubbers feature pill-shaped geometry (`9999px`).

## Components

- **Buttons:**
  - *Primary Action:* Rich gradient from `#8B5CF6` to `#6366F1`, white label, 1px border of `rgba(255, 255, 255, 0.15)`, with an ambient violet bloom on hover.
  - *Secondary / Utility:* Slate fill (`#1E293B`), `#F8FAFC` label, crisp 1px border (`#334155`), transitioning to `#06B6D4` border tone on hover.
  - *Live / Stream State:* Solid `#10B981` indicator or vibrant pulsing outline.
- **Chips & Badges:**
  - Compact padding (`0.25rem 0.625rem`) with semi-transparent background tints (e.g., `rgba(139, 92, 246, 0.12)`).
  - Paired with monospaced metadata and glowing 6px circular dot markers indicating stream stability, key detection, or latency.
- **Input Fields & Audio Knobs:**
  - Inset slate boxes (`#0B0F19`) with `#1E293B` hairline strokes.
  - Focus state transitions border to `#8B5CF6` accompanied by an inner and outer violet glow.
- **Lists & Track Queues:**
  - Alternating hairline divider rows (`#1E293B`) with instant hover elevation to `#1E293B` surface.
  - Left edge features a 2px vertical neon stripe indicator on the currently performing track.
- **Cards & Waveform Containers:**
  - Dark slate base (`#111827`) bounded by clean hairline borders.
  - Audio waveform areas feature translucent background grids with high-contrast electric cyan visualizer bars and a neon violet tracking head.
- **Specialized Audio Components:**
  - *VU Meters & Faders:* Multi-segment vertical or horizontal bars with sharp transitions from cyan (nominal) to violet (peak) to amber/red (clip).
  - *Latency Badges:* Monospaced numeric readout (`JetBrains Mono`) with subtle green or cyan pulse badges.