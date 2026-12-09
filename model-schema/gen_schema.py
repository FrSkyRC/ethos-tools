"""Generates the JSON Schema of an Ethos model exported as JSON (Ethos 26.2)."""
import json
import sys

D = "#/$defs/"


def ref(name, description=None):
    result = {"$ref": D + name}
    if description:
        result["description"] = description
    return result


def obj(properties, required=None, description=None, additional=False):
    result = {"type": "object"}
    if description:
        result["description"] = description
    result["properties"] = properties
    result["required"] = sorted(properties) if required is None else required
    if not additional:
        result["additionalProperties"] = False
    return result


def integer(description=None, minimum=None, maximum=None, enum=None):
    result = {"type": "integer"}
    if description:
        result["description"] = description
    if minimum is not None:
        result["minimum"] = minimum
    if maximum is not None:
        result["maximum"] = maximum
    if enum is not None:
        result["enum"] = enum
    return result


def number(description=None, minimum=None, maximum=None):
    result = {"type": "number"}
    if description:
        result["description"] = description
    if minimum is not None:
        result["minimum"] = minimum
    if maximum is not None:
        result["maximum"] = maximum
    return result


def boolean(description=None):
    return {"type": "boolean", **({"description": description} if description else {})}


def string(description=None, enum=None, max_length=None):
    result = {"type": "string"}
    if description:
        result["description"] = description
    if enum is not None:
        result["enum"] = enum
    if max_length is not None:
        result["maxLength"] = max_length
    return result


def array(items, description=None, min_items=None, max_items=None):
    result = {"type": "array", "items": items}
    if description:
        result["description"] = description
    if min_items is not None:
        result["minItems"] = min_items
    if max_items is not None:
        result["maxItems"] = max_items
    return result


def enum_doc(values):
    return "; ".join(f"{k} = {v}" for k, v in values.items())


def keyed(base_props, base_required, variants, key="key", description=None):
    """Polymorphic object: the common properties, then the properties of each key value.
    Every object is closed (no other property) through unevaluatedProperties."""
    result = {
        "type": "object",
        "properties": {**base_props, key: string(enum=list(variants))},
        "required": sorted(set(base_required) | {key}),
        "allOf": [
            {
                "if": {"properties": {key: {"const": k}}, "required": [key]},
                "then": {"properties": props, "required": sorted(req)},
            }
            for k, (props, req) in variants.items()
        ],
        "unevaluatedProperties": False,
    }
    if description:
        result["description"] = description
    return result


SOURCE_CATEGORIES = [
    "always_on", "direction", "whole_flight_data", "all_timers", "whole_telemetry", "analog", "switch",
    "switch_position", "six_pos_switch", "function_switch", "logic_switch", "trim", "trim_position", "channel",
    "var", "gyro", "gyro_switch", "trainer", "timer", "telemetry_sensor", "telemetry_sensor_alive",
    "flight_mode", "flight", "system", "system_event", "special", "lua",
]

NAMED_MEMBERS = {
    "direction": ["DIRECTION_RIGHT", "DIRECTION_LEFT", "DIRECTION_TOP", "DIRECTION_BOTTOM"],
    "flight": ["FLIGHT_CURRENT_MODE"],
    "system": ["SYSTEM_MAIN_VOLTAGE", "SYSTEM_RTC_VOLTAGE", "SYSTEM_INTERNAL_CLOCK", "SYSTEM_INTERNAL_GPS",
               "SYSTEM_RAM_AVAILABLE", "SYSTEM_RUNTIME"],
    "system_event": ["SYSTEM_EVENT_THROTTLE_HOLD", "SYSTEM_EVENT_THROTTLE_CUT", "SYSTEM_EVENT_THROTTLE_ACTIVE",
                     "SYSTEM_EVENT_TELEMETRY_ACTIVE", "SYSTEM_EVENT_RSSI_LOW", "SYSTEM_EVENT_TRAINER_ACTIVE",
                     "SYSTEM_EVENT_FLIGHT_RESET", "SYSTEM_EVENT_THROTTLE_DEAD_BAND"],
    "special": ["SPECIAL_VALUE_MAX", "SPECIAL_VALUE_ZERO", "SPECIAL_VALUE_MIN"],
    "gyro_switch": ["GYRO_SWITCH_LEFT", "GYRO_SWITCH_RIGHT", "GYRO_SWITCH_UP", "GYRO_SWITCH_DOWN"],
}

defs = {}

# ---------------------------------------------------------------- sources and values

