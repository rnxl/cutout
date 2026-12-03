# Cutout design direction

Cutout removes a photograph's background with one action. Drop an image anywhere,
choose Upload image, or paste it; processing begins automatically. The result
opens in Cutout view with Download PNG first. Model selection and refinement
remain available inside the collapsed Options disclosure.

## Composition

The opening screen pairs a plain task statement and a real photographic example
with one upload panel. The example's aligned Original, Matte and Cutout layers
show what the product does. It opens the actual sample only when selected.
On a phone, the upload action precedes the example. Lightweight display previews
load initially; the full sample and lossless output load on demand.

After processing, the photograph occupies a neutral inspection frame. On desktop,
download and optional settings sit beside it. On phones, download follows the
result and its status, before inspection tools. Upload another is secondary;
dropping and pasting also replace the current image.

The name is Cutout throughout the product, guide, error page and server identity.
No domain ownership or public deployment is implied by the name.

## Visual system

- Ground #f4f4f2, white panels, dark neutral ink and graphite image surrounds.
  Restrained sage signals selection; the photograph supplies the color.
- Self-hosted IBM Plex Sans 400/500/600 for interface text and IBM Plex Mono for
  file and pixel metadata. Upstream font licenses remain under static/fonts.
- A 1240px entry composition and a wider result frame use consistent gutters,
  thin functional dividers, quiet borders and small control radii.
- Original, comparison, cutout and matte modes inspect the actual output.
  The comparison strip holds a narrow alpha view between the aligned source and
  result. The guide presents these proofs in Original, Matte, Cutout order.
- The guide's marked rind opens the same source pixel at 100% scale. Its crops
  are lossless extractions from the actual source and result. Full PNG exports
  preserve alpha and all visible pixels; fully transparent RGB is cleared.

## Interaction and motion

File dragging shows a page-wide drop cue. Leaving, cancelling or dropping clears
it. Invalid formats, oversized files and multiple-image drops produce inline
feedback before an API request. Keyboard paste works independently of the Paste
image button's clipboard permission; denied access provides a keyboard fallback.

A short GSAP scan reveals the aligned result without delaying download. Changing
view, replacing the image or selecting reduced motion cancels the scan. Page
navigation uses the same aligned Original/Matte/Cutout treatment. Reduced motion
uses immediate states and ordinary links. Lenis handles wheel scrolling through
the GSAP ticker; touch scrolling remains native. The working image is still at
rest so edge inspection remains useful.

The first keyboard stop is a skip link. Controls retain visible focus. Status
updates use a polite live region; the decorative drag overlay stays out of the
accessibility tree. Guide proofs use keyboard tabs on phones.

## Runtime and provenance

The loopback app says processing runs on this computer and blocks indexing.
Hosted mode states that images are processed on the server. Its canonical,
robots and sitemap derive from an explicitly configured HTTPS origin; indexing
stays disabled until enabled for a real host. The CPU hosting package is prepared
but has not been publicly deployed or exercised as a Docker container.

The citrus photograph is Evan-Amos's Orange-Fruit-Pieces, CC BY-SA 3.0, resized
and composited on a sage background. Attribution and source links appear in the
guide and help dialog. Product proof uses actual model output rather than an
invented result. Vendored GSAP and Lenis retain their upstream notices.

Unslop by Damir Sokolovsky (@heydamir), CC BY 4.0, was applied as a design process.
