// SPDX-License-Identifier: MIT
import { test } from "node:test";
import assert from "node:assert/strict";
import {
	availableModules, customFirmwareRelease, isStandardPreset, localBuildCommand, moduleEnabled, moduleOmissions, releasePreset,
} from "../static/js/flasher/custommodes.js";

const binaryModes = "DMR,FM,P25,NXDN,YSF,M17,DSTAR,APRS,MDC1200,RSSI_GRAPH";
const oldRelease = { variant: "full", version: "old", features: binaryModes };
const full = { variant: "full", version: "current", features: binaryModes, off: "CW,MONITOR_SCAN" };
const monitor = { ...full, variant: "modes-monitor-scan", features: binaryModes + ",MONITOR_SCAN", off: "CW" };
const cw = { ...full, variant: "modes-cw", features: binaryModes + ",CW", off: "MONITOR_SCAN" };
const tools = { ...full, variant: "modes-monitor-scan-cw", features: binaryModes + ",MONITOR_SCAN,CW", off: "" };
const releases = [full, monitor, cw, tools];

test("new selections use merged defaults while old firmware retains its switches", () => {
	assert.deepEqual(moduleOmissions(), new Set(["satellite"]));
	assert.equal(localBuildCommand(moduleOmissions()), "python3 tools/build_current.py");
	const omitted = moduleOmissions(oldRelease.off, oldRelease.features);
	assert.deepEqual(omitted, new Set(["monitor-scan", "cw", "pocsag-tx", "satellite"]));
	assert.equal(customFirmwareRelease([oldRelease], omitted), oldRelease);
	assert.equal(customFirmwareRelease(releases, omitted), full);
	assert.equal(localBuildCommand(omitted), "python3 tools/build_current.py --without monitor-scan --without cw --without pocsag-tx");
	assert.equal(availableModules([oldRelease]).some(([id]) => id === "monitor-scan" || id === "cw" || id === "satellite"), false);
	assert.deepEqual(availableModules([full]).slice(-2).map(([id]) => id), ["monitor-scan", "cw"]);
});

test("each tool is independent, and upgrades match the exact compiled switches", () => {
	for (const expected of releases) {
		const omitted = moduleOmissions(expected.off, expected.features);
		assert.equal(customFirmwareRelease(releases, omitted), expected);
	}
	const omitted = moduleOmissions([], tools.features);
	assert.equal(customFirmwareRelease([full, monitor, cw], omitted), undefined);
	assert.equal(localBuildCommand(omitted), "python3 tools/build_current.py --without pocsag-tx");
});

test("existing dependencies still take effect when opting into the RX tools", () => {
	const omitted = new Set(["p25", "nxdn", "ysf", "aprs", "cw", "satellite"]);
	for (const mode of ["p25", "dstar", "m17", "mdc1200", "cw", "pocsag-tx"]) assert.equal(moduleEnabled(mode, omitted), false);
	assert.equal(moduleEnabled("monitor-scan", omitted), true);
	assert.equal(localBuildCommand(omitted), "python3 tools/build_current.py --without p25 --without nxdn --without ysf --without aprs --without cw");
});


test("satellite selects the dedicated build and excludes M17 and D-STAR", () => {
	const satellite = { ...full, variant: "modes-p25-nxdn-ysf-satellite",
		features: "DMR,FM,P25,NXDN,YSF,APRS,MDC1200,RSSI_GRAPH,SATELLITE_TLE", off: "M17,DSTAR,CW,MONITOR_SCAN" };
	const omitted = moduleOmissions(full.off, full.features);
	omitted.delete("satellite");
	assert.equal(moduleEnabled("m17", omitted), false);
	assert.equal(moduleEnabled("dstar", omitted), false);
	assert.equal(customFirmwareRelease([full, satellite], omitted), satellite);
	assert.equal(localBuildCommand(omitted), "python3 tools/build_current.py --without monitor-scan --without cw --without pocsag-tx --with satellite");
	assert.equal(availableModules([satellite]).at(-1)[0], "satellite");
});

test("merged full and satellite packages match the exact module selections", () => {
	const standard = { ...tools, variant: "full", features: tools.features + ",POCSAG_TX" };
	const satellite = { ...standard, variant: "satellite",
		features: standard.features.replace(",M17,DSTAR", "") + ",SATELLITE_TLE", off: "M17,DSTAR" };
	for (const release of [standard, satellite]) {
		assert.ok(isStandardPreset(release.variant));
		const omitted = moduleOmissions(release.off, release.features);
		assert.equal(customFirmwareRelease([standard, satellite], omitted), release);
	}
	assert.equal(localBuildCommand(moduleOmissions(satellite.off, satellite.features)),
		"python3 tools/build_current.py --without m17 --without dstar --with satellite");
	assert.equal(isStandardPreset("experimental"), false);
	assert.equal(isStandardPreset("satellite-experimental"), false);
	assert.equal(releasePreset("experimental"), "full");
	assert.equal(releasePreset("satellite-experimental"), "satellite");
	assert.equal(releasePreset("satellite"), "satellite");
});