defs["SourceRef"] = {
    "type": "object",
    "description": "A reference to a source of the radio (stick, switch, channel, sensor...). The member is the "
                   "index of the source in its category, starting at 0, except for the categories whose members "
                   "have names (direction, flight, system, system_event, special, gyro_switch), where it is that name.",
    "properties": {
        "category": string("The category of the source.", SOURCE_CATEGORIES),
        "member": {"type": ["integer", "string"], "description": "The index of the source in its category, or its name (see the description of the object)."},
        "options": integer("Options of the source, a bit field which depends on the category (bit 0: inverted). "
                           "Not written when 0.", 1),
    },
    "required": ["category", "member"],
    "additionalProperties": False,
    "allOf": [
        {"if": {"properties": {"category": {"const": c}}},
         "then": {"properties": {"member": {"enum": names}}}}
        for c, names in NAMED_MEMBERS.items()
    ],
}
defs["Source"] = {
    "description": "A source: null when there is none, otherwise a reference to a source of the radio.",
    "oneOf": [{"type": "null"}, ref("SourceRef")],
}
defs["Condition"] = {
    "description": "A condition (active condition, start / stop / reset condition...): null when there is none, "
                   "otherwise a source, e.g. a switch position, a logic switch, a flight mode or a system event.",
    "oneOf": [{"type": "null"}, ref("SourceRef")],
}
defs["Value"] = {
    "description": "A value which can be either a constant (a number) or taken from a source (a variable, a channel...).",
    "oneOf": [{"type": "number"}, ref("SourceRef")],
}
defs["OptionalValue"] = {
    "description": "Same as Value, null when there is none.",
    "oneOf": [{"type": "null"}, {"type": "number"}, ref("SourceRef")],
}
defs["MultiRate"] = obj({
    "defaultValue": ref("Value", "The value when no rate condition is true."),
    "rates": array(obj({"condition": ref("Condition"), "value": ref("Value")}),
                   "Alternative values, the first one whose condition is true is used."),
}, description="A value which can change with conditions (rates).")
defs["ScreenRef"] = obj({
    "category": integer("Screen category."),
    "member": integer("Screen index in its category."),
}, description="A reference to a screen.")

# ---------------------------------------------------------------- curves

defs["CurvePoint"] = obj({
    "x": ref("Value", "Input, -100 to 100 (%)."),
    "y": ref("Value", "Output, -100 to 100 (%), 0.1 precision."),
})
defs["CustomCurve"] = obj({
    "easyMode": boolean("Easy mode: the X of the points are evenly spaced."),
    "smooth": boolean("Smooth curve between the points."),
    "points": array(ref("CurvePoint")),
}, description="A curve defined by points.")
defs["Curve"] = {
    "type": "object",
    "description": "An entry of the curves list of the model.",
    "properties": {
        "name": string(max_length=15),
        "type": string("Curve type.", ["none", "expo", "function", "custom"]),
        "offset": ref("Value", "Output offset."),
        "expo": ref("Value", "expo curves: expo, -100 to 100."),
        "weight": ref("Value", "expo curves: weight, -100 to 100."),
        "function": string("function curves: the function.", [
            "CURVE_FUNCTION_NONE", "CURVE_FUNCTION_X_POSITIVE", "CURVE_FUNCTION_X_NEGATIVE", "CURVE_FUNCTION_X_ABS",
            "CURVE_FUNCTION_FUNC_POSITIVE", "CURVE_FUNCTION_FUNC_NEGATIVE", "CURVE_FUNCTION_FUNC_ABS"]),
        "easyMode": boolean("custom curves, see CustomCurve."),
        "smooth": boolean("custom curves, see CustomCurve."),
        "points": array(ref("CurvePoint"), "custom curves, see CustomCurve."),
    },
    "required": ["name", "type", "offset"],
    "additionalProperties": False,
    "allOf": [
        {"if": {"properties": {"type": {"const": "expo"}}}, "then": {"required": ["expo", "weight"]}},
        {"if": {"properties": {"type": {"const": "function"}}}, "then": {"required": ["function"]}},
        {"if": {"properties": {"type": {"const": "custom"}}}, "then": {"required": ["easyMode", "smooth", "points"]}},
    ],
}
defs["CurveRef"] = {
    "description": "The curve applied to a value: null when there is none, an expo, or one of the curves of the model.",
    "oneOf": [
        {"type": "null"},
        obj({"type": {"const": "expo"}, "expo": ref("Value", "Expo, -100 to 100.")}),
        obj({"type": {"const": "curve"}, "index": integer("Index in the curves list of the model, starting at 0.", 0)}),
    ],
}
defs["MultiCurve"] = obj({
    "defaultCurve": ref("CurveRef", "The curve when no condition of multiCurves is true."),
    "multiCurves": array(obj({"curve": ref("CurveRef"), "activeCondition": ref("Condition")}),
                         "Alternative curves, the first one whose condition is true is used."),
}, description="A curve which can change with conditions.")

# ---------------------------------------------------------------- channels, trims, flight modes

defs["Channel"] = obj({
    "name": string(max_length=15),
    "invert": boolean("Output inverted."),
    "limitMin": ref("Value", "Min limit, % (0.1 precision), -100 by default."),
    "limitMax": ref("Value", "Max limit, % (0.1 precision), 100 by default."),
    "center": ref("Value", "Center (subtrim), % (0.1 precision)."),
    "centerDeviation": integer("Center deviation mode."),
    "slowUp": ref("Value", "Slow up, seconds (0.1 precision)."),
    "slowDown": ref("Value", "Slow down, seconds (0.1 precision)."),
    "failsafeMode": integer(enum_doc({0: "not set", 1: "hold", 2: "custom", 3: "no pulses", 4: "receiver"}) + ". 1 by default.", 0, 4),
    "failsafeValue": number("Custom failsafe value, % (0.1 precision)."),
    "balanceCurve": ref("CustomCurve", "Balance curve (output correction)."),
    "curve": ref("CurveRef", "Output curve."),
}, required=[], description="An output channel. Only the values different from the default ones are written.")

