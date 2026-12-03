# Cutout Bench design direction

## Brief
An image-removal workspace for people preparing transparent still images locally.
The job is to choose an image, inspect the cutout, and export it with confidence.
The existing citrus sample is a credited photograph; all product claims describe
the existing application. The loopback utility remains runnable. The user also
requested preparation of a public hosting package; its separate entrypoint
uses explicit server-processing copy and configured public discovery metadata.

## Three territories

| Concept | Signature moment and feeling | Anchor | Originality / fit / feasibility / portability |
| --- | --- | --- | --- |
| Contact sheet | The image sits on a photographic inspection board; a divider exposes the two treatments. Precise and tactile. | Before and after are the actual product output. | 4 / 5 / 5 / 2 |
| Darkroom tray | The subject appears in a dark processing tray, with time as the focal readout. Patient and technical. | Processing is local and takes measurable time. | 3 / 4 / 5 / 3 |
| Cut-paper studio | The subject is placed on a paper cutting mat with crop marks. Approachable and physical. | The output removes a photographic background. | 3 / 4 / 5 / 4 |

The concept is implemented as a retoucher's light table: one continuous workspace,
with a graphite image apron, compact file metadata and an integrated control rail.
The guide uses a photographic proof strip of the actual original, cutout and matte.

## Concept card
Idea: A photographic workbench where the image and its transparent result are inspected side by side.
Metaphor: A contact sheet on an image editor's desk.
Signature: A movable divider between the actual original and the cutout, with clear view modes.
Emotion: Immediate clarity and confidence.
Motion verb: Slide and settle.
Screenshot: A crisp image split by a precise divider, with an understated control rail.

## System
- Ground #f4f4f2; panel #ffffff; ink #20211f; secondary #5d605a; line #d9dbd6; accent #d85b2e.
- Type: self-hosted IBM Plex Sans at 400/500/600 for the interface, IBM Plex Mono for file and pixel metadata. Both retain their upstream licenses under static/fonts. Body 16px, task controls 14–15px, secondary metadata 12–13px.
- Grid: centered 1440px maximum; 24–40px page gutters; wide image stage and narrow control rail. A single-column phone layout preserves reading order.
- Radius: 6px for the continuous workbench, 4px for controls. Hairlines separate functional groups.
- Motion: 160–220ms ease-out for control feedback and divider feedback. The working image stays still at rest because motion would interfere with inspecting edges. Reduced-motion disables transitions and the processing spinner.
- Section plan: masthead / left-aligned task introduction / wide inspection stage + right control rail / status. On phones the rail follows the image.
- Motion stack: GSAP confirms a finished cutout with a short opacity change. Lenis handles wheel scrolling through the GSAP ticker and connects to ScrollTrigger; touch remains native and reduced motion disables the motion stack. Lenis was chosen over Locomotive Scroll because the app needs only a small, single scrolling surface, not section-based navigation. Three.js and WebGL are omitted because the image itself is the content.
- Asset provenance: existing citrus sample and cutout, credited in the help dialog. No generated people, claims, or invented projects.
- Inspection modes: original, comparison, cutout and a real alpha matte displayed as white on black. The original-pixel view keeps source pixels at one CSS pixel and allows scrolling. Downloads use the engine's unmodified RGBA result.
- Comparison signature: one slider moves a narrow opacity strip between the original on the left and the cutout on the right. The shared source/result alignment makes fine opacity visible while inspecting the color boundary. The guide includes matched native-pixel crops of the actual input/output rather than a generated illustration.
- Navigation uses a brief GSAP shutter in the same horizontal direction as the comparison divider. Reduced motion uses ordinary links. Browser-back restoration removes retained shutters.
- The shutter retains the actual aligned original, cutout and matte at the image frame's position, rather than stretching the photograph with its wipe. It uses the current comparison position and original/result image URLs. No uploaded image bytes are persisted across pages. Native-pixel zoom centers the comparison point and keeps its handle reachable at the image extremes.
- Discovery metadata uses the actual loopback origin and server port. Robots explicitly disallows indexing this local app. No public domain or deployment is claimed.
- Hosted mode derives canonical, robots and sitemap locations from an explicitly configured HTTPS origin. Indexing stays off until enabled for the chosen host. A CPU Docker/Waitress package is prepared; public deployment remains unverified.
- The guide's whole-image proofs use lightweight display previews. Native-pixel edge crops are lossless extractions from the original and actual cutout; the downloaded PNG retains original dimensions and visible pixels. Text assets negotiate gzip in both server entrypoints.
- The guide's marked rind links directly to the sample editor at source pixel (244, 392), centered at 100% scale with the same inspection ring. The dedicated state is titled “One edge, three views.” Both proof groups become in-place keyboard tabs on phones. PNG export zeros fully transparent RGB; alpha and all visible pixels are retained.
- Genericness test: the divider and checkerboard are actual editing tools, not a decorative mockup. The controlled split, file metadata, original dimensions, and edge-inspection swatches all belong to this product.

## Initial audit
- Small 10–12px uppercase labels and dense control copy reduce legibility.
- Mobile actions and swatches have small hit areas.
- Numerous green-tinted surfaces compete with the image and make controls harder to group.
- The brand and page title use heavy weights and tight tracking; the page title ends in a decorative period.
- Controls primarily change color on hover; their focus, active, error and loading states need a shared treatment.
- The image comparison is useful but lacks an explanation visible on both desktop and touch.

Unslop by Damir Sokolovsky (@heydamir), CC BY 4.0; applied as a design process, not copied as a visual identity.
