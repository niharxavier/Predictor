# Design System Strategy: Techno-Futurism & High-Density HUD

## 1. Overview & Creative North Star: "The Neon Scribe"
The Creative North Star for this design system is **"The Neon Scribe."** It represents a departure from the "clean and friendly" SaaS aesthetic toward a high-performance, command-center interface. We are building a digital environment that feels like a pressurized, high-tech cockpit. 

The system rejects the standard boxy grid in favor of **Intentional Asymmetry and Kinetic Depth**. By utilizing wide typography scales against monospaced data readouts, we create a rhythmic tension between "Human Command" (Headings) and "Machine Logic" (Data). The UI should never feel static; it should feel like a living OS, pulsing with background data and "shader" style visual interference.

## 2. Colors & The Luminance Protocol
Our palette is anchored in `background: #0e0e13` (Deep Obsidian). The neon accents—`primary: #c1fffe` (Cyan), `secondary: #ff51fa` (Magenta), and `tertiary: #b0ff96` (Electric Lime)—are not mere decorations; they are light sources.

### The "No-Line" Rule
Standard 1px borders are strictly forbidden for layout sectioning. In a high-tech HUD, boundaries are defined by light or density.
- **Sectioning:** Use background shifts. Place a `surface_container_low` (#131319) block against the `background` to define a zone.
- **Tonal Transitions:** Use a 10% opacity `surface_tint` as a subtle floor-gradient to "ground" a section rather than drawing a line across it.

### Surface Hierarchy & Nesting
Treat the UI as a series of stacked, semi-transparent obsidian glass panes.
- **Root Layer:** `surface_dim` (#0e0e13).
- **Sub-Panels:** `surface_container` (#19191f).
- **Active Modals/Overlays:** `surface_bright` (#2c2b33) with a `backdrop-blur` of 12px-20px. 

### Signature Textures & Glassmorphism
To achieve a "Premium Shader" feel:
- **Glassmorphism:** Apply to all floating HUD panels using `surface_container_high` at 60% opacity with a high-strength backdrop blur.
- **Gradients:** Use a linear gradient from `primary` (#c1fffe) to `primary_container` (#00ffff) for active states. This mimics the internal glow of a gas-discharge tube.

## 3. Typography: The Command & Readout Logic
We use a dual-font strategy to differentiate between editorial authority and raw data.

- **The Display Scale (Space Grotesk):** Wide, modern, and aggressive. Use `display-lg` (3.5rem) for main module titles. The wide tracking of Space Grotesk provides the "High-Tech Editorial" feel.
- **The Body Scale (Inter/Monospaced):** While Inter is our base for readability, all labels, numbers, and system status readouts must use a monospaced variant (or Inter with `font-feature-settings: "tnum"`) to maintain the HUD aesthetic.
- **Hierarchy:** `headline-lg` should always be paired with a `label-sm` technical readout (e.g., "SYSTEM_READY_01") to ground the high-end typography in a techno-future context.

## 4. Elevation & Depth: The Tonal Layering Principle
We do not use drop shadows in the traditional sense. In a dark, neon world, objects don't cast shadows; they emit light.

- **Ambient Glows:** Instead of a black shadow, use the `primary` (#c1fffe) or `secondary` (#ff51fa) color with a 4% opacity and a 40px blur to create a "bloom" effect around floating panels.
- **The Ghost Border:** If a container requires definition, use `outline_variant` (#48474d) at 20% opacity. This creates a "scanning line" edge rather than a heavy physical border.
- **Chromatic Aberration:** For high-alert states (`error_container`), apply a subtle 1px offset shadow in `error` (#ff716c) and `primary` (#c1fffe) to mimic a glitching CRT monitor.

## 5. Components: Kinetic & Reactive Primitives

### Buttons (The "Pulse" Variants)
- **Primary:** Background of `primary_dim` (#00e6e6), text `on_primary` (#006767). On hover, apply a "Scanline" overlay—a repeating 2px linear-gradient pattern.
- **Secondary:** Transparent background with a `Ghost Border` using `secondary` (#ff51fa). On hover, the border should "glitch" (a rapid 0.1s jitter animation).

### Sliders (The "Energy Track")
- **Track:** `surface_variant` (#25252d).
- **Progress:** A glowing gradient of `tertiary` (#b0ff96) to `tertiary_container` (#32ff00).
- **Thumb:** A sharp, 0px-radius square using `on_tertiary_fixed`.

### Inputs & Data Entry
- **Default:** `surface_container_lowest` (#000000) with a bottom-only border of `outline` (#76747b).
- **Focus:** The bottom border expands to `primary` (#c1fffe) with a 2px outer glow. Labels should use `label-sm` in a monospaced weight, positioned top-left of the input.

### Cards & Lists
- **Forbid Dividers:** Use `spacing-4` (0.9rem) or `spacing-6` (1.3rem) of vertical "void" space. 
- **The HUD Card:** A `surface_container_low` card with a corner-only "bracket" highlight using `primary` at 40% opacity.

### Additional Custom Components
- **The Pulse Badge:** A small status indicator using `tertiary` with a CSS keyframe animation mimicking a heartbeat "bloom."
- **Grid Overlay:** A global background element using `outline` at 5% opacity, creating a subtle 24px square grid that anchors all components.

## 6. Do's and Don'ts

### Do:
- **Use Sharp Corners:** The `roundedness` scale is set to `0px`. High-tech precision is found in hard angles, not soft curves.
- **Embrace Asymmetry:** Align a display heading to the left and a technical data readout to the far right of the same container to create "HUD tension."
- **Layer Your Opacities:** Use the spacing scale to create breathing room between overlapping glass panels.

### Don't:
- **Don't Use Grey Shadows:** Shadows must always be a tinted "glow" of the component's accent color.
- **Don't Use 100% Opaque Borders:** High-contrast borders break the "glass" illusion and make the UI look like a legacy 2010s web template.
- **Don't Soften the Edges:** Avoid any border-radius. This system is about the "brutalism" of the future.