defs["TrimLine"] = obj({
    "activeCondition": ref("Condition"),
    "value": integer("Trim value."),
    "mode": integer(enum_doc({0: "unplugged", 1: "normal", 2: "equal to the default value",
                              3: "offset over the default value", 4: "equal to line 1"}), 0, 4),
})
TRIM_PROPS = {
    "range": integer("Trim range, %."),
    "step": integer(enum_doc({0: "disabled", 1: "extra fine", 2: "fine", 3: "medium", 4: "coarse",
                              5: "exponential", 6: "custom"}), 0, 6),
    "mode": integer(enum_doc({0: "simple", 1: "one value per flight mode", 2: "custom", 3: "off"}), 0, 3),
    "customStep": integer("Step when step is custom."),
    "defaultValue": integer("Default value."),
    "playAudio": boolean("Audio feedback."),
    "lines": array(ref("TrimLine"), "custom mode: the trim lines."),
}
defs["Trim"] = obj(TRIM_PROPS, description="A trim (the trims list follows the order of the trims of the radio).")
defs["ExtraTrim"] = obj({
    **TRIM_PROPS,
    "name": string(max_length=15),
    "triggerUp": ref("Source", "The source which increases the trim."),
    "triggerDown": ref("Source", "The source which decreases the trim."),
}, description="An additional trim, moved by any sources.")

defs["FlightMode"] = obj({
    "key": integer("Internal key."),
    "name": string(max_length=15),
    "activeCondition": ref("Condition", "null for the default flight mode (the first one)."),
    "fadeIn": ref("Value", "Fade in, seconds (0.1 precision)."),
    "fadeOut": ref("Value", "Fade out, seconds (0.1 precision)."),
})

# ---------------------------------------------------------------- mixes

FREE_ACTIONS = {
    "curve": ({"curve": ref("MultiCurve")}, ["curve"]),
    "weight": ({"weight": ref("MultiRate", "Weight, %.")}, ["weight"]),
    "differential": ({"differential": ref("Value", "Differential, -100 to 100 (%).")}, ["differential"]),
    "offset": ({"offsetActive": ref("Value", "Offset when the action is active, -100 to 100 (%)."),
                "offsetInactive": ref("Value", "Offset when the action is inactive, -100 to 100 (%).")},
               ["offsetActive", "offsetInactive"]),
    "slow": ({"slowUp": ref("Value", "Slow up."), "slowDown": ref("Value", "Slow down.")}, ["slowUp", "slowDown"]),
    "trim": ({"trim": ref("Source", "The trim.")}, ["trim"]),
}
defs["FreeMixAction"] = keyed({"activeCondition": ref("Condition")}, ["activeCondition"], FREE_ACTIONS,
                              description="An action of a free mix, applied in order on its input.")

M = {  # the properties of the mixes, by type
    "channels": array({"type": ["integer", "null"], "minimum": 1},
                      "The output channels of the mix: the channel number (1 = CH1) or null when not assigned."),
    "curve": ref("MultiCurve"),
    "weight": ref("MultiRate", "Weight, %."),
    "weights": array(ref("Value"), "The weights of the outputs, %."),
    "trim": boolean("Trim enabled."),
    "differential": ref("Value", "Differential, -100 to 100 (%)."),
    "input": ref("OptionalValue", "The input of the mix."),
    "slowUp": ref("Value", "Slow up."),
    "slowDown": ref("Value", "Slow down."),
}
# each mix property is defined once in $defs, the mix types reference it
for name in list(M):
    defs["Mix" + name[0].upper() + name[1:]] = M[name]
    M[name] = ref("Mix" + name[0].upper() + name[1:])
