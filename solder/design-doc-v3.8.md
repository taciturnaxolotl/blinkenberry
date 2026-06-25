# RP2350 Custom Development Board
 
**Design Specification & Decision Log — v3.8**

*Multi-Purpose Robotics Platform*

Author: Kieran | Date: February 2026 | Planned Quantity: 5 boards

> **v3.8 input-stage upgrade.** Replaces the Stage-1 buck (TPS54331, 30V abs-max) with the **LMR16030SDDAR (60V abs-max)** and the input TVS (SMBJ18A, 18V standoff) with the **SMBJ24A (24V standoff / 38.9V clamp)** — removing the only flagged power-section risk in v3.7: the SMBJ18A's 18V standoff sat just 0.4V above the 17.6V 4S-LiHV peak, and its 29.2V clamp sat just 0.8V under the TPS54331's 30V abs-max. The new pair clears the LiHV peak by 6.4V and clamps ~21V under the 60V abs-max. Everything downstream of VPWR (OR-ing, PD, 3.3V buck, MCU, comms) is unchanged. Changes flagged inline.
> 
> **v3.7 design-review revision.** Resolves issues found in audit of v3.5: added required QSPI boot flash and 12MHz USB crystal; swapped CAN transceiver to FD-rated MCP2562FD; added USB-C receptacle + USB ESD; reworked power OR-ing to a correct 3-FET topology with deterministic battery-priority (PD capped at 9V); swapped input TVS to SMBJ18A (clamp under buck abs-max); replaced 3.3V LDO with a 2A buck; corrected battery-ADC divider; fixed CAN-activity LED drive; scrubbed stale BMI270 references (IMU is LSM6DSOX). Changes are flagged inline.
 
---
 
## 1. Project Overview
 
A compact, modular RP2350-based development board designed to serve as the brain of multiple robotics projects. It also serves as a wifi / ble experimentation platform
 
The board acts as a signal processing hub for logic and communication only. Motor controllers (ODrive, VESC, Moteus etc.) are powered directly from the battery via a per-project pigtail harness — the devboard carries no motor current at all. This keeps the devboard thermally clean and adaptable regardless of motor type per project.
 
**Core design goals:**
 
- 50×50mm square with 30.5mm M3 mounting pattern (flight stack convention)
- XT-30 battery input and USB PD as dual logic power inputs, OR-ed automatically — no high-current passthrough
- CAN bus and RS485 as primary motor communication interfaces — no onboard motor drivers
- RP2350B as MCU with ESP32-C6 as a co-equal wireless and security research coprocessor
- Designed for small-batch JLCPCB assembly with commonly available components
 
---
 
## 2. Form Factor & Mechanical
 
**Board dimensions:** 50×50mm square. Sits comfortably in the common flight stack range (45–65mm), large enough for easy hand soldering, compact enough to integrate into most robot builds.
 
**Mounting pattern:** Four M3 holes at 30.5×30.5mm centre spacing, centred on the board. Matches standard flight controller stack convention — compatible with M3 standoff hardware, vibration dampeners, and mounting plates.
 
**Connector placement:**
 
- XT-30 and USB-C on opposite short edges — separated power inputs route cleanly to OR-ing circuit
- CAN and RS485 headers on one long edge (motor-facing side)
- GPIO breakout headers on remaining edges
- SWD and programming buttons accessible from one corner
 
---
 
## 3. MCU — RP2350B
 
The **RP2350B** variant is selected over the standard RP2350A. The B variant provides 48 GPIO vs 30 on the A, which is necessary given the number of dedicated peripheral pins required:
 
| Function | Pins |
|---|---|
| ESP32-C6 SPI (MOSI, MISO, SCK, CS, INT, handshake) | 6 |
| ESP32-C6 control (EN, BOOT) | 2 |
| CAN controller SPI (MOSI, MISO, SCK, CS, INT) | 5 |
| RS485 UART (TX, RX, DE/RE) | 3 |
| LSM6DSOX IMU I2C (SDA, SCL) | 2 |
| MicroSD SPI (MOSI, MISO, SCK, CS) | 4 |
| Buttons (BOOT, RESET, USER) | 3 |
| SWD (SWDIO, SWDCLK) | 2 |
| LEDs, battery ADC | 3 |
| **Reserved total** | **~30** |
 
Remaining ~18 GPIO broken out to headers for project-specific use. Several PWM-capable GPIO should be clearly labelled in the breakout for future I2S or audio use (relevant to the violin project). A full pin allocation map must be completed before schematic work begins.
 
**SPI bus assignment:** MicroSD and CAN controller share SPI0; ESP32-C6 gets dedicated SPI1. This prevents bus contention and allows both to operate independently. Assign deliberately during pin allocation — do not leave to router.
 
**ESP32-C6 control lines:** Two GPIO from RP2350 connect to ESP32-C6 EN and BOOT pins. This allows the RP2350 to hard-reset and bootstrap the ESP32-C6 programmatically — useful for remote firmware updates to the wireless subsystem without physical access.
 
The RP2350's PIO state machines are a core reason for selection — cycle-accurate timing for motor signals and custom protocols without CPU overhead.

