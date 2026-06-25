# RP2350 Custom Development Board
 
**Design Specification & Decision Log — v3.8**

*Multi-Purpose Robotics Platform*

Author: Kieran | Date: February 2026 | Planned Quantity: 5 boards

> **v3.8 schematic implementation + audit revision.** The SKiDL schematic (`circuit.py`) is now built out and passes compile/ERC plus all declared requirements. Finalized the input system as a complete chain rather than just a regulator swap: LMR16030 60V Stage-1 buck, 60V/2A input PTC, SMBJ20A battery TVS, 60V P-channel OR-ing/load-switch FETs with 18V gate-source clamps, LTC4414 VIN/SENSE damping, USBLC6 data-only ESD, and SMBJ11A dedicated USB VBUS TVS for 9V PD. Also corrected RP2350 hardware SPI/UART pinmux, ESP32-C6 pass-through flashing wiring with CTS/RTS flow-control option, RP2350 BOOTSEL wiring, LED polarity/assignments, CAN/RS485 robustness, Qwiic ESD/protected power, MODE button, and power/PWM/I2S/ADC breakout headers. Current schematic is the source of truth for this revision.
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
- SWD header and programming buttons accessible from one corner; SWD also exposes RUN/reset
 
---
 
## 3. MCU — RP2350B
 
The **RP2350B** variant is selected over the standard RP2350A. The B variant provides 48 GPIO vs 30 on the A, which is necessary given the number of dedicated peripheral pins required:
 
| Function | Pins |
|---|---|
| ESP32-C6 SPI (MOSI, MISO, SCK, CS, INT, handshake) | 6 |
| ESP32-C6 control (EN, BOOT) | 2 |
| CAN controller SPI (MOSI, MISO, SCK, CS, INT) | 5 |
| RS485 UART (TX, RX, DE/RE) | 3 |
| 9DoF IMU/magnetometer I2C (SDA, SCL, INT) | 3 |
| MicroSD SPI (MOSI, MISO, SCK, CS) | 4 |
| Buttons (BOOT, RESET, USER, MODE) | 4 |
| SWD (SWDIO, SWDCLK; RUN/reset also exposed on header) | 2 |
| LEDs, battery ADC | 3 |
| **Reserved total** | **~30** |
 
Remaining GPIO are broken out to headers for project-specific use, including a general GPIO header, a PWM/I2S-labelled signal header, and an ADC/GPIO header for GPIO45–GPIO47. The schematic pin allocation is now concrete and reconciled against RP2350 hardware functions: SPI0 uses GPIO0/GPIO2/GPIO3 plus separate CS pins, SPI1 uses GPIO8–GPIO11, UART0 handles RS485 on GPIO16/GPIO17, UART1 handles ESP32-C6 pass-through flashing on GPIO24/GPIO25 plus CTS/RTS on GPIO26/GPIO27, IMU_INT moved to GPIO22, MODE button uses GPIO28, battery ADC moved to GPIO40_ADC0, and LED5 moved to GPIO31.
 
**SPI bus assignment:** MicroSD and CAN controller share SPI0; ESP32-C6 gets dedicated SPI1. Hardware pinmux is fixed in the schematic: SPI0 MISO=GPIO0, SCK=GPIO2, MOSI=GPIO3, SD_CS=GPIO1, CAN_CS=GPIO4, CAN_INT=GPIO5. SPI1 MISO=GPIO8, CS=GPIO9, SCK=GPIO10, MOSI=GPIO11, with additional ESP INT/handshake lines on GPIO12/GPIO13.

**UART / button allocation:** UART1 to ESP32-C6 uses GPIO24 TX, GPIO25 RX, GPIO26 CTS, GPIO27 RTS. GPIO22 is LSM6DSOX INT1 (`IMU_INT`). GPIO28 is a second user/MODE button for boot-time mode selection. GPIO40_ADC0 is the battery ADC input.
 
**ESP32-C6 control lines:** RP2350 GPIO14 connects to ESP32-C6 EN and GPIO15 connects to ESP32-C6 IO9/BOOT. This allows the RP2350 to hard-reset and bootstrap the ESP32-C6 programmatically — required for USB pass-through flashing and useful for remote firmware updates to the wireless subsystem without physical access.
 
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
 