STICK = ["channels", "curve", "trim", "weight"]
STICK_DIFF = STICK + ["differential"]
SIMPLE = ["channels", "curve", "input", "weights"]
COMBI = ["channels", "curve", "weights"]
MIX_TYPES = {
    "ailerons": STICK_DIFF, "elevators": STICK_DIFF, "rudders": STICK_DIFF, "ail_to_flaps": STICK_DIFF,
    "heli_ailerons": STICK, "heli_elevators": STICK, "heli_rudders": STICK,
    "multi_aileron": STICK, "multi_elevator": STICK, "multi_rudder": STICK,
    "flaps": SIMPLE + ["slowUp", "slowDown"],
    "heli_pitch": SIMPLE, "bank": SIMPLE, "airbrake": SIMPLE, "butterfly": SIMPLE, "camber": SIMPLE,
    "flaps_to_ele": SIMPLE, "ele_to_camber": SIMPLE, "heli_gyro": SIMPLE, "pitch_to_rud": SIMPLE, "snaproll": SIMPLE,
    "ail_to_rud": COMBI, "rud_to_ail": COMBI, "rud_to_ele": COMBI, "thr_to_ele": COMBI, "thr_to_rud": COMBI,
}
mix_variants = {k: ({p: M[p] for p in props}, props) for k, props in MIX_TYPES.items()}
mix_variants["free"] = ({
    "channels": array(obj({
        "index": {"type": ["integer", "null"], "minimum": 1, "description": "The channel number (1 = CH1), null when not assigned."},
        "invert": boolean("Output inverted."),
    }), "The output channels of the mix."),
    "input": ref("OptionalValue", "The input of the mix."),
    "operation": integer(enum_doc({0: "add", 1: "multiply", 2: "replace", 3: "lock"}), 0, 3),
    "actions": array(ref("FreeMixAction"), "The actions applied on the input."),
}, ["channels", "input", "operation", "actions"])
mix_variants["throttle"] = ({
    "channels": M["channels"], "curve": M["curve"], "input": M["input"],
    "inputTrim": ref("Source", "The trim of the input."),
    "lowPositionTrim": integer("Trim only active at low throttle."),
    "cut": obj({"activeCondition": ref("Condition"), "triggerValue": ref("Value", "Throttle cut trigger, %."),
                "idleValue": ref("Value", "Throttle cut value, %."), "sticky": boolean("Sticky throttle cut.")},
               description="Throttle cut."),
    "hold": obj({"activeCondition": ref("Condition"), "value": ref("Value", "Throttle hold value, %.")},
                description="Throttle hold."),
}, ["channels", "curve", "input", "inputTrim", "lowPositionTrim", "cut", "hold"])
mix_variants["test"] = ({
    "channels": M["channels"], "slowUp": M["slowUp"], "slowDown": M["slowDown"],
    "range": ref("Value", "Range, %."), "offset": ref("Value", "Offset, %."),
    "delayUp": ref("Value", "Delay at the top."), "delayMid": ref("Value", "Delay at the middle."),
    "delayDown": ref("Value", "Delay at the bottom."),
}, ["channels", "slowUp", "slowDown", "range", "offset", "delayUp", "delayMid", "delayDown"])
mix_variants["offset"] = ({
    "channels": M["channels"], "offset": ref("Value", "Offset, -100 to 100 (%)."), "reverse": boolean(),
}, ["channels", "offset", "reverse"])
mix_variants["sequencer"] = ({
    "channels": M["channels"],
    "forwardCondition": ref("Condition", "Starts the forward sequence."),
    "backwardCondition": ref("Condition", "Starts the backward sequence."),
    "pauseCondition": ref("Condition", "Pauses the sequence."),
    "forwardDuration": ref("Value", "Forward duration, 0.1 s."),
    "backwardDuration": ref("Value", "Backward duration, 0.1 s."),
    "loopMode": boolean(), "earlyBackward": boolean(), "earlyForward": boolean(),
    "curves": array(obj({"forward": ref("CustomCurve"), "backward": ref("CustomCurve", "When different from the forward curve.")},
                        required=["forward"]), "One entry per output: the position over time."),
}, ["channels", "forwardCondition", "backwardCondition", "pauseCondition", "forwardDuration", "backwardDuration",
    "loopMode", "earlyBackward", "earlyForward", "curves"])
# surface (car / boat) radios only
mix_variants["steering"] = ({**{p: M[p] for p in STICK}, "ackerman": ref("Value", "Ackerman, -100 to 100 (%).")},
                            STICK + ["ackerman"])
mix_variants["steering_brake"] = mix_variants["steering"]
mix_variants["brake"] = ({**{p: M[p] for p in SIMPLE}, "abs": obj({
    "activeCondition": ref("Condition"), "triggerPoint": ref("Value", "-100 to 100 (%)."),
    "returnPercent": ref("Value", "0 to 100 (%)."), "algorithm": ref("ChoppingAlgorithm"),
}, description="Anti-lock braking.")}, SIMPLE + ["abs"])
defs["ChoppingAlgorithm"] = obj({
    "dutyRatio": ref("Value", "Duty ratio, 0 to 100 (%)."),
    "cycleDuration": ref("Value", "Cycle duration."),
    "delay": ref("Value", "Delay."),
}, required=[])

defs["Mix"] = keyed({
    "name": string(max_length=15),
    "activeFlightModes": array(integer(minimum=0), "The indexes of the flight modes in which the mix is active."),
    "activeCondition": ref("Condition"),
}, ["name", "activeFlightModes", "activeCondition"], mix_variants,
    description="A mix. Its key gives its type, and the type gives its other properties. steering, steering_brake "
                "and brake only exist on surface (car / boat) radios.")

# ---------------------------------------------------------------- logic switches, vars

defs["LogicSwitch"] = obj({
    "key": string("The function of the logic switch.", ["none", "around", "eq", "gt", "lt", "abs_gt", "abs_lt",
                                                        "delta_gt", "abs_delta_gt", "range", "and", "or", "xor",
                                                        "timer", "sticky", "edge"]),
    "name": string(max_length=15),
    "comment": string(),
    "values": array(ref("OptionalValue"),
                    "The operands, which depend on the function: e.g. [source, value] for gt / lt, [source, min, max] "
                    "for range, the conditions for and / or / xor, [on duration, off duration] for timer."),
    "negative": boolean("The result is inverted."),
    "activeCondition": ref("Condition", "AND condition."),
    "delayOn": integer("Delay before ON."),
    "delayOff": integer("Delay before OFF."),
    "minDuration": integer("Minimum ON duration."),
    "maxDuration": integer("Maximum ON duration."),
    "confirmOn": boolean("Audio confirmation when ON."),
    "confirmOff": boolean("Audio confirmation when OFF."),
    "checkInterval": integer("Check interval."),
})
defs["Var"] = obj({
    "key": integer("Internal key."),
    "name": string(max_length=15),
    "comment": string(),
    "values": ref("MultiRate", "The value of the variable (0.1 precision: 1000 = 100.0)."),
    "min": ref("Value", "Minimum (0.1 precision)."),
    "max": ref("Value", "Maximum (0.1 precision)."),
    "actions": array(obj({
        "condition": ref("Condition"),
        "function": integer(enum_doc({0: "set", 1: "+", 2: "-", 3: "*", 4: "/", 5: "%", 6: "min", 7: "max",
                                      8: "repurpose trim"}), 0, 8),
        "source": ref("OptionalValue", "The operand: a constant (0.1 precision: 1000 = 100.0) or a source. "
                                       "repurpose trim: the trim, null when there is none."),
        "step": ref("Value", "repurpose trim: the step of the trim, a constant (0.1 precision: 10 = 1.0) or a source. "
                             "Written for every function."),
    }), "Actions which change the value of the variable."),
}, description="A variable.")

