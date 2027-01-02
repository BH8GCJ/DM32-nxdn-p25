// SPDX-License-Identifier: MIT
import assert from "node:assert/strict";
import { test } from "node:test";
import { decode, empty, encode, validate } from "../static/js/codeplug/model.js";
import { decodeArea, getValue } from "../static/js/codeplug/kv.js";

test("P25 voice tones round-trip in their own records and can be cleared", () => {
 const m = empty();
 assert.equal(m.general.sigP25Begin ?? null, null);
 const tone = { dmr: 2, fm: 2, hz: [1000,0,700,0,0,0,0,0,0,0], ms: [60,20,60,0,0,0,0,0,0,0] };
 m.general.sigP25Begin = tone;
 const image = encode(m);
 assert.equal(getValue(decodeArea(image.bytes).entries, 13).length, 32);
 const reopened = decode(image);
 assert.deepEqual(reopened.general.sigP25Begin, tone);
 reopened.general.sigP25Begin.fm = 4;
 assert.ok(validate(reopened).some(e => e.field === "sigP25Begin"));
 reopened.general.sigP25Begin = null;
 assert.equal(decode(encode(reopened)).general.sigP25Begin, null);
});

test("the three P25 tones are separate records", () => {
 const m = empty();
 m.general.sigP25Begin = { dmr: 2, fm: 2, hz: [900,0,0,0,0,0,0,0,0,0], ms: [40,0,0,0,0,0,0,0,0,0] };
 m.general.sigP25End = { dmr: 2, fm: 2, hz: [700,0,0,0,0,0,0,0,0,0], ms: [40,0,0,0,0,0,0,0,0,0] };
 const image = encode(m);
 const entries = decodeArea(image.bytes).entries;
 assert.equal(getValue(entries, 13).length, 32);
 assert.equal(getValue(entries, 14).length, 32);
 assert.equal(getValue(entries, 15), null);
 assert.notDeepEqual(getValue(entries, 13), getValue(entries, 14));
 const reopened = decode(image);
 assert.deepEqual(reopened.general.sigP25End.hz.slice(0, 2), [700, 0]);
});