The RP2350 acts as a USB-UART bridge for flashing the ESP32-C6, using one of its cores to pipe USB CDC (virtual serial port) to UART1. The final schematic uses the valid RP2350 UART1 pair **GPIO24 TX / GPIO25 RX**; GPIO25 is therefore reserved for ESP flashing receive and is no longer used for LED5. From the PC, esptool.py sees a standard serial port and flashes the ESP32-C6 exactly as if it were connected via a native USB-UART adapter.

**Pass-through flashing wiring locked in schematic:**
- RP2350 **GPIO24 / UART1 TX** → net `ESP_TXD` → ESP32-C6 **RXD0** (U8 pin 30). This is RP transmit into the ESP ROM bootloader.
- RP2350 **GPIO25 / UART1 RX** ← net `ESP_RXD` ← ESP32-C6 **TXD0** (U8 pin 31). This is ESP transmit back to the RP USB-CDC bridge.
- RP2350 **GPIO26 / UART1 CTS** ← net `ESP_RTS` ← ESP32-C6 **IO2**. Optional hardware flow-control input to RP2350; weak 100kΩ pull-up keeps it idle-high if ESP resets.
- RP2350 **GPIO27 / UART1 RTS** → net `ESP_CTS` → ESP32-C6 **IO3**. Optional hardware flow-control output from RP2350.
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

*PD voltage capped at 9V (was "up to 20V"). 9V is a USB-PD mandatory fixed PDO (universally supported, unlike the optional 12V), gives the 5V buck ample headroom, and keeps the USB path below the battery range. The schematic now uses 60V P-channel MOSFETs with 18V gate-source clamps, so transient Vgs is bounded even under TVS events. Critically, 9V is always below the 4S battery range (13.2–16.8V nominal, 17.6V LiHV peak), so the ideal-diode OR-ing yields **deterministic battery-priority** whenever the battery is present (see 5.5). The board is logic-only (~6W), so there is no reason to negotiate higher.*
 
### 5.3 Battery Distribution (Per Project)
 
Motor controllers are powered by a parallel battery pigtail harness assembled per project. The battery lead splits at the source — one branch goes to the devboard XT-30, one or more branches go directly to motor controllers with whatever connector each requires (XT-30, XT-60, bare wire, etc.). The devboard never sees motor current.
 
### 5.4 USB Power Delivery
 
**STUSB4500** autonomous PD sink controller. Negotiates a pre-programmed voltage autonomously after its NVM has been configured. The PDO/NVM settings are **not hardware-strappable**: there are no resistor/pin strap options for PDO2/PDO3 or `POWER_ONLY_ABOVE_5V`. They must be written digitally over I2C into the STUSB4500 internal NVM, or loaded into volatile registers at each boot. Once NVM is programmed, normal PD negotiation needs no application firmware.

**Production configuration options:**
- Preferred prototype flow: power the board from battery or a bench supply, then have RP2350 bring-up firmware program the STUSB4500 over the shared I2C bus once. Keep a firmware guard so NVM is not repeatedly burned; NVM endurance is finite.
- Fixture flow: use Qwiic/test pads/SDA/SCL/GND plus a powered board to program the STUSB4500 with an external I2C tool during PCBA test.
- High-volume flow: order pre-programmed STUSB4500 devices if the supplier/MOQ supports it.
- Do **not** rely on factory defaults: typical defaults enable 5V passthrough and include higher PDOs such as 15V/20V, which breaks the board's intended 9V-only, no-5V-fallback behavior.

**NVM configuration:**
- **PDO1 = 5V** (hard-locked by the PD spec; not changeable).
- **PDO2 = 9V** (primary target). 9V is a mandatory USB-PD fixed voltage offered by essentially every PD source — unlike 12V, which is optional and missing from many chargers. Earlier "12V or 15V" plan was risky on charger compatibility and pushed the OR-ing FET Vgs toward its limit; 9V is the safe choice for a logic-only load.
- **`POWER_ONLY_ABOVE_5V = 1`**: if the source cannot meet the 9V contract, the STUSB4500 keeps its power path **open** (no power passed) rather than falling back to 5V. This is required because the Stage-1 regulator is a 5V **buck** (step-down) — it cannot regulate 5V out from a 5V in, so a silent 5V fallback would leave the board apparently powered but actually dead. With this bit set, a non-PD/5V-only charger simply gives no USB power and the battery path covers field use.
 
