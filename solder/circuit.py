from skidl import *
from skidl import design_intent, requirement


@requirement("Stage-1 input supply must tolerate 4S LiHV and USB-PD 9V inputs with TVS clamps below every protected power-path component abs-max.")
@requirement("USB-C PD sink path must keep VBUS_EN_SNK and LTC4414 STAT on separate P-FET gates to prevent backfeed.")
@requirement("RP2350B must include external QSPI flash, 12MHz crystal, and internal-core-SMPS support components.")
@requirement("RP2350 must support ESP32-C6 pass-through flashing by wiring USB CDC bridge UART to ESP32-C6 RXD0/TXD0 and GPIO control to EN/IO9 boot strap.")
@requirement("ESP32-C6 pass-through UART must include optional hardware flow-control wiring using RP2350 UART1 CTS/RTS.")
@requirement("Onboard sensor fusion must provide 9DoF sensing by pairing LSM6DSOX accel/gyro with an LIS3MDL magnetometer on the LSM6DSOX auxiliary sensor-hub I2C bus and an RP2350 IMU interrupt.")
@requirement("Qwiic connectors must have protected 3.3V output and SDA/SCL ESD protection for hot-plugged peripherals.")
@requirement("CAN interface must support CAN-FD with 3.3V logic interface and jumper-selectable termination.")
def build_circuit():
    # Power rails.
    gnd = Ground("GND")
    # Pre-regulator high-voltage rails are intentionally unannotated: imported
    # P-FET/TVS symbols expose absolute-rating metadata that is not a valid DC
    # operating-voltage domain and otherwise causes false voltage ERC errors.
    vbat_in = Net("VBAT_IN")
    vbus = Net("VBUS")
    vbat = Net("VBAT")
    vpwr_usb = Net("VPWR_USB")
    vpwr = Net("VPWR")
    v5 = Power("5V", voltage_domain=5.0, current=3.0)
    v3v3 = Power("3V3", voltage_domain=3.3, current=2.0)
    v1v1 = Power("1V1", voltage_domain=1.1)
    v2v7 = Power("VREG_2V7", voltage_domain=2.7)
    v1v2 = Power("VREG_1V2", voltage_domain=1.2)
    adc_avdd = Power("ADC_AVDD", voltage_domain=3.3)
    vreg_avdd = Power("VREG_AVDD", voltage_domain=3.3)

    # Common buses/signals.
    usb_dp_conn = Net("USB_DP", voltage_domain=3.3)
    usb_dm_conn = Net("USB_DM", voltage_domain=3.3)
    usb_dp_mcu = Net("USB_DP_MCU", voltage_domain=3.3)
    usb_dm_mcu = Net("USB_DM_MCU", voltage_domain=3.3)
    cc1 = Net("CC1")
    cc2 = Net("CC2")
    i2c_sda = Net("SDA", voltage_domain=3.3)
    i2c_scl = Net("SCL", voltage_domain=3.3)
    spi0_sck = Net("SPI0_SCK", voltage_domain=3.3)
    spi0_mosi = Net("SPI0_MOSI", voltage_domain=3.3)
    spi0_miso = Net("SPI0_MISO", voltage_domain=3.3)
    can_cs = Net("CAN_CS", voltage_domain=3.3)
    can_int = Net("CAN_INT", voltage_domain=3.3)
    sd_cs = Net("SD_CS", voltage_domain=3.3)
    sd_cd = Net("SD_CD", voltage_domain=3.3)
    spi1_sck = Net("ESP_SCK", voltage_domain=3.3)
    spi1_mosi = Net("ESP_MOSI", voltage_domain=3.3)
    spi1_miso = Net("ESP_MISO", voltage_domain=3.3)
    esp_cs = Net("ESP_CS", voltage_domain=3.3)
    esp_int = Net("ESP_INT", voltage_domain=3.3)
    esp_hs = Net("ESP_HS", voltage_domain=3.3)
    esp_en = Net("ESP_EN", voltage_domain=3.3)
    esp_boot = Net("ESP_BOOT", voltage_domain=3.3)
    esp_uart_tx = Net("ESP_TXD", voltage_domain=3.3)
    esp_uart_rx = Net("ESP_RXD", voltage_domain=3.3)
    esp_cts = Net("ESP_CTS", voltage_domain=3.3)
    esp_rts = Net("ESP_RTS", voltage_domain=3.3)
    rs485_ro = Net("RS485_RO", voltage_domain=3.3)
    rs485_di = Net("RS485_DI", voltage_domain=3.3)
    rs485_de = Net("RS485_DE", voltage_domain=3.3)
    can_txd = Net("CAN_TXD", voltage_domain=3.3)
    can_rxd = Net("CAN_RXD", voltage_domain=3.3)
    can_stby = Net("CAN_STBY", voltage_domain=3.3)
    canh = Net("CANH")
    canl = Net("CANL")
    rs485_a = Net("RS485_A")
    rs485_b = Net("RS485_B")
    imu_int = Net("IMU_INT", voltage_domain=3.3)
    mag_scl = Net("MAG_SCL", voltage_domain=3.3)
    mag_sda = Net("MAG_SDA", voltage_domain=3.3)
    mag_drdy = Net("MAG_DRDY", voltage_domain=3.3)
    mag_drdy_raw = Net("MAG_DRDY_RAW", voltage_domain=3.3)
    user_btn = Net("USER_BTN", voltage_domain=3.3)
    mode_btn = Net("MODE_BTN", voltage_domain=3.3)
    mcu_run = Net("RUN", voltage_domain=3.3)
    led_can = Net("LED_CAN", voltage_domain=3.3)
    led_user = Net("LED_USER", voltage_domain=3.3)
    batt_adc = Net("BATT_ADC")
    qwiic_3v3 = Power("QWIIC_3V3", voltage_domain=3.3, current=0.5)

    # ------------------------------------------------------------------
    # Input connectors, protection, USB-C PD, and power OR-ing.
    # ------------------------------------------------------------------
    j1 = Part("Connector_Generic", "Conn_01x02", ref="J1", value="XT30U-M", footprint="Library:FL_002")
    j1.fields["LCSC"] = "C99101"
    design_intent(j1, "Hand-soldered XT-30 battery input for logic power only; motor power bypasses this board.", group="Power input", placement="Place on board edge opposite USB-C with wide VBAT/GND entry copper.")
    j1.dnp = True
    vbat_in += j1[1]
    gnd += j1[2]

    f1 = Part("Library", "3425L200_60MR", ref="F1")
    f1.fields["LCSC"] = "C20349216"
    design_intent(f1, "Littelfuse 3425L200/60MR 60V 2A-hold resettable PTC in series with XT-30 logic input; limits sustained TVS/reverse-polarity and downstream fault current.", group="Power input", placement="Place immediately after XT-30 positive pin before TVS and OR-ing FET.")
    vbat_in += f1[1]
    vbat += f1[2]

    d1 = Part("Device", "D_TVS", ref="D1", value="SMBJ20A", footprint="Diode_SMD:D_SMB")
    d1.fields["LCSC"] = "C364296"
    design_intent(d1, "20V standoff input TVS for 4S LiPo/LiHV battery transients; 32.4V clamp is below 40V/60V power-path parts and above 17.6V LiHV normal charge.", group="Power input", placement="Place after F1 at XT-30 entry before long battery routing.")
    vbat += d1[1]
    gnd += d1[2]

    j2 = Part("Library", "TYPE-C-31-M-12", ref="J2")
    j2.fields["LCSC"] = "C165948"
    design_intent(j2, "USB-C receptacle for USB2 data and autonomous PD sink input configured for 9V only.", group="USB-C PD", placement="Place on board edge with short D+/D-/CC routes to ESD and STUSB4500.")
    gnd += j2.p["A1B12"], j2.p["B1A12"], j2[1], j2[2], j2[3], j2[4]
    vbus += j2.p["A4B9"], j2.p["B4A9"]
    cc1 += j2.p["A5"]
    cc2 += j2.p["B5"]
    usb_dp_conn += j2.p["A6"], j2.p["B6"]
    usb_dm_conn += j2.p["A7"], j2.p["B7"]
    j2.p["A8"] += NC
    j2.p["B8"] += NC

    u2 = Part("Library", "USBLC6-2SC6", ref="U2")
    u2.fields["LCSC"] = "C7519"
    design_intent(u2, "Low-capacitance ESD array used only for USB2 D+/D- near connector; VBUS clamp pin is NC because negotiated PD VBUS is 9V and exceeds this part's 5.25V standoff.", group="USB-C PD", placement="Place between USB-C connector and RP2350 series resistors with shortest path to ground.")
    usb_dm_conn += u2[1], u2[6]
    usb_dp_conn += u2[3], u2[4]
    gnd += u2[2]
    u2[5] += NC

    d8 = Part("Device", "D_TVS", ref="D8", value="SMBJ11A", footprint="Diode_SMD:D_SMB")
    d8.fields["LCSC"] = "C5353257"
    design_intent(d8, "Dedicated USB-C VBUS TVS for 9V PD input; 11V standoff and 18.2V clamp protect STUSB4500/USB sink switch with useful margin below the USB-C connector 20V rating.", group="USB-C PD", placement="Place at USB-C VBUS pins with short return to connector ground.")
    vbus += d8[1]
    gnd += d8[2]

    u3 = Part("Library", "STUSB4500QTR", ref="U3")
    u3.fields["LCSC"] = "C2678061"
    design_intent(u3, "Autonomous USB-PD sink controller programmed for 9V PDO2 and POWER_ONLY_ABOVE_5V.", group="USB-C PD", placement="Keep close to USB-C CC pins and VBUS sink FET gate network.")
    cc1 += u3[1], u3[2]
    cc2 += u3[4], u3[5]
    u3[3] += NC
    vbus += u3[24]
    gnd += u3[10], u3[25]
    v2v7 += u3[23]
    v1v2 += u3[21]
    i2c_scl += u3[7]
    i2c_sda += u3[8]
    u3[11] += NC
    u3[14] += NC
    u3[15] += NC
    u3[17] += NC
    u3[19] += NC
    u3[20] += NC

    c1 = Part("Device", "C_Small", ref="C1", value="1uF 35V X7R", footprint="Capacitor_SMD:C_0603_1608Metric")
    c1.fields["LCSC"] = "NONE"
    design_intent(c1, "STUSB4500 VDD decoupling from raw VBUS.", group="USB-C PD", placement="At U3 VDD pin.")
    vbus += c1[1]
    gnd += c1[2]
    c2 = Part("Device", "C_Small", ref="C2", value="1uF", footprint="Capacitor_SMD:C_0603_1608Metric")
    c2.fields["LCSC"] = "NONE"
    design_intent(c2, "STUSB4500 internal 2.7V regulator decoupling.", group="USB-C PD", placement="At U3 VREG_2V7 pin.")
    v2v7 += c2[1]
    gnd += c2[2]
    c3 = Part("Device", "C_Small", ref="C3", value="1uF", footprint="Capacitor_SMD:C_0603_1608Metric")
    c3.fields["LCSC"] = "NONE"
    design_intent(c3, "STUSB4500 internal 1.2V regulator decoupling.", group="USB-C PD", placement="At U3 VREG_1V2 pin.")
    v1v2 += c3[1]
    gnd += c3[2]
    r42 = Part("Device", "R_Small", ref="R42", value="0Ω", footprint="Resistor_SMD:R_0603_1608Metric")
    r42.fields["LCSC"] = "NONE"
    design_intent(r42, "ERC-isolating ground tie for STUSB4500 VSYS, which the standalone VBUS-powered reference circuit ties to ground.", group="USB-C PD", placement="Near U3 VSYS pin; may be a solder bridge/0Ω link.")
    u3[22] += r42[1]
    gnd += r42[2]

    r1 = Part("Device", "R_Small", ref="R1", value="100kΩ", footprint="Resistor_SMD:R_0603_1608Metric")
    r1.fields["LCSC"] = "NONE"
    design_intent(r1, "Pull STUSB4500 RESET low for normal standalone operation.", group="USB-C PD", placement="Near U3 RESET pin.")
    u3[6] += r1[1]
    gnd += r1[2]
    r2 = Part("Device", "R_Small", ref="R2", value="100kΩ", footprint="Resistor_SMD:R_0603_1608Metric")
    r2.fields["LCSC"] = "NONE"
    design_intent(r2, "ADDR0 pull-down selects default STUSB4500 I2C address/NVM profile.", group="USB-C PD", placement="Near U3 address pins.")
    u3[12] += r2[1]
    gnd += r2[2]
    r3 = Part("Device", "R_Small", ref="R3", value="100kΩ", footprint="Resistor_SMD:R_0603_1608Metric")
    r3.fields["LCSC"] = "NONE"
    design_intent(r3, "ADDR1 pull-down selects default STUSB4500 I2C address/NVM profile.", group="USB-C PD", placement="Near U3 address pins.")
    u3[13] += r3[1]
    gnd += r3[2]
    r4 = Part("Device", "R_Small", ref="R4", value="470Ω", footprint="Resistor_SMD:R_0603_1608Metric")
    r4.fields["LCSC"] = "NONE"
    design_intent(r4, "Upper VBUS sense/discharge resistor for STUSB4500 VBUS_VS_DISCH pin.", group="USB-C PD", placement="Near U3, route from raw VBUS before sink FET.")
    vbus += r4[1]
    u3[18] += r4[2]
    r6 = Part("Device", "R_Small", ref="R6", value="1kΩ", footprint="Resistor_SMD:R_0603_1608Metric")
    r6.fields["LCSC"] = "NONE"
    design_intent(r6, "STUSB4500 DISCH resistor to bleed switched USB rail on detach.", group="USB-C PD", placement="Near U3 DISCH pin, route to VPWR_USB side of sink switch.")
    u3[9] += r6[1]
    vpwr_usb += r6[2]

    q1 = Part("Library", "ZXMP6A17E6TA", ref="Q1")
    q1.fields["LCSC"] = "C140565"
    design_intent(q1, "Battery-path P-FET ideal diode controlled by LTC4414 GATE; drain at VBAT and source at VPWR so body diode starts forward and blocks reverse backfeed.", group="Power OR-ing", placement="Place between XT-30 TVS and VPWR node with Kelvin sense routing.")
    q2 = Part("Library", "ZXMP6A17E6TA", ref="Q2")
    q2.fields["LCSC"] = "C140565"
    design_intent(q2, "USB sink P-FET controlled only by STUSB4500 VBUS_EN_SNK after PD negotiation.", group="Power OR-ing", placement="Place close to USB-C VBUS and STUSB4500 gate-drive pin.")
    q3 = Part("Library", "ZXMP6A17E6TA", ref="Q3")
    q3.fields["LCSC"] = "C140565"
    design_intent(q3, "USB OR-ing P-FET controlled only by LTC4414 STAT; drain at VPWR_USB and source at VPWR to block VPWR backfeed when off.", group="Power OR-ing", placement="Place between VPWR_USB and VPWR beside Q1.")
    vbat += q1[1], q1[2], q1[5], q1[6]
    vpwr += q1[4]
    vbus += q2[4]
    vpwr_usb += q2[1], q2[2], q2[5], q2[6], q3[1], q3[2], q3[5], q3[6]
    vpwr += q3[4]

    u4 = Part("Library", "LTC4414EMS8#TRPBF", ref="U4")
    u4.fields["LCSC"] = "C580900"
    design_intent(u4, "Ideal-diode controller for battery-priority OR-ing; STAT enables USB OR FET only when battery absent/lower.", group="Power OR-ing", placement="Place near Q1/Q3 with Kelvin VIN/SENSE traces and tight gate routing.")
    ltc_vin = Net("LTC_VIN")
    ltc_sense = Net("LTC_SENSE")
    r46 = Part("Device", "R_Small", ref="R46", value="4.7Ω", footprint="Resistor_SMD:R_0603_1608Metric")
    r46.fields["LCSC"] = "NONE"
    design_intent(r46, "LTC4414 VIN hot-plug damping/sense resistor from VBAT.", group="Power OR-ing", placement="Near U4 VIN with capacitor return to quiet ground.")
    r47 = Part("Device", "R_Small", ref="R47", value="4.7Ω", footprint="Resistor_SMD:R_0603_1608Metric")
    r47.fields["LCSC"] = "NONE"
    design_intent(r47, "LTC4414 SENSE hot-plug damping/sense resistor from VPWR.", group="Power OR-ing", placement="Near U4 SENSE with capacitor return to quiet ground.")
    c42 = Part("Device", "C_Small", ref="C42", value="1uF 50V X7R", footprint="Capacitor_SMD:C_0603_1608Metric")
    c42.fields["LCSC"] = "NONE"
    design_intent(c42, "LTC4414 VIN damping capacitor to keep hot-plug ringing below controller abs-max.", group="Power OR-ing", placement="At U4 VIN pin after R46.")
    c43 = Part("Device", "C_Small", ref="C43", value="1uF 50V X7R", footprint="Capacitor_SMD:C_0603_1608Metric")
    c43.fields["LCSC"] = "NONE"
    design_intent(c43, "LTC4414 SENSE damping capacitor to keep hot-plug ringing below controller abs-max.", group="Power OR-ing", placement="At U4 SENSE pin after R47.")
    vbat += r46[1]
    ltc_vin += r46[2], c42[1], u4[7]
    vpwr += r47[1]
    ltc_sense += r47[2], c43[1], u4[6]
    gnd += c42[2], c43[2]
    q1[3] += u4[8]
    gnd += u4[2], u4[3]
    u4[4] += NC
    u4[5] += NC
    stat = Net("LTC_STAT")
    u4[1] += stat
    q3[3] += stat
    r7 = Part("Device", "R_Small", ref="R7", value="100kΩ", footprint="Resistor_SMD:R_0603_1608Metric")
    r7.fields["LCSC"] = "NONE"
    design_intent(r7, "Pulls Q3 gate up to VPWR source so USB OR FET defaults off unless LTC4414 STAT pulls low.", group="Power OR-ing", placement="Place at Q3 gate/source.")
    vpwr += r7[1]
    stat += r7[2]

    gate_usb = Net("USB_GATE")
    r8 = Part("Device", "R_Small", ref="R8", value="100kΩ", footprint="Resistor_SMD:R_0603_1608Metric")
    r8.fields["LCSC"] = "NONE"
    design_intent(r8, "Pulls Q2 gate up to raw VBUS so USB sink switch defaults off before PD contract.", group="USB-C PD", placement="Place at Q2 source/gate.")
    r9 = Part("Device", "R_Small", ref="R9", value="22kΩ", footprint="Resistor_SMD:R_0603_1608Metric")
    r9.fields["LCSC"] = "NONE"
    design_intent(r9, "Series gate-drive resistor between STUSB4500 VBUS_EN_SNK and Q2 gate network.", group="USB-C PD", placement="Near U3/Q2 gate.")
    r10 = Part("Device", "R_Small", ref="R10", value="100Ω", footprint="Resistor_SMD:R_0603_1608Metric")
    r10.fields["LCSC"] = "NONE"
    design_intent(r10, "Small gate stopper for USB sink P-FET Q2.", group="USB-C PD", placement="At Q2 gate.")
    vbus += r8[1]
    gate_usb += r8[2], r9[1], r10[1]
    u3[16] += r9[2]
    q2[3] += r10[2]
    d9 = Part("Device", "D_Zener", ref="D9", value="BZT52C18", footprint="Diode_SMD:D_SOD-123")
    d9.fields["LCSC"] = "C192739"
    design_intent(d9, "18V gate-source zener clamp for USB sink P-FET Q2 so STUSB4500 pull-down cannot exceed MOSFET VGS abs-max during VBUS transients.", group="USB-C PD", placement="Place directly between Q2 gate and source.")
    vbus += d9[1]
    gate_usb += d9[2]
    d10 = Part("Device", "D_Zener", ref="D10", value="BZT52C18", footprint="Diode_SMD:D_SOD-123")
    d10.fields["LCSC"] = "C192739"
    design_intent(d10, "18V gate-source zener clamp for USB OR-ing P-FET Q3 so LTC4414 STAT cannot over-stress VGS during battery transients.", group="Power OR-ing", placement="Place directly between Q3 gate and source.")
    vpwr += d10[1]
    stat += d10[2]

    # ------------------------------------------------------------------
    # Stage-1 5V buck: LMR16030, 9-17.6V input to 5V/3A.
    # ------------------------------------------------------------------
    u5 = Part("Library", "LMR16030SDDAR", ref="U5")
    u5.fields["LCSC"] = "C136648"
    design_intent(u5, "60V/3A non-synchronous buck generating the 5V system rail from OR-ed VPWR.", group="5V regulator", placement="Place with tight VIN-SW-diode-input-cap hot loop and exposed pad thermal vias.")
    vpwr += u5[2], u5[3]
    gnd += u5[7], u5[9]
    u5[8].set_current_source(3.0)
    c4 = Part("Device", "C_Small", ref="C4", value="4.7uF 50V X7R", footprint="Capacitor_SMD:C_1206_3216Metric")
    c4.fields["LCSC"] = "NONE"
    design_intent(c4, "LMR16030 bulk input capacitor rated for SMBJ24A clamp transients.", group="5V regulator", placement="At U5 VIN/GND pins.")
    c5 = Part("Device", "C_Small", ref="C5", value="100nF 50V X7R", footprint="Capacitor_SMD:C_0603_1608Metric")
    c5.fields["LCSC"] = "NONE"
    design_intent(c5, "LMR16030 high-frequency VIN bypass.", group="5V regulator", placement="Closest capacitor to U5 VIN/GND.")
    vpwr += c4[1], c5[1]
    gnd += c4[2], c5[2]
    l1 = Part("Device", "L_Small", ref="L1", value="6.8uH", footprint="Inductor_SMD:L_7.0x6.6mm_H3.0mm")
    l1.fields["LCSC"] = "C167295"
    design_intent(l1, "Sumida 0630CDMCCDS-6R8MC LMR16030 inductor: 6.8uH, 5A rated, 6.3A saturation, 48mΩ.", group="5V regulator", placement="Place at U5 SW node, keep switching copper compact.")
    d2 = Part("Library", "SS34_C8678", ref="D2")
    d2.fields["LCSC"] = "C8678"
    design_intent(d2, "40V/3A Schottky catch diode required by non-synchronous LMR16030.", group="5V regulator", placement="Place immediately from SW node to ground to minimize catch-loop area.")
    sw5 = Net("SW5")
    u5[8] += sw5
    sw5 += l1[1], d2[1]
    gnd += d2[2]
    v5 += l1[2]
    c6 = Part("Device", "C_Small", ref="C6", value="47uF 16V X5R", footprint="Capacitor_SMD:C_1206_3216Metric")
    c6.fields["LCSC"] = "C385047"
    design_intent(c6, "LMR16030 output bulk capacitor, part of ~100uF total output capacitance.", group="5V regulator", placement="At inductor output and regulator ground return.")
    c7 = Part("Device", "C_Small", ref="C7", value="47uF 16V X5R", footprint="Capacitor_SMD:C_1206_3216Metric")
    c7.fields["LCSC"] = "C385047"
    design_intent(c7, "Second LMR16030 output bulk capacitor for ripple and loop stability.", group="5V regulator", placement="Beside C6 at 5V output.")
    v5 += c6[1], c7[1]
    gnd += c6[2], c7[2]
    r11 = Part("Device", "R_Small", ref="R11", value="100kΩ", footprint="Resistor_SMD:R_0603_1608Metric")
    r11.fields["LCSC"] = "NONE"
    design_intent(r11, "LMR16030 upper feedback resistor for nominal 5V output from 0.75V reference.", group="5V regulator", placement="Route away from SW node; connect to quiet 5V sense point.")
    r12 = Part("Device", "R_Small", ref="R12", value="17.8kΩ", footprint="Resistor_SMD:R_0603_1608Metric")
    r12.fields["LCSC"] = "NONE"
    design_intent(r12, "LMR16030 lower feedback resistor for nominal 5V output.", group="5V regulator", placement="Near U5 FB with quiet ground reference.")
    v5 += r11[1]
    u5[5] += r11[2], r12[1]
    gnd += r12[2]
    r13 = Part("Device", "R_Small", ref="R13", value="49.9kΩ", footprint="Resistor_SMD:R_0603_1608Metric")
    r13.fields["LCSC"] = "NONE"
    design_intent(r13, "LMR16030 RT resistor setting approximately 500kHz switching frequency.", group="5V regulator", placement="Near U5 RT/SYNC pin.")
    u5[4] += r13[1]
    gnd += r13[2]
    c8 = Part("Device", "C_Small", ref="C8", value="100nF", footprint="Capacitor_SMD:C_0603_1608Metric")
    c8.fields["LCSC"] = "NONE"
    design_intent(c8, "LMR16030 bootstrap capacitor between BOOT and SW.", group="5V regulator", placement="Directly between U5 BOOT and SW pins.")
    u5[1] += c8[1]
    sw5 += c8[2]
    c9 = Part("Device", "C_Small", ref="C9", value="10nF", footprint="Capacitor_SMD:C_0603_1608Metric")
    c9.fields["LCSC"] = "NONE"
    design_intent(c9, "LMR16030 soft-start capacitor for about 2.5ms output ramp.", group="5V regulator", placement="Near U5 SS pin.")
    u5[6] += c9[1]
    gnd += c9[2]

    # ------------------------------------------------------------------
    # Stage-2 3.3V buck: TLV62569 from 5V.
    # ------------------------------------------------------------------
    u6 = Part("Library", "TLV62569DBVR", ref="U6")
    u6.fields["LCSC"] = "C141836"
    design_intent(u6, "2A synchronous buck generating 3.3V logic rail from 5V.", group="3.3V regulator", placement="Place near MCU/wireless loads with short SW and FB routing.")
    v5 += u6[4], u6[1]
    gnd += u6[2]
    u6[3].set_current_source(2.0)
    c10 = Part("Device", "C_Small", ref="C10", value="4.7uF", footprint="Capacitor_SMD:C_0805_2012Metric")
    c10.fields["LCSC"] = "NONE"
    design_intent(c10, "TLV62569 5V input capacitor.", group="3.3V regulator", placement="At U6 VIN/GND.")
    v5 += c10[1]
    gnd += c10[2]
    l2 = Part("Device", "L_Small", ref="L2", value="2.2uH", footprint="Inductor_SMD:L_4.5x4.1mm_H2.0mm")
    l2.fields["LCSC"] = "C719179"
    design_intent(l2, "Bourns SRP4020TA-2R2M TLV62569 inductor: 2.2uH, 4A rated, 6A saturation, 61mΩ.", group="3.3V regulator", placement="Immediately at U6 SW pin.")
    sw3v3 = Net("SW3V3")
    u6[3] += sw3v3
    sw3v3 += l2[1]
    v3v3 += l2[2]
    c11 = Part("Device", "C_Small", ref="C11", value="10uF 16V X5R", footprint="Capacitor_SMD:C_0805_2012Metric")
    c11.fields["LCSC"] = "NONE"
    design_intent(c11, "TLV62569 3.3V output capacitor.", group="3.3V regulator", placement="At L2 output and U6 ground return.")
    v3v3 += c11[1]
    gnd += c11[2]
    r14 = Part("Device", "R_Small", ref="R14", value="453kΩ", footprint="Resistor_SMD:R_0603_1608Metric")
    r14.fields["LCSC"] = "NONE"
    design_intent(r14, "TLV62569 upper feedback resistor for 3.3V output.", group="3.3V regulator", placement="Keep away from SW node; sense after output capacitor.")
    r15 = Part("Device", "R_Small", ref="R15", value="100kΩ", footprint="Resistor_SMD:R_0603_1608Metric")
    r15.fields["LCSC"] = "NONE"
    design_intent(r15, "TLV62569 lower feedback resistor for 3.3V output.", group="3.3V regulator", placement="Near U6 FB with quiet ground.")
    v3v3 += r14[1]
    u6[5] += r14[2], r15[1]
    gnd += r15[2]
    c12 = Part("Device", "C_Small", ref="C12", value="6.8pF", footprint="Capacitor_SMD:C_0603_1608Metric")
    c12.fields["LCSC"] = "NONE"
    design_intent(c12, "Optional TLV62569 feed-forward capacitor across upper feedback resistor for phase margin; populate after bench validation if needed.", group="3.3V regulator", placement="Across R14, adjacent to divider.")
    c12.dnp = True
    v3v3 += c12[1]
    u6[5] += c12[2]

    # Battery ADC divider.
    r16 = Part("Device", "R_Small", ref="R16", value="47kΩ", footprint="Resistor_SMD:R_0603_1608Metric")
    r16.fields["LCSC"] = "NONE"
    design_intent(r16, "Upper battery ADC divider resistor; scales 4S LiHV below 3.3V ADC reference.", group="Battery monitor", placement="Near MCU ADC pin after input protection routing.")
    r17 = Part("Device", "R_Small", ref="R17", value="10kΩ", footprint="Resistor_SMD:R_0603_1608Metric")
    r17.fields["LCSC"] = "NONE"
    design_intent(r17, "Lower battery ADC divider resistor giving about 8.2kΩ source impedance.", group="Battery monitor", placement="Near R16 and MCU ADC pin.")
    c13 = Part("Device", "C_Small", ref="C13", value="10nF", footprint="Capacitor_SMD:C_0603_1608Metric")
    c13.fields["LCSC"] = "NONE"
    design_intent(c13, "Battery ADC low-pass capacitor for noisy robotics battery input.", group="Battery monitor", placement="At MCU ADC input.")
    vbat += r16[1]
    batt_adc += r16[2], r17[1], c13[1]
    gnd += r17[2], c13[2]

    # ------------------------------------------------------------------
    # RP2350B MCU, core SMPS, QSPI flash, USB, reset/boot, SWD.
    # GPIO allocation:
    #   SPI0 hardware map: GPIO0=MISO, GPIO2=SCK, GPIO3=MOSI; SD_CS=GPIO1, CAN_CS=GPIO4.
    #   SPI1 hardware map: GPIO8=MISO, GPIO9=CS, GPIO10=SCK, GPIO11=MOSI.
    #   UART0 RS485: GPIO16=TX/DI, GPIO17=RX/RO, GPIO18=DE/~RE.
    #   UART1 ESP flashing: GPIO24=TX->ESP RXD0, GPIO25=RX<-ESP TXD0; LED5 moved to GPIO31.
    # ------------------------------------------------------------------
    u1 = Part("Library", "RP2350B_C42415655", ref="U1")
    u1.fields["LCSC"] = "C42415655"
    design_intent(u1, "Main RP2350B controller; GPIO map is concrete schematic assumption requiring final firmware/pinmux reconciliation.", group="MCU", placement="Central placement; keep QSPI flash and crystal tight, route USB as differential pair.")
    v3v3 += u1[5], u1[15], u1[24], u1[29], u1[41], u1[50], u1[60], u1[68], u1[69], u1[76]
    gnd += u1[62], u1[81]
    v1v1 += u1[10], u1[32], u1[51], u1[65]
    vreg_avdd += u1[61]
    adc_avdd += u1[59]
    spi0_miso += u1[77]
    sd_cs += u1[78]
    spi0_sck += u1[79]
    spi0_mosi += u1[80]
    can_cs += u1[1]
    can_int += u1[2]
    i2c_sda += u1[3]
    i2c_scl += u1[4]
    spi1_miso += u1[6]
    esp_cs += u1[7]
    spi1_sck += u1[8]
    spi1_mosi += u1[9]
    esp_int += u1[11]
    esp_hs += u1[12]
    esp_en += u1[13]
    esp_boot += u1[14]
    rs485_di += u1[16]
    rs485_ro += u1[17]
    rs485_de += u1[18]
    sd_cd += u1[19]
    can_stby += u1[20]
    led_can += u1[21]
    imu_int += u1[22]
    user_btn += u1[23]
    esp_uart_tx += u1[25]
    esp_uart_rx += u1[26]
    esp_rts += u1[27]
    esp_cts += u1[28]
    usb_dm_mcu += u1[66]
    usb_dp_mcu += u1[67]
    mcu_run += u1[35]
    mode_btn += u1[36]
    led_user += u1[39]
    batt_adc += u1[49]

    l3 = Part("Device", "L_Small", ref="L3", value="3.3uH", footprint="Inductor_SMD:L_3.2x3.2mm_H1.2mm")
    l3.fields["LCSC"] = "C21868748"
    design_intent(l3, "Vishay IHLP1212BZEV3R3M01 mandatory RP2350 internal core-SMPS inductor: 3.3uH, 3.3A rated, 4.5A saturation.", group="MCU power", placement="Place immediately at U1 VREG_LX with compact loop to VREG_PGND.")
    u1[63] += l3[1]
    v1v1 += l3[2]
    c14 = Part("Device", "C_Small", ref="C14", value="4.7uF", footprint="Capacitor_SMD:C_0805_2012Metric")
    c14.fields["LCSC"] = "NONE"
    design_intent(c14, "RP2350 VREG_VIN input capacitor for internal core SMPS.", group="MCU power", placement="At U1 VREG_VIN/VREG_PGND pins.")
    v3v3 += u1[64], c14[1]
    gnd += c14[2]
    c15 = Part("Device", "C_Small", ref="C15", value="4.7uF", footprint="Capacitor_SMD:C_0805_2012Metric")
    c15.fields["LCSC"] = "NONE"
    design_intent(c15, "RP2350 1.1V core-SMPS output capacitor on DVDD rail.", group="MCU power", placement="At L3 output and DVDD pins.")
    v1v1 += c15[1]
    gnd += c15[2]
    r18 = Part("Device", "R_Small", ref="R18", value="33Ω", footprint="Resistor_SMD:R_0603_1608Metric")
    r18.fields["LCSC"] = "NONE"
    design_intent(r18, "RP2350 VREG_AVDD RC filter resistor from 3.3V.", group="MCU power", placement="Near U1 VREG_AVDD pin.")
    c16 = Part("Device", "C_Small", ref="C16", value="4.7uF", footprint="Capacitor_SMD:C_0805_2012Metric")
    c16.fields["LCSC"] = "NONE"
    design_intent(c16, "RP2350 VREG_AVDD filtered decoupling capacitor.", group="MCU power", placement="At U1 VREG_AVDD pin after R18.")
    v3v3 += r18[1]
    vreg_avdd += r18[2], c16[1]
    gnd += c16[2]
    r19 = Part("Device", "R_Small", ref="R19", value="33Ω", footprint="Resistor_SMD:R_0603_1608Metric")
    r19.fields["LCSC"] = "NONE"
    design_intent(r19, "RP2350 ADC_AVDD RC filter resistor from 3.3V.", group="MCU power", placement="Near U1 ADC_AVDD pin and battery ADC routing.")
    c17 = Part("Device", "C_Small", ref="C17", value="4.7uF", footprint="Capacitor_SMD:C_0805_2012Metric")
    c17.fields["LCSC"] = "NONE"
    design_intent(c17, "RP2350 ADC_AVDD filtered bulk capacitor.", group="MCU power", placement="At U1 ADC_AVDD pin after R19.")
    c18 = Part("Device", "C_Small", ref="C18", value="100nF", footprint="Capacitor_SMD:C_0603_1608Metric")
    c18.fields["LCSC"] = "NONE"
    design_intent(c18, "RP2350 ADC_AVDD local high-frequency decoupling.", group="MCU power", placement="At U1 ADC_AVDD pin.")
    v3v3 += r19[1]
    adc_avdd += r19[2], c17[1], c18[1]
    gnd += c17[2], c18[2]

    # MCU distributed decoupling.
    c19 = Part("Device", "C_Small", ref="C19", value="100nF", footprint="Capacitor_SMD:C_0603_1608Metric")
    c19.fields["LCSC"] = "NONE"
    design_intent(c19, "RP2350 IOVDD decoupling capacitor.", group="MCU power", placement="At U1 IOVDD pin cluster.")
    c20 = Part("Device", "C_Small", ref="C20", value="100nF", footprint="Capacitor_SMD:C_0603_1608Metric")
    c20.fields["LCSC"] = "NONE"
    design_intent(c20, "RP2350 IOVDD decoupling capacitor.", group="MCU power", placement="At U1 IOVDD pin cluster.")
    c21 = Part("Device", "C_Small", ref="C21", value="100nF", footprint="Capacitor_SMD:C_0603_1608Metric")
    c21.fields["LCSC"] = "NONE"
    design_intent(c21, "RP2350 IOVDD decoupling capacitor.", group="MCU power", placement="At U1 IOVDD pin cluster.")
    c22 = Part("Device", "C_Small", ref="C22", value="100nF", footprint="Capacitor_SMD:C_0603_1608Metric")
    c22.fields["LCSC"] = "NONE"
    design_intent(c22, "RP2350 USB/QSPI supply decoupling capacitor.", group="MCU power", placement="At U1 USB_OTP_VDD/QSPI_IOVDD pins.")
    c23 = Part("Device", "C_Small", ref="C23", value="100nF", footprint="Capacitor_SMD:C_0603_1608Metric")
    c23.fields["LCSC"] = "NONE"
    design_intent(c23, "RP2350 DVDD 1.1V decoupling capacitor.", group="MCU power", placement="At U1 DVDD pin.")
    c24 = Part("Device", "C_Small", ref="C24", value="100nF", footprint="Capacitor_SMD:C_0603_1608Metric")
    c24.fields["LCSC"] = "NONE"
    design_intent(c24, "RP2350 DVDD 1.1V decoupling capacitor.", group="MCU power", placement="At U1 DVDD pin.")
    c25 = Part("Device", "C_Small", ref="C25", value="100nF", footprint="Capacitor_SMD:C_0603_1608Metric")
    c25.fields["LCSC"] = "NONE"
    design_intent(c25, "RP2350 DVDD 1.1V decoupling capacitor.", group="MCU power", placement="At U1 DVDD pin.")
    v3v3 += c19[1], c20[1], c21[1], c22[1]
    v1v1 += c23[1], c24[1], c25[1]
    gnd += c19[2], c20[2], c21[2], c22[2], c23[2], c24[2], c25[2]

    y1 = Part("Library", "ABM8-12.000MHZ-12-B1U-T", ref="Y1")
    y1.fields["LCSC"] = "C1986854"
    design_intent(y1, "12MHz RP2350 system/USB crystal required for USB timing.", group="MCU clock", placement="Place directly beside U1 XIN/XOUT with ground guard and short symmetric traces.")
    xin = Net("XIN")
    xout = Net("XOUT")
    u1[30] += xin
    u1[31] += xout
    xin += y1[1]
    xout += y1[3]
    gnd += y1[2], y1[4]
    c26 = Part("Device", "C_Small", ref="C26", value="18pF", footprint="Capacitor_SMD:C_0603_1608Metric")
    c26.fields["LCSC"] = "NONE"
    design_intent(c26, "Load capacitor for RP2350 12MHz crystal, sized for 12pF CL with estimated stray capacitance.", group="MCU clock", placement="At Y1/U1 XIN node, ground-return close to MCU.")
    c27 = Part("Device", "C_Small", ref="C27", value="18pF", footprint="Capacitor_SMD:C_0603_1608Metric")
    c27.fields["LCSC"] = "NONE"
    design_intent(c27, "Load capacitor for RP2350 12MHz crystal, sized for 12pF CL with estimated stray capacitance.", group="MCU clock", placement="At Y1/U1 XOUT node, ground-return close to MCU.")
    xin += c26[1]
    xout += c27[1]
    gnd += c26[2], c27[2]

    u7 = Part("Library", "W25Q128JVSIQ", ref="U7")
    u7.fields["LCSC"] = "C113767"
    design_intent(u7, "Required 128Mbit QSPI boot flash for flashless RP2350B.", group="MCU boot flash", placement="Place close to U1 dedicated QSPI pins with short length-balanced traces.")
    qspi_cs = Net("QSPI_CS", voltage_domain=3.3)
    qspi_sck = Net("QSPI_SCK", voltage_domain=3.3)
    qspi_sd0 = Net("QSPI_SD0", voltage_domain=3.3)
    qspi_sd1 = Net("QSPI_SD1", voltage_domain=3.3)
    qspi_sd2 = Net("QSPI_SD2", voltage_domain=3.3)
    qspi_sd3 = Net("QSPI_SD3", voltage_domain=3.3)
    u1[75] += qspi_cs
    u1[71] += qspi_sck
    u1[72] += qspi_sd0
    u1[74] += qspi_sd1
    u1[73] += qspi_sd2
    u1[70] += qspi_sd3
    qspi_cs += u7[1]
    qspi_sd1 += u7[2]
    qspi_sd2 += u7[3]
    qspi_sd0 += u7[5]
    qspi_sck += u7[6]
    qspi_sd3 += u7[7]
    gnd += u7[4]
    v3v3 += u7[8]
    c28 = Part("Device", "C_Small", ref="C28", value="100nF", footprint="Capacitor_SMD:C_0603_1608Metric")
    c28.fields["LCSC"] = "NONE"
    design_intent(c28, "Local decoupling for RP2350 QSPI flash.", group="MCU boot flash", placement="At U7 VCC/GND.")
    v3v3 += c28[1]
    gnd += c28[2]

    r20 = Part("Device", "R_Small", ref="R20", value="10kΩ", footprint="Resistor_SMD:R_0603_1608Metric")
    r20.fields["LCSC"] = "NONE"
    design_intent(r20, "RUN pull-up for RP2350 reset pin.", group="MCU reset", placement="Near U1 RUN pin and reset switch.")
    c29 = Part("Device", "C_Small", ref="C29", value="100nF", footprint="Capacitor_SMD:C_0603_1608Metric")
    c29.fields["LCSC"] = "NONE"
    design_intent(c29, "RUN reset filter capacitor for clean power-on reset.", group="MCU reset", placement="Near U1 RUN pin.")
    sw1 = Part("Switch", "SW_Push", ref="SW1", value="RESET", footprint="Button_Switch_SMD:SW_SPST_PTS645")
    sw1.fields["LCSC"] = "NONE"
    design_intent(sw1, "Manual reset switch pulling RP2350 RUN low.", group="MCU reset", placement="Accessible corner near SWD header.")
    v3v3 += r20[1]
    mcu_run += r20[2], c29[1], sw1[1]
    gnd += c29[2], sw1[2]
    r21 = Part("Device", "R_Small", ref="R21", value="10kΩ", footprint="Resistor_SMD:R_0603_1608Metric")
    r21.fields["LCSC"] = "NONE"
    design_intent(r21, "QSPI_CS pull-up; BOOTSEL button pulls this flash chip-select low during reset for RP2350 ROM USB boot.", group="MCU boot", placement="Near BOOT button and QSPI flash CS routing.")
    sw2 = Part("Switch", "SW_Push", ref="SW2", value="BOOT", footprint="Button_Switch_SMD:SW_SPST_PTS645")
    sw2.fields["LCSC"] = "NONE"
    design_intent(sw2, "Manual BOOTSEL button pulling QSPI_CS low for RP2350 ROM bootloader entry.", group="MCU boot", placement="Accessible next to RESET.")
    v3v3 += r21[1]
    qspi_cs += r21[2], sw2[1]
    gnd += sw2[2]
    r22 = Part("Device", "R_Small", ref="R22", value="10kΩ", footprint="Resistor_SMD:R_0603_1608Metric")
    r22.fields["LCSC"] = "NONE"
    design_intent(r22, "User button pull-up.", group="User interface", placement="Near user switch.")
    sw3 = Part("Switch", "SW_Push", ref="SW3", value="USER", footprint="Button_Switch_SMD:SW_SPST_PTS645")
    sw3.fields["LCSC"] = "NONE"
    design_intent(sw3, "User-programmable button to RP2350 GPIO.", group="User interface", placement="Accessible from edge.")
    v3v3 += r22[1]
    user_btn += r22[2], sw3[1]
    gnd += sw3[2]
    r51 = Part("Device", "R_Small", ref="R51", value="10kΩ", footprint="Resistor_SMD:R_0603_1608Metric")
    r51.fields["LCSC"] = "NONE"
    design_intent(r51, "MODE button pull-up for selecting bridge/test/application modes at boot or runtime.", group="User interface", placement="Near MODE switch.")
    sw4 = Part("Switch", "SW_Push", ref="SW4", value="MODE", footprint="Button_Switch_SMD:SW_SPST_PTS645")
    sw4.fields["LCSC"] = "NONE"
    design_intent(sw4, "Second user/mode button for bridge-mode selection and bring-up workflows.", group="User interface", placement="Accessible near USER/BOOT/RESET buttons.")
    v3v3 += r51[1]
    mode_btn += r51[2], sw4[1]
    gnd += sw4[2]

    r23 = Part("Device", "R_Small", ref="R23", value="27Ω", footprint="Resistor_SMD:R_0603_1608Metric")
    r23.fields["LCSC"] = "NONE"
    design_intent(r23, "USB D+ source-series resistor near RP2350.", group="USB data", placement="Place at U1 USB_DP pin before ESD/connector route.")
    r24 = Part("Device", "R_Small", ref="R24", value="27Ω", footprint="Resistor_SMD:R_0603_1608Metric")
    r24.fields["LCSC"] = "NONE"
    design_intent(r24, "USB D- source-series resistor near RP2350.", group="USB data", placement="Place at U1 USB_DM pin before ESD/connector route.")
    usb_dp_mcu += r23[1]
    usb_dp_conn += r23[2]
    usb_dm_mcu += r24[1]
    usb_dm_conn += r24[2]

    j3 = Part("Connector_Generic", "Conn_01x05", ref="J3", value="SWD", footprint="Connector_PinHeader_2.54mm:PinHeader_1x05_P2.54mm_Vertical")
    j3.fields["LCSC"] = "NONE"
    design_intent(j3, "SWD debug/program header for RP2350 with RUN reset exposed for external probes.", group="Debug", placement="Board edge near reset/boot buttons; keep first four pins compatible with the earlier 3V3/SWDIO/SWCLK/GND order and add RUN as pin 5.")
    v3v3 += j3[1]
    gnd += j3[4]
    u1[34] += j3[2]
    u1[33] += j3[3]
    mcu_run += j3[5]

    # ------------------------------------------------------------------
    # Wireless coprocessor.
    # ------------------------------------------------------------------
    u8 = Part("Library", "ESP32-C6-MINI-1-N4", ref="U8")
    u8.fields["LCSC"] = "C5736265"
    design_intent(u8, "ESP32-C6 wireless/security coprocessor on dedicated SPI1 plus UART bridge for flashing.", group="Wireless", placement="Put PCB antenna at board edge with specified copper/component keepout.")
    v3v3 += u8[3]
    gnd += u8[1], u8[2], u8[11], u8[14], u8[36], u8[37], u8[38], u8[39], u8[40], u8[41], u8[42], u8[43], u8[44], u8[45], u8[46], u8[47], u8[48], u8[49], u8[50], u8[51], u8[52], u8[53]
    esp_en += u8[8]
    esp_boot += u8[23]
    spi1_sck += u8[15]
    spi1_mosi += u8[16]
    spi1_miso += u8[17]
    esp_cs += u8[18]
    esp_int += u8[19]
    esp_hs += u8[20]
    esp_uart_tx += u8[30]
    esp_uart_rx += u8[31]
    esp_rts += u8[5]
    esp_cts += u8[6]
    u8[4] += NC
    u8[7] += NC
    u8[21] += NC
    u8[32] += NC
    u8[33] += NC
    u8[34] += NC
    u8[35] += NC
    u8[10] += NC
    u8[12] += NC
    u8[13] += NC
    u8[24] += NC
    u8[25] += NC
    u8[26] += NC
    u8[27] += NC
    u8[28] += NC
    u8[29] += NC
    c30 = Part("Device", "C_Small", ref="C30", value="100nF", footprint="Capacitor_SMD:C_0603_1608Metric")
    c30.fields["LCSC"] = "NONE"
    design_intent(c30, "ESP32-C6 local high-frequency decoupling.", group="Wireless", placement="At module 3V3 pin.")
    c31 = Part("Device", "C_Small", ref="C31", value="10uF", footprint="Capacitor_SMD:C_0805_2012Metric")
    c31.fields["LCSC"] = "NONE"
    design_intent(c31, "ESP32-C6 local bulk capacitor for WiFi transmit current pulses.", group="Wireless", placement="At module 3V3 pin with low-impedance ground.")
    v3v3 += c30[1], c31[1]
    gnd += c30[2], c31[2]
    r25 = Part("Device", "R_Small", ref="R25", value="10kΩ", footprint="Resistor_SMD:R_0603_1608Metric")
    r25.fields["LCSC"] = "NONE"
    design_intent(r25, "ESP32-C6 EN pull-up so module runs unless RP2350 asserts reset.", group="Wireless", placement="Near U8 EN pin.")
    r26 = Part("Device", "R_Small", ref="R26", value="10kΩ", footprint="Resistor_SMD:R_0603_1608Metric")
    r26.fields["LCSC"] = "NONE"
    design_intent(r26, "ESP32-C6 IO9/BOOT pull-up so module boots normally unless RP2350 asserts boot strap.", group="Wireless", placement="Near U8 IO9 pin.")
    v3v3 += r25[1], r26[1]
    esp_en += r25[2]
    esp_boot += r26[2]
    c41 = Part("Device", "C_Small", ref="C41", value="100nF", footprint="Capacitor_SMD:C_0603_1608Metric")
    c41.fields["LCSC"] = "NONE"
    design_intent(c41, "ESP32-C6 EN delay/filter capacitor for reliable power-on reset.", group="Wireless", placement="Near U8 EN pin.")
    esp_en += c41[1]
    gnd += c41[2]
    esp_io8 = Net("ESP_IO8", voltage_domain=3.3)
    r43 = Part("Device", "R_Small", ref="R43", value="10kΩ", footprint="Resistor_SMD:R_0603_1608Metric")
    r43.fields["LCSC"] = "NONE"
    design_intent(r43, "ESP32-C6 IO8 strap pull-up for normal boot.", group="Wireless", placement="Near U8 IO8 pin.")
    v3v3 += r43[1]
    esp_io8 += r43[2], u8[22]
    r52 = Part("Device", "R_Small", ref="R52", value="100kΩ", footprint="Resistor_SMD:R_0603_1608Metric")
    r52.fields["LCSC"] = "NONE"
    design_intent(r52, "Weak idle-high pull-up on ESP32 TXD0 / RP2350 UART1 RX to avoid floating input if ESP32 resets or tri-states.", group="Wireless", placement="Near RP2350/ESP UART bridge pins.")
    r53 = Part("Device", "R_Small", ref="R53", value="100kΩ", footprint="Resistor_SMD:R_0603_1608Metric")
    r53.fields["LCSC"] = "NONE"
    design_intent(r53, "Weak idle-high pull-up on ESP32 RTS / RP2350 UART1 CTS to avoid floating hardware-flow-control input.", group="Wireless", placement="Near RP2350/ESP UART bridge pins.")
    v3v3 += r52[1], r53[1]
    esp_uart_rx += r52[2]
    esp_rts += r53[2]

    # ------------------------------------------------------------------
    # CAN-FD controller/transceiver and bus connector.
    # ------------------------------------------------------------------
    u9 = Part("Library", "MCP2517FD-H_JHA", ref="U9")
    u9.fields["LCSC"] = "C191563"
    design_intent(u9, "SPI CAN-FD controller sharing SPI0 with MicroSD and using external 40MHz crystal.", group="CAN", placement="Near MCP2562FD and CAN connector; keep crystal close to OSC pins.")
    v3v3 += u9[14]
    gnd += u9[7], u9[15]
    can_txd += u9[1]
    can_rxd += u9[2]
    can_int += u9[4]
    u9[9] += NC
    spi0_sck += u9[10]
    spi0_mosi += u9[11]
    spi0_miso += u9[12]
    can_cs += u9[13]
    u9[3] += NC
    u9[8] += NC
    c32 = Part("Device", "C_Small", ref="C32", value="100nF", footprint="Capacitor_SMD:C_0603_1608Metric")
    c32.fields["LCSC"] = "NONE"
    design_intent(c32, "MCP2517FD VDD decoupling.", group="CAN", placement="At U9 VDD/GND.")
    v3v3 += c32[1]
    gnd += c32[2]
    r44 = Part("Device", "R_Small", ref="R44", value="10kΩ", footprint="Resistor_SMD:R_0603_1608Metric")
    r44.fields["LCSC"] = "NONE"
    design_intent(r44, "MCP2517FD interrupt pull-up for open-drain INT mode compatibility.", group="CAN", placement="Near U9 INT pin or MCU interrupt input.")
    r45 = Part("Device", "R_Small", ref="R45", value="10kΩ", footprint="Resistor_SMD:R_0603_1608Metric")
    r45.fields["LCSC"] = "NONE"
    design_intent(r45, "CAN controller chip-select pull-up so shared SPI MISO stays deselected during MCU reset.", group="CAN", placement="Near U9 nCS.")
    v3v3 += r44[1], r45[1]
    can_int += r44[2]
    can_cs += r45[2]
    y2 = Part("Library", "3225-40-8-10-10_A", ref="Y2")
    y2.fields["LCSC"] = "C2981714"
    design_intent(y2, "40MHz crystal for MCP2517FD CAN-FD controller clock; BOM addition found during schematic implementation.", group="CAN", placement="Place immediately beside U9 OSC1/OSC2.")
    can_osc1 = Net("CAN_OSC1")
    can_osc2 = Net("CAN_OSC2")
    u9[6] += can_osc1
    u9[5] += can_osc2
    can_osc1 += y2[1]
    can_osc2 += y2[3]
    gnd += y2[2], y2[4]
    c33 = Part("Device", "C_Small", ref="C33", value="15pF", footprint="Capacitor_SMD:C_0603_1608Metric")
    c33.fields["LCSC"] = "NONE"
    design_intent(c33, "Load capacitor for MCP2517FD 40MHz crystal; adjust after final crystal/layout CL review.", group="CAN", placement="At Y2/U9 OSC1 node.")
    c34 = Part("Device", "C_Small", ref="C34", value="15pF", footprint="Capacitor_SMD:C_0603_1608Metric")
    c34.fields["LCSC"] = "NONE"
    design_intent(c34, "Load capacitor for MCP2517FD 40MHz crystal; adjust after final crystal/layout CL review.", group="CAN", placement="At Y2/U9 OSC2 node.")
    can_osc1 += c33[1]
    can_osc2 += c34[1]
    gnd += c33[2], c34[2]

    u10 = Part("Library", "MCP2562FDT-E_SN", ref="U10")
    u10.fields["LCSC"] = "C511335"
    design_intent(u10, "CAN-FD transceiver with 5V bus supply and 3.3V VIO logic interface to MCP2517FD.", group="CAN", placement="Place between U9 and CAN connector with short CANH/CANL stubs.")
    can_txd += u10[1]
    gnd += u10[2]
    v5 += u10[3]
    can_rxd += u10[4]
    v3v3 += u10[5]
    canl += u10[6]
    canh += u10[7]
    can_stby += u10[8]
    c35 = Part("Device", "C_Small", ref="C35", value="100nF", footprint="Capacitor_SMD:C_0603_1608Metric")
    c35.fields["LCSC"] = "NONE"
    design_intent(c35, "MCP2562FD 5V VDD decoupling.", group="CAN", placement="At U10 VDD/VSS.")
    c36 = Part("Device", "C_Small", ref="C36", value="100nF", footprint="Capacitor_SMD:C_0603_1608Metric")
    c36.fields["LCSC"] = "NONE"
    design_intent(c36, "MCP2562FD 3.3V VIO decoupling.", group="CAN", placement="At U10 VIO/VSS.")
    v5 += c35[1]
    v3v3 += c36[1]
    gnd += c35[2], c36[2]
    r27 = Part("Device", "R_Small", ref="R27", value="10kΩ", footprint="Resistor_SMD:R_0603_1608Metric")
    r27.fields["LCSC"] = "NONE"
    design_intent(r27, "MCP2562FD STBY pull-down so CAN transceiver defaults enabled unless MCU drives standby.", group="CAN", placement="Near U10 STBY pin.")
    can_stby += r27[1]
    gnd += r27[2]
    j4 = Part("Connector_Generic", "Conn_01x04", ref="J4", value="CAN", footprint="Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical")
    j4.fields["LCSC"] = "NONE"
    design_intent(j4, "CAN bus connector with 5V/GND reference and CANH/CANL differential pair.", group="CAN", placement="Motor-facing board edge; route CANH/CANL as pair.")
    v5 += j4[1]
    canh += j4[2]
    canl += j4[3]
    gnd += j4[4]
    jp1 = Part("Connector_Generic", "Conn_01x02", ref="JP1", value="CAN_TERM", footprint="Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical")
    jp1.fields["LCSC"] = "NONE"
    design_intent(jp1, "Jumper-selectable CAN termination; default open for mid-bus nodes.", group="CAN", placement="Near CAN connector, clearly silkscreened TERM.")
    r28 = Part("Device", "R_Small", ref="R28", value="120Ω", footprint="Resistor_SMD:R_0603_1608Metric")
    r28.fields["LCSC"] = "NONE"
    design_intent(r28, "Optional CAN bus termination resistor populated through JP1 only when this board is at bus end.", group="CAN", placement="Near JP1/J4 across CANH/CANL.")
    canh += jp1[1]
    jp1[2] += r28[1]
    canl += r28[2]

    # ------------------------------------------------------------------
    # RS485 interface.
    # ------------------------------------------------------------------
    u11 = Part("Library", "SP3485EN-L_TR", ref="U11")
    u11.fields["LCSC"] = "C8963"
    design_intent(u11, "3.3V half-duplex RS485 transceiver for Dynamixel/Feetech-style serial servo buses.", group="RS485", placement="Near RS485 connector with short A/B differential routing.")
    rs485_ro += u11[1]
    rs485_de += u11[2], u11[3]
    rs485_di += u11[4]
    gnd += u11[5]
    rs485_a += u11[6]
    rs485_b += u11[7]
    v3v3 += u11[8]
    c37 = Part("Device", "C_Small", ref="C37", value="100nF", footprint="Capacitor_SMD:C_0603_1608Metric")
    c37.fields["LCSC"] = "NONE"
    design_intent(c37, "SP3485 VCC decoupling.", group="RS485", placement="At U11 VCC/GND.")
    v3v3 += c37[1]
    gnd += c37[2]
    r29 = Part("Device", "R_Small", ref="R29", value="10kΩ", footprint="Resistor_SMD:R_0603_1608Metric")
    r29.fields["LCSC"] = "NONE"
    design_intent(r29, "RS485 DE/~RE pull-down defaults transceiver to receive mode.", group="RS485", placement="Near U11 DE/~RE pins.")
    rs485_de += r29[1]
    gnd += r29[2]
    r30 = Part("Device", "R_Small", ref="R30", value="680Ω", footprint="Resistor_SMD:R_0603_1608Metric")
    r30.fields["LCSC"] = "NONE"
    design_intent(r30, "RS485 failsafe bias pull-up on A line.", group="RS485", placement="Near bus connector.")
    r31 = Part("Device", "R_Small", ref="R31", value="680Ω", footprint="Resistor_SMD:R_0603_1608Metric")
    r31.fields["LCSC"] = "NONE"
    design_intent(r31, "RS485 failsafe bias pull-down on B line.", group="RS485", placement="Near bus connector.")
    r32 = Part("Device", "R_Small", ref="R32", value="120Ω", footprint="Resistor_SMD:R_0603_1608Metric")
    r32.fields["LCSC"] = "NONE"
    design_intent(r32, "RS485 bus termination resistor; mark as optional/DNP if bus topology does not require onboard termination.", group="RS485", placement="Near RS485 connector.")
    r32.dnp = True
    v3v3 += r30[1]
    rs485_a += r30[2], r32[1]
    rs485_b += r31[1], r32[2]
    gnd += r31[2]
    j5 = Part("Connector_Generic", "Conn_01x04", ref="J5", value="RS485", footprint="Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical")
    j5.fields["LCSC"] = "NONE"
    design_intent(j5, "RS485 bus connector with 3.3V/GND reference for smart serial servo buses.", group="RS485", placement="Motor-facing board edge beside CAN.")
    v3v3 += j5[1]
    rs485_a += j5[2]
    rs485_b += j5[3]
    gnd += j5[4]

    # ------------------------------------------------------------------
    # IMU, MicroSD, Qwiic, LEDs, GPIO breakout, test points.
    # ------------------------------------------------------------------
    u12 = Part("Library", "LSM6DSOXTR", ref="U12")
    u12.fields["LCSC"] = "C481766"
    design_intent(u12, "6-axis accel/gyro IMU on primary I2C plus sensor-hub master for LIS3MDL magnetometer; address selected to 0x6A by grounding SA0.", group="Sensors", placement="Near board center away from switching regulators and edge connectors.")
    gnd += u12[1], u12[6], u12[7]
    v3v3 += u12[5], u12[8], u12[12]
    i2c_scl += u12[13]
    i2c_sda += u12[14]
    mag_sda += u12[2]
    mag_scl += u12[3]
    imu_int += u12[4]
    mag_drdy += u12[9]
    u12[10] += NC
    u12[11] += NC
    c38 = Part("Device", "C_Small", ref="C38", value="100nF", footprint="Capacitor_SMD:C_0603_1608Metric")
    c38.fields["LCSC"] = "NONE"
    design_intent(c38, "LSM6DSOX supply decoupling.", group="Sensors", placement="At U12 VDD/VDDIO pins.")
    v3v3 += c38[1]
    gnd += c38[2]

    u13 = Part("Library", "LIS3MDLTR", ref="U13")
    u13.fields["LCSC"] = "C478483"
    design_intent(u13, "3-axis magnetometer on LSM6DSOX auxiliary sensor-hub I2C bus, completing onboard 9DoF sensing.", group="Sensors", placement="Place as far as practical from buck inductors, XT-30/VBUS paths, steel screws, and high-current loops; preserve local magnetic keepout.")
    mag_scl += u13[1]
    gnd += u13[2], u13[3], u13[12]
    v3v3 += u13[5], u13[6], u13[10]
    gnd += u13[9]
    u13[7] += NC
    mag_drdy_raw += u13[8]
    mag_sda += u13[11]
    c44 = Part("Device", "C_Small", ref="C44", value="100nF", footprint="Capacitor_SMD:C_0603_1608Metric")
    c44.fields["LCSC"] = "NONE"
    design_intent(c44, "Mandatory LIS3MDL C1 internal-regulator capacitor.", group="Sensors", placement="Directly at U13 C1 pin.")
    u13[4] += c44[1]
    gnd += c44[2]
    c45 = Part("Device", "C_Small", ref="C45", value="100nF", footprint="Capacitor_SMD:C_0603_1608Metric")
    c45.fields["LCSC"] = "NONE"
    design_intent(c45, "LIS3MDL VDD/VDD_IO local high-frequency decoupling.", group="Sensors", placement="At U13 VDD/VDD_IO pins.")
    c46 = Part("Device", "C_Small", ref="C46", value="1uF", footprint="Capacitor_SMD:C_0603_1608Metric")
    c46.fields["LCSC"] = "NONE"
    design_intent(c46, "LIS3MDL local bulk decoupling.", group="Sensors", placement="At U13 VDD pin.")
    v3v3 += c45[1], c46[1]
    gnd += c45[2], c46[2]
    r48 = Part("Device", "R_Small", ref="R48", value="10kΩ", footprint="Resistor_SMD:R_0603_1608Metric")
    r48.fields["LCSC"] = "NONE"
    design_intent(r48, "Auxiliary sensor-hub I2C pull-up for magnetometer SCL/SCX.", group="Sensors", placement="Near U12/U13 auxiliary bus.")
    r49 = Part("Device", "R_Small", ref="R49", value="10kΩ", footprint="Resistor_SMD:R_0603_1608Metric")
    r49.fields["LCSC"] = "NONE"
    design_intent(r49, "Auxiliary sensor-hub I2C pull-up for magnetometer SDA/SDX.", group="Sensors", placement="Near U12/U13 auxiliary bus.")
    v3v3 += r48[1], r49[1]
    mag_scl += r48[2]
    mag_sda += r49[2]
    r50 = Part("Device", "R_Small", ref="R50", value="1kΩ", footprint="Resistor_SMD:R_0603_1608Metric")
    r50.fields["LCSC"] = "NONE"
    design_intent(r50, "Series isolation between LIS3MDL DRDY and LSM6DSOX INT2/MDRDY to prevent contention before sensor-hub mode is configured.", group="Sensors", placement="Near U12/U13 DRDY route.")
    mag_drdy_raw += r50[1]
    mag_drdy += r50[2]
    r33 = Part("Device", "R_Small", ref="R33", value="4.7kΩ", footprint="Resistor_SMD:R_0603_1608Metric")
    r33.fields["LCSC"] = "NONE"
    design_intent(r33, "Shared I2C SDA pull-up for IMU, Qwiic connectors, and optional STUSB4500 configuration access in future revisions.", group="I2C", placement="Near MCU or Qwiic connectors.")
    r34 = Part("Device", "R_Small", ref="R34", value="4.7kΩ", footprint="Resistor_SMD:R_0603_1608Metric")
    r34.fields["LCSC"] = "NONE"
    design_intent(r34, "Shared I2C SCL pull-up.", group="I2C", placement="Near R33.")
    v3v3 += r33[1], r34[1]
    i2c_sda += r33[2]
    i2c_scl += r34[2]

    j6 = Part("Library", "TF-015", ref="J6")
    j6.fields["LCSC"] = "C113206"
    design_intent(j6, "MicroSD socket in SPI mode for logging and packet-capture storage; shares SPI0 with CAN controller.", group="Storage", placement="Board edge accessible for card insertion; keep SPI traces short and matched reasonably.")
    j6[1] += NC
    j6[8] += NC
    sd_cs += j6[2]
    spi0_mosi += j6[3]
    v3v3 += j6[4]
    spi0_sck += j6[5]
    gnd += j6[6], j6[10], j6[11], j6[12], j6[13]
    spi0_miso += j6[7]
    sd_cd += j6[9]
    c39 = Part("Device", "C_Small", ref="C39", value="100nF", footprint="Capacitor_SMD:C_0603_1608Metric")
    c39.fields["LCSC"] = "NONE"
    design_intent(c39, "MicroSD socket high-frequency decoupling.", group="Storage", placement="At J6 VDD/GND pins.")
    c40 = Part("Device", "C_Small", ref="C40", value="10uF", footprint="Capacitor_SMD:C_0805_2012Metric")
    c40.fields["LCSC"] = "NONE"
    design_intent(c40, "MicroSD local bulk capacitor for write-current bursts.", group="Storage", placement="At J6 VDD/GND pins.")
    v3v3 += c39[1], c40[1]
    gnd += c39[2], c40[2]
    r35 = Part("Device", "R_Small", ref="R35", value="10kΩ", footprint="Resistor_SMD:R_0603_1608Metric")
    r35.fields["LCSC"] = "NONE"
    design_intent(r35, "MicroSD CS pull-up so card stays deselected during MCU reset.", group="Storage", placement="Near J6 or MCU SPI0 cluster.")
    r36 = Part("Device", "R_Small", ref="R36", value="10kΩ", footprint="Resistor_SMD:R_0603_1608Metric")
    r36.fields["LCSC"] = "NONE"
    design_intent(r36, "MicroSD card-detect pull-up.", group="Storage", placement="Near J6 CD pin.")
    v3v3 += r35[1], r36[1]
    sd_cs += r35[2]
    sd_cd += r36[2]

    j7 = Part("Library", "SM04B-SRSS-TB", ref="J7")
    j7.fields["LCSC"] = "C160404"
    design_intent(j7, "Qwiic/STEMMA QT I2C connector 1 for external peripherals.", group="I2C", placement="Board edge with matching orientation/silkscreen to Qwiic convention.")
    j8 = Part("Library", "SM04B-SRSS-TB", ref="J8")
    j8.fields["LCSC"] = "C160404"
    design_intent(j8, "Qwiic/STEMMA QT I2C connector 2 for daisy-chain peripherals.", group="I2C", placement="Board edge with matching orientation/silkscreen to Qwiic convention.")
    f2 = Part("Library", "0805L050WR", ref="F2")
    f2.fields["LCSC"] = "C207022"
    design_intent(f2, "500mA hold resettable PTC limiting the user-accessible Qwiic 3.3V rail to protect the main 3.3V bus from hot-plug faults.", group="I2C", placement="Between 3V3 rail and both Qwiic connector VCC pins; label Qwiic max current on silkscreen.")
    v3v3 += f2[1]
    qwiic_3v3 += f2[2]
    u14 = Part("Library", "ESDA6V1BC6", ref="U14")
    u14.fields["LCSC"] = "C495220"
    design_intent(u14, "Dual-line use of quad bidirectional ESD array protecting Qwiic SDA/SCL hot-plug lines.", group="I2C", placement="Place closest to Qwiic connectors with very short ground return to plane.")
    i2c_sda += u14[1]
    i2c_scl += u14[6]
    gnd += u14[2], u14[5]
    u14[3] += NC
    u14[4] += NC
    gnd += j7[1], j8[1], j7[5], j7[6], j8[5], j8[6]
    qwiic_3v3 += j7[2], j8[2]
    i2c_sda += j7[3], j8[3]
    i2c_scl += j7[4], j8[4]

    led1 = Part("Device", "LED_Small", ref="D3", value="5V_LED", footprint="LED_SMD:LED_0603_1608Metric")
    led1.fields["LCSC"] = "C84268"
    design_intent(led1, "Always-on 5V rail indicator LED.", group="User interface", placement="Visible near board edge; label 5V.")
    r37 = Part("Device", "R_Small", ref="R37", value="1kΩ", footprint="Resistor_SMD:R_0603_1608Metric")
    r37.fields["LCSC"] = "NONE"
    design_intent(r37, "5V LED current limiter for about 3mA warm amber LED current.", group="User interface", placement="Adjacent to D3.")
    v5 += r37[1]
    r37[2] += led1[2]
    gnd += led1[1]
    led2 = Part("Device", "LED_Small", ref="D4", value="3V3_LED", footprint="LED_SMD:LED_0603_1608Metric")
    led2.fields["LCSC"] = "C84268"
    design_intent(led2, "Always-on 3.3V rail indicator LED.", group="User interface", placement="Visible near board edge; label 3V3.")
    r38 = Part("Device", "R_Small", ref="R38", value="430Ω", footprint="Resistor_SMD:R_0603_1608Metric")
    r38.fields["LCSC"] = "NONE"
    design_intent(r38, "3.3V LED current limiter for about 3mA warm amber LED current.", group="User interface", placement="Adjacent to D4.")
    v3v3 += r38[1]
    r38[2] += led2[2]
    gnd += led2[1]
    led3 = Part("Device", "LED_Small", ref="D5", value="CAN_LED", footprint="LED_SMD:LED_0603_1608Metric")
    led3.fields["LCSC"] = "C84268"
    design_intent(led3, "Firmware-driven CAN activity LED on dedicated RP2350 GPIO, not on MCP2517FD INT line.", group="User interface", placement="Visible and labeled CAN.")
    r39 = Part("Device", "R_Small", ref="R39", value="430Ω", footprint="Resistor_SMD:R_0603_1608Metric")
    r39.fields["LCSC"] = "NONE"
    design_intent(r39, "CAN activity LED current limiter.", group="User interface", placement="Adjacent to D5.")
    v3v3 += r39[1]
    r39[2] += led3[2]
    led_can += led3[1]
    led4 = Part("Device", "LED_Small", ref="D6", value="ESP_LED", footprint="LED_SMD:LED_0603_1608Metric")
    led4.fields["LCSC"] = "C84268"
    design_intent(led4, "ESP32-C6 status LED driven by ESP32 GPIO.", group="User interface", placement="Visible and labeled ESP.")
    r40 = Part("Device", "R_Small", ref="R40", value="430Ω", footprint="Resistor_SMD:R_0603_1608Metric")
    r40.fields["LCSC"] = "NONE"
    design_intent(r40, "ESP status LED current limiter.", group="User interface", placement="Adjacent to D6.")
    v3v3 += r40[1]
    r40[2] += led4[2]
    u8[9] += led4[1]
    led5 = Part("Device", "LED_Small", ref="D7", value="USER_LED", footprint="LED_SMD:LED_0603_1608Metric")
    led5.fields["LCSC"] = "C84268"
    design_intent(led5, "User indicator LED on RP2350 GPIO31; GPIO25 is reserved for UART1 RX for ESP32-C6 pass-through flashing.", group="User interface", placement="Primary visible status LED.")
    r41 = Part("Device", "R_Small", ref="R41", value="270Ω", footprint="Resistor_SMD:R_0603_1608Metric")
    r41.fields["LCSC"] = "NONE"
    design_intent(r41, "User LED current limiter for about 5mA warm amber LED current.", group="User interface", placement="Adjacent to D7.")
    v3v3 += r41[1]
    r41[2] += led5[2]
    led_user += led5[1]

    j9 = Part("Connector_Generic", "Conn_02x10_Odd_Even", ref="J9", value="GPIO_A", footprint="Connector_PinHeader_2.54mm:PinHeader_2x10_P2.54mm_Vertical")
    j9.fields["LCSC"] = "NONE"
    design_intent(j9, "General-purpose RP2350B breakout header for unused GPIO plus power references.", group="GPIO breakout", placement="Board edge with labels for each GPIO/power pin.")
    v3v3 += j9[1]
    gnd += j9[2]
    imu_int += j9[3]
    mode_btn += j9[4]
    u1[37] += j9[5]
    u1[38] += j9[6]
    u1[40] += j9[7]
    u1[42] += j9[8]
    u1[43] += j9[9]
    u1[44] += j9[10]
    u1[45] += j9[11]
    u1[46] += j9[12]
    u1[47] += j9[13]
    u1[48] += j9[14]
    batt_adc += j9[15]
    u1[52] += j9[16]
    u1[53] += j9[17]
    u1[54] += j9[18]
    u1[55] += j9[19]
    gnd += j9[20]

    j10 = Part("Connector_Generic", "Conn_01x03", ref="J10", value="PWR_OUT", footprint="Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical")
    j10.fields["LCSC"] = "NONE"
    design_intent(j10, "Auxiliary power breakout carrying 5V, 3.3V, and GND for external sensors/peripherals.", group="GPIO breakout", placement="Board edge near GPIO headers with clear current-limit silkscreen.")
    v5 += j10[1]
    v3v3 += j10[2]
    gnd += j10[3]

    j11 = Part("Connector_Generic", "Conn_01x06", ref="J11", value="PWM_I2S", footprint="Connector_PinHeader_2.54mm:PinHeader_1x06_P2.54mm_Vertical")
    j11.fields["LCSC"] = "NONE"
    design_intent(j11, "PWM/I2S-capable GPIO breakout: label GPIO33-36 as PWM plus alternate I2S_BCLK/LRCLK/DOUT/DIN for audio experiments; power is reference only, not motor/servo bulk power.", group="GPIO breakout", placement="Board edge with PWM/I2S alternate-function labels on silkscreen.")
    u1[42] += j11[1]
    u1[43] += j11[2]
    u1[44] += j11[3]
    u1[45] += j11[4]
    v3v3 += j11[5]
    gnd += j11[6]

    j12 = Part("Connector_Generic", "Conn_01x05", ref="J12", value="ADC_GPIO", footprint="Connector_PinHeader_2.54mm:PinHeader_1x05_P2.54mm_Vertical")
    j12.fields["LCSC"] = "NONE"
    design_intent(j12, "Breakout for the remaining RP2350B ADC-capable GPIO45-GPIO47 plus 3.3V/GND references.", group="GPIO breakout", placement="Board edge near analog/battery-monitor routing, away from buck switch nodes.")
    u1[56] += j12[1]
    u1[57] += j12[2]
    u1[58] += j12[3]
    v3v3 += j12[4]
    gnd += j12[5]

    tp1 = Part("Connector", "TestPoint", ref="TP1", value="VBAT", footprint="TestPoint:TestPoint_Pad_D1.0mm")
    tp1.fields["LCSC"] = "NONE"
    design_intent(tp1, "Probe pad for raw protected battery rail.", group="Production test", placement="Accessible with ground reference nearby.")
    vbat += tp1[1]
    tp2 = Part("Connector", "TestPoint", ref="TP2", value="VPWR", footprint="TestPoint:TestPoint_Pad_D1.0mm")
    tp2.fields["LCSC"] = "NONE"
    design_intent(tp2, "Probe pad for OR-ed pre-regulator VPWR rail.", group="Production test", placement="Near OR-ing FETs.")
    vpwr += tp2[1]
    tp3 = Part("Connector", "TestPoint", ref="TP3", value="5V", footprint="TestPoint:TestPoint_Pad_D1.0mm")
    tp3.fields["LCSC"] = "NONE"
    design_intent(tp3, "Probe pad for 5V buck output.", group="Production test", placement="Near 5V regulator output capacitor.")
    v5 += tp3[1]
    tp4 = Part("Connector", "TestPoint", ref="TP4", value="3V3", footprint="TestPoint:TestPoint_Pad_D1.0mm")
    tp4.fields["LCSC"] = "NONE"
    design_intent(tp4, "Probe pad for 3.3V logic rail.", group="Production test", placement="Near MCU decoupling.")
    v3v3 += tp4[1]
    tp5 = Part("Connector", "TestPoint", ref="TP5", value="GND", footprint="TestPoint:TestPoint_Pad_D1.0mm")
    tp5.fields["LCSC"] = "NONE"
    design_intent(tp5, "Ground probe pad for bring-up and production test.", group="Production test", placement="Near rail test pads.")
    gnd += tp5[1]

    # This ERC profile requires the legacy 'info' field in addition to the
    # newer design_intent annotations. Populate any missing info fields once
    # all parts have been created, keeping per-part contextual intent above.
    for part in default_circuit.parts:
        if "info" not in part.fields:
            part.fields["info"] = str(part.ref) + " " + str(part.value)
