# P2 electronics and JLC review

Status is preliminary. Review again with the user's preferred stronger model before fabrication. No order has been placed and no checkout quote has been obtained.

## Findings

The layout has 47 electronic/test footprints. Excluding five test points and two DNP capacitors leaves 40 intended placements, including the unresolved RF inductor. Existing DRC passes connectivity and geometric rules. There is no independent schematic or ERC.

* Resolve L1, presently TUNE. Without a fitted series part the RF path is open. C13/C14 are tuning placeholders. Validate the matching network and the long switch-to-patch lines with the actual ground stack.
* Select an exact 40 MHz crystal and calculate load capacitance including stray capacitance. The present two 10 pF caps do not establish compatibility with a 15 pF-load crystal.
* Add and review USB/VBUS ESD protection. Confirm connector footprint against the exact GCT ordering suffix and its through-hole shell anchors. Check differential routing and USB reference continuity.
* Review AP2112 thermal performance. At 5 V input, 3.3 V output and 350 mA, regulator dissipation is 0.595 W. The 600 mA current rating alone does not establish safe continuous dissipation in this layout. Retain 3.3 V because the C3 requires at least 3.0 V.
* Three 10k/15k dividers target 1.98 V at the switch controls. Check input current, timing and reset state. Verify every SKY13418 pad, exposed paddle, rear-side rotation and solder-paste aperture against the manufacturer drawing.
* C3 boot pullups, reset RC, USB series resistors and supply decoupling are represented. Verify exact C3FH4 pin mapping, integrated flash connections, crystal loop, thermal-pad vias and RF supply filtering against the reference design.
* Antenna simulations used ideal lumped feeds. Switch loads, traces, solder mask and full-board coupling remain pending. DRC does not establish RF correctness.

## Current JLC costs

See jlc-live.json for live lookup timestamps, stock and price tiers. All four major candidates report Economic assembly eligibility.

| Part | LCSC | Stock | USD each at 32 units |
|---|---|---:|---:|
| ESP32-C3FH4 | C2858491 | 22146 | 1.7074 |
| SKY13418-485LF | C150871 | 3822 | 0.7435 |
| Diodes AP2112K-3.3TRG1 | C51118 | 50256 | 0.1664 |
| GCT USB4105-GF-A-120 candidate | C5184243 | 2835 | 0.7729 |
| Subtotal | | | 3.3902 |

These four parts total $108.49 for 32 boards. Reserve an assumed $0.50–1.50 per board for the crystal, buttons, LEDs, passives, matching and protection. That makes a preliminary component budget of $124.49–156.49 for 32 boards, excluding attrition and minimum purchase quantities. The remaining parts have not all been assigned purchasable MPNs.

For Economic assembly, published setup plus stencil is $9.71, extended loading $3.07 per unique type, soldering $0.0016 per joint, and placement confirmation $0.45. If there are 8–12 extended types, approximately 150–170 joints per board, and 64 QFN packages billed at $0.49 each for X-ray, the illustrative assembly subtotal is $73.76–87.07. Through-hole handling and other order-specific fees may add to this.

Combined components plus assembly budget is therefore about $198–244 for 32 boards, PLUS bare PCB fabrication, shipping, tax and any extra fees. This is a calculation with explicit assumptions, not a JLC quotation. Bare-board pricing requires an actual quote for 50 × 250 mm, four layers, the selected stack, finish and quantities. The older $3.50 bare-board estimate has not been revalidated.

The published Economic capability accepts single boards up to 470 × 500 mm, four layers, 1.6 mm and quantities up to 50. Use single boards initially. Standard assembly lists a 70 mm minimum dimension and requires rails/fiducials. A 250 mm-long board needs care when adding rails or panelizing against the nominal 250 × 250 mm panel limit. Confirm exact stack and finish eligibility in checkout. Masked and exposed versions may create separate setup costs.

## Switch 3D model

cad/models/SKY13418-485LF-provisional.wrl is a local 2 × 2 × 0.55 mm body envelope attached to U2 in both boards and in the generator. It omits terminals, exposed-pad shape and pin-1 marking. It is not a manufacturer-certified STEP model. Review its placement and replace with a verified detailed model if available. The SolidCraft selector is also a simplified envelope.

## Independent review handoff

Review the current PCB and generator from first principles. Verify pin maps against datasheets, RF impedance and loading, power/thermal behavior, decoupling, crystal load, USB protection, boot modes, package land patterns, paste/via treatment and bottom-side assembly orientation. Assign exact MPNs to all fitted parts, produce BOM/CPL and Gerbers, run ERC/DRC/DFM, then obtain a JLC quote. Record findings with severity and file locations. Do not treat successful DRC or the antenna tile simulation as electrical sign-off.

Sources consulted

* https://jlcpcb.com/help/article/pcb-assembly-price
* https://jlcpcb.com/capabilities/pcb-assembly-capabilities
* https://docs.espressif.com/projects/esp-hardware-design-guidelines/en/latest/esp32c3/esp-hardware-design-guidelines-en-master-esp32c3.pdf
* https://www.skyworksinc.com/-/media/SkyWorks/Documents/Products/701-800/SKY13418_485LF_201712F.pdf

A subsequent live calculator comparison is saved in construction.md. It supplies provisional bare-board prices and supersedes the earlier missing-fabrication-price statement for the listed options only. It is still not a Gerber-reviewed assembly quote.