**Note:** STUSB4500 default I2C address is 0x28 (configurable to 0x29). No conflict with the LSM6DSOX (0x6A/0x6B) or the Qwiic chain — verified during review. Consider isolating STUSB4500 on its own pull-up network to prevent accidental reconfiguration mid-operation.
 
### 5.5 Power OR-ing

**Three ZXMP6A17E6TA 60V P-channel MOSFETs** in an LTC4414 ideal-diode OR. The schematic was audited after initial implementation and corrected for real P-FET body-diode direction (P-FET body diode is drain→source). Battery priority is deterministic because USB-PD is fixed at 9V and the battery rail is always higher when present. Both OR-ing drains/sources meet at VPWR, which feeds the LMR16030 buck.

**Input protection before OR-ing:**
- XT-30 positive enters `VBAT_IN`, then passes through **F1 3425L200/60MR (C20349216)**, a 60V / 2A-hold resettable PTC, to create `VBAT`. This limits sustained TVS/reverse-polarity/fault current on the logic board input. The XT-30 itself remains hand-solder/DNP in PCBA.
- **D1 SMBJ20A (C364296)** clamps `VBAT` to GND. Its 20V standoff clears 17.6V LiHV normal operation; 32.4V max clamp stays below the 40V/60V protected path parts when paired with the 60V PTC and 60V MOSFETs.
- USB-C `VBUS` has its own **D8 SMBJ11A (C5353257)** TVS: 11V standoff clears a 9V PD PDO including tolerance; 18.2V clamp gives margin below the 20V connector rating and the STUSB4500 28V abs-max.

**How the LTC4414 OR works (datasheet-confirmed):** the controller regulates the battery P-FET to maintain a small forward drop from VIN to SENSE. When battery input is available and higher than VPWR, Q1 is enhanced and STAT is high-Z. When VPWR is held above VIN by USB, the LTC4414 turns Q1 off and STAT pulls low to enable the USB OR-ing FET.

**VBAT path (Q1 — battery ideal-diode FET):**
- Q1: **drain pins → VBAT**, **source → VPWR**, gate → LTC4414 GATE pin. Body diode points VBAT→VPWR, allowing startup and blocking VPWR backfeed into VBAT when the FET is off.
- LTC4414 VIN and SENSE use Kelvin sense routing with implemented hot-plug damping: 4.7Ω series resistors and 1µF/50V capacitors to GND on both VIN and SENSE sense nodes.
- LTC4414 CTL → GND for automatic ideal-diode mode.

**USB PD path (Q2 — sink switch, Q3 — OR-ing FET):**
- Q2 (sink/load switch): **source → VBUS**, **drain pins → VPWR_USB**, gate driven only by STUSB4500 **VBUS_EN_SNK** through a 22k/100Ω gate network with 100kΩ pull-up to VBUS. A BZT52C18 18V zener clamps Q2 Vgs.
- Q3 (USB OR-ing FET): **drain pins → VPWR_USB**, **source → VPWR**, gate driven only by LTC4414 **STAT** with 100kΩ pull-up to VPWR. Body diode points VPWR_USB→VPWR, allowing USB startup but blocking battery/VPWR backfeed into the USB path when Q3 is off. A BZT52C18 18V zener clamps Q3 Vgs.
- Sequence: PD negotiates 9V → VBUS_EN_SNK pulls low → Q2 on → VPWR_USB live. If the battery is absent/lower, STAT pulls low, Q3 turns on, and USB powers VPWR. If the battery is present (>9V), STAT is high-Z, Q3 stays off, and VPWR cannot backfeed VBUS.

**Corrections from earlier drafts:**
1. The original two-FET idea let VBUS_EN_SNK and STAT fight over one gate. The final design separates Q2 and Q3 so each gate has exactly one driver.
2. The first SKiDL implementation had P-FET source/drain orientation backwards for ideal-diode reverse blocking. Final schematic uses drain=input/source=output for Q1/Q3 ideal-diode paths.
3. AO3407 30V FETs were replaced by 60V ZXMP6A17E6TA parts and gate-source zeners so the SMBJ20A/SMBJ11A clamps are below the full protected path ratings.
 
### 5.6 Voltage Regulation
 
**Stage 1 — Buck converter:** **LMR16030SDDAR (C136648)**. TI 60V non-synchronous buck, 5V/3A output, SO-8-EP (HSOIC-8 with thermal pad). Input range 4.3–60V; **60V absolute max**. Well stocked on LCSC (~87k units), minimum order of 1.

