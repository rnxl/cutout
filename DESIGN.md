# Cutout interface

The interface follows the requested direct background-removal flow. The user
asked to remove How it works, replace the controls with a back arrow and an
add/paste action, and add image copying.

The upload screen has a task title, Upload image, drop instruction and Paste
image. File limits and processing location sit below in quiet text. It has no
sample, guide or help navigation.

The result screen shows the transparent output on a checkerboard. The header
contains a back arrow and one compact Add image / paste another control. Copy
image and Download PNG sit immediately below the image. The image has no
inspection toolbar, settings sidebar, model selector, proof labels or metadata.
A small inline message appears only for copy feedback, errors or recovery.

White surfaces, charcoal text and one neutral action treatment keep attention
on the photograph. IBM Plex Sans is self-hosted. Rounded controls share visible
keyboard focus. Phones keep the same actions and omit the wordmark on the result
screen to leave room for the back arrow and add/paste control.

Back cancels active worker processing, revokes image URLs, clears copy feedback
and returns focus to Upload image. Images are processed locally by the browser worker. Engine preparation and
processing share one small progress message; backend selection adds no controls. A short spinner
indicates processing; reduced motion disables its animation. No scrolling or
transition libraries load in the current app.

Copy writes the actual result blob as image/png through ClipboardItem. It starts
inside the click activation, confirms success and recovers from denied or
unsupported clipboard access with an inline download instruction. Copy results
from an earlier image cannot update a replacement image's feedback.

The app states that images stay on the device, including when served from
Cloudflare Pages. Only static engine assets are downloaded. No public service
or public origin is claimed.

The retained guide and historical proof assets credit Evan-Amos's
Orange-Fruit-Pieces, CC BY-SA 3.0. They are not navigation or content in the
current app. Upstream font and vendor licenses remain in the repository.
Unslop by Damir Sokolovsky (@heydamir), CC BY 4.0, informed the design process.
