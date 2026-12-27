# Stage 1 · Design the hero

Run this stage when I ask for Stage 1. Lock the visual identity of this game's tracker before any research happens. This stage covers the sticky header, the hero and the colour scheme. Those are the only design elements fixed across every game. Stage 4 builds everything else around them without changing them.

**Game:** [use the title in my message]
**Platform and edition:** [use my platform, edition and DLC details]
**Inputs:** `Hero Example 1.png`, `Hero Example 2.png` and `hero-reference.html` from Project knowledge. No artwork is needed. I can import the wallpaper and logo later from inside the HTML, or upload them with my message if I have them to hand.
**Output:** `[code]-hero.html`, a self-contained file that renders the header and hero with a working **Import art** button. If I uploaded artwork, it is adjusted and already embedded, with a short note of the adjustments you made.

## Choose the identity

Choose one short, lowercase game code (for example three to six letters) and a storage key of the form `[code]-story-tracker-v1`. The `story` part keeps this guide's saves apart from any other type of guide I make for the same game. Every later filename, ID and saved state uses them. If an earlier Main Story Only tracker for this game exists in Project knowledge, reuse its code and key.

Build without stopping to ask, and never wait for artwork or ask me for it. Until I import a logo, the game's name stands in for it in the heading font. Until I import a wallpaper, the hero shows the template's dark warm gradient with the Import art button on the right. That is the designed starting state, not a fault to flag. Do not take an image from the web.

## Match the reference exactly

`Hero Example 2.png` is the correct design. Match its placement, proportions and colours. `Hero Example 1.png` places the logo and artwork correctly but adds text that is not wanted. Leave out the tagline line, star mark and subtitle. Treat `hero-reference.html` as the working template and keep its structure and class names.

**Colours.** These are sampled from the screenshots and are fixed: page and header `#fbf5ef`, cards and square header buttons `#fffdf9`, fine borders `#efe5da`, dark text `#1f2a2e`, accent `#a3304f` for Resume, selected controls and progress fills. Use subtle warm card shadows and rounded corners. The hero overlay is the only dark area on the page.

**Type.** `"Segoe UI Variable Text", "Segoe UI", system-ui, -apple-system, "Helvetica Neue", Arial, sans-serif` at 15px with 1.55 line height. Headings and large values use the same stack starting with `"Segoe UI Variable Display"`. Form controls inherit the font.

**Header.** Full-width sticky cream bar with a fine bottom border. Centre the inner row on a 1000px content column (a 1040px border-box wrapper with 20px side padding), with 12px vertical padding and 12px gaps. Far left: a 40px square, rounded hamburger button on the card colour with a fine border. Next: the game name, a slash and the current view in 11px, widely spaced uppercase lettering, with the view name bold. The breadcrumb fills the middle and truncates on small screens. Right: a matching square magnifying-glass button, then the solid accent, rounded **Resume** button with a white play triangle and label. On narrow screens the triangle can stand alone with an accessible "Resume" label. Stage 4 wires up these controls. Here they only need to render correctly.

**Hero frame.** Centre the hero at `min(calc(100vw - 40px), 1000px)` wide. Make it exactly 300px tall, or 240px at viewport widths of 760px and below. Use a 24px corner radius, with 20px of space above and 18px below. Fill the frame with the artwork using cover sizing, anchored right centre. Lay a dark overlay that fades from left to right, strong behind the logo and clear by roughly two-thirds across, so the focal point stays bright.

**Logo.** The logo is the only element in the hero. Put no words, controls, figures or badges there. The one exception is the starting state in the template, where the game's name and the Import art button show until I import a logo and a wallpaper. Each clears itself when its art arrives. Place it on the left, perfectly centred vertically in the frame. Use a flex container the full height of the hero with equal top and bottom space, not padding offsets. Use 40px left padding, or 24px at 760px and below. Make it prominent: scale it proportionally into a box up to 440px wide and 170px high (up to 58% of the hero width and 120px high on narrow screens), so it fills whichever dimension limits it. Trim transparent margins from the logo file first so that vertical centring is visually true. Add a soft drop shadow only if it is needed for legibility. Do not recolour the logo unless it is unreadable on the overlay. If it is, make the smallest change that fixes it and flag it.