# ---------------------------------------------------------------- special functions

audio_elements = {
    0: ({"filename": string("Audio file, without its extension."), "haptic": boolean()}, ["filename", "haptic"]),
    1: ({"source": ref("Source", "The value to announce."), "haptic": boolean(), "unit": boolean("Announce the unit.")},
        ["source", "haptic", "unit"]),
    2: ({"duration": integer("Wait duration.")}, ["duration"]),
    3: ({"condition": ref("Condition", "Wait until this condition is true.")}, ["condition"]),
}
defs["PlayAudioElement"] = {
    "type": "object",
    "description": "An element of an audio sequence. key: " + enum_doc({0: "play file", 1: "play value",
                                                                       2: "wait duration", 3: "wait condition"}) + ".",
    "properties": {"key": integer(enum=[0, 1, 2, 3])},
    "required": ["key"],
    "allOf": [{"if": {"properties": {"key": {"const": k}}}, "then": {"properties": p, "required": r}}
              for k, (p, r) in audio_elements.items()],
    "unevaluatedProperties": False,
}
PLAY = {"repeat": integer("Repeat interval, 0 = no repeat."), "skipOnModelLoad": integer("Skip when the model is loaded."),
        "priority": integer("Priority.")}
FUNCTIONS = {
    "reset": ({"source": ref("Source", "What is reset (flight data, timers, telemetry, a timer, a sensor...).")}, ["source"]),
    "screenshot": ({"pngFormat": boolean("PNG instead of BMP.")}, ["pngFormat"]),
    "set_failsafe": ({"module": integer("Module: 0 = internal, 1 = external.", 0, 1)}, ["module"]),
    "play_audio": ({**PLAY, "resetCondition": ref("Condition"), "voice": integer("Voice."),
                    "elements": array(ref("PlayAudioElement"), "The audio sequence.")},
                   list(PLAY) + ["resetCondition", "voice", "elements"]),
    "play_haptic": ({**PLAY, "pattern": integer(), "strength": integer(), "select": integer()},
                    list(PLAY) + ["pattern", "strength", "select"]),
    "write_logs": ({"writeSticksAndPots": boolean(), "writeSwitches": boolean(), "writeLogicSwitches": boolean(),
                    "writeChannels": boolean(), "writeInterval": integer("Interval.")},
                   ["writeSticksAndPots", "writeSwitches", "writeLogicSwitches", "writeChannels", "writeInterval"]),
    "play_text": ({**PLAY, "text": string("Text to speak.")}, list(PLAY) + ["text"]),
    "go_to_screen": ({"screen": ref("ScreenRef")}, ["screen"]),
    "lock_touchscreen": ({}, []),
    "load_model": ({"path": string("Model file."), "confirmation": integer("Confirmation.")}, ["path", "confirmation"]),
    "play_vario": ({"source": ref("Source"), "range": ref("Range", "Range."), "center": ref("Range", "Silent zone."),
                    "centerSilent": integer()}, ["source", "range", "center", "centerSilent"]),
}
defs["Range"] = obj({"min": number(), "max": number()})
defs["SpecialFunction"] = keyed({"enable": boolean(), "activeCondition": ref("Condition")}, ["enable", "activeCondition"],
                                FUNCTIONS, description="A special function of the model (the global ones are part "
                                                       "of the radio settings, not of the model).")

# ---------------------------------------------------------------- timers

defs["Timer"] = obj({
    "name": string(max_length=15),
    "mode": integer(enum_doc({0: "up", 1: "down"}), 0, 1),
    "persistent": integer("Persistent: the value is kept when the radio is switched off.", 0, 1),
    "startValue": integer("Start value, seconds."),
    "alarmValue": integer("Alarm value, seconds."),
    "startCondition": ref("Condition"),
    "customStopCondition": integer("A stop condition is used.", 0, 1),
    "stopCondition": ref("Condition"),
    "resetCondition": ref("Condition"),
    "countingSource": ref("OptionalValue", "Counting speed source."),
    "audioActions": array({
        "type": "object",
        "properties": {
            "type": string(enum=["countdown_value", "countdown_beep", "play_file", "play_value"]),
            "start": integer("Starts at this value, seconds."),
            "step": integer("Every, seconds."),
            "filename": string("play_file only: the audio file."),
            "haptic": boolean(),
        },
        "required": ["type", "start", "step", "haptic"],
        "additionalProperties": False,
        "if": {"properties": {"type": {"const": "play_file"}}},
        "then": {"required": ["filename"]},
    }, "Audio announcements."),
})

