// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (c) 2026 lyra XE1POC
#include "dv_data.h"
#include "dv_frame.h"

#include <assert.h>
#include <stdio.h>
#include <string.h>

static dstar_position_result_t parse(const char *line, const char *source, int32_t *lat, int32_t *lon)
{
	return dstar_position_parse((const uint8_t *)line, strlen(line), source, lat, lon);
}

static void test_gpsa(void)
{
	// Fixed wire fixture from the independently checked TX GPS-A regression.
	static const char packet[] = "$$CRC7A44,XE1POC>APRS,DSTAR*:!1929.00N/09852.00W[\r";
	int32_t lat = 1, lon = 2;
	assert(parse(packet, "XE1POC", &lat, &lon) == DSTAR_POSITION_FIX);
	assert(lat == 194833333 && lon == -988666666);
	assert(parse(packet, "N0CALL", &lat, &lon) == DSTAR_POSITION_NONE);
	assert(parse(packet, "", &lat, &lon) == DSTAR_POSITION_NONE);
	assert(parse(packet, "????????", &lat, &lon) == DSTAR_POSITION_NONE);

	char bad[sizeof packet];
	memcpy(bad, packet, sizeof bad);
	bad[8] = '5';
	assert(parse(bad, "XE1POC", &lat, &lon) == DSTAR_POSITION_NONE);
	for (size_t n = 0; n < sizeof packet - 1u; n++)
		assert(dstar_position_parse((const uint8_t *)packet, n, "XE1POC", &lat, &lon) == DSTAR_POSITION_NONE);
	uint8_t wire[DSTAR_DPRS_BYTES];
	unsigned length = dstar_dprs_packet(wire, (const uint8_t *)"N0CALL  ", "!0000.00N/00000.00E[");
	assert(dstar_position_parse(wire, length, "N0CALL", &lat, &lon) == DSTAR_POSITION_FIX && lat == 0 && lon == 0);
	length = dstar_dprs_packet(wire, (const uint8_t *)"N0CALL  ", "!9160.00N/18100.00E[");
	lat = 123; lon = 456;
	assert(dstar_position_parse(wire, length, "N0CALL", &lat, &lon) == DSTAR_POSITION_NONE && lat == 123 && lon == 456);
	length = dstar_dprs_packet(wire, (const uint8_t *)"N0CALL-7", "!0000.00N/00000.00E[");
	assert(dstar_position_parse(wire, length, "N0CALL", &lat, &lon) == DSTAR_POSITION_FIX);
	assert(dstar_position_parse(wire, length, "N0CAL", &lat, &lon) == DSTAR_POSITION_NONE);
	length = dstar_dprs_packet(wire, (const uint8_t *)"N0CALL-X", "!0000.00N/00000.00E[");
	assert(dstar_position_parse(wire, length, "N0CALL X", &lat, &lon) == DSTAR_POSITION_FIX);
	// APRS101 chapter 9's compressed example, enclosed in a GPS-A report.
	length = dstar_dprs_packet(wire, (const uint8_t *)"N0CALL  ", "=/5L!!<*e7>7P[");
	assert(dstar_position_parse(wire, length, "N0CALL", &lat, &lon) == DSTAR_POSITION_FIX);
	assert(lat == 495000000 && lon == -727500039);
	length = dstar_dprs_packet(wire, (const uint8_t *)"N0CALL  ", "=/5L$!<*e7>7P[");
	assert(dstar_position_parse(wire, length, "N0CALL", &lat, &lon) == DSTAR_POSITION_FIX);
	length = dstar_dprs_packet(wire, (const uint8_t *)"N0CALL  ", "!1929.00N/09852.00W[$");
	assert(dstar_position_parse(wire, length, "N0CALL", &lat, &lon) == DSTAR_POSITION_FIX);
	uint8_t joined[2 * DSTAR_DPRS_BYTES];
	memcpy(joined, wire, 12);
	memcpy(joined + 12, wire, length);
	assert(dstar_position_parse(joined, length + 12u, "N0CALL", &lat, &lon) == DSTAR_POSITION_NONE);
	length = dstar_dprs_packet(wire, (const uint8_t *)"N0CALL  ", "@011225z1929.00N/09852.00W[");
	assert(dstar_position_parse(wire, length, "N0CALL", &lat, &lon) == DSTAR_POSITION_FIX);
	assert(lat == 194833333 && lon == -988666666);
}

static void test_nmea(void)
{
	static const char rmc[] = "$GPRMC,123519,A,4807.038,N,01131.000,E,022.4,084.4,230394,003.1,W*6A\r";
	int32_t lat = 1, lon = 2;
	assert(parse(rmc, "N0CALL", &lat, &lon) == DSTAR_POSITION_FIX);
	assert(lat == 481173000 && lon == 115166666);
	assert(parse(rmc, "", &lat, &lon) == DSTAR_POSITION_NONE);
	assert(parse("$GPRMC,123519,V,,,,,,,230394,,,N*51\r", "N0CALL", &lat, &lon) == DSTAR_POSITION_NO_FIX);
	assert(parse("$GPGGA,123519,,,,,0,00,99.9,,,,,,*7C\r", "N0CALL", &lat, &lon) == DSTAR_POSITION_NO_FIX);
	assert(parse("$GPRMC,123519,X,,,,,,,230394,,,N*5F\r", "N0CALL", &lat, &lon) == DSTAR_POSITION_NONE);
	assert(parse("$GPGGA,123519,,,,,,00,99.9,,,,,,*4C\r", "N0CALL", &lat, &lon) == DSTAR_POSITION_NONE);
	assert(parse("$GPGGA,123519,0000.000,N,00000.000,E,1,08,0.9,0.0,M,0.0,M,,*7E\r", "N0CALL", &lat, &lon) == DSTAR_POSITION_FIX);
	assert(lat == 0 && lon == 0);
	char bad[sizeof rmc];
	memcpy(bad, rmc, sizeof bad);
	bad[sizeof bad - 3u] = 'B';
	assert(parse(bad, "N0CALL", &lat, &lon) == DSTAR_POSITION_NONE);
	assert(parse("$GPRMC,123519,A,4807.038,N,01131.000,E", "N0CALL", &lat, &lon) == DSTAR_POSITION_NONE);
	assert(parse("$GPRMC,,,,*00\r", "N0CALL", &lat, &lon) == DSTAR_POSITION_NONE);
}

int main(void)
{
	test_gpsa();
	test_nmea();
	puts("D-STAR GPS-A/NMEA metadata tests passed");
	return 0;
}
