---
name: Jira Copilot
colors:
  surface: '#fff7fc'
  surface-dim: '#e7d4ec'
  surface-bright: '#fff7fc'
  surface-container-lowest: '#ffffff'
  surface-container-low: '#fdefff'
  surface-container: '#fae8ff'
  surface-container-high: '#f5e2fa'
  surface-container-highest: '#efdcf4'
  on-surface: '#221728'
  on-surface-variant: '#464835'
  inverse-surface: '#382c3e'
  inverse-on-surface: '#fcecff'
  outline: '#767963'
  outline-variant: '#c6c8af'
  surface-tint: '#576500'
  primary: '#576500'
  on-primary: '#ffffff'
  primary-container: '#c5de3d'
  on-primary-container: '#536000'
  inverse-primary: '#b9d231'
  secondary: '#7e4b87'
  on-secondary: '#ffffff'
  secondary-container: '#f7bafe'
  on-secondary-container: '#774580'
  tertiary: '#5f5985'
  on-tertiary: '#ffffff'
  tertiary-container: '#d4ccff'
  on-tertiary-container: '#5a5580'
  error: '#ba1a1a'
  on-error: '#ffffff'
  error-container: '#ffdad6'
  on-error-container: '#93000a'
  primary-fixed: '#d5ef4d'
  primary-fixed-dim: '#b9d231'
  on-primary-fixed: '#191e00'
  on-primary-fixed-variant: '#414c00'
  secondary-fixed: '#fdd6ff'
  secondary-fixed-dim: '#eeb2f5'
  on-secondary-fixed: '#33033e'
  on-secondary-fixed-variant: '#64346d'
  tertiary-fixed: '#e5deff'
  tertiary-fixed-dim: '#c8c0f3'
  on-tertiary-fixed: '#1b153d'
  on-tertiary-fixed-variant: '#47416c'
  background: '#fff7fc'
  on-background: '#221728'
  surface-variant: '#efdcf4'
typography:
  display-lg:
    fontFamily: Newsreader
    fontSize: 40px
    fontWeight: '500'
    lineHeight: 48px
    letterSpacing: -0.02em
  display-lg-mobile:
    fontFamily: Newsreader
    fontSize: 32px
    fontWeight: '500'
    lineHeight: 38px
    letterSpacing: -0.02em
  headline-lg:
    fontFamily: Newsreader
    fontSize: 32px
    fontWeight: '500'
    lineHeight: 40px
    letterSpacing: -0.015em
  headline-md:
    fontFamily: Newsreader
    fontSize: 24px
    fontWeight: '500'
    lineHeight: 32px
    letterSpacing: -0.01em
  headline-sm:
    fontFamily: Inter
    fontSize: 18px
    fontWeight: '600'
    lineHeight: 26px
    letterSpacing: -0.01em
  title-md:
    fontFamily: Inter
    fontSize: 16px
    fontWeight: '600'
    lineHeight: 24px
  body-lg:
    fontFamily: Inter
    fontSize: 15px
    fontWeight: '400'
    lineHeight: 24px
  body-md:
    fontFamily: Inter
    fontSize: 14px
    fontWeight: '400'
    lineHeight: 20px
  body-sm:
    fontFamily: Inter
    fontSize: 13px
    fontWeight: '400'
    lineHeight: 18px
  label-lg:
    fontFamily: Inter
    fontSize: 13px
    fontWeight: '500'
    lineHeight: 18px
  label-sm:
    fontFamily: Inter
    fontSize: 11px
    fontWeight: '600'
    lineHeight: 16px
    letterSpacing: 0.04em
  mono-md:
    fontFamily: JetBrains Mono
    fontSize: 13px
    fontWeight: '500'
    lineHeight: 18px
  mono-sm:
    fontFamily: JetBrains Mono
    fontSize: 11px
    fontWeight: '500'
    lineHeight: 16px
rounded:
  sm: 0.25rem
  DEFAULT: 0.5rem
  md: 0.75rem
  lg: 1rem
  xl: 1.5rem
  full: 9999px
spacing:
  gutter: 1rem
  margin: 1.5rem
  space-xs: 0.25rem
  space-sm: 0.5rem
  space-md: 1rem
  space-lg: 1.5rem
  space-xl: 2rem
---

## Brand & Style

