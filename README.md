# tzdm-ab

Manual A/B switch with buffered outputs for Takazudo Modular (tzdm), in two variants:

| Variant | Format | Function |
| --- | --- | --- |
| [`tzdm-ab-1u`](hardware/tzdm-ab-1u/README.md) | Intellijel 1U, 6HP | One switch: IN A and IN B, a toggle, and OUT |
| [`tzdm-ab-3u`](hardware/tzdm-ab-3u/README.md) | Eurorack 3U, 3HP | Two independent switches |

The circuit and its simulation are done. The boards and panels are not designed yet. Nothing is ordered, built or measured.

- [Documentation](doc/src/content/docs/project/index.mdx). The site is not live yet ([deployment](circuit/WORKFLOW.md#deployment))
- [Shared hardware and tools](hardware/shared/README.md)
- [Workflow](circuit/WORKFLOW.md)

```sh
pnpm install
pnpm dev                       # documentation site
bash verification/validate.sh  # offline checks
bash verification/kicad.sh     # KiCad 10.0.9 checks
python3 hardware/shared/sim/run.py  # simulation: ngspice 42, downloads the TI model
node verification/browser.mjs  # 3D viewers and page screenshots, after pnpm build; needs Playwright
```
