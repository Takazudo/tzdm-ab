---
name: component-yageo-rc-l-resistors
description: "Resolve the exact YAGEO RC_L thick-film resistors RC0603FR-07470RL, RC0603FR-074K7L, RC0603FR-0710KL, RC0603FR-071ML, RC0603FR-0710ML and RC1206FR-071KL. Use whenever one of these MPNs or LCSC IDs, a resistor rating, TCR, placement or substitution is relevant."
---

# YAGEO RC_L resistor evidence owner

Run `pnpm circuit:check`, read every local JSON record, and cite fact/source IDs with conditions and exact locators. Keep each record aligned with its inventory line and direct-routing fixture. Preserve `SOURCE UNAVAILABLE`, `UNSOURCED` and `NEEDS BENCH`; never replace exact-orderable evidence with memory, family data or same-name vendor data. A datasheet does not qualify procurement, physical fit or the circuit.

## Human component reference

- [rec-rc0603fr-0710kl](/docs/components/records/rc0603fr-0710kl/): YAGEO RC0603FR-0710KL (R0603)
- [rec-rc0603fr-071ml](/docs/components/records/rc0603fr-071ml/): YAGEO RC0603FR-071ML (R0603)
- [rec-rc0603fr-074k7l](/docs/components/records/rc0603fr-074k7l/): YAGEO RC0603FR-074K7L (R0603)
- [rec-rc0603fr-07470rl](/docs/components/records/rc0603fr-07470rl/): YAGEO RC0603FR-07470RL (R0603)
- [rec-rc0603fr-0710ml](/docs/components/records/rc0603fr-0710ml/): YAGEO RC0603FR-0710ML (R0603)
- [rec-rc1206fr-071kl](/docs/components/records/rc1206fr-071kl/): YAGEO RC1206FR-071KL (R1206)

See the [component catalog](/docs/components/catalog/) and [cross-component rules](/docs/components/integration/). The generated pages project only records selected in `circuit/publication/selection.json`; these JSON files remain the evidence source.

## Open review points

- The 0603 records are carried over from Takazudo/tzdm-ao@ba6106f. RC0603FR-07470RL and RC1206FR-071KL come from the same data sheet.
- The 1 kOhm output resistor is 1206 for its 0.25 W rating: a shorted output puts 0.14 W into it (hardware/shared/sim/results.json).
- If both toggle contacts touch, each 470 Ohm resistor can take 0.21 W for that moment. Its continuous rating is 0.1 W, and the data sheet gives no pulse limit that applies.
