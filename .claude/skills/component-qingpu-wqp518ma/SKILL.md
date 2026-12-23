---
name: component-qingpu-wqp518ma
description: "Resolve exact Qingpu WQP518MA (WQP-WQP518MA) evidence: identity, LCSC code, pins, package, limits, project nets and open checks. Use whenever WQP518MA or its role, footprint, substitution or bring-up is relevant."
---

# Exact component evidence owner

Run `pnpm circuit:check`, read every local JSON record, and cite fact/source IDs with conditions and exact locators. Keep each record aligned with its inventory line and direct-routing fixture. Preserve `SOURCE UNAVAILABLE`, `UNSOURCED` and `NEEDS BENCH`; never replace exact-orderable evidence with memory, family data or same-name vendor data. A datasheet does not qualify procurement, physical fit or the circuit.

## Human component reference

- [rec-wqp518ma](/docs/components/records/wqp518ma/): Qingpu WQP518MA (3.5 mm mono panel jack, threaded bushing, 3 PCB terminals (THT))

See the [component catalog](/docs/components/catalog/) and [cross-component rules](/docs/components/integration/). The generated pages project only records selected in `circuit/publication/selection.json`; these JSON files remain the evidence source.

## Open review points

- Only a manufacturer-authored drawing on a distributor host exists; identity, pinout and dimensions stay below primary authority. Searches up to 2026-12-20 found no Qingpu-hosted drawing.
- The drawing callouts are not proven terminal sections. The pad drills are held until jacks are measured on the [tzdm-ao fit coupon](https://github.com/Takazudo/tzdm-ao/tree/ba6106f16a77505a587bb8daa672a2745f8407d5/hardware/coupons/wqp518ma-fit). Do not change them here.
- LCSC is blank on both boards: C53058333 (WQP-WQP518MA) had stock 0 and is not adopted.
- The WRL and the assembly models are built from the drawing by `hardware/shared/gen/model_geometry.py`. Nut, washer and terminal sections are trial values, not sourced dimensions.