# ---------------------------------------------------------------- telemetry

defs["SensorKey"] = {
    "type": "object",
    "description": "What identifies a sensor: its protocol and its ids in that protocol, or, for a calculated "
                   "sensor, its function.",
    "properties": {
        "type": string("Protocol.", ["sport", "crsf", "diy", "lua", "frsky_d", "ghost", "flysky", "spektrum",
                                     "mlink", "hott", "hitec", "calculated"]),
        "module": integer("Module: 0 = internal, 1 = external."),
        "band": integer(), "rx": integer("Receiver index."), "subId": integer(), "physId": integer(),
        "appId": integer(), "frameId": integer(), "sensorId": integer(), "id": integer(), "address": integer(),
        "function": string("calculated sensors: the function.", ["consumption", "distance", "trip", "multi_lipo",
                                                               "percent", "power", "custom"]),
    },
    "required": ["type"],
    "additionalProperties": False,
}
CALCULATED = {
    "consumption": ({"source": ref("Source", "Current sensor."), "persistent": boolean(), "consumption": number("When persistent.")},
                    ["source", "persistent"]),
    "distance": ({"gpsSource": ref("Source"), "altSource": ref("Source"), "persistent": boolean(),
                  "originAltitude": number("When persistent."), "originLatitude": number("When persistent."),
                  "originLongitude": number("When persistent.")}, ["gpsSource", "altSource", "persistent"]),
    "trip": ({"source": ref("Source", "Speed sensor."), "persistent": boolean(), "totalTrip": number("When persistent.")},
             ["source", "persistent"]),
    "multi_lipo": ({"sourcesCount": integer(minimum=2, maximum=4),
                    "sources": array(ref("Source"), "The LiPo sensors, the first sourcesCount are used.", 4, 4)},
                   ["sourcesCount", "sources"]),
    "percent": ({"source": ref("Source"), "invert": boolean()}, ["source", "invert"]),
    "power": ({"current": ref("Source"), "voltage": ref("Source")}, ["current", "voltage"]),
    "custom": ({"firstSource": ref("Source"), "operations": array(obj({
        "source": ref("Source"),
        "function": integer(enum_doc({0: "+", 1: "-", 2: "*", 3: "/", 4: "min", 5: "max", 6: "sqrt"}), 0, 6),
    }), "Operations applied after the first source.", max_items=5)}, ["firstSource", "operations"]),
}
defs["Sensor"] = {
    "type": "object",
    "description": "A telemetry sensor. The optional properties depend on the kind of sensor (voltage, RPM, RSSI...).",
    "properties": {
        "key": ref("SensorKey"),
        "name": string(max_length=15),
        "displayUnit": integer("Unit, see the UNIT_* constants of the Lua API."),
        "displayDecimals": integer("Decimals."),
        "writeLogs": boolean("Written in the logs."),
        "userLimit": obj({"min": number(), "max": number()}, description="Range defined by the user, when not the default one."),
        "resetCondition": ref("Condition"),
        "offset": number("Offset."),
        "autoOffset": boolean("Automatic offset."),
        "ratio": number("Ratio."),
        "sensorLostWarningDelay": integer("Sensor lost warning delay, ms."),
        "thresholds": array(integer(), "RSSI thresholds."),
        "accessThresholds": array(integer(), "RSSI thresholds (ACCESS)."),
        "accstThresholds": array(integer(), "RSSI thresholds (ACCST)."),
        "warningValue": integer("VFR warning value."),
        "heli": boolean("RPM: heli mode."), "blades": integer("RPM: blades."),
        "maingearTeeth": integer("RPM: main gear teeth."), "pinionTeeth": integer("RPM: pinion teeth."),
        "average.maxSamples": integer("RPM: averaging samples."),
    },
    "required": ["key", "name", "displayUnit", "displayDecimals", "writeLogs", "resetCondition"],
    "allOf": [
        {"if": {"properties": {"key": {"properties": {"function": {"const": f}}, "required": ["function"]}}},
         "then": {"properties": p, "required": r}}
        for f, (p, r) in CALCULATED.items()
    ],
    "unevaluatedProperties": False,
}

# ---------------------------------------------------------------- RF, trainer, connectors

defs["TrainerChannelIn"] = obj({
    "calculationMode": integer(enum_doc({0: "off", 1: "add", 2: "replace"}), 0, 2),
    "weight": integer("Weight, %."),
    "destination": ref("Source", "The control replaced by this trainer channel."),
    "activeCondition": ref("Condition"),
})
defs["TrainerIn"] = obj({"activeCondition": ref("Condition"), "channels": array(ref("TrainerChannelIn"))},
                        description="Trainer master: the channels received from the student radio.")
defs["TrainerOut"] = obj({"channelsStart": integer("First channel, starting at 0."), "channelsCount": integer()},
                         description="Trainer slave: the channels sent to the master radio.")