This design system is built for an AI-powered meeting-to-Jira action assistant guided by the principle: *"AI proposes. Code validates. Humans decide."* It serves engineering leads, product managers, and developers who need to translate unstructured meeting discussions into accurate, validated Jira issues without cognitive friction.

The interface evokes calm authority, technical precision, and editorial clarity. Rather than loud, gamified AI aesthetics, the experience feels like a refined developer tool—quietly intelligent, structured, and trustworthy.

The visual direction blends **Minimal Technical UI** with **Subtle Glassmorphism** and **Editorial Typography**:
- **Minimal Technical UI:** Crisp 1px borders, disciplined 8px spacing, and high-signal data density that keeps the focus on issue keys, acceptance criteria, and validation states.
- **Subtle Glassmorphism:** Restrained backdrop blurs and translucent surfaces reserved for elevated overlays, floating action bars, and command palettes.
- **Editorial Typography:** High-contrast serif headings paired with neutral geometric sans-serif UI text and monospaced technical metadata, creating a distinctive, sophisticated hierarchy.

## Colors

The color architecture pairs a warm, plum-tinted neutral scale with a high-visibility **Electric Wasabi** (`#C5DE3D`) accent. Electric Wasabi is used selectively for primary actions, active navigation indicators, and key interactive states so that human decision points stand out immediately.

### Light Theme (Alabaster Plum — Default)
- **Main Background:** `#F7F4F9`
- **Sidebar Surface:** `#F0EBF4`
- **Card Surface:** `#FFFFFF`
- **Primary Text:** `#261B2C`
- **Secondary Text:** `#786C80`
- **Borders:** `#E7DEEA`
- **Primary Accent (Electric Wasabi):** `#C5DE3D` (paired with `#261B2C` text for accessible contrast)
- **Supporting Accent (Deep Plum):** `#55265F`

### Dark Theme (Void Aubergine)
- **Main Background:** `#120917`
- **Sidebar Surface:** `#1B1122`
- **Card Surface:** `#24172C`
- **Elevated Surface:** `#302039`
- **Primary Text:** `#F5EEF7`
- **Secondary Text:** `#B4A6BC`
- **Borders:** `#3D2B45`
- **Primary Accent (Electric Wasabi):** `#C5DE3D` (paired with `#120917` text)
- **Supporting Accent (Soft Orchid):** `#B981C6`

### Semantic Colors
Semantic states use muted, desaturated tones that harmonize with the plum-neutral canvas without competing with Electric Wasabi:
- **Success (Validated):** `#3D8B68` (Light) / `#5CB88A` (Dark)
- **Warning (Needs Review):** `#C2882B` (Light) / `#E0A84B` (Dark)
- **Error (Validation Failed):** `#C24152` (Light) / `#E06C7A` (Dark)
- **Blocked:** `#786C80` (Light) / `#94859E` (Dark)

## Typography

The typographic system balances editorial warmth with technical precision across three distinct font families:

- **Editorial Serif (`Newsreader`):** Used for page titles, meeting summary headers, and major section headings (`display-lg`, `headline-lg`, `headline-md`). It lends an authoritative, human-centered voice to the workspace.
- **UI Sans (`Inter`):** Used for all interface controls, issue descriptions, navigation, and form inputs (`headline-sm` through `label-sm`).
- **Monospace (`JetBrains Mono`):** Reserved strictly for Jira issue keys (e.g., `CORE-412`), sprint identifiers, timestamps, confidence scores, and code/validation metadata (`mono-md`, `mono-sm`).

### Usage Rules
- Never use `Newsreader` for dense UI controls, table headers, or buttons.
- Always apply `tabular-nums` on `JetBrains Mono` and `Inter` when displaying issue counts, timestamps, or validation metrics.
- On mobile viewports, `display-lg` steps down to `display-lg-mobile` (32px) to preserve comfortable reading margins.

## Layout & Spacing

The layout is built on an **8px spacing system** (`0.5rem` base unit) paired with a **fluid content grid** inside a structured application shell.

### Application Shell
- **Sidebar:** Fixed `240px` width on desktop, housing workspace navigation, active meeting queues, and user settings. Collapses into a slide-over drawer below `1024px`.
- **Header:** Compact `56px` height bar containing the breadcrumb trail, current meeting/sprint context, and the light/dark theme toggle.
- **Main Content Area:** Centered within the remaining viewport with a maximum content width of `1200px` and `24px` (`1.5rem`) outer margins.

