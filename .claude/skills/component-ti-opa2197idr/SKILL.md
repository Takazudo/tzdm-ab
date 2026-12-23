---
name: component-ti-opa2197idr
description: "Resolve exact Texas Instruments OPA2197IDR evidence: identity, LCSC code, pins, package, limits, project nets and open checks. Use whenever OPA2197IDR or its role, footprint, substitution or bring-up is relevant."
---

# OPA2197IDR evidence owner

Run `pnpm circuit:check`, read every local JSON record, and cite fact/source IDs with conditions and exact locators. Keep each record aligned with its inventory line and direct-routing fixture. Preserve `SOURCE UNAVAILABLE`, `UNSOURCED` and `NEEDS BENCH`; never replace exact-orderable evidence with memory, family data or same-name vendor data. A datasheet does not qualify procurement, physical fit or the circuit.

## Human component reference

- [rec-opa2197idr](/docs/components/records/opa2197idr/): Texas Instruments OPA2197IDR (SOIC-8 (D))

See the [component catalog](/docs/components/catalog/) and [cross-component rules](/docs/components/integration/). The generated pages project only records selected in `circuit/publication/selection.json`; these JSON files remain the evidence source.

## Open review points

- One section drives one OUT jack. On the 1U board the second section is a follower on GND.
- The data sheet is the same document as for the OPA4197 of tzdm-b-mult (SBOS737C). The rows here were read again for the dual part in the D package.
- TI does not allow its SPICE model to be redistributed. `hardware/shared/sim/run.py` downloads it and checks its hash; never commit the model.
