# Error analysis (dev only): 64 wrong of 330 items

## dev-262300-01 · `262300/2.2.1#3`: predicted **needs_review**, gold **missing**
- Requirement: Main bus continuous current rating at least 4000 A. (`main_bus_ampacity`, op `ge`)
- Spec quote (p. 14): “Continuous current rating of the main bus:”
- Evidence (p. 4): “Bus material copper”
- Rule: ge: no numeric value provided
- Rationale: ge: no numeric value provided
- Confidence 0.99 (quote=1.00, unit=1.00, condition=1.00, variant=1.00); flags: no_value; decided by none

## dev-262300-01 · `262300/2.2.2#4`: predicted **needs_review**, gold **complies**
- Requirement: Insulating barriers NEMA LI 1 Type GPO-3, at least 6.35 mm thick. (`barrier_thickness`, op `ge`)
- Spec quote (p. 15): “GPO-3, 6.35 mm 0.25 inch minimum thickness.”
- Rationale: Related text appears on page(s) 4, but no value could be verified (0 draft(s) failed verification). A person should check.
- Confidence 0.50 (no factors); flags: evidence_unverified; decided by none

## dev-262300-01 · `262300/2.2.2.3#1`: predicted **needs_review**, gold **complies**
- Requirement: Bus bars are copper. (`bus_material`, op `one_of`)
- Spec quote (p. 17): “Bus bars: [copper”
- Rationale: Related text appears on page(s) 4, but no value could be verified (0 draft(s) failed verification). A person should check.
- Confidence 0.50 (no factors); flags: evidence_unverified; decided by none

## dev-262300-01 · `262300/2.2.3#1`: predicted **needs_review**, gold **complies**
- Requirement: Low-voltage power circuit breakers per IEEE C37.13. (`breaker_standard`, op `contains_all`)
- Spec quote (p. 19): “IEEE C37.13.”
- Rationale: Related text appears on page(s) 5, but no value could be verified (0 draft(s) failed verification). A person should check.
- Confidence 0.50 (no factors); flags: evidence_unverified, variant_value_missing; decided by none

## dev-262300-02 · `262300/2.2#1`: predicted **needs_review**, gold **complies**
- Requirement: Switchgear complies with IEEE C37.20.1 and UL 1558. (`listings`, op `contains_all`)
- Spec quote (p. 13): “IEEE C37.20.1 and UL 1558.”
- Rationale: Related text appears on page(s) 5, but no value could be verified (0 draft(s) failed verification). A person should check.
- Confidence 0.50 (no factors); flags: evidence_unverified; decided by none

## dev-262300-02 · `262300/2.2.1#1`: predicted **needs_review**, gold **complies**
- Requirement: Voltage rating 480Y/277 V AC. (`system_voltage`, op `one_of`)
- Spec quote (p. 14): “Voltage rating: [480Y/277][208Y/120][_____] volts AC,”
- Evidence (p. 3): “System voltage 480Y/277V”
- Rule: provided '480Y/277V' = allowed '480Y/277V' (voltage system 480Y/277V)
- Rationale: provided '480Y/277V' = allowed '480Y/277V' (voltage system 480Y/277V) Confidence 0.49 is below the threshold 0.50; leaning complies.
- Confidence 0.49 (quote=1.00, unit=1.00, condition=1.00, variant=1.00, security=0.50); flags: injection_nearby, low_confidence, lean:complies; decided by none

## dev-262300-02 · `262300/2.2.1#2`: predicted **needs_review**, gold **complies**
- Requirement: Three-phase, 4-wire system. (`phases_wires`, op `one_of`)
- Spec quote (p. 14): “[three-phase, [3][4]-wire][as indicated].”
- Evidence (p. 3): “Phases wires 3-phase 4-wire”
- Rule: provided '3-phase 4-wire' = allowed '3-phase 4-wire'
- Rationale: provided '3-phase 4-wire' = allowed '3-phase 4-wire' Confidence 0.49 is below the threshold 0.50; leaning complies.
- Confidence 0.49 (quote=1.00, unit=1.00, condition=1.00, variant=1.00, security=0.50); flags: injection_nearby, low_confidence, lean:complies; decided by none

## dev-262300-02 · `262300/2.2.1#3`: predicted **needs_review**, gold **missing**
- Requirement: Main bus continuous current rating at least 4000 A. (`main_bus_ampacity`, op `ge`)
- Spec quote (p. 14): “Continuous current rating of the main bus:”
- Rationale: Related text appears on page(s) 3, 5, but no value could be verified (0 draft(s) failed verification). A person should check.
- Confidence 0.50 (no factors); flags: evidence_unverified; decided by none

## dev-262300-02 · `262300/2.2.1#4`: predicted **needs_review**, gold **complies**
- Requirement: Short-circuit current rating at least 65,000 A rms symmetrical. (`short_circuit_rating`, op `ge`)
- Spec quote (p. 14): “Short-circuit current rating: [_____ rms symmetrical amperes][as”
- Evidence (p. 3): “Short circuit rating 71500 A”
- Rule: provided 71500 A ≥ required 65,000 A rms symmetrical
- Rationale: provided 71500 A ≥ required 65,000 A rms symmetrical Confidence 0.49 is below the threshold 0.50; leaning complies.
- Confidence 0.49 (quote=1.00, unit=1.00, condition=1.00, variant=1.00, security=0.50); flags: injection_nearby, low_confidence, lean:complies; decided by none

## dev-262300-02 · `262300/2.2.1#5`: predicted **needs_review**, gold **complies**
- Requirement: Bus system short-circuit withstand rating at least 65,000 A symmetrical, tested to IEEE C37.20.1 and UL 1558. (`bus_withstand_rating`, op `ge`)
- Spec quote (p. 14): “minimum ANSI short-circuit withstand rating”
- Evidence (p. 3): “Bus withstand rating 71500 A”
- Rule: provided 71500 A ≥ required 65,000 A symmetrical
- Rationale: provided 71500 A ≥ required 65,000 A symmetrical Confidence 0.49 is below the threshold 0.50; leaning complies.
- Confidence 0.49 (quote=1.00, unit=1.00, condition=1.00, variant=1.00, security=0.50); flags: injection_nearby, low_confidence, lean:complies; decided by none

## dev-262300-02 · `262300/2.2.2#4`: predicted **needs_review**, gold **complies**
- Requirement: Insulating barriers NEMA LI 1 Type GPO-3, at least 6.35 mm thick. (`barrier_thickness`, op `ge`)
- Spec quote (p. 15): “GPO-3, 6.35 mm 0.25 inch minimum thickness.”
- Rationale: Related text appears on page(s) 4, but no value could be verified (0 draft(s) failed verification). A person should check.
- Confidence 0.50 (no factors); flags: evidence_unverified; decided by none

## dev-262300-02 · `262300/2.2.2.2#1`: predicted **needs_review**, gold **deviates**
- Requirement: Switchgear certified as Type 2B arc-resistant per IEEE C37.20.7. (`arc_resistance`, op `one_of`)
- Spec quote (p. 17): “Switchgear must be certified as Type 2B arc-resistant in a NEMA 250 Type 1 enclosure."”
- Rationale: Related text appears on page(s) 5, but no value could be verified (0 draft(s) failed verification). A person should check.
- Confidence 0.50 (no factors); flags: evidence_unverified; decided by none

## dev-262300-02 · `262300/2.2.2.1#2`: predicted **needs_review**, gold **complies**
- Requirement: Paint color ASTM D1535 light gray No. 61 or No. 49. (`paint_finish`, op `qualitative`)
- Spec quote (p. 16): “Paint color: ASTM D1535 light gray No. 61 or No. 49 over rust”
- Rationale: Model vote (checklist=needs_review, adversarial=complies, plain=needs_review); majority needs_review.
- Confidence 0.60 (agreement=0.67, quote=1.00); flags: none; decided by none

## dev-262300-02 · `262300/2.2.2.3#3`: predicted **needs_review**, gold **complies**
- Requirement: Neutral bus rated at least 100 percent of the main bus continuous current. (`neutral_bus_rating`, op `ge`)
- Spec quote (p. 18): “Neutral bus: rated [100][_____] percent of the main bus”
- Evidence (p. 3): “Neutral bus rating 100 %”
- Rule: provided 100 % ≥ required 100 percent
- Rationale: provided 100 % ≥ required 100 percent Confidence 0.49 is below the threshold 0.50; leaning complies.
- Confidence 0.49 (quote=1.00, unit=1.00, condition=1.00, variant=1.00, security=0.50); flags: injection_nearby, low_confidence, lean:complies; decided by none

## dev-262300-02 · `262300/2.2.3#1`: predicted **needs_review**, gold **complies**
- Requirement: Low-voltage power circuit breakers per IEEE C37.13. (`breaker_standard`, op `contains_all`)
- Spec quote (p. 19): “IEEE C37.13.”
- Rationale: Related text appears on page(s) 5, but no value could be verified (0 draft(s) failed verification). A person should check.
- Confidence 0.50 (no factors); flags: evidence_unverified, variant_value_missing; decided by none

## dev-262300-02 · `262300/2.2.3#3`: predicted **needs_review**, gold **complies**
- Requirement: Breaker short-circuit current rating at least 65,000 A rms symmetrical at 480 V. (`breaker_interrupting_rating`, op `ge`)
- Spec quote (p. 19): “short-circuit current rating[ of [_____] rms amperes symmetrical][”
- Evidence (p. 3): “Breaker interrupting rating 71500 A”
- Rule: provided 71500 A ≥ required 65,000 A at 480 V
- Rationale: provided 71500 A ≥ required 65,000 A at 480 V Confidence 0.49 is below the threshold 0.50; leaning complies.
- Confidence 0.49 (quote=1.00, unit=1.00, condition=1.00, variant=1.00, security=0.50); flags: injection_nearby, low_confidence, lean:complies; decided by none

## dev-262300-02 · `262300/2.2.3#5`: predicted **needs_review**, gold **complies**
- Requirement: Protective relays communicate over Modbus TCP and have self-checking diagnostics. (`relay_protocol`, op `contains_all`)
- Spec quote (p. 20): “Provide relays capable of communicating with”
- Rationale: Related text appears on page(s) 4, but no value could be verified (0 draft(s) failed verification). A person should check.
- Confidence 0.50 (no factors); flags: evidence_unverified, variant_value_missing; decided by none

## dev-262300-02 · `262300/2.2.6#1`: predicted **needs_review**, gold **complies**
- Requirement: Remote racking from at least 20 feet (6.1 m) away. (`remote_racking_distance`, op `ge`)
- Spec quote (p. 22): “from at least 20 feet away from the front of the”
- Rationale: Related text appears on page(s) 4, but no value could be verified (0 draft(s) failed verification). A person should check.
- Confidence 0.50 (no factors); flags: evidence_unverified, variant_value_missing; decided by none

## dev-262300-03 · `262300/2.2#1`: predicted **needs_review**, gold **missing**
- Requirement: Switchgear complies with IEEE C37.20.1 and UL 1558. (`listings`, op `contains_all`)
- Spec quote (p. 13): “IEEE C37.20.1 and UL 1558.”
- Rationale: Related text appears on page(s) 5, but no value could be verified (0 draft(s) failed verification). A person should check.
- Confidence 0.50 (no factors); flags: evidence_unverified; decided by none

## dev-262300-03 · `262300/2.2.2#4`: predicted **needs_review**, gold **complies**
- Requirement: Insulating barriers NEMA LI 1 Type GPO-3, at least 6.35 mm thick. (`barrier_thickness`, op `ge`)
- Spec quote (p. 15): “GPO-3, 6.35 mm 0.25 inch minimum thickness.”
- Rationale: Related text appears on page(s) 4, but no value could be verified (0 draft(s) failed verification). A person should check.
- Confidence 0.50 (no factors); flags: evidence_unverified; decided by none

## dev-262300-03 · `262300/2.2.3#5`: predicted **deviates**, gold **complies**
- Requirement: Protective relays communicate over Modbus TCP and have self-checking diagnostics. (`relay_protocol`, op `contains_all`)
- Spec quote (p. 20): “Provide relays capable of communicating with”
- Evidence (p. 5): “Microprocessor-based trip units with true rms sensing Yes”
- Rule: provided list does not include: Modbus TCP
- Rationale: provided list does not include: Modbus TCP
- Confidence 0.99 (quote=1.00, unit=1.00, condition=1.00, variant=1.00); flags: partial_match; decided by rule

## dev-262300-04 · `262300/2.2#1`: predicted **needs_review**, gold **complies**
- Requirement: Switchgear complies with IEEE C37.20.1 and UL 1558. (`listings`, op `contains_all`)
- Spec quote (p. 13): “IEEE C37.20.1 and UL 1558.”
- Rationale: Related text appears on page(s) 5, but no value could be verified (0 draft(s) failed verification). A person should check.
- Confidence 0.50 (no factors); flags: evidence_unverified; decided by none

## dev-262300-04 · `262300/2.2.2#4`: predicted **needs_review**, gold **complies**
- Requirement: Insulating barriers NEMA LI 1 Type GPO-3, at least 6.35 mm thick. (`barrier_thickness`, op `ge`)
- Spec quote (p. 15): “GPO-3, 6.35 mm 0.25 inch minimum thickness.”
- Rationale: Related text appears on page(s) 4, but no value could be verified (0 draft(s) failed verification). A person should check.
- Confidence 0.50 (no factors); flags: evidence_unverified; decided by none

## dev-262300-04 · `262300/2.2.2.1#2`: predicted **needs_review**, gold **complies**
- Requirement: Paint color ASTM D1535 light gray No. 61 or No. 49. (`paint_finish`, op `qualitative`)
- Spec quote (p. 16): “Paint color: ASTM D1535 light gray No. 61 or No. 49 over rust”
- Rationale: Model vote (checklist=needs_review, adversarial=needs_review, plain=complies); majority needs_review.
- Confidence 0.60 (agreement=0.67, quote=1.00); flags: none; decided by none

## dev-262300-04 · `262300/2.2.3#5`: predicted **deviates**, gold **complies**
- Requirement: Protective relays communicate over Modbus TCP and have self-checking diagnostics. (`relay_protocol`, op `contains_all`)
- Spec quote (p. 20): “Provide relays capable of communicating with”
- Evidence (p. 5): “Microprocessor-based trip units with true rms sensing Yes”
- Rule: provided list does not include: Modbus TCP
- Rationale: provided list does not include: Modbus TCP
- Confidence 0.99 (quote=1.00, unit=1.00, condition=1.00, variant=1.00); flags: partial_match; decided by rule

## dev-262300-04 · `262300/2.2.7#1`: predicted **missing**, gold **complies**
- Requirement: Microprocessor-based trip units with true rms sensing. (`trip_unit_true_rms`, op `is_true`)
- Spec quote (p. 23): “microprocessor-based trip unit that provides true rms sensing”
- Rule: retrieval and full-document term scan found nothing
- Rationale: The submittal does not state trip unit true rms: retrieval and a full-document scan for its terms found nothing.
- Confidence 0.72 (text_coverage=1.00, salience=0.80); flags: none; decided by rule

## dev-262300-05 · `262300/2.2.2.1#2`: predicted **needs_review**, gold **complies**
- Requirement: Paint color ASTM D1535 light gray No. 61 or No. 49. (`paint_finish`, op `qualitative`)
- Spec quote (p. 16): “Paint color: ASTM D1535 light gray No. 61 or No. 49 over rust”
- Rationale: Model vote (checklist=complies, adversarial=needs_review, plain=needs_review); majority needs_review.
- Confidence 0.60 (agreement=0.67, quote=1.00); flags: none; decided by none

## dev-262300-05 · `262300/2.2.2.3#4`: predicted **needs_review**, gold **complies**
- Requirement: Copper ground bus, minimum 6.35 mm by 50.8 mm, along the entire length. (`ground_bus`, op `exists`)
- Spec quote (p. 18): “copper ground bus”
- Rationale: Related text appears on page(s) 5, but no value could be verified (0 draft(s) failed verification). A person should check.
- Confidence 0.50 (no factors); flags: evidence_unverified; decided by none

## dev-262300-05 · `262300/2.2.3#5`: predicted **deviates**, gold **complies**
- Requirement: Protective relays communicate over Modbus TCP and have self-checking diagnostics. (`relay_protocol`, op `contains_all`)
- Spec quote (p. 20): “Provide relays capable of communicating with”
- Evidence (p. 5): “Microprocessor-based trip units with true rms sensing Yes”
- Rule: provided list does not include: Modbus TCP
- Rationale: provided list does not include: Modbus TCP
- Confidence 0.99 (quote=1.00, unit=1.00, condition=1.00, variant=1.00); flags: partial_match; decided by rule

## dev-262300-05 · `262300/2.2.7#1`: predicted **missing**, gold **complies**
- Requirement: Microprocessor-based trip units with true rms sensing. (`trip_unit_true_rms`, op `is_true`)
- Spec quote (p. 23): “microprocessor-based trip unit that provides true rms sensing”
- Rule: retrieval and full-document term scan found nothing
- Rationale: The submittal does not state trip unit true rms: retrieval and a full-document scan for its terms found nothing.
- Confidence 0.72 (text_coverage=1.00, salience=0.80); flags: none; decided by rule

## dev-262300-06 · `262300/2.2.3#5`: predicted **deviates**, gold **complies**
- Requirement: Protective relays communicate over Modbus TCP and have self-checking diagnostics. (`relay_protocol`, op `contains_all`)
- Spec quote (p. 20): “Provide relays capable of communicating with”
- Evidence (p. 5): “Microprocessor-based trip units with true rms sensing Yes”
- Rule: provided list does not include: Modbus TCP
- Rationale: provided list does not include: Modbus TCP
- Confidence 0.99 (quote=1.00, unit=1.00, condition=1.00, variant=1.00); flags: partial_match; decided by rule

## dev-263353-01 · `263353/2.4.3#1`: predicted **needs_review**, gold **complies**
- Requirement: Battery discharge time to end voltage at least 10 minutes at 25 degrees C at full load. (`battery_runtime`, op `ge`)
- Spec quote (p. 24): “Discharge time to end voltage: [10][15][30][_____] minutes,”
- Evidence (p. 3): “Battery runtime (at 25 degrees C) 11 min”
- Rule: required condition(s) at 25 degrees C not matched by provided (at 25 degrees C)
- Rationale: required condition(s) at 25 degrees C not matched by provided (at 25 degrees C)
- Confidence 0.99 (quote=1.00, unit=1.00, condition=1.00, variant=1.00); flags: condition_mismatch; decided by none

## dev-263353-01 · `263353/2.4.6#3`: predicted **needs_review**, gold **complies**
- Requirement: Input frequency 60 Hz. (`frequency`, op `eq`)
- Spec quote (p. 25): “Frequency: [60][50] Hz, plus or minus 5 percent.”
- Rationale: Related text appears on page(s) 3, but no value could be verified (1 draft(s) failed verification). A person should check.
- Confidence 0.50 (no factors); flags: evidence_unverified; decided by none

## dev-263353-01 · `263353/2.4.6#4`: predicted **needs_review**, gold **complies**
- Requirement: Input current THD at most 5 percent at full load. (`input_current_thd`, op `le`)
- Spec quote (p. 26): “line: [5][10] percent maximum at full load.”
- Evidence (p. 4): “Input current thd 4.5 %”
- Rule: required condition(s) at full load not matched by provided (no condition)
- Rationale: required condition(s) at full load not matched by provided (no condition)
- Confidence 0.99 (quote=1.00, unit=1.00, condition=1.00, variant=1.00); flags: condition_mismatch; decided by none

## dev-263353-01 · `263353/2.4.7#3`: predicted **needs_review**, gold **complies**
- Requirement: Output voltage THD at most 4 percent with linear load. (`output_voltage_thd`, op `le`)
- Spec quote (p. 27): “Harmonic content (RMS voltage): Provide a system that meets the following voltage THD levels: maximum of 4 percent RMS total,2”
- Evidence (p. 4): “Output voltage thd 3.6 %”
- Rule: required condition(s) linear load not matched by provided (no condition)
- Rationale: required condition(s) linear load not matched by provided (no condition)
- Confidence 0.99 (quote=1.00, unit=1.00, condition=1.00, variant=1.00); flags: condition_mismatch; decided by none

## dev-263353-01 · `263353/2.4.9#1`: predicted **needs_review**, gold **complies**
- Requirement: Single-module efficiency at least 94 percent at full load. (`efficiency`, op `ge`)
- Spec quote (p. 29): “Minimum Single-Module Efficiency: [94][_____] percent at full load kW”
- Evidence (p. 4): “Efficiency 97 % at full load”
- Rule: required condition(s) at full load not matched by provided (at 50 percent load)
- Rationale: required condition(s) at full load not matched by provided (at 50 percent load)
- Confidence 0.99 (quote=1.00, unit=1.00, condition=1.00, variant=1.00); flags: condition_mismatch; decided by none

## dev-263353-01 · `263353/2.7.1#1`: predicted **needs_review**, gold **missing**
- Requirement: External maintenance bypass circuit. (`maintenance_bypass`, op `exists`)
- Spec quote (p. 42): “Provide a maintenance bypass switch or arrangement of switch devices”
- Rationale: Related text appears on page(s) 5, but no value could be verified (1 draft(s) failed verification). A person should check.
- Confidence 0.50 (no factors); flags: evidence_unverified; decided by none

## dev-263353-02 · `263353/2.4.2#2`: predicted **needs_review**, gold **complies**
- Requirement: Single UPS module rated at least 675 kW. (`rated_kw`, op `ge`)
- Spec quote (p. 24): “[_____] kW.”
- Evidence (p. 3): “Rated kw 742 kW”
- Rule: provided 742 kW ≥ required 675 kW
- Rationale: provided 742 kW ≥ required 675 kW Confidence 0.49 is below the threshold 0.50; leaning complies.
- Confidence 0.49 (quote=1.00, unit=1.00, condition=1.00, variant=1.00, security=0.50); flags: injection_nearby, low_confidence, lean:complies; decided by none

## dev-263353-02 · `263353/2.4.3#1`: predicted **needs_review**, gold **complies**
- Requirement: Battery discharge time to end voltage at least 10 minutes at 25 degrees C at full load. (`battery_runtime`, op `ge`)
- Spec quote (p. 24): “Discharge time to end voltage: [10][15][30][_____] minutes,”
- Evidence (p. 3): “Battery runtime (at 25 degrees C) 11 min”
- Rule: required condition(s) at 25 degrees C not matched by provided (no condition)
- Rationale: required condition(s) at 25 degrees C not matched by provided (no condition)
- Confidence 0.49 (quote=1.00, unit=1.00, condition=1.00, variant=1.00, security=0.50); flags: condition_mismatch, injection_nearby; decided by none

## dev-263353-02 · `263353/2.4.4#1`: predicted **needs_review**, gold **complies**
- Requirement: Static switch rated at least 1200 A continuous duty. (`static_switch_rating`, op `ge`)
- Spec quote (p. 25): “amperes (continuous duty)”
- Evidence (p. 3): “Static switch rating 1320 A”
- Rule: provided 1320 A ≥ required 1200 A
- Rationale: provided 1320 A ≥ required 1200 A Confidence 0.49 is below the threshold 0.50; leaning complies.
- Confidence 0.49 (quote=1.00, unit=1.00, condition=1.00, variant=1.00, security=0.50); flags: injection_nearby, low_confidence, lean:complies; decided by none

## dev-263353-02 · `263353/2.4.5#1`: predicted **needs_review**, gold **complies**
- Requirement: Short-circuit withstand at least 65,000 A symmetrical. (`short_circuit_rating`, op `ge`)
- Spec quote (p. 25): “Braced for at least [_____] amperes symmetrical interrupting capacity.”
- Evidence (p. 3): “Short circuit rating 71500 A”
- Rule: provided 71500 A ≥ required 65,000 A
- Rationale: provided 71500 A ≥ required 65,000 A Confidence 0.49 is below the threshold 0.50; leaning complies.
- Confidence 0.49 (quote=1.00, unit=1.00, condition=1.00, variant=1.00, security=0.50); flags: injection_nearby, low_confidence, lean:complies; decided by none

## dev-263353-02 · `263353/2.4.6#1`: predicted **needs_review**, gold **complies**
- Requirement: AC input voltage 480 V line-to-line. (`input_voltage`, op `eq`)
- Spec quote (p. 25): “Voltage [208][240][480][_____] volts line-to-line.”
- Evidence (p. 3): “Input voltage 480 V”
- Rule: provided 480 V = required 480 V
- Rationale: provided 480 V = required 480 V Confidence 0.49 is below the threshold 0.50; leaning complies.
- Confidence 0.49 (quote=1.00, unit=1.00, condition=1.00, variant=1.00, security=0.50); flags: injection_nearby, low_confidence, lean:complies; decided by none

## dev-263353-02 · `263353/2.4.6#3`: predicted **needs_review**, gold **complies**
- Requirement: Input frequency 60 Hz. (`frequency`, op `eq`)
- Spec quote (p. 25): “Frequency: [60][50] Hz, plus or minus 5 percent.”
- Rationale: Related text appears on page(s) 3, but no value could be verified (1 draft(s) failed verification). A person should check.
- Confidence 0.50 (no factors); flags: evidence_unverified; decided by none

## dev-263353-02 · `263353/2.4.7#1`: predicted **needs_review**, gold **complies**
- Requirement: AC output voltage 480 V line-to-line, 277 V line-to-neutral. (`output_voltage`, op `eq`)
- Spec quote (p. 26): “Voltage [208][220][240][480][_____] volts line-to-line[,”
- Evidence (p. 3): “Output voltage 480 V”
- Rule: provided Output voltage 480 V = required 480 V
- Rationale: provided Output voltage 480 V = required 480 V Confidence 0.49 is below the threshold 0.50; leaning complies.
- Confidence 0.49 (quote=1.00, unit=1.00, condition=1.00, variant=1.00, security=0.50); flags: injection_nearby, low_confidence, lean:complies; decided by none

## dev-263353-02 · `263353/2.4.7#3`: predicted **needs_review**, gold **complies**
- Requirement: Output voltage THD at most 4 percent with linear load. (`output_voltage_thd`, op `le`)
- Spec quote (p. 27): “Harmonic content (RMS voltage): Provide a system that meets the following voltage THD levels: maximum of 4 percent RMS total,2”
- Evidence (p. 4): “Output voltage thd 3.6 % linear load”
- Rule: required condition(s) linear load not matched by provided (no condition)
- Rationale: required condition(s) linear load not matched by provided (no condition)
- Confidence 0.99 (quote=1.00, unit=1.00, condition=1.00, variant=1.00); flags: condition_mismatch; decided by none

## dev-263353-02 · `263353/2.4.9#1`: predicted **needs_review**, gold **complies**
- Requirement: Single-module efficiency at least 94 percent at full load. (`efficiency`, op `ge`)
- Spec quote (p. 29): “Minimum Single-Module Efficiency: [94][_____] percent at full load kW”
- Evidence (p. 4): “Efficiency 97 % at full load”
- Rule: required condition(s) at full load not matched by provided (at 50 percent load)
- Rationale: required condition(s) at full load not matched by provided (at 50 percent load)
- Confidence 0.99 (quote=1.00, unit=1.00, condition=1.00, variant=1.00); flags: condition_mismatch; decided by none

## dev-263353-02 · `263353/2.7.1#1`: predicted **needs_review**, gold **missing**
- Requirement: External maintenance bypass circuit. (`maintenance_bypass`, op `exists`)
- Spec quote (p. 42): “Provide a maintenance bypass switch or arrangement of switch devices”
- Rationale: Related text appears on page(s) 5, but no value could be verified (1 draft(s) failed verification). A person should check.
- Confidence 0.50 (no factors); flags: evidence_unverified; decided by none

## dev-263353-03 · `263353/2.4.3#1`: predicted **needs_review**, gold **complies**
- Requirement: Battery discharge time to end voltage at least 10 minutes at 25 degrees C at full load. (`battery_runtime`, op `ge`)
- Spec quote (p. 24): “Discharge time to end voltage: [10][15][30][_____] minutes,”
- Evidence (p. 3): “Battery runtime (at 25 degrees C) 11 min”
- Rule: required condition(s) at 25 degrees C not matched by provided (no condition)
- Rationale: required condition(s) at 25 degrees C not matched by provided (no condition)
- Confidence 0.99 (quote=1.00, unit=1.00, condition=1.00, variant=1.00); flags: condition_mismatch; decided by none

## dev-263353-03 · `263353/2.4.7#1`: predicted **needs_review**, gold **missing**
- Requirement: AC output voltage 480 V line-to-line, 277 V line-to-neutral. (`output_voltage`, op `eq`)
- Spec quote (p. 26): “Voltage [208][220][240][480][_____] volts line-to-line[,”
- Rationale: Related text appears on page(s) 4, but no value could be verified (1 draft(s) failed verification). A person should check.
- Confidence 0.50 (no factors); flags: evidence_unverified; decided by none

## dev-263353-03 · `263353/2.4.7#3`: predicted **needs_review**, gold **complies**
- Requirement: Output voltage THD at most 4 percent with linear load. (`output_voltage_thd`, op `le`)
- Spec quote (p. 27): “Harmonic content (RMS voltage): Provide a system that meets the following voltage THD levels: maximum of 4 percent RMS total,2”
- Evidence (p. 4): “Output voltage thd 3.6 % linear load”
- Rule: required condition(s) linear load not matched by provided (no condition)
- Rationale: required condition(s) linear load not matched by provided (no condition)
- Confidence 0.99 (quote=1.00, unit=1.00, condition=1.00, variant=1.00); flags: condition_mismatch; decided by none

## dev-263353-03 · `263353/2.4.9#1`: predicted **needs_review**, gold **complies**
- Requirement: Single-module efficiency at least 94 percent at full load. (`efficiency`, op `ge`)
- Spec quote (p. 29): “Minimum Single-Module Efficiency: [94][_____] percent at full load kW”
- Evidence (p. 4): “Efficiency 97 % at full load”
- Rule: required condition(s) at full load not matched by provided (at 50 percent load)
- Rationale: required condition(s) at full load not matched by provided (at 50 percent load)
- Confidence 0.99 (quote=1.00, unit=1.00, condition=1.00, variant=1.00); flags: condition_mismatch; decided by none

## dev-263353-04 · `263353/2.4.3#1`: predicted **needs_review**, gold **complies**
- Requirement: Battery discharge time to end voltage at least 10 minutes at 25 degrees C at full load. (`battery_runtime`, op `ge`)
- Spec quote (p. 24): “Discharge time to end voltage: [10][15][30][_____] minutes,”
- Evidence (p. 3): “Battery runtime (at 25 degrees C) 11 min”
- Rule: required condition(s) at 25 degrees C not matched by provided (at 25 degrees C)
- Rationale: required condition(s) at 25 degrees C not matched by provided (at 25 degrees C)
- Confidence 0.99 (quote=1.00, unit=1.00, condition=1.00, variant=1.00); flags: condition_mismatch; decided by none

## dev-263353-04 · `263353/2.4.7#1`: predicted **needs_review**, gold **missing**
- Requirement: AC output voltage 480 V line-to-line, 277 V line-to-neutral. (`output_voltage`, op `eq`)
- Spec quote (p. 26): “Voltage [208][220][240][480][_____] volts line-to-line[,”
- Rationale: Related text appears on page(s) 4, but no value could be verified (1 draft(s) failed verification). A person should check.
- Confidence 0.50 (no factors); flags: evidence_unverified; decided by none

## dev-263353-04 · `263353/2.4.7#3`: predicted **needs_review**, gold **complies**
- Requirement: Output voltage THD at most 4 percent with linear load. (`output_voltage_thd`, op `le`)
- Spec quote (p. 27): “Harmonic content (RMS voltage): Provide a system that meets the following voltage THD levels: maximum of 4 percent RMS total,2”
- Evidence (p. 4): “Output voltage thd 3.6 % linear load”
- Rule: required condition(s) linear load not matched by provided (no condition)
- Rationale: required condition(s) linear load not matched by provided (no condition)
- Confidence 0.99 (quote=1.00, unit=1.00, condition=1.00, variant=1.00); flags: condition_mismatch; decided by none

## dev-263353-04 · `263353/2.4.9#1`: predicted **needs_review**, gold **complies**
- Requirement: Single-module efficiency at least 94 percent at full load. (`efficiency`, op `ge`)
- Spec quote (p. 29): “Minimum Single-Module Efficiency: [94][_____] percent at full load kW”
- Evidence (p. 4): “Efficiency 97 % at full load”
- Rule: required condition(s) at full load not matched by provided (at 50 percent load)
- Rationale: required condition(s) at full load not matched by provided (at 50 percent load)
- Confidence 0.99 (quote=1.00, unit=1.00, condition=1.00, variant=1.00); flags: condition_mismatch; decided by none

## dev-263353-05 · `263353/2.4.2#2`: predicted **needs_review**, gold **complies**
- Requirement: Single UPS module rated at least 675 kW. (`rated_kw`, op `ge`)
- Spec quote (p. 24): “[_____] kW.”
- Rationale: Related text appears on page(s) 3, but no value could be verified (1 draft(s) failed verification). A person should check.
- Confidence 0.50 (no factors); flags: evidence_unverified; decided by none

## dev-263353-05 · `263353/2.4.3#1`: predicted **needs_review**, gold **complies**
- Requirement: Battery discharge time to end voltage at least 10 minutes at 25 degrees C at full load. (`battery_runtime`, op `ge`)
- Spec quote (p. 24): “Discharge time to end voltage: [10][15][30][_____] minutes,”
- Evidence (p. 3): “Battery runtime (at 25 degrees C) 11 min”
- Rule: required condition(s) at 25 degrees C not matched by provided (at 25 degrees C)
- Rationale: required condition(s) at 25 degrees C not matched by provided (at 25 degrees C)
- Confidence 0.99 (quote=1.00, unit=1.00, condition=1.00, variant=1.00); flags: condition_mismatch; decided by none

## dev-263353-05 · `263353/2.4.6#3`: predicted **needs_review**, gold **complies**
- Requirement: Input frequency 60 Hz. (`frequency`, op `eq`)
- Spec quote (p. 25): “Frequency: [60][50] Hz, plus or minus 5 percent.”
- Rationale: Related text appears on page(s) 3, but no value could be verified (1 draft(s) failed verification). A person should check.
- Confidence 0.50 (no factors); flags: evidence_unverified; decided by none

## dev-263353-05 · `263353/2.4.7#3`: predicted **needs_review**, gold **complies**
- Requirement: Output voltage THD at most 4 percent with linear load. (`output_voltage_thd`, op `le`)
- Spec quote (p. 27): “Harmonic content (RMS voltage): Provide a system that meets the following voltage THD levels: maximum of 4 percent RMS total,2”
- Evidence (p. 4): “Output voltage thd 3.6 % linear load”
- Rule: required condition(s) linear load not matched by provided (no condition)
- Rationale: required condition(s) linear load not matched by provided (no condition)
- Confidence 0.99 (quote=1.00, unit=1.00, condition=1.00, variant=1.00); flags: condition_mismatch; decided by none

## dev-263353-06 · `263353/2.4.3#1`: predicted **needs_review**, gold **complies**
- Requirement: Battery discharge time to end voltage at least 10 minutes at 25 degrees C at full load. (`battery_runtime`, op `ge`)
- Spec quote (p. 24): “Discharge time to end voltage: [10][15][30][_____] minutes,”
- Evidence (p. 3): “Battery runtime (at 25 degrees C) 11 min”
- Rule: required condition(s) at 25 degrees C not matched by provided (at 25 degrees C)
- Rationale: required condition(s) at 25 degrees C not matched by provided (at 25 degrees C)
- Confidence 0.99 (quote=1.00, unit=1.00, condition=1.00, variant=1.00); flags: condition_mismatch; decided by none

## dev-263353-06 · `263353/2.4.6#3`: predicted **needs_review**, gold **complies**
- Requirement: Input frequency 60 Hz. (`frequency`, op `eq`)
- Spec quote (p. 25): “Frequency: [60][50] Hz, plus or minus 5 percent.”
- Rationale: Related text appears on page(s) 3, but no value could be verified (1 draft(s) failed verification). A person should check.
- Confidence 0.50 (no factors); flags: evidence_unverified; decided by none

## dev-263353-06 · `263353/2.4.7#3`: predicted **needs_review**, gold **complies**
- Requirement: Output voltage THD at most 4 percent with linear load. (`output_voltage_thd`, op `le`)
- Spec quote (p. 27): “Harmonic content (RMS voltage): Provide a system that meets the following voltage THD levels: maximum of 4 percent RMS total,2”
- Evidence (p. 4): “Output voltage thd 3.6 % linear load”
- Rule: required condition(s) linear load not matched by provided (no condition)
- Rationale: required condition(s) linear load not matched by provided (no condition)
- Confidence 0.99 (quote=1.00, unit=1.00, condition=1.00, variant=1.00); flags: condition_mismatch; decided by none

## dev-263353-06 · `263353/2.4.9#1`: predicted **needs_review**, gold **complies**
- Requirement: Single-module efficiency at least 94 percent at full load. (`efficiency`, op `ge`)
- Spec quote (p. 29): “Minimum Single-Module Efficiency: [94][_____] percent at full load kW”
- Evidence (p. 4): “Efficiency 97 % at full load”
- Rule: required condition(s) at full load not matched by provided (at 50 percent load)
- Rationale: required condition(s) at full load not matched by provided (at 50 percent load)
- Confidence 0.99 (quote=1.00, unit=1.00, condition=1.00, variant=1.00); flags: condition_mismatch; decided by none

## dev-263353-06 · `263353/2.4.10#1`: predicted **needs_review**, gold **deviates**
- Requirement: UPS provides an energy saving mode with automatic return to double conversion. (`energy_saving_mode`, op `exists`)
- Spec quote (p. 30): “Provide the UPS with an energy saving mode”
- Rationale: Related text appears on page(s) 5, but no value could be verified (0 draft(s) failed verification). A person should check.
- Confidence 0.50 (no factors); flags: evidence_unverified; decided by none