defs["Module"] = {
    "type": "object",
    "description": "An RF module (internal, then external). Only enable is written when the module is disabled.",
    "properties": {
        "enable": boolean(),
        "type": integer(enum_doc({0: "ISRM", 1: "XJT", 2: "XJT lite", 3: "R9M", 4: "R9M ACCESS", 5: "R9M lite",
                                  6: "R9M lite ACCESS", 7: "R9M lite pro ACCESS", 8: "TD ISRM", 9: "TW ISRM",
                                  10: "TW lite", 11: "TD ISRM pro", 12: "TD ISRM RS", 13: "PPM", 14: "Ghost",
                                  15: "Multimodule", 16: "ELRS", 17: "Crossfire", 18: "SBUS", 19: "mLRS",
                                  20: "PPM in", 21: "SBUS in"}), 0),
        "protocol": integer(), "frequency": integer(), "rawFlags": integer(),
        "channelsStart": integer("First channel, starting at 0."), "channelsCount": integer(),
        "power": integer(), "registrationId": string("Owner registration ID (ACCESS)."),
        "failsafeMode": integer(enum_doc({0: "not set", 1: "hold", 2: "custom", 3: "no pulses", 4: "receiver"}), 0, 4),
        "settingsType": string("Which settings follow.", ["access", "multimodule", "crsf"]),
        "receivers": array(string(), "access: the names of the bound receivers."),
        "subprotocol": integer("multimodule."), "options": integer("multimodule."),
        "baudrate": integer("crsf."), "armingCondition": ref("Condition", "crsf."),
        "bands": array(obj({"enable": integer(), "antenna": integer(), "power": integer()}), "The RF bands."),
        "tandemFlexMode": integer(),
        "racingModeActiveCondition": ref("Condition"),
        "trainer": ref("TrainerIn", "When the module is used as trainer master."),
    },
    "required": ["enable"],
    "if": {"properties": {"enable": {"const": True}}},
    "then": {"required": ["type", "protocol", "frequency", "rawFlags", "channelsStart", "channelsCount", "power",
                          "registrationId", "failsafeMode", "settingsType", "bands", "tandemFlexMode",
                          "racingModeActiveCondition"]},
    "additionalProperties": False,
}
defs["BluetoothAddress"] = obj({
    "type": {"description": "public, random, or the address type number.", "oneOf": [string(enum=["public", "random"]), integer()]},
    "address": string("The address, as text."),
})

# ---------------------------------------------------------------- screens

defs["Widget"] = {
    "type": "object",
    "description": "A widget. Its key is a native widget name, or the key of a Lua widget. The other properties depend "
                   "on the widget (an empty object for an empty slot).",
    "properties": {
        "key": string("none, bitmap, source, timer_logs, gps_map, lipo, channels, line_chart, text, or the key of a Lua widget."),
        "title": boolean("Title displayed."),
        "source": ref("Source"),
        "type": string("bitmap: the model bitmap, or a user one.", ["model", "user"]),
        "path": string("bitmap: the user bitmap."),
        "reversedOrder": boolean("timer_logs."),
        "minLatitude": number("gps_map."), "maxLatitude": number("gps_map."),
        "minLongitude": number("gps_map."), "maxLongitude": number("gps_map."), "background": string("gps_map."),
        "voltageWarning": integer("lipo: warning voltage, 0.01 V."),
        "isVertical": boolean("channels."), "channels": array(integer(), "channels: the channels displayed."),
        "pauseCondition": ref("Condition", "line_chart."), "interval": integer("line_chart."),
        "inverted": boolean("line_chart."), "autoRange": boolean("line_chart."),
        "minValue": number("line_chart, when not autoRange."), "maxValue": number("line_chart, when not autoRange."),
        "filePath": string("text: the file displayed."),
    },
    "additionalProperties": False,
}
defs["Screen"] = obj({
    "key": string("The layout: a native layout name (1+3_trims, 2x2, 3x2, 3x3, 2+1, 1+2+2, 3+1+1, full_screen, 1x2, "
                  "2x1, full_screen_borderless, 3x1, 2x1_trims, 2x2_trims, 2x3_trims, video for the main screens), "
                  "or the key of a Lua layout."),
    "widgets": array(ref("Widget")),
}, description="A screen: its layout and its widgets.")
defs["GlassesScreen"] = obj({
    "key": string("Layout: full_screen, 2x1, 3x1, 2x1+2, 2+2x1, 1+2+1."),
    "widgets": array(ref("Widget")),
    "batteryDisplay": boolean(), "timeDisplay": boolean(),
    "shiftX": integer(), "shiftY": integer(), "luma": integer(), "autoBrightness": boolean(),
}, description="The screen of the ActiveLook glasses.")

# ---------------------------------------------------------------- model

# The trainer settings of a link (S.Port connector, trainer cable, Bluetooth)
TRAINER_SETTINGS = {
    "settingsType": string("Which trainer settings the link holds.", ["trainer_in", "trainer_out"]),
    "trainerIn": ref("TrainerIn", "When settingsType is trainer_in."),
    "trainerOut": ref("TrainerOut", "When settingsType is trainer_out."),
}

model = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "Ethos model",
    "description": "A model of the FrSky Ethos firmware, as exported in JSON (Ethos 26.2). The format follows the "
                   "firmware: new properties can appear in later versions. Numbers documented with a 0.1 precision "
                   "can be decimal numbers. Some lists depend on the radio (number of trims, pots, modules...).",
    "type": "object",
    "properties": {
        "version": string("The Ethos version which wrote the file."),
        "name": string("Model name.", max_length=15),
        "bitmap": string("Model bitmap file."),
        "stabRxProductId": string("The stabilized receiver chosen in the model wizard, --- when none."),
        "type": integer(enum_doc({-1: "none", 0: "plane", 1: "glider", 2: "heli", 3: "multirotor", 4: "car",
                                  5: "boat", 99: "other"}), enum=[-1, 0, 1, 2, 3, 4, 5, 99]),
        "modelId": array(integer(), "Receiver number (model match), per module."),
        "modulesType": array(integer(), "The type of each RF module, -1 when off (see Module.type)."),
        "enginesCount": integer("Number of motors."),
        "adcFilter": string("ADC filter.", ["global", "off", "on"]),
        "throttleDeadBand": integer(),
        "expoFormula": string("The formula of the expos (inputs, mixes and curves), since Ethos 27.",
                              ["ethos", "spektrum"]),
        "sportConnector": obj({
            "mode": string(enum=["none", "telemetry_forward_fbus", "sbus_out", "sbus_in", "telemetry_sport", "ghost",
                                 "multimodule", "crsf", "lua_serial", "sport_sensor", "fbus_sensor"]),
            "powerCondition": ref("Condition"),
            **TRAINER_SETTINGS,
        }, required=["mode", "powerCondition"], description="The S.Port connector."),
        "trainerCable": obj({
            "mode": string(enum=["none", "slave", "master"]),
            **TRAINER_SETTINGS,
        }, required=["mode"], description="The trainer port."),
        "bluetooth": obj({
            "mode": string(enum=["none", "telemetry", "trainer_master", "trainer_slave", "activelook_glasses"]),
            "lastConnection": obj({"address": ref("BluetoothAddress"), "name": string()},
                                  description="The last connected device."),
            **TRAINER_SETTINGS,  # kept even when mode is not a trainer one
        }, required=["mode", "lastConnection"], description="Bluetooth."),
        "trainer": array(string(enum=["trainer_cable", "trainer_jack", "bluetooth", "external_module", "sport_connector"]),
                         "The trainer links used (trainer_jack is the name of the trainer cable written by older firmwares)."),
        "aileronsCount": integer("plane / glider."), "flapsCount": integer("plane / glider."),
        "ruddersCount": integer("plane / glider / heli."), "elevatorsCount": integer("plane / glider."),
        "tailType": integer("plane / glider."),
        "swashType": integer("heli."),
        "steeringConfig": integer("car."), "brakesCount": integer("car."),
        "mainScreenIndex": integer("The main screen displayed at startup."),
        "trims": array(ref("Trim"), "The trims of the radio, in their order."),
        "extraTrims": array(ref("ExtraTrim")),
        "crossTrims": array(integer(), "Trims assignment, when not the default one."),
        "instantTrim": ref("Source", "The instant trim switch."),
        "channels": array(ref("Channel"), "The channels, up to the last one which is not the default one."),
        "rf": obj({"modules": array(ref("Module"), "Internal module, then external module.")}),
        "flightModes": array(ref("FlightMode")),
        "mixes": array(ref("Mix"), "The mixes, in their order of execution."),
        "curves": array(ref("Curve")),
        "logicSwitches": array(ref("LogicSwitch")),
        "vars": array(ref("Var")),
        "functions": array(ref("SpecialFunction"), "The special functions of the model."),
        "timers": array(ref("Timer")),
        "telemetry": obj({"sensors": array(ref("Sensor")), "competition": boolean("Competition mode.")}),
        "preflightChecks": obj({
            "switches": integer("Switches positions to check, 2 bits per switch."),
            "failsafeCheck": integer(),
            "analogsChecks": integer("Pots / sliders to check, 1 bit per pot."),
            "potValues": array(integer(), "The expected pot positions."),
            "throttleValue": integer("Throttle check value, %."),
            "fsCheck": integer("Function switches to check."),
        }, description="Checks done when the model is loaded."),
        "functionSwitches": obj({
            "config": string(enum=["multi_positions_with_off", "multi_positions", "double_multi_positions",
                                   "multi_2pos_switches", "multi_moment_switches"]),
            "persistent": boolean(),
            "state": integer("Current state."),
        }, description="Function switches (radios which have them)."),
        "screens": array(ref("Screen"), "The main screens."),
        "topScreen": ref("Screen", "The screen of the top display (radios which have one)."),
        "glassesScreen": ref("GlassesScreen", "Radios with ActiveLook glasses support."),
        "luaSources": array(obj({"key": string()}), "The Lua sources used by the model."),
        "luaTasks": array(obj({"key": string()}), "The Lua tasks used by the model."),
        "runTime": integer("Model run time, seconds."),
    },
    "required": ["version", "name", "bitmap", "stabRxProductId", "type", "modelId", "modulesType", "enginesCount",
                 "adcFilter", "throttleDeadBand", "sportConnector", "trainerCable", "bluetooth", "trainer",
                 "mainScreenIndex", "trims", "extraTrims", "instantTrim", "channels", "rf", "flightModes", "mixes",
                 "curves", "logicSwitches", "vars", "functions", "timers", "telemetry", "preflightChecks",
                 "functionSwitches", "screens", "luaSources", "luaTasks", "runTime"],
    "additionalProperties": False,
    "$defs": dict(sorted(defs.items())),
}

json.dump(model, open(sys.argv[1], "w", encoding="utf-8", newline="\n"), indent=2, ensure_ascii=False)
