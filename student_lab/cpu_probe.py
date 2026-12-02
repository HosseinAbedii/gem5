"""Identify the RISC-V CPU classes exposed by the connected gem5 executable."""
import json
import re

FAMILIES = (("noncaching", "BaseNonCachingSimpleCPU"), ("atomic", "BaseAtomicSimpleCPU"),
            ("timing", "BaseTimingSimpleCPU"), ("minor", "BaseMinorCPU"), ("o3", "BaseO3CPU"))
# These scalar SimObject parameters are independent of the classroom's named knobs.
NATIVE = {
    "o3": {"fetchWidth": (1, 16), "decodeWidth": (1, 16), "renameWidth": (1, 16)},
    "minor": {"decodeInputBufferSize": (1, 16), "executeInputBufferSize": (1, 16)},
}
MARKER = "GEM5_CLASSROOM_CPUS="
# Browser numbers and JSON share this exact integer range.
EXACT_INT = 2**53-1
INTEGRAL = {"Int", "Unsigned", "Int8", "Int16", "Int32", "Int64", "UInt8",
            "UInt16", "UInt32", "UInt64", "Cycles"}


def classes():
    import m5.objects as objects
    from m5.params import VectorParamDesc
    found = {}
    for name in sorted(dir(objects)):
        cls = getattr(objects, name)
        if not isinstance(cls, type) or cls.__name__ != name or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,95}", name):
            continue
        isa = getattr(cls, "ArchISA", None)
        if not isinstance(isa, type) or not issubclass(isa, objects.RiscvISA) or getattr(cls, "abstract", False):
            continue
        for family, basename in FAMILIES:
            base = getattr(objects, basename, None)
            if base is not None and issubclass(cls, base):
                native = {k: list(bounds) for k, bounds in NATIVE.get(family, {}).items() if k in cls._params}
                for key, desc in cls._params.items():
                    if (key in base._params or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,95}",key)
                            or isinstance(desc, VectorParamDesc) or getattr(desc, "ptype_str", None) not in INTEGRAL):
                        continue
                    native[key] = [max(-EXACT_INT, desc.ptype.min), min(EXACT_INT, desc.ptype.max)]
                found[name] = dict(family=family, config_type=cls.type, native=native)
                break
    return found


if __name__ in ("__main__", "__m5_main__"):
    print(MARKER + json.dumps(classes(), sort_keys=True))
