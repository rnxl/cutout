# Direct upload/result flow and image copy — 3 December 2026

The requested interface now has no How it works or Help links, no proof/example
panel, no model/options sidebar and no inspection toolbar. Upload, drop or paste
starts the existing Fast/refined pipeline. The result screen contains the
transparent image, a back arrow, compact Add image / paste another control,
Copy image and Download PNG.

Back cancels a pending request, clears the result and returns focus to Upload
image. An aborted older response cannot reopen the result screen. Invalid,
oversized and multiple-file drops are rejected before an API request. Global
file drops and keyboard image paste remain available in both states.

Copy starts navigator.clipboard.write inside the button's click activation and
supplies the actual PNG blob using ClipboardItem with image/png. The button
shows Copying, then Copied on success. Denied or unsupported clipboard access
shows an inline download fallback. Downloads remain enabled after copy errors.

## Exercised evidence

- All 37 Python tests pass, including hosted privacy text, HTTP and export checks.
- The desktop browser exercised initial and additional file selection, page-wide
  drop, automatic inference, actual PNG download, Copy image success and failures,
  paste another, keyboard paste, back, aborted processing and invalid input.
- The copy write fixture captured a native ClipboardItem with image/png. Its PNG
  bytes exactly match the downloaded engine output: 1280 × 856 RGBA, 751,517 bytes,
  SHA-256 9ce79bdb54a699c2eec105424cb2ac7a54f0598581b04223fe6028b98a8e47f2.
  Pillow verified alpha includes both 0 and 255.
- Upload and result axe scans have zero violations and zero unresolved contrast
  checks. No browser page errors were recorded.
- Phone result actions were exercised at 390px; 390px and 320px layouts have no
  horizontal overflow. Reduced-motion keyboard-paste processing also passed.

Copy/read were mocked at the browser clipboard boundary. Keyboard paste used a
synthetic ClipboardEvent. The OS clipboard was not read or overwritten, so an
actual native clipboard round trip remains unverified. The app uses the real
browser clipboard API when clicked normally, with permission and support checks.

The model and inference algorithm were unchanged. No new speed or quality claim
against remove.bg is established by this UI pass. Public deployment and Docker
remain outside the exercised scope. The previous visual score applies to the
previous interface, not this simplified version.