### Responsive Breakpoints
- **Desktop (`>= 1024px`):** Fixed `240px` sidebar + fluid 12-column grid (`16px` gutters) capped at `1200px` max width.
- **Tablet (`768px – 1023px`):** Collapsible sidebar drawer; 8-column grid with `16px` gutters and `24px` outer margins.
- **Mobile (`< 768px`):** Single-column stacked layout with `16px` outer margins and `12px`–`16px` vertical card spacing.

## Elevation & Depth

Visual hierarchy relies on **low-contrast structural borders**, **tonal surface stepping**, and **restrained glassmorphism** rather than heavy drop shadows.

- **Base & Surface Stepping:** Depth is communicated primarily through subtle background shifts—from the main canvas (`#F7F4F9` / `#120917`) to the sidebar (`#F0EBF4` / `#1B1122`) and crisp card surfaces (`#FFFFFF` / `#24172C`).
- **Low-Contrast Outlines:** All cards, inputs, and containers use a `1px solid` border (`#E7DEEA` in light mode, `#3D2B45` in dark mode) to maintain sharp, technical boundaries.
- **Subtle Glassmorphism:** Elevated surfaces such as floating approval bars, command palettes, and toast notifications use a translucent surface (`rgba(255, 255, 255, 0.82)` in light mode; `rgba(48, 32, 57, 0.78)` in dark mode) with `backdrop-filter: blur(12px)`.
- **Restrained Shadows:** Shadows are used sparingly on modals and popovers (`0 8px 24px -4px rgba(38, 27, 44, 0.08)` in light mode; `0 12px 32px -4px rgba(0, 0, 0, 0.35)` in dark mode).

## Shapes

The shape language is **cleanly rounded** (`0.5rem` / `8px` base radius, `1rem` / `16px` for large containers), softening the technical grid without feeling playful or bulbous.

- **Cards & Panels:** `12px` to `16px` (`0.75rem` – `1rem`) border radius.
- **Buttons, Inputs & Selects:** `8px` (`0.5rem`) border radius.
- **Issue Key Badges & Status Chips:** `6px` (`0.375rem`) border radius for compact, inline technical tags, or full pill (`9999px`) for status indicators.
- **Modals & Elevated Overlays:** `16px` (`1rem`) border radius.

## Components

### Buttons
- **Primary Action (Approve / Sync to Jira):** Solid Electric Wasabi (`#C5DE3D`) background with `#261B2C` (light) or `#120917` (dark) text, `8px` radius, `14px` medium `Inter`. Hover state shifts brightness slightly without harsh color jumps.
- **Secondary Action:** Transparent or card-surface background with a `1px` border (`#E7DEEA` / `#3D2B45`) and primary text.
- **Ghost / Icon Button:** Transparent background with `6px`–`8px` radius; reveals a subtle plum-tinted hover fill.

### Chips & Issue Key Badges
- **Jira Issue Key (`CORE-412`):** Rendered in `JetBrains Mono` (`11px`–`13px`), uppercase, inside a `6px`-rounded container with a `1px` border and subtle tonal fill.
- **Validation Status Pills:** Compact `9999px` pills with a `6px` status dot and muted semantic text (e.g., *Validated*, *Needs Review*, *Blocked*).

### Cards (AI Proposal Cards)
- `12px`–`16px` radius, `1px` border, `16px`–`24px` internal padding.
- Header row displays the `JetBrains Mono` issue key, proposal type, and validation status pill.
- Body displays the `Inter` summary and acceptance criteria, with a subtle divider separating the human decision footer (Approve / Edit / Dismiss).

### Input Fields
- `8px` radius, `1px` border (`#E7DEEA` / `#3D2B45`), `36px`–`40px` height.
- Focus state applies a `2px` ring in Deep Plum (`#55265F`) in light mode or Soft Orchid (`#B981C6`) in dark mode.

### Lists & Checkboxes / Radio Buttons
- **Lists:** Clean `1px` horizontal dividers between rows, `12px`–`16px` vertical padding, and generous `16px` horizontal gaps for metadata columns.
- **Checkboxes & Radios:** `16px`–`18px` controls with `4px` radius (checkbox) or full circle (radio). Selected states use Electric Wasabi (`#C5DE3D`) with a dark checkmark/dot for immediate visual confirmation.