*Upgraded from the TPS54331 (30V abs-max) in v3.8, then re-audited as a complete protected input chain.* The first v3.8 draft paired the 60V LMR16030 with an SMBJ24A TVS, but the full audit showed the OR-ing FETs/controller, fuse, and gate stress must be protected as a system — not just the buck VIN pin. The final design uses an **SMBJ20A (20V standoff / 32.4V clamp)** on the battery path, a **60V PTC**, **60V P-FETs**, and **18V gate-source clamps**. Actual VPWR never exceeds ~17.6V (4S LiHV) or 9V (PD), so the LMR16030 runs at low duty in a comfortable mid-range. The LMR16030 remains the right Stage-1 regulator because its 60V operating/abs-max margin makes the protection chain practical.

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
 
**9DoF sensor-fusion block** — **LSM6DSOXTR + LIS3MDLTR**. The LSM6DSOX provides 3-axis accelerometer + 3-axis gyro on the board's primary I2C bus, while the LIS3MDL provides the missing 3-axis magnetometer on the LSM6DSOX auxiliary sensor-hub I2C bus (`SCX/SDX`). The RP2350 reads the LSM6DSOX as the primary device; firmware configures the LSM6DSOX sensor hub to poll the LIS3MDL and align accel/gyro/mag samples for fusion.

Schematic details:
- LSM6DSOX primary I2C address is 0x6A (`SA0` grounded); `CS` is tied high to select I2C mode.
- LIS3MDL address is 0x1C (`SA1` grounded); `CS` is tied high to select I2C mode.
- Auxiliary sensor-hub I2C has 10kΩ pull-ups to 3.3V on `MAG_SCL`/`MAG_SDA`.
- LIS3MDL `DRDY` routes through a 1kΩ series resistor to LSM6DSOX `INT2/MDRDY` for sensor-hub synchronization.
- LSM6DSOX `INT1` routes to RP2350 GPIO22 (`IMU_INT`) for host data-ready/FIFO timing.

**Magnetometer placement warning:** unlike accel/gyro, magnetometers are highly layout/environment sensitive. Place LIS3MDL as far as practical from buck inductors, XT-30/VBUS current loops, steel screws/standoffs, speakers/magnets, and motor wiring. If robot magnetic interference is too high, use an external Qwiic magnetometer mounted away from the powertrain and fuse it in firmware instead.
 
**MicroSD slot** — SPI, RP2350-owned. Used for data logging (IMU, CAN telemetry, packet captures relayed from ESP32-C6), config files, and firmware images.
 
**2× Qwiic / STEMMA QT** — JST-SH 4-pin I2C connectors. Daisy-chain I2C peripherals (displays, sensors) without soldering. Qwiic 3.3V is isolated from the main 3.3V rail through a **Littelfuse 0805L050WR (C207022) 500mA-hold resettable PTC**, creating `QWIIC_3V3`; silkscreen should mark the Qwiic current limit. SDA/SCL are protected at the connector side by an **ST ESDA6V1BC6 (C495220)** ESD array.
 
**User interface** — BOOT and RESET buttons (required for RP2350 flashing), USER and MODE buttons, 1×5 SWD debug header with 3V3/SWDIO/SWDCLK/GND/RUN, 5× status LEDs (all warm amber NCD0603Y1, 586–595nm — consistent visual language across the board).
 
**LED assignment:**
 
| LED | Function | Drive method | RP2350 GPIO cost | Current | Resistor |
|---|---|---|---|---|---|
| LED1 | 5V rail indicator | Always-on, resistor to 5V rail | 0 | ~3mA | 1kΩ |
| LED2 | 3.3V rail indicator | Always-on, resistor to 3.3V rail | 0 | ~3mA | 430Ω |
| LED3 | CAN TX/RX activity | Driven by a dedicated RP2350 GPIO (firmware blink) | 1 | ~3mA | 430Ω |
| LED4 | ESP32-C6 status | ESP32-C6 GPIO (not RP2350) | 0 | ~3mA | 430Ω |
| LED5 | User LED | RP2350 GPIO31 | 1 | ~5mA | 270Ω |
 
**Visual hierarchy:** Power rail and activity LEDs run at 3mA — clearly visible but not aggressive. LED5 runs at 5mA and is intentionally brighter, giving it visual priority as the primary status indicator and making blinks stand out against the always-on background.