**External QSPI boot flash (REQUIRED):** The RP2350**B** is flashless — the trailing `0` denotes no internal non-volatile memory (the 2MB-stacked variants are RP235**4**). It has no internal program store and **will not boot without an external QSPI flash**; the bootrom loads and executes application code from it over the dedicated QSPI bus (QSPI_SD0–3, QSPI_SCLK, QSPI_CS#). A **W25Q128JVSIQ (C113767)**, 128Mbit / 16MB SPI NOR in SOIC-8, is selected — within the RP2350's 16MB addressable QSPI limit and large enough for dual-core application code plus assets. Decouple with 100nF at the flash VCC pin; the QSPI lines need no series termination at these lengths but should be kept short and length-balanced under the MCU.

**12MHz crystal (REQUIRED for USB):** The internal ROSC/LPOSC do not meet USB 1.1 frequency tolerance, so a precision external reference is mandatory — and USB is central to this board (USB-PD sink, native BOOTSEL enumeration, and the USB-CDC→UART bridge that flashes the ESP32-C6). A **12MHz crystal (ABM8-12.000MHZ-12-B1U-T, C1986854; ±10ppm, 12pF, SMD 3.2×2.5mm)** drives XIN/XOUT and feeds the PLLs that synthesize the 48MHz USB clock and the up-to-150MHz system clock. Two load caps sized for the 12pF C_L: C = 2×(C_L − C_stray) ≈ 2×(12 − ~3) = ~18pF each (verify against final layout stray); 1MΩ damping resistor not required for the RP2350 oscillator but keep XIN/XOUT traces short and guarded by ground.
 
---
 
## 4. Wireless Architecture
 
### 4.1 ESP32-C6 as Co-Equal Coprocessor
 
The ESP32-C6 is not a peripheral modem — it is a co-equal processor with its own domain: all wireless communication including security research tooling. The RP2350 handles robot control logic. The two communicate over SPI with a defined message protocol.
 
This architecture was chosen over ESP-AT firmware deliberately. ESP-AT locks the ESP32-C6 into a command/response modem model that prevents raw radio access. Custom ESP-IDF firmware enables:
 
- WiFi promiscuous mode (passive 802.11 packet capture)
- Raw 802.11 frame injection
- BLE passive sniffing and active scanning
- Monitor mode and channel hopping
- Concurrent or switchable WiFi 6 and BLE 5.3 operation
 
### 4.2 Inter-Processor Communication
 
SPI is preferred over UART for the RP2350↔ESP32-C6 link — faster, more deterministic, and the ESP32-C6 supports SPI slave mode. A message framing protocol with typed messages, checksums, and flow control must be defined before firmware development begins.
 
### 4.3 ESP32-C6 Programming Interface
 
The RP2350 acts as a USB-UART bridge for flashing the ESP32-C6, using one of its cores to pipe USB CDC (virtual serial port) to UART1 (GPIO24 TX / GPIO31 RX). GPIO25 is reserved exclusively for LED5 / BOOTSEL OTP — it was originally assigned to UART1 RX but moved to GPIO31 to avoid conflict. From the PC, esptool.py sees a standard serial port and flashes the ESP32-C6 exactly as if it were connected via a native USB-UART adapter.

**Pass-through flashing wiring locked in schematic:**
- RP2350 **GPIO24** → net `ESP_TXD` → ESP32-C6 **RXD0** (U8 pin 30). This is RP transmit into the ESP ROM bootloader.
- RP2350 **GPIO31** ← net `ESP_RXD` ← ESP32-C6 **TXD0** (U8 pin 31). This is ESP transmit back to the RP USB-CDC bridge.
- RP2350 native USB D+/D− routes through 27Ω series resistors to the USB-C connector, so the host enumerates the RP2350 as the USB CDC bridge.
 
The DTR and RTS USB control lines are mapped in RP2350 bridge firmware to the two ESP32-C6 control nets: RP2350 **GPIO14** → `ESP_EN` → ESP32-C6 **EN** (chip enable / reset, U8 pin 8), and RP2350 **GPIO15** → `ESP_BOOT` → ESP32-C6 **IO9** (BOOT strap, U8 pin 23). Both nets have 10kΩ pull-ups so the ESP32-C6 boots normally by default; the RP2350 actively pulls them low/high in the esptool reset sequence. esptool.py toggles these automatically as part of its standard handshake — the ESP32-C6 resets into flash mode without any manual button pressing. *(The "GPIO13/14" in v3.5 was ambiguous; the controlled pins are the ESP32-C6's EN and IO9 boot-strap; the RP2350-side GPIO are now concretely assigned as GPIO14/GPIO15 in the schematic.)*
 
The RP2350 must be running bridge firmware (not robot control firmware) during flashing. This is not a practical limitation since wireless firmware updates would never occur during field operation. A dedicated button or USB descriptor can be used to switch the RP2350 into bridge mode.
 
This eliminates the need for a separate USB-UART adapter on the bench and makes the ESP32-C6 feel like a first-class programmable device. The Raspberry Pi pico-examples repo includes a working USB-CDC to UART bridge reference implementation.
 
### 4.4 Module Selection
 
The **ESP32-C6-MINI-1** is selected. Key reasons:
 
- **Compact footprint (13.2 × 16.6mm)** — the WROOM-1 (25.5 × 18mm) would consume half the board width on a 50×50mm design. The MINI-1 leaves adequate room for the RP2350B, regulators, and connectors.
- **Integrated PCB antenna** — no external antenna or u.FL pigtail required. Simpler BOM, works out of the box. The MINI-1U (u.FL connector variant) was considered for robot builds with enclosures but rejected since the PCB antenna is adequate for open robotics use; the MINI-1U requires an external antenna always connected and adds unnecessary complexity.
- **53 castellated pins** — exposes more GPIO than the WROOM-1's 29 pins, giving more routing flexibility despite the smaller footprint.
- **In-package flash (4MB or 8MB)** — sufficient for custom ESP-IDF firmware; packet capture logs route to the RP2350's MicroSD rather than ESP32-C6 flash.
 
**Antenna keepout:** No copper pours, vias, or components may be placed in the keepout zone under and around the PCB antenna overhang. Enforce this as a keepout region in KiCad before placing any other components.
 
The Murata Type 1DX (too locked-down for security research) and CYW43439 (difficult sourcing and antenna routing) were evaluated and rejected.
 
---
 
## 5. Power Architecture
 
### 5.1 Design Philosophy
 
The devboard is a **logic and signal hub only** — it carries no motor current. Motor controllers (ODrive, VESC, Moteus, etc.) are large standalone boards with their own power inputs; they connect directly to the battery via a per-project pigtail harness, completely bypassing the devboard. This is the same pattern used in drone flight stacks: the FC powers from USB or battery for logic, while ESCs connect directly to the battery for motor power.
 
The devboard has two logic power inputs — XT-30 (field use) and USB PD (bench/demo use) — with automatic OR-ing between them. Both sources feed only the onboard regulators; neither carries more than ~1–2A.
 
### 5.2 Input Sources
 
| | 4S LiPo (XT-30) | USB Power Delivery | Target |
|---|---|---|---|
| Voltage | 13.2–16.8V (LiHV peak 17.6V) | 9V negotiated (fixed PDO) | Auto-OR |
| Use case | Field / robot operation | Bench / demo use | Auto-select |
| Motor power | **No — direct battery pigtail** | No | — |
| Max current | ~1–2A (logic only) | ~1–2A (logic only) | — |

*PD voltage capped at 9V (was "up to 20V"). 9V is a USB-PD mandatory fixed PDO (universally supported, unlike the optional 12V), gives the 5V buck ample headroom, and keeps the OR-ing P-FET Vgs at −9V — well inside the AO3407 ±20V limit with no gate clamp needed. Critically, 9V is always below the 4S battery range (13.2–16.8V), so the ideal-diode OR-ing yields **deterministic battery-priority** whenever the battery is present (see 5.5). The board is logic-only (~6W), so there is no reason to negotiate higher.*
 
### 5.3 Battery Distribution (Per Project)
 
Motor controllers are powered by a parallel battery pigtail harness assembled per project. The battery lead splits at the source — one branch goes to the devboard XT-30, one or more branches go directly to motor controllers with whatever connector each requires (XT-30, XT-60, bare wire, etc.). The devboard never sees motor current.
 
### 5.4 USB Power Delivery
 
**STUSB4500** autonomous PD sink controller. Negotiates a pre-programmed voltage without any software involvement — configured once via I2C at board bring-up. Keeps the power subsystem independent of application firmware.

**NVM configuration:**
- **PDO1 = 5V** (hard-locked by the PD spec; not changeable).
- **PDO2 = 9V** (primary target). 9V is a mandatory USB-PD fixed voltage offered by essentially every PD source — unlike 12V, which is optional and missing from many chargers. Earlier "12V or 15V" plan was risky on charger compatibility and pushed the OR-ing FET Vgs toward its limit; 9V is the safe choice for a logic-only load.
- **`POWER_ONLY_ABOVE_5V = 1`**: if the source cannot meet the 9V contract, the STUSB4500 keeps its power path **open** (no power passed) rather than falling back to 5V. This is required because the Stage-1 regulator is a 5V **buck** (step-down) — it cannot regulate 5V out from a 5V in, so a silent 5V fallback would leave the board apparently powered but actually dead. With this bit set, a non-PD/5V-only charger simply gives no USB power and the battery path covers field use.
 
**Note:** STUSB4500 default I2C address is 0x28 (configurable to 0x29). No conflict with the LSM6DSOX (0x6A/0x6B) or the Qwiic chain — verified during review. Consider isolating STUSB4500 on its own pull-up network to prevent accidental reconfiguration mid-operation.
 
### 5.5 Power OR-ing

**Three** AO3407 P-channel MOSFETs in an LTC4414 ideal-diode OR. The previous two-FET scheme was reworked after a datasheet-level review found two faults (see *Corrections* below). Both OR-ing drains meet at VPWR, which feeds the LMR16030 buck. The LTC4414 regulates an ideal diode on the battery path and its open-drain STAT pin controls the USB OR-ing FET; **priority always follows the higher rail**, and because PD is fixed at 9V (always < the 13.2–16.8V battery), the battery wins whenever it is present.

**How the LTC4414 OR works (datasheet-confirmed):** the controller keeps VIN→SENSE at a ~20mV forward drop. When VIN (battery) ≥ SENSE (VPWR), the battery FET is on and STAT is high-Z. When SENSE rises above VIN (battery removed, USB carrying the load), GATE pulls high to turn the battery FET off (body diode reverse-biased → no backfeed into the battery) and STAT pulls low to enable the USB OR-ing FET.

**VBAT path (Q1 — battery ideal-diode FET):**
- SMBJ24A TVS across the XT-30 input (24V standoff, 38.9V clamp — see 5.6 for the upgrade rationale).
- Q1: **source → VBAT**, **drain → VPWR**, gate → LTC4414 GATE pin. Body diode points VBAT→VPWR.
- LTC4414 VIN → VBAT (Kelvin trace), SENSE → VPWR (Kelvin trace), CTL → GND (automatic mode).
- 1–5Ω + 0.1–10µF RC damper on VIN and on SENSE to keep hot-plug ringing under the LTC4414's +40V abs-max.

**USB PD path (Q2 — sink switch, Q3 — OR-ing FET):**
- Q2 (sink/load switch): gated by STUSB4500 **VBUS_EN_SNK** (active-low, high-voltage open-drain, 28V-rated — designed to drive a P-FET gate referenced to VBUS). Source → VBUS (post-connector), drain → VPWR_USB, gate pull-up 100kΩ to VBUS. Stays off until PD negotiation completes, then turns on. **This is the only thing VBUS_EN_SNK drives.**
- Q3 (OR-ing FET): **source → VPWR_USB**, **drain → VPWR**, gate → LTC4414 **STAT** pin with 100kΩ pull-up to VPWR_USB. Body diode points VPWR_USB→VPWR. STAT (and nothing else) controls this gate.
- Sequence: PD negotiates 9V → VBUS_EN_SNK pulls low → Q2 on → VPWR_USB live. If the battery is absent (or below 9V), SENSE exceeds VIN, STAT pulls low, Q3 turns on, USB powers VPWR. If the battery is present (>9V), STAT is high-Z, Q3 stays off, and its body diode is reverse-biased so the battery cannot backfeed the STUSB4500.

**Priority:** Battery-priority is **deterministic** because 9V PD < battery voltage — no CTL trickery needed; CTL is simply grounded for automatic mode. USB takes the load only when the battery is gone. All three FETs see Vds well under 30V and Vgs ≤ −9V (USB path) or ≤ −16.8V (battery path), both inside the AO3407 ±20V limit — no gate Zener required.

**Corrections from prior revision (v3.5 two-FET scheme):**
1. *Priority was backwards.* The old text claimed "CTL low = VBAT priority." With VIN=battery and SENSE=VPWR in automatic mode, the LTC4414 actually gives priority to whichever rail is **higher** — so a higher USB rail would have won. Fixed structurally by capping PD at 9V (always below the battery) so the battery is always the higher, priority rail.
2. *Two drivers fought over one gate.* The old scheme wired **both** STAT and VBUS_EN_SNK onto the single USB-FET gate. With the battery present and higher, VBUS_EN_SNK (low after negotiation) would have forced that FET on, back-feeding the battery into the STUSB4500 output through the conducting P-FET. Split into two FETs: VBUS_EN_SNK drives only the sink switch (Q2); STAT drives only the OR-ing FET (Q3). Each gate has exactly one driver.
 
### 5.6 Voltage Regulation
 
**Stage 1 — Buck converter:** **LMR16030SDDAR (C136648)**. TI 60V non-synchronous buck, 5V/3A output, SO-8-EP (HSOIC-8 with thermal pad). Input range 4.3–60V; **60V absolute max**. Well stocked on LCSC (~87k units), minimum order of 1.

*Upgraded from the TPS54331 (30V abs-max) in v3.8.* The v3.7 input stage was the only flagged risk in the power section: the buck's 30V abs-max forced a TVS clamp below 30V, which forced the SMBJ18A (29.2V clamp), whose 18V standoff then sat only 0.4V above the 17.6V 4S-LiHV peak — two tight margins stacked at once (0.4V standoff headroom over LiHV, 0.8V clamp headroom under abs-max). The LMR16030's **60V abs-max breaks the constraint chain**: it permits the **SMBJ24A (C123819)** — 24V standoff (clears the 17.6V LiHV peak by 6.4V, and well above the 16.8V LiPo, so it never conducts in normal operation) and 38.9V clamp (~21V under the 60V abs-max). Actual VPWR never exceeds ~17.6V (4S LiHV) or 9V (PD), so the LMR16030 runs at low duty in a comfortable mid-range. Both the old and new parts are non-synchronous (external catch diode either way), so the swap is part-count-neutral; it trades the TPS54331's larger ~260k stock for the LMR16030's still-healthy ~87k and a tighter ~500kHz layout under the thermal pad — acceptable since the board is being routed fresh.

**LMR16030 power-stage values (9–17.6V in → 5V/3A out, from datasheet):**
- Internal feedback reference: 0.75V. Divider for 5V: R_FBT = 100kΩ (VOUT→FB), R_FBB = 17.8kΩ (FB→GND), E96 1% → 4.96V (within tolerance of 5V).
- Switching frequency ~500kHz via R_T = 49.9kΩ from RT/SYNC to GND (relationship R_T[kΩ] = 42904 × f_SW[kHz]^−1.088).
- Inductor: 6.8µH (calc ≈5.96µH at 500kHz, K_IND≈0.4). Peak inductor current ≈3.6A; spec I_SAT ≥ 5A and RMS ≥ 3A.
- Catch diode: external Schottky, SW (cathode) → GND (anode), ≥30V (prefer 40V) and ≥3A — e.g. SS34-class. Required: this is a non-synchronous buck.
- Input cap: 4.7µF X7R ≥50V (must survive the 38.9V TVS clamp transient) plus a 0.1µF HF bypass at VIN/GND.
- Output cap: ~100µF total — 2×47µF X7R/X5R ≥16V.
- Bootstrap cap: 0.1µF ≥16V between BOOT and SW. Soft-start cap: 10nF on SS (≈2.5ms ramp; the "S" variant requires it).
 
**Stage 2 — 3.3V regulator:** **TLV62569DBVR (C141836)** synchronous buck. From 5V rail. Powers RP2350, ESP32-C6, IMU, CAN controller, and other logic.

*Changed from the AP2112K LDO (v3.5) to a buck after a worst-case rail budget.* The original ~350mA estimate undercounted the real concurrent workload. The documented headline use case — relaying ESP32-C6 packet captures to MicroSD — runs WiFi RX/TX and SD writes simultaneously by design, so those loads coincide rather than being mutually exclusive:

| 3.3V load | Worst-case current | Basis |
|---|---|---|
| ESP32-C6-MINI-1 (WiFi TX peak) | 350mA | datasheet, 802.11b 1Mbps @ 20.5dBm; module requires supply rated ≥500mA |
| RP2350B (core via internal buck + IOVDD + USB) | ~120mA | datasheet worst-case core ~180mA @1.1V ≈ 60mA from 3V3, plus IO/USB |
| MicroSD write burst | ~100mA | push-push card write peak (estimate — verify against final card) |
| SP3485 driving bus + failsafe/termination | ~50–70mA | driving 120Ω + bias network (estimate) |
| MCP2517FD | ~25mA | datasheet estimate |
| MCP2562FD (VIO logic only) | ~1–2mA | bus-driving current is on the 5V VDD rail; only TXD/RXD/STBY logic on 3.3V VIO (estimate) |
| LEDs on 3V3 (LED2/3/4 + LED5) | ~15mA | 3mA rails/activity + 5mA user LED |
| LSM6DSOX | ~0.6mA | datasheet |
| **Onboard worst-case total** | **≈690mA** | before any Qwiic peripheral draw |

At ~690mA the 600mA AP2112K is over its rating, and even at 600mA an LDO dropping 5V→3.3V dissipates (5.0−3.3)×0.6 ≈ 1.0W in a SOT-23-5 — it would hit thermal foldback/shutdown before reaching budget. The TLV62569 buck removes both the current ceiling and the heat: 2A rated (≈3× headroom over the 690mA onboard total, plus margin for the two Qwiic connectors), ~95% efficient at the 5V→3.3V operating point, and internally compensated.

**TLV62569 power-stage values (5V in → 3.3V/2A out, verified against datasheet):**
- Internal feedback reference: 0.6V. Divider for 3.3V: R1 = 453kΩ, R2 = 100kΩ (E96 1%); optional 6.8pF feed-forward cap across R1 for phase margin.
- Inductor: 2.2µH, I_SAT ≥ 3.5A (prefer ≥4.0A) — high-side current limit peaks at 3.0A typ.
- Input cap: 4.7µF X7R/X5R, ≥10V. Output cap: 10µF X7R/X5R, ≥10V.
- No external compensation network required.
 
5V rail broken out on headers for external sensors and peripherals.
 
### 5.7 Battery Monitoring
 
Resistor voltage divider scales VBAT to a safe ADC range. The v3.5 100k/20k pair scales 16.8V→2.80V but presents ~16.7kΩ source impedance — too high for the RP2350 SAR ADC, which wants a low-impedance source (≈≤10kΩ) for accurate sampling; input leakage and incomplete S/H settling cause DC error. **Lower the divider to 47k/10k** (16.8V→2.95V, 17.6V LiHV→3.09V — both safely under the 3.3V reference) for ~8.2kΩ source impedance. Add a small filter cap (e.g. 10nF) on the ADC pin for noise; size the divider/cap RC so it settles within the sampling window. Note: 4S LiHV cells charge to 17.6V — the 47k/10k values already accommodate this; recheck if higher chemistries are used.
 
---
 
## 6. Motor Communication Interfaces
 
All motor control is external. The board provides communication interfaces only — no driver ICs.
 
### CAN Bus — ODrive, VESC, Moteus
 
CAN is the primary interface for high-power motor controllers. Provides a multi-drop bus topology (multiple controllers share two wires), built-in error detection, and deterministic timing.
 
- **MCP2517FD-H/JHA (C191563)** — SPI CAN-FD controller in VDFN-14-EP 3×4.5mm package. Selected over the SOIC-14 variant for compact footprint on a 50×50mm board — JLCPCB handles the exposed pad reflow without issue. Supports Moteus full-speed CAN-FD and is backwards-compatible with classic CAN for ODrive and VESC.
- **MCP2562FDT-E/SN (C511335)** — CAN-FD transceiver, SOIC-8. **Replaces the SN65HVD230, which tops out at 1Mbps (classic CAN only) and is *not* FD-data-rate rated** — pairing it with the FD controller would have capped the bus at 1Mbps and defeated the reason for choosing the FD controller. The MCP2562FD supports 2/5/8Mbps FD, covering Moteus's 5Mbps data phase. It has a dedicated **VIO pin (3.3V)** that level-shifts TXD/RXD/STBY to the 3.3V controller while **VDD runs on 5V**, so no external level shifters are needed: VDD→5V, VIO→3.3V, TXD/RXD→MCP2517FD, STBY→host GPIO. Drives the physical CANH/CANL differential bus.
- **CAN termination:** make the 120Ω bus termination **jumper-selectable**, not fixed. This board is a multi-drop node that may sit mid-bus, where it must not terminate. Default the jumper open and document it.
 
### RS485 — Dynamixel, Feetech Serial Servos
 
RS485 is the interface for smart serial servo ecosystems. These servos have built-in drivers, daisy-chain on a single half-duplex RS485 bus, and provide position feedback — well suited to precision mechanisms like the violin's finger/fretting actuators.
 
- **SP3485 or MAX3485** — SOT-23 transceiver (~$0.30), uses an existing RP2350 UART with DE/RE direction control from a single GPIO.
 
**Failsafe biasing required:** When the RS485 bus is idle or open, the A/B lines can float and trigger spurious framing errors. Add a pull-up on A and pull-down on B (560Ω–1kΩ typical for Dynamixel bus speeds). Include in schematic.
 
### PWM Header
 
PWM-capable GPIO broken out to a header for conventional analog RC servos and basic ESCs. No additional silicon required.
 
### Summary
 
| Interface | Ecosystem | Silicon | Use Case |
|---|---|---|---|
| CAN Bus | ODrive, VESC, Moteus | MCP2517FD + MCP2562FD | High-power motor controllers |
| RS485 | Dynamixel, Feetech | SP3485 | Smart serial servos |
| PWM GPIO | Generic RC servos, basic ESCs | None | Simple analog servo control |

**SPI0 sharing note:** MicroSD and the MCP2517FD share SPI0. This is functionally fine with CS arbitration, but the two cannot be serviced in the same SPI transaction window — a real constraint for the headline use case (logging CAN telemetry + relayed packet captures to SD concurrently). The MCP2517FD's deep RX FIFO buffers CAN frames while the SD card is mid-write, so plan firmware to drain it in bursts between SD block writes. If sustained high-rate CAN logging proves bottlenecked, a future rev should move the SD card to its own SPI.
 
---
 
## 7. Onboard Peripherals
 
**LSM6DSOX IMU** — 6-axis (accel + gyro) over I2C. Onboard machine learning core and sensor hub. Useful across all project types for orientation tracking and stabilisation. Shared I2C bus with Qwiic connectors. I2C address 0x6A/0x6B (SDO-selectable).
 
**MicroSD slot** — SPI, RP2350-owned. Used for data logging (IMU, CAN telemetry, packet captures relayed from ESP32-C6), config files, and firmware images.
 
**2× Qwiic / STEMMA QT** — JST-SH 4-pin I2C connectors. Daisy-chain I2C peripherals (displays, sensors) without soldering.
 
**User interface** — BOOT and RESET buttons (required for RP2350 flashing), one user-programmable button, SWD debug header, 5× status LEDs (all warm amber NCD0603Y1, 586–595nm — consistent visual language across the board).
 
**LED assignment:**
 
| LED | Function | Drive method | RP2350 GPIO cost | Current | Resistor |
|---|---|---|---|---|---|
| LED1 | 5V rail indicator | Always-on, resistor to 5V rail | 0 | ~3mA | 1kΩ |
| LED2 | 3.3V rail indicator | Always-on, resistor to 3.3V rail | 0 | ~3mA | 430Ω |
| LED3 | CAN TX/RX activity | Driven by a dedicated RP2350 GPIO (firmware blink) | 1 | ~3mA | 430Ω |
| LED4 | ESP32-C6 status | ESP32-C6 GPIO (not RP2350) | 0 | ~3mA | 430Ω |
| LED5 | User / BOOTSEL LED | RP2350 GPIO25 | 1 | ~5mA | 270Ω |
 
**Visual hierarchy:** Power rail and activity LEDs run at 3mA — clearly visible but not aggressive. LED5 runs at 5mA and is intentionally brighter, giving it visual priority as the primary status indicator and making blinks stand out against the always-on background.

*LED3 drive corrected:* the v3.5 plan tapped the MCP2517FD INT/TX line directly. INT is an active-low open-drain interrupt — loading it with an LED would corrupt the interrupt timing and wouldn't produce clean activity blinks. LED3 is instead driven by a spare RP2350 GPIO that firmware toggles on CAN TX/RX activity (costs 1 GPIO; the budget still has ~17 free). This keeps the INT line clean for the controller.
 
**LED5 / GPIO25 dual role — BOOTSEL LED:** LED5 is wired to GPIO25, the conventional RP2350/RP2040 user LED pin used as the default by MicroPython, the C SDK, and most community examples. Additionally, the RP2350B bootrom supports an OTP bit (`ENABLE_BOOTSEL_LED`, `BOOT_FLAGS0`) that automatically blinks a nominated GPIO during BOOTSEL/USB boot mode — before any firmware runs. Configure this OTP bit to GPIO25 during board bring-up so LED5 blinks automatically whenever the board is in flash mode. This gives visual confirmation of BOOTSEL entry with no firmware involvement and costs zero extra GPIO or hardware. Note: this feature is RP2350B-specific — there is a silicon bug on the A variant that prevents it from working, which is one additional reason the B variant was selected.
 
All LEDs are warm amber (NCD0603Y1, 586–595nm) for visual cohesion; position and silkscreen labels distinguish function.
 
**GPIO breakout** — remaining RP2350B GPIO on 2.54mm pitch headers around board edges, with 3.3V and GND references.
 
---
 
## 8. Intentional Omissions
 
| Omission | Rationale |
|---|---|
| Motor driver ICs | Project diversity, motor type variation, thermal isolation — CAN/RS485/PWM covers all ecosystems externally |
| Onboard high-current power distribution | Separate ESC board per project; devboard only carries logic current |
| Audio headers | Speculative for violin; add on a project-specific carrier in rev 2 if needed |
| PCA9685 PWM expander | RP2350B has sufficient GPIO directly; expander adds I2C complexity without clear benefit |
| Onboard display | No fixed use case; Qwiic allows I2C OLED when needed |
 
---
 
## 9. Component Summary
 
| Subsystem | Component | LCSC # | Notes |
|---|---|---|---|
| MCU | RP2350B | C42415655 | 48 GPIO, PIO state machines |
| Boot flash | W25Q128JVSIQ | C113767 | **REQUIRED** — RP2350B is flashless, will not boot without it; 128Mbit/16MB QSPI NOR, SOIC-8, 2.7–3.6V; 14k+ units |
| System crystal | ABM8-12.000MHZ-12-B1U-T | C1986854 | **REQUIRED for USB** — 12MHz ±10ppm, 12pF, SMD 3.2×2.5mm; XIN/XOUT + ~18pF load caps; feeds 48MHz USB PLL |
| Wireless coprocessor | ESP32-C6-MINI-1-N4 | C5736265 | Co-equal peer over SPI1, custom ESP-IDF firmware; 13.2×16.6mm, integrated PCB antenna; 4MB flash |
| CAN controller | MCP2517FD-H/JHA | C191563 | SPI0; VDFN-14-EP 3×4.5mm; CAN-FD for Moteus, backwards-compatible classic CAN |
| CAN transceiver | MCP2562FDT-E/SN | C511335 | **Replaces SN65HVD230 (1Mbps, not FD-rated)**; SOIC-8 CAN-FD up to 8Mbps; VDD=5V, VIO=3.3V (no level shifters); 2.4k+ units |
| RS485 transceiver | SP3485EN-L/TR | C8963 | SOT-23, half-duplex, failsafe biasing resistors required |
| USB-C receptacle | TYPE-C-31-M-12 | C165948 | 16-pin USB-C SMD, 20V/5A rated; USB2.0 + CC for PD; 89k+ units |
| USB data ESD | USBLC6-2SC6 | C7519 | **REQUIRED** — ESD protection for D+/D- (and VBUS); SOT-23-6, USB2.0-rated; 30k+ units |
| USB PD controller | STUSB4500QTR | C2678061 | QFN-24; autonomous negotiation, no firmware dependency; I2C 0x28; PDO2=9V, POWER_ONLY_ABOVE_5V=1 |
| Buck converter | LMR16030SDDAR | C136648 | **Replaces TPS54331** (30V abs-max too tight for the input-TVS chain); TI 60V non-sync buck, 5V/3A, SO-8-EP; Vref 0.75V → FB 100k/17.8k, R_T 49.9k (~500kHz), 6.8µH (I_SAT≥5A), 40V/3A Schottky catch diode, 0.1µF boot + 10nF SS; ~87k units in stock |
| 3.3V regulator | TLV62569DBVR | C141836 | Synchronous buck, 2A, SOT-23-5, ~95% eff @ 5V→3.3V; replaces AP2112K (600mA LDO insufficient + ~1W thermal at worst-case ~690mA load); needs 2.2µH inductor (I_SAT≥3.5A), 4.7µF in / 10µF out, FB divider 453k/100k; 107k+ units in stock |
| IMU | LSM6DSOXTR | C481766 | 6-axis, I2C; ~$1.48/unit, 5.4k units in stock; ML core + sensor hub; I2C 0x6A/0x6B (no conflict) |
| Storage | MicroSD slot (push-push SMD) | C113206 | SOFNG TF-015; SPI0 shared with CAN controller; needs assembly fixture |
| Battery connector | XT30U-M | C99101 | ~$0.16, 35k+ units; **hand-solder only** — do not include in PCBA BOM (wire-solder barrel, not true PCB-mount; avoids fixture surcharge) |
| OR-ing P-FETs | AO3407 × 3 | C181093 | SOT-23; 30V Vds, ±20V Vgs; Q1=VBAT ideal-diode (LTC4414 GATE), Q2=USB sink switch (VBUS_EN_SNK), Q3=USB OR-ing (LTC4414 STAT); ~$0.016 each, 137k+ units |
| Input TVS | SMBJ24A | C123819 | **Replaces SMBJ18A** (18V standoff only 0.4V above the 17.6V LiHV peak); SMB (DO-214AA), 24V standoff / 38.9V clamp (≪ LMR16030 60V abs-max); unidirectional; 6.4V standoff margin over LiHV; ~26k units |
| Power OR-ing | LTC4414EMS8#TRPBF | C580900 | MSOP-8; ideal-diode OR controller; ~$3.48, 314 units — pre-purchase with MCP2517FD and STUSB4500 |
| I2C expansion | 2× JST SM04B-SRSS-TB(LF)(SN) | C160404 | Genuine JST Qwiic/STEMMA QT connector; ~$0.10, 88k+ units |
| Status LEDs | NCD0603Y1 | C84268 | 0603 warm amber, 586–595nm, Vf typ. 2.0V; 5 per board (25 for 5-board batch), order 40 for rework margin; ~$0.006/unit, 367k+ units in stock |
| LED resistor (user/BOOTSEL) | 270Ω 0603 1% | — | 1 per board (LED5/GPIO25, ~5mA); basic JLCPCB part |
| LED resistors (rail + activity) | 430Ω 0603 1% | — | 4 per board (LED2 3.3V rail, LED3 CAN, LED4 ESP32-C6, ~3mA each); basic JLCPCB part |
| LED resistor (5V rail) | 1kΩ 0603 1% | — | 1 per board (LED1 5V rail, ~3mA); basic JLCPCB part |
 
---
 
## 10. Fabrication Notes
 
**PCB finish:** ENIG (Electroless Nickel Immersion Gold). Flat gold pads are essential for reliable reflow of fine-pitch parts (MCP2517FD VDFN-14-EP, STUSB4500 QFN-24). At 50×50mm the ENIG surcharge at JLCPCB is minimal (~$5–10 for a 5-board batch).
 
**Solder mask:** Black. Pairs with ENIG gold pads and warm amber LEDs for a cohesive aesthetic.
 
**Silkscreen:** White on black. Ensure all LED positions are clearly labelled (LED1–LED5 with function) and polarity marked. Mark pin 1 on all ICs.
 
**Stackup:** 4-layer — Signal / GND / Power / Signal.
 
---
 
## 11. Next Steps
 
**Completed**
- ⚠️ GPIO pin allocation map — dedicated functions assigned and SPI0/SPI1 split confirmed, but **needs final firmware pinmux reconciliation** against the RP2350B datasheet/SDK: v3.8 schematic currently assigns UART bridge GPIO24 TX / GPIO31 RX, ESP32-C6 control GPIO14→EN and GPIO15→IO9 BOOT, LED5 on GPIO25, and LED3 on GPIO21.
- ✅ Component selection — all critical ICs chosen with LCSC part numbers confirmed; MCP2517FD VDFN-14 package locked (C191563)
- ✅ ESP32-C6-MINI-1-N4 selected (C5736265) — footprint and antenna keepout documented
- ✅ Power architecture finalised — logic-only OR-ing (corrected 3-FET topology, deterministic battery-priority, PD capped at 9V), no VBAT passthrough, per-project battery pigtail for motor controllers; Stage-1 is a 60V LMR16030 buck (v3.8 upgrade from TPS54331) and the 3.3V stage is a 2A buck (TLV62569)
- ✅ USB-UART bridge approach confirmed — RP2350 bridges USB CDC to UART1 for ESP32-C6 flashing; schematic wiring is GPIO24→ESP RXD0, GPIO31←ESP TXD0, GPIO14→ESP EN, GPIO15→ESP IO9 BOOT

- ✅ BOM LCSC part numbers confirmed, including v3.7 additions: QSPI flash (W25Q128, C113767), 12MHz crystal (C1986854), USB-C receptacle (C165948), USB ESD (USBLC6-2SC6, C7519), CAN-FD transceiver (MCP2562FD, C511335), Stage-1 buck (LMR16030, C136648), input TVS (SMBJ24A, C123819), 3.3V buck (TLV62569, C141836); LEDs (NCD0603Y1, C84268) and resistors (270Ω, 430Ω, 1kΩ); XT30U-M (C99101) hand-soldered, not in PCBA BOM
- ✅ LED design finalised — 5× warm amber NCD0603Y1; visual hierarchy (3mA rails/activity, 5mA user LED); LED5 on GPIO25 serves dual role as user LED and RP2350B BOOTSEL indicator via OTP

**Remaining**
1. Pre-purchase LTC4414 (C580900, 314 units), MCP2517FD (C191563), and STUSB4500QTR (C2678061) from LCSC — consign to JLCPCB at order time
2. Define RP2350 / ESP32-C6 SPI message protocol — message types, framing, flow control (can be done in parallel with schematic)
3. Create KiCad schematic — all subsystems in order: power → MCU (incl. QSPI flash + 12MHz crystal) → ESP32-C6 → CAN → RS485 → IMU → peripherals; verify all footprints match LCSC parts; include RS485 failsafe biasing, STUSB4500 I2C isolation, USB ESD on D+/D-, jumper-selectable CAN termination, ESP32-C6-MINI-1 antenna keepout
4. Route 4-layer PCB — stackup: Signal / GND / Power / Signal; GND plane on layer 2 directly under buck switching node and ESP32-C6 module; CAN differential pair length-matched; no copper under ESP32-C6 antenna keepout zone
5. Design review — 3-FET OR-ing (Q1 VBAT source→VBAT/drain→VPWR/gate→GATE; Q2 USB sink gate→VBUS_EN_SNK; Q3 USB OR-ing source→VPWR_USB/drain→VPWR/gate→STAT), LTC4414 Kelvin sense + hot-plug RC damper, SMBJ24A 24V standoff margin vs 17.6V LiHV, LMR16030 60V abs-max headroom + FB 100k/17.8k (Vref 0.75V) + R_T 49.9k (~500kHz) + 6.8µH (I_SAT≥5A) + 40V/3A catch diode + 0.1µF boot/10nF SS, TLV62569 FB divider (453k/100k) + 2.2µH inductor, battery ADC divider (47k/10k), MCP2562FD VIO=3.3V/VDD=5V, jumper CAN termination, RS485 biasing values, STUSB4500 I2C 0x28 + NVM (PDO2=9V, POWER_ONLY_ABOVE_5V=1), MCP2517FD VDFN footprint
6. Order 5-board prototype batch from JLCPCB with PCBA — pre-purchase MCP2517FD (C191563) and STUSB4500QTR (C2678061) from LCSC and consign if stock is low at order time
7. Bring-up sequence: power rails → MCU boot → CAN loopback → RS485 loopback → ESP32-C6 SPI comms → USB-UART bridge flash test → wireless → peripherals; configure OTP `ENABLE_BOOTSEL_LED` → GPIO25 once MCU boot is confirmed
