# Factory Classic display style (DM-32UV)

This optional visual style is inspired by the original radio interface, without distributing the factory firmware, its artwork or the AMBE codec. All seven menu entries have independently drawn icons (including the gold Z, antenna and wrench); the larger numeric bitmap is derived from the bundled OFL-1.1 JetBrains Mono font. The existing Pink, RadioFoundry and Centered Home styles remain selectable.

## Select on the radio

Menu → Settings → Display → Visual style → Factory Classic. Exit to Home. The style is stored in the existing style setting; choose another style to return. The Classic artwork is used on supported color displays, not the high-contrast theme.

The About page lists lyra XE1POC for DM32-NXDN-P25 alongside the upstream RadioFoundry maintainers. WG5EEK contributed Factory Classic.

## Build and install (experimental)

Use the repository's documented GCC 14.3.0 C-SKY toolchain and build from the root of this branch:

```sh
sh tools/bootstrap_toolchain.sh
sh tools/bootstrap_newlib.sh
python3 tools/build_current.py --jobs 4
```

The Full preset keeps DMR, P25, NXDN, YSF, M17 and D-STAR, with Satellite, Monitor Scan and CW off by default. Do not enable Satellite if you want M17 and D-STAR in the same build. The standard build produces a codec-free image at `build/current/build/dm32/rfoundry_dm32.bin`. For distribution, use the existing Firmware workflow's verified BIN and matching rfoundry-release/1 JSON from its artifact, or package the local build as documented in the workflow. For a custom local flasher, choose Custom local BIN, load the corresponding JSON manifest first, then the codec-free BIN. Keep the backup option enabled; never substitute a private codec-merged image. If your web flasher has no local upload option, use the documented RadioFoundry local flashing method with the correct image format, not its stock-firmware codec selector.

Keep a working firmware and codeplug backup. This source-only public variant uses different independently drawn icons from the privately hardware-tested prototype. It needs its own hardware test, and full CI validation is pending. No AMBE material or factory bitmap data is included.

## Verification

Run `make -C build/current/tests/host check-classic-ui` after building. The simulator checks that the setting survives a reboot, shows the fork and upstream credits in About, and renders the seven menu icons, RSSI and VHF/GHz tuning on both the 240×320 display and the inset geometry. The public artwork still needs verification on a physical DM-32UV.