*LED3 drive corrected:* the v3.5 plan tapped the MCP2517FD INT/TX line directly. INT is an active-low open-drain interrupt — loading it with an LED would corrupt the interrupt timing and wouldn't produce clean activity blinks. LED3 is instead driven by a spare RP2350 GPIO that firmware toggles on CAN TX/RX activity (costs 1 GPIO; the budget still has ~17 free). This keeps the INT line clean for the controller.
 
**BOOTSEL and LED5 final wiring:** the RP2350 BOOT button is not an arbitrary GPIO; it pulls **QSPI_CS** low during reset so the RP2350 ROM enters USB BOOTSEL mode even on a blank/bricked board. GPIO25 is reserved for UART1 RX from the ESP32-C6 flashing bridge. LED5 therefore moved to **GPIO31** as a firmware-driven user LED; do not configure the RP2350 BOOTSEL LED OTP for GPIO25 on this revision.
 
All LEDs are warm amber (NCD0603Y1, 586–595nm) for visual cohesion; position and silkscreen labels distinguish function.
 
**GPIO breakout** — remaining RP2350B GPIO are broken out on 2.54mm headers with 3.3V/GND references. The schematic includes a general GPIO header, a dedicated PWM/I2S-labelled signal header, a 5V/3.3V/GND auxiliary power header, and an ADC/GPIO header for GPIO45–GPIO47. Label the PWM/I2S header with alternate audio roles (`I2S_BCLK`, `I2S_LRCLK`, `I2S_DOUT`, `I2S_DIN`) so audio experiments do not need a board respin.
 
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
| CAN controller crystal | 3225-40-8-10-10/A | C2981714 | **REQUIRED** — 40MHz crystal for MCP2517FD OSC1/OSC2; SMD3225-4P, 8pF, ±10ppm; load caps currently 15pF each pending layout stray review |
| CAN transceiver | MCP2562FDT-E/SN | C511335 | **Replaces SN65HVD230 (1Mbps, not FD-rated)**; SOIC-8 CAN-FD up to 8Mbps; VDD=5V, VIO=3.3V (no level shifters); 2.4k+ units |
| RS485 transceiver | SP3485EN-L/TR | C8963 | SOT-23, half-duplex, failsafe biasing resistors required |
| USB-C receptacle | TYPE-C-31-M-12 | C165948 | 16-pin USB-C SMD, 20V/5A rated; USB2.0 + CC for PD; 89k+ units |
| USB data ESD | USBLC6-2SC6 | C7519 | **REQUIRED** — ESD protection for D+/D- only; VBUS clamp pin is NC because negotiated PD VBUS is 9V and exceeds the USBLC6 5.25V standoff |
| USB VBUS TVS | SMBJ11A | C5353257 | Dedicated USB-C VBUS transient clamp for 9V PD; 11V standoff clears 9V PDO tolerance, 18.2V clamp gives margin below the 20V connector rating |
| USB PD controller | STUSB4500QTR | C2678061 | QFN-24; autonomous after NVM programming; SCL/SDA wired to board I2C for RP2350 or fixture programming; target NVM PDO2=9V, POWER_ONLY_ABOVE_5V=1 |
| Buck converter | LMR16030SDDAR | C136648 | **Replaces TPS54331**; TI 60V non-sync buck, 5V/3A, SO-8-EP; Vref 0.75V → FB 100k/17.8k, R_T 49.9k (~500kHz), 0.1µF boot + 10nF SS; ~87k units in stock |
| 5V buck inductor | 0630CDMCCDS-6R8MC | C167295 | Sumida 6.8µH molded inductor; 5A rated, 6.3A saturation, 48mΩ; used with LMR16030 |
| 5V buck catch diode | SS34 | C8678 | 40V/3A Schottky catch diode required by non-synchronous LMR16030; cathode to SW, anode to GND |
| 5V buck output capacitors | GRM31CR61C476ME44L ×2 | C385047 | muRata 47µF 16V X5R 1206 ceramic output capacitors for ~100µF total |
| 3.3V regulator | TLV62569DBVR | C141836 | Synchronous buck, 2A, SOT-23-5, ~95% eff @ 5V→3.3V; replaces AP2112K; FB divider 453k/100k; 107k+ units in stock |
| 3.3V buck inductor | SRP4020TA-2R2M | C719179 | Bourns 2.2µH shielded inductor; 4A rated, 6A saturation, 61mΩ; used with TLV62569 |
| RP2350 core-SMPS inductor | IHLP1212BZEV3R3M01 | C21868748 | **REQUIRED** — 3.3µH inductor for RP2350 internal 1.1V core buck; 3.3A rated, 4.5A saturation |
| IMU accel/gyro | LSM6DSOXTR | C481766 | 6-axis accel/gyro, primary I2C 0x6A, sensor-hub master for LIS3MDL; INT1 to RP2350 GPIO22 |
| Magnetometer | LIS3MDLTR | C478483 | 3-axis magnetometer on LSM6DSOX auxiliary sensor-hub I2C; completes onboard 9DoF sensing; 13k+ units |
| Storage | MicroSD slot (push-push SMD) | C113206 | SOFNG TF-015; SPI0 shared with CAN controller; needs assembly fixture |
| Battery connector | XT30U-M | C99101 | ~$0.16, 35k+ units; **hand-solder/DNP for PCBA** — wire-solder barrel, not true assembly part; schematic marks it DNP |
| Battery input PTC | 3425L200/60MR | C20349216 | Littelfuse 60V / 2A-hold resettable PTC in series with XT-30 logic input before VBAT TVS |
| OR-ing P-FETs | ZXMP6A17E6TA ×3 | C140565 | 60V / 3A P-channel SOT-26; Q1=VBAT ideal diode, Q2=USB sink switch, Q3=USB OR-ing; source/drain orientation follows P-FET body diode direction |
| Gate-source clamps | BZT52C18 ×2 | C192739 | 18V SOD-123 zeners across Q2/Q3 gate-source to keep Vgs within ±20V during TVS/hot-plug events |
| Input TVS | SMBJ20A | C364296 | **Replaces SMBJ24A** after full input-path audit; 20V standoff clears 17.6V LiHV, 32.4V clamp stays below the 40V/60V protected power-path parts when paired with 60V P-FETs and 60V PTC |
| Power OR-ing | LTC4414EMS8#TRPBF | C580900 | MSOP-8; ideal-diode OR controller; ~$3.48, 314 units — pre-purchase with MCP2517FD and STUSB4500 |
| I2C expansion | 2× JST SM04B-SRSS-TB(LF)(SN) | C160404 | Genuine JST Qwiic/STEMMA QT connector; ~$0.10, 88k+ units |
| Qwiic rail PTC | 0805L050WR | C207022 | Littelfuse 6V / 500mA-hold resettable PTC feeding `QWIIC_3V3`; protects main 3.3V rail from Qwiic hot-plug faults |
| Qwiic I2C ESD | ESDA6V1BC6 | C495220 | ST SOT-23-6L bidirectional ESD array; SDA/SCL protected, unused channels NC, ground pins tied to plane near Qwiic connectors |
| Status LEDs | NCD0603Y1 | C84268 | 0603 warm amber, 586–595nm, Vf typ. 2.0V; 5 per board (25 for 5-board batch), order 40 for rework margin; ~$0.006/unit, 367k+ units in stock |
| LED resistor (user) | 270Ω 0603 1% | — | 1 per board (LED5/GPIO31, ~5mA); basic JLCPCB part |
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
- ✅ GPIO pin allocation map — reconciled against RP2350 hardware pinmux in the schematic: SPI0 uses GPIO0 MISO / GPIO2 SCK / GPIO3 MOSI with SD_CS on GPIO1 and CAN_CS on GPIO4; SPI1 uses GPIO8 MISO / GPIO9 CS / GPIO10 SCK / GPIO11 MOSI; UART0 RS485 uses GPIO16 TX / GPIO17 RX; UART1 ESP flashing uses GPIO24 TX / GPIO25 RX / GPIO26 CTS / GPIO27 RTS; ESP control GPIO14→EN and GPIO15→IO9 BOOT; IMU_INT on GPIO22; MODE button on GPIO28; BATT_ADC on GPIO40_ADC0; LED5 on GPIO31.
- ✅ Component selection — all critical ICs chosen with LCSC part numbers confirmed; MCP2517FD VDFN-14 package locked (C191563)
- ✅ ESP32-C6-MINI-1-N4 selected (C5736265) — footprint and antenna keepout documented
- ✅ Power architecture finalised — logic-only OR-ing (corrected 3-FET topology, deterministic battery-priority, PD capped at 9V), no VBAT passthrough, per-project battery pigtail for motor controllers; Stage-1 is a 60V LMR16030 buck (v3.8 upgrade from TPS54331) and the 3.3V stage is a 2A buck (TLV62569)
- ✅ USB-UART bridge approach confirmed — RP2350 bridges USB CDC to UART1 for ESP32-C6 flashing; schematic wiring is GPIO24→ESP RXD0, GPIO25←ESP TXD0, GPIO26 CTS←ESP IO2, GPIO27 RTS→ESP IO3, GPIO14→ESP EN, GPIO15→ESP IO9 BOOT, with IO8 strap pull-up and EN RC reset delay

