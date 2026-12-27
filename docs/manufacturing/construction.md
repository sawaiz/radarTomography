# Construction cost comparison

JLC online calculator checked 2026-12-27. Fifty boards per design, FR4, 1.6 mm, green, lead-free HASL, 1 oz outer copper, default fabrication time. Four-layer options use 0.5 oz inner copper and unspecified standard stack. No Gerbers uploaded. Prices exclude components, assembly, interconnects, shipping and tax. Calculator estimates need confirmation against fabrication files and the required RF stack.

| Construction | Bare PCB total for 50 modules | Per module |
|---|---:|---:|
| 50 × 250 mm four layers, 0.25 mm vias | $161.89 | $3.24 |
| Same four layers, redesigned 0.30 mm vias | $110.20 | $2.20 |
| 50 × 250 mm two layers, 0.25 mm vias | $133.87 | $2.68 |
| Same two layers, redesigned 0.30 mm vias | $66.20 | $1.32 |
| Two-layer antenna above plus assumed 50 × 50 mm four-layer radio, 0.25 mm vias | $149.11 | $2.98 |

The small four-layer radio board alone quoted $82.91 for 50. Its 50 × 50 mm size is a planning assumption, not an existing layout. The split cost adds $66.20 + $82.91, before eight RF interconnects per module and mechanical attachment. This is only $12.78 less per batch than the current 0.25 mm four-layer option and costs $38.91 more than the four-layer 0.30 mm alternative. Exact assembly pricing can also change.

Selecting 0.25 mm vias triggered high-precision surcharges and Kelvin testing, plus plugged vias for two layers. The current CAD uses 0.25 mm drills and 0.50 mm pads. Increasing drill sizes requires rerouting/DRC and exposed-pad solder-wicking review. It is not a fabrication-order substitution.

A single two-layer board is worth prototyping if minimum recurring cost is the priority. Its rear layer must combine patch ground with circuitry and RF feeds. Routes or antipads can interrupt the antenna return plane, and the four-layer layout cannot simply be flattened. Patch-to-ground distance also changes from the modeled 1.2906 mm to the actual two-layer substrate spacing. Recalculate and simulate dimensions, launches and coupling.

A two-layer antenna board plus small four-layer radio improves modularity and concentrates expensive circuitry on a small board. Eight RF transitions need defined impedance and ground returns. A solid ground back face also conflicts with running eight feed traces to one small central daughterboard unless the feed architecture is redesigned. Long pin headers are not an established RF solution. Coax cables/connectors add parts, labor and phase stability requirements. Two large stacked two-layer boards are another option, but cost at least two large PCB sets before interconnects and have an additional uncontrolled air gap unless mechanically defined.

Recommendation is to first check whether 0.30 mm vias can be used in the existing four-layer design. The potential $51.69 saving per fifty boards exceeds the further $44 saving from moving that design to two layers. Keep the split design as a modular development option rather than assuming it is cheapest. No architecture change has been applied to P2.

Source https://cart.jlcpcb.com/quote
