# A19 bare board estimates · 29 December 2026

Each node uses **three designs** with 60 mm across flats. Allow 60 × 69.3 mm for each bounding rectangle, including the 22 mm cutout on the carriers. The active radio board is four layers at 1.6 mm. Each of the driven and passive carriers is priced as a separate two-layer order at 0.8 mm. These estimates include laminate and fabrication only. Add components, assembly, feed hardware, fixtures, housing, shipping, duties and tax separately. No Gerbers uploaded or orders placed. The [layout](../hex64/A19-working-a16-and-fullbody.md) is preliminary.

## JLCPCB

[Instant calculator](https://cart.jlcpcb.com/quote), USD, default lead time and standard stack options, FR4, single boards, green, lead-free HASL. Pricing assumes the two distinct carriers get the same individual rate. Recheck discounts across multiple designs, the specific RF stack, drill and routing charges after DFM.

| Sets ordered | Active lot | One carrier lot | Three lots | Per set |
|---:|---:|---:|---:|---:|
| 5 | $13.10 | $3.20 | $19.50 | $3.90 |
| 20 | $40.70 | $13.60 | $67.90 | $3.40 |
| 300 | $173.00 | $102.30 | $377.60 | $1.26 |

20 covers the desktop with four spares. 300 covers 32 × 8 with 44 spares. The earlier A16 budget already includes PCB allowances and excludes the second carrier. Replace those allowances before adding electronics.

### RF laminate alternatives

Same calculator session and dimensions, with the active PCB kept on FR4. RF selections use the offered finish and nominal 0.76 mm option. Verify finished thickness including copper with the fab. See [JLCPCB RF materials](https://jlcpcb.com/news/rogers-ptfe-high-frequency-pcb-available).

| Carrier material | 5 carriers | 20 carriers | 20 sets, driven only upgraded | 20 sets, both upgraded |
|---|---:|---:|---:|---:|
| PTFE ZYF300CA-P, Dk 3.0, Df 0.0018 | $70.46 | $88.81 | $143.11 | $218.32 |
| Rogers RO4350B, Dk 3.48, Df 0.0037 | $103.46 | $130.11 | $184.41 | $300.92 |

**Keep FR4 for the first run.** The suspended 2.4 GHz rings store much of their field in air. Lower dielectric loss may help efficiency, but it can also narrow the match. The 5.8 GHz patch sits on the active PCB, so changing the carriers leaves its substrate unchanged. The off-axis peak merits a geometry and coupling study first. If evaluating alternatives, retune ring dimensions, spacing and matching for each stack. Measure worst-band match, efficiency and complex through response against an FR4 control in the same fixture.

## AISLER

[Published net Budget rates](https://community.aisler.net/t/our-simple-pricing/102) use multiples of three. For ENIG, estimate €14 + €0.130/cm² for the active job, with area charges multiplied by board count. The table omits the exact two-layer 0.8 mm service. Use two scenarios per carrier, €12 plus either €0.097/cm² (two-layer 1.6 mm proxy) or €0.156/cm² (four-layer 0.8 mm proxy). These proxies estimate cost only. Neither alternative stack is specified for the build. Confirm 35 µm copper, ENIG, actual core and antenna ground spacing with AISLER. Its [thin board notes](https://community.aisler.net/t/2-layers-0-8mm-70-m-stackup/5526) describe variable FR4 stock.

Total EUR = 38 + 41.58 × sets × (0.130 + 2 × carrier rate).

| Sets | Lower proxy | Higher proxy |
|---:|---:|---:|
| 6 | €118.83 | €148.27 |
| 18 | €280.49 | €368.81 |
| 21 | €320.91 | €423.95 |
| 258 | €3,513.76 | €4,779.62 |

These are scenarios, not guaranteed bounds. The large batch extrapolates prototype pricing. Request series pricing for production and a custom quote for any RF laminate. The finishes, quantities and currencies differ across vendors.