- ✅ BOM LCSC part numbers confirmed for all critical active/protection/power-stage parts, including QSPI flash, 12MHz crystal, CAN 40MHz crystal, USB-C receptacle, USB data ESD, USB VBUS TVS, Qwiic I2C ESD, Qwiic PTC, STUSB4500, MCP2517FD/MCP2562FD, LMR16030, TLV62569, 60V PTC, 60V OR-ing FETs, gate zeners, SMBJ20A input TVS, buck inductors/catch diode/output caps, LEDs, Qwiic connectors, and XT30U-M hand-solder/DNP connector
- ✅ LED/button/breakout design finalised — 5× warm amber NCD0603Y1; USER and MODE buttons; PWM/I2S-labelled header; LED5 is firmware-driven on GPIO31, while BOOTSEL is the QSPI_CS button path

**Remaining**
1. Pre-purchase LTC4414 (C580900, thin stock), MCP2517FD (C191563), and STUSB4500QTR (C2678061) from LCSC — consign to JLCPCB at order time. LTC4414 concern is supply-chain availability, not electrical correctness; buy extras early for prototypes.
2. Define RP2350 / ESP32-C6 SPI message protocol — message types, framing, flow control (can be done in parallel with schematic)
3. Generate/review the KiCad schematic from `circuit.py` — SKiDL schematic netlist already exists and compiles; schematic review should focus on symbol readability, labels, test points, footprints, and whether generic headers/switches should be source-locked
4. Route 4-layer PCB — stackup: Signal / GND / Power / Signal; GND plane on layer 2 directly under buck switching node and ESP32-C6 module; CAN differential pair length-matched; no copper under ESP32-C6 antenna keepout zone
5. Design review — 3-FET OR-ing (Q1 drain→VBAT/source→VPWR/gate→GATE; Q2 source→VBUS/drain→VPWR_USB/gate→VBUS_EN_SNK; Q3 drain→VPWR_USB/source→VPWR/gate→STAT), 60V P-FETs with 18V gate-source zener clamps, 60V/2A PTC on XT-30 input, LTC4414 Kelvin sense + hot-plug RC damper, SMBJ20A 20V standoff / 32.4V battery clamp vs 17.6V LiHV and 40V/60V power-path ratings, SMBJ11A 11V standoff / 18.2V USB VBUS clamp vs 9V PD and 20V connector rating, LMR16030 60V abs-max headroom + FB 100k/17.8k (Vref 0.75V) + R_T 49.9k (~500kHz) + 6.8µH (I_SAT≥5A) + 40V/3A catch diode + 0.1µF boot/10nF SS, TLV62569 FB divider (453k/100k) + 2.2µH inductor, Qwiic PTC/ESD placement, battery ADC divider (47k/10k) on GPIO40_ADC0, MCP2562FD VIO=3.3V/VDD=5V, jumper CAN termination, RS485 biasing values, STUSB4500 I2C 0x28 + NVM (PDO2=9V, POWER_ONLY_ABOVE_5V=1), MCP2517FD VDFN footprint
6. Order 5-board prototype batch from JLCPCB with PCBA — pre-purchase MCP2517FD (C191563) and STUSB4500QTR (C2678061) from LCSC and consign if stock is low at order time
7. Bring-up sequence: power rails → RP2350 BOOTSEL by holding QSPI_CS BOOT button during reset → program STUSB4500 NVM over I2C (PDO2=9V, POWER_ONLY_ABOVE_5V=1) → MCU boot → CAN loopback → RS485 loopback → ESP32-C6 SPI comms → USB-UART bridge flash test → wireless → peripherals
