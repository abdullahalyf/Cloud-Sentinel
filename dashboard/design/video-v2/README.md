# Demo video v2 graphics

Export canvas is 1920×1080. Motion clips are silent H.264 MP4s, each four seconds.

| Placement | Graphic | Motion |
| --- | --- | --- |
| Opening, before Fleet Overview | [Title card](01-title.png) | Hold through the title narration |
| After Beta is paused and its verdict opens | [Seen before](02-seen-before.png) | [Highlight clip](02-seen-before.mp4) |
| After the memory edit and resume | [n8n/Slack alert](03-alert.png) | [Alert clip](03-alert.mp4) |
| Closing, after the ROI dashboard | [Results](04-results.png) | Hold while narrating the benchmarks |

The incident highlight uses Agent Detail captured against the local CloudSentinel backend with synthetic agents and a deterministic local judge fixture. The alert card uses the delivery image from `integrations/n8n/slack-delivery.jpg`. The image shows only the synthetic alert messages and contains no personal identifiers or webhook addresses. The results card is an exact copy of the deck’s slide 6 export, with all source footnotes visible.

The current stills use the CloudSentinel breaker mark and Geist type. The motion clips are archival exports from the earlier review. Review overlays against the video v1 master during editing. No v1 video master or overlays are tracked in this checkout.

To preview the HTML, run `python -m http.server 18022 -d dashboard/design` from the repository root and open `/video-v2/01-title.html`, `/video-v2/02-seen-before.html` or `/video-v2/03-alert.html`. For still exports, render at 1920×1080 with reduced motion. For motion exports, sample the CSS animation at 24 frames per second for four seconds and encode to H.264 with YUV 4:2:0.
