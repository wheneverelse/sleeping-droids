---
status: verified
---
# Runtime option readback on Odin 3 Portal

Tested the multiline editor and startup panel on the installed Android build. Added a second line using Add line and a third using Enter. Saved and reopened all three. A duplicate key produced an inline line number and prevented saving. Verified that the keyboard leaves the editor and Save options accessible.

From Back in game, Runtime options showed exact native matches for vsync=true and present_effect=bilinear and an unknown test key as Not detected. Scrolled through the launch list and checked scale, dimensions and readback flags. Returned to the launcher, restored the original overrides, restarted the game and checked the panel again. This verifies startup readback only. No performance conclusions follow from startup FPS.

[Live settings review](I-002.md) remains a separate task.
