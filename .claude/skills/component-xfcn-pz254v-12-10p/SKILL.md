---
name: component-xfcn-pz254v-12-10p
description: "Resolve exact XFCN PZ254V-12-10P (LCSC C492422) Eurorack 10-pin unshrouded power header evidence: identity, bus pinout, body, land, limits and open checks. Use whenever PZ254V-12-10P, C492422, the P1 power header or its cable is relevant."
---

# PZ254V-12-10P evidence owner

Run `pnpm circuit:check`, read every local JSON record, and cite fact/source IDs with conditions and exact locators. Keep each record aligned with its inventory line and direct-routing fixture. Preserve `SOURCE UNAVAILABLE`, `UNSOURCED` and `NEEDS BENCH`; never replace exact-orderable evidence with memory, family data or same-name vendor data. A datasheet does not qualify procurement, physical fit or the circuit.

## Human component reference

- [rec-pz254v-12-10p](/docs/components/records/pz254v-12-10p/): XFCN PZ254V-12-10P (2x5 2.54 mm unboxed pin header, through hole, vertical)

See the [component catalog](/docs/components/catalog/) and [cross-component rules](/docs/components/integration/). The generated pages project only records selected in `circuit/publication/selection.json`; these JSON files remain the evidence source.

## Open review points

- Evidence carried over from Takazudo/tzdm-ao@ba6106f.
- Pins 1-2 carry -12 V, the red stripe side of the cable. The header has no key: a board marking must show the stripe side.
- A socket shifted by one row shorts a bus rail to GND on the header itself. Fit the cable only with the power off, and check that no pin is left outside the socket.