## Include Import art

`hero-reference.html` holds the finished feature between the `ART IMPORT START` and `ART IMPORT END` markers: styles, dialog, art slot and script. Copy all of it verbatim and do not rewrite it. It lets me choose a wallpaper and a logo, place and shade both with a live preview, and pick dark mode and other colours, and then saves a copy of the HTML with the art embedded inside. If you can run code, copy these parts with a script instead of typing them out.

- Set the three attributes on `<html>` for this game: `data-code="[code]"`, `data-game="[Game Name]"` and `data-file="[code]-hero.html"`. Replace the stand-in name in `.hero-name` too.
- Keep the import script at the very top of the page's one main script, as the last element in `<body>`. It takes a clean copy of the page before anything renders, and that copy is what gets saved.
- The script dresses the hero itself, in inline styles and a canvas. Do not style `.hero-art`, `.hero-shade` or `.hero-logo` anywhere else, and do not redraw them.
- Dark mode is worked out from your stylesheet. Write colours as `#hex`, `rgb()` or custom properties in `<style>`, name the main colour `--accent` and the page background `--page`, and keep colours out of inline styles. Do not write a dark theme of your own.
- Any art lives only in the `#hero-art-data` slot, never in the styles or the markup, so that I can always replace it.
- Leave the slot empty (`{}`) unless I uploaded artwork, and set `data-game` to the game's exact official title. My dashboard fills an empty slot from SteamGridDB using that name when I add the guide, and shows a **Search SteamGridDB** button in the dialog. Never ask me for an API key.

## Adjust the artwork to fit

Do this section only if I uploaded artwork with my message. Otherwise skip it, because Import art does the same job in the page.

The right side of the hero belongs to the artwork and the left side to the logo. Adjust the image itself so that this works at both the 300px and 240px heights and at narrow widths. Use code, not a description:

- **Flip** the wallpaper horizontally if its subject faces or sits on the left. Check that flipping does not reverse visible text or an asymmetric emblem in the art. If it would, crop instead.
- **Crop** to a wide frame of about 10:3 with the focal subject in the right 55–60% and its face or key detail clear of the right edge at narrow widths.
- **Extend** the left side if the crop leaves the subject behind the logo. Widen the canvas with a darkened, blurred edge fill or a soft mirrored extension blended into the original, so the logo sits over calm, dark space. Never invent new subjects.
- **Clean** baked-in text or logos in the wallpaper that would compete with the real logo. Crop them out where possible. Otherwise use the cleanest crop and flag it.
- Export at twice display size (about 2000×600) as a JPEG around quality 82, and the trimmed logo as a PNG of up to 880×340. Put both in the `#hero-art-data` slot as `{"savedAt":"[ISO 8601 time]","wall":"data:image/jpeg;base64,…","logo":"data:image/png;base64,…"}`, leaving out whichever I did not supply. `"set"` in the slot holds my own placing and shading. Leave it out.

Render `[code]-hero.html` in a browser at 1280px and 390px wide and look at the screenshots. Check that the logo is vertically centred (measure the space above and below), prominent and readable, that the focal point is on the right and uncovered, that the header matches the reference, and that no extra text appears in the hero. If there is no art yet, check the starting state instead: the game's name on the left, Import art on the right, nothing overlapping at 390px. Then import a disposable test image, confirm the hero updates, and open the saved copy in a clean browser to confirm the art is inside it. Fix any problems and render again. Deliver the version without the test image.

**Handoff.** Deliver `[code]-hero.html` and the two screenshots, then state the game code, storage key, whether art is embedded or waiting for Import art, and any adjustments made to it. Stage 4 copies this header and hero verbatim. Keep the reply short and spoiler-free.
