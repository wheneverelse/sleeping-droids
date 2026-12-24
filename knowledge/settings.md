# Harbour settings

Read 01-launcher/CONTEXT.md. Work in 01-launcher/java/com/rexauto/port. The host tree in .local is overwritten by staging.

1. Trace a setting from GraphicsSettings.java through asCvars and write, then 02-recomp/native.patch and the actual consumer. Check preset bundles and advanced overrides. Orientation uses MainActivity directly. For FPS check both src/main.cpp under 02-recomp and pacing.patch.
2. Record what reads the value and when. Keep startup-only controls disabled in MainActivity.onBackPressed with a short explanation pointing to Display. A preference write alone does not prove the running game changed.
3. For an explicitly requested live change, verify the native setter, owning thread, synchronization and readback. Report failure and keep the prior value if rejected. Never imply live support based on a config key. Preserve the last launch preference unless the control is explicitly session-only.
4. Update SetupActivity.display, the in-game menu, and 01-launcher/CONTEXT.md together. Keep the same labels, units, allowed values and timing on both screens. Preserve debounce, immediate flush on tab exit or launch, save feedback and existing user choices. Do not change performance defaults as part of UI work.
5. Build with bash _tools/launcher.sh after Java edits or bash build.sh after native edits. Test a cold launch, rapid changes, tab switching, game launch, Back, controller focus, and return to launcher. Check live behavior during the same game session and startup-only behavior after restarting. Record evidence and remaining unknowns in 05-investigations. Keep personal captures and logs in .local.
