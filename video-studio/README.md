# Cricket Video Studio

The daily pipeline uses a small, open-source post-production stack:

- **FFmpeg** — final encode, audio mastering, muxing and format validation.
- **whisper.cpp** — local Hindi speech transcription for long-form subtitle sidecars.
- **Auto-Editor** — controlled dead-air cleanup / pacing on rendered narration-led edits.
- **Remotion** — reusable React motion-graphics compositions (animated documentary opener).
- **HyperFrames** — HTML/CSS motion-graphics compositions (animated documentary end card).

The pipeline keeps the tools in separate jobs: Remotion and HyperFrames create branded motion-graphics segments; FFmpeg assembles them with the story render; Whisper captions the final assembled audio. Auto-Editor is used conservatively so it does not remove meaningful cricket pauses or desynchronise captions.

Licensing notes: FFmpeg's build configuration determines LGPL/GPL obligations; whisper.cpp is MIT; Auto-Editor is public domain; HyperFrames is Apache-2.0; Remotion has a separate free-license eligibility policy. Review upstream licenses before changing the project’s commercial use.
