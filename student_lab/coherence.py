"""Guest ABI, capability detection and measured Ruby/Garnet evidence."""
import gzip
import math
import re
import subprocess
import tempfile

from i18n import tr

PAGE_VIRT = 0x50000000
PAGE_PHYS = 0x0C000000
LINE_BYTES = 64
MARKER = re.compile(r"^COHERENCE_STEP (\d+) (\d+)$", re.M)
TRANSITION = re.compile(
    r"^\s*(\d+)\s+(\d+)\s+L1Cache\s+(\w+)\s+(\w+)>(\w+)\s+\[?(0x[0-9a-fA-F]+)\b"
)


SEQUENCER = re.compile(
    r"^\s*(\d+)\s+(\d+)\s+Seq\s+(Begin|Done)\s+>\s+\[(0x[0-9a-fA-F]+),[^\]]+\]\s+(\w+)"
)


def supports_coherence(engine):
    probe = ("from m5 import objects, debug; from _m5 import core; "
             "print('CLASSROOM_RUBY_OK' if core.TRACING_ON and "
             "hasattr(objects,'MI_example_L1Cache_Controller') and "
             "hasattr(objects,'GarnetNetwork') and 'ProtocolTrace' in debug.flags else 'unavailable')")
    try:
        with tempfile.TemporaryDirectory() as out:
            result = subprocess.run([str(engine), "--outdir="+out, "-c", probe],
                                    capture_output=True, text=True, timeout=15)
        return result.returncode == 0 and "CLASSROOM_RUBY_OK" in result.stdout.splitlines()
    except (OSError, subprocess.TimeoutExpired):
        return False


def network_metrics(cfg, stats, p):
    def sections(kind):
        return [s for s in cfg.sections() if cfg[s].get("type") == kind]

    nets = sections("GarnetNetwork")
    core_count = p["cores"]
    links = sections("GarnetIntLink")
    external = sections("GarnetExtLink")
    expected_routers = 1 if p["noc_topology"] == "crossbar" else core_count + 1
    if (len(nets) != 1 or len(sections("MI_example_L1Cache_Controller")) != core_count
            or len(sections("MI_example_Directory_Controller")) != 1
            or len(sections("GarnetRouter")) != expected_routers
            or len(external) != core_count + 1 or len(links) != 2 * (expected_routers - 1)
            or any(int(cfg[s]["latency"]) != p["link_cycles"] for s in links + external)):
        raise ValueError(tr("چیدمان کنترلرهای Ruby یا پیوندهای Garnet با config.ini هم‌خوان نیست."))
    net = cfg[nets[0]]
    caches = sections("MI_example_L1Cache_Controller")
    directory, = sections("MI_example_Directory_Controller")
    endpoints = {s:int(cfg[s]["version"]) for s in caches}
    endpoints[directory] = core_count
    router = {s:int(cfg[s]["router_id"]) for s in sections("GarnetRouter")}
    actual_endpoints = {(cfg[s]["ext_node"],router[cfg[s]["int_node"]]) for s in external}
    expected_endpoints = {(s,0 if expected_routers == 1 else rank) for s,rank in endpoints.items()}
    adjacent = {(i-1,i) for i in range(1,expected_routers)}
    directions = {(router[cfg[s]["src_node"]],router[cfg[s]["dst_node"]]) for s in links}
    if (net["topology"] != p["noc_topology"] or int(net["ni_flit_size"]) != 16
            or int(cfg["board"]["cache_line_size"]) != LINE_BYTES
            or actual_endpoints != expected_endpoints or directions != adjacent | {(b,a) for a,b in adjacent}
            or any(int(cfg[cfg[s]["cacheMemory"]]["size"]) != 32768 or
                   int(cfg[cfg[s]["cacheMemory"]]["assoc"]) != 8 for s in caches)):
        raise ValueError(tr("اتصال مسیریاب‌ها یا اندازهٔ کش ثبت‌شده با مدل کارگاه یکسان نیست."))
    prefix = nets[0] + "."
    packets = int(stats[prefix + "packets_injected::total"])
    flits = int(stats[prefix + "flits_injected::total"])
    latency_ns = float(stats[prefix + "average_packet_latency"]) * 1e9 / int(stats["simFreq"])
    hops = float(stats[prefix + "average_hops"])
    if not (math.isfinite(hops) and 0 <= hops <= expected_routers - 1 and 0 < packets <= flits and math.isfinite(latency_ns) and latency_ns >= 0):
        raise ValueError(tr("آمار ترافیک معتبر Garnet برای این اجرا ثبت نشد."))
    return dict(noc_packets=packets, noc_flits=flits, noc_latency=latency_ns, noc_hops=hops)


def read_timeline(directory, p, tick_hz):
    cores, rounds = p["cores"], p["coherence_rounds"]
    shared = p["line_layout"] == "shared"
    markers = [(int(step), int(tick)) for step, tick in MARKER.findall((directory/"run.log").read_text())]
    if ([step for step, _ in markers] != list(range(2 * cores * rounds))
            or any(a[1] >= b[1] for a, b in zip(markers, markers[1:]))):
        raise ValueError(tr("ترتیب یا تعداد نشانگرهای اجرای مهمان کامل نیست."))
    lines = 1 if shared else cores
    addresses = {PAGE_PHYS + i * LINE_BYTES: i for i in range(lines)}
    steps, events, demands = [], [], []
    pending = {}
    error = tr("ردپای Ruby برای بازسازی وضعیت خط داده کافی نیست.")
    with gzip.open(directory/"protocol.trace.gz", "rt") as trace:
        for record in trace:
            seq = SEQUENCER.match(record)
            if seq:
                tick, core, kind, address, detail = seq.groups()
                line = addresses.get(int(address,16))
                if line is None:
                    continue
                key = (int(core), line)
                if kind == "Begin":
                    if key in pending:
                        raise ValueError(error)
                    pending[key] = (int(tick), detail)
                else:
                    if key not in pending:
                        raise ValueError(error)
                    begin, request = pending.pop(key)
                    demands.append((key, begin, int(tick), request))
                continue
            match = TRANSITION.match(record)
            if not match or "Protocol Stall" in record or "Resource Stall" in record:
                continue
            tick, core, event, before, after, address = match.groups()
            line = addresses.get(int(address, 16))
            if line is None:
                continue
            core, tick = int(core), int(tick)
            if not 0 <= core < cores or (events and events[-1]["tick"] > tick):
                raise ValueError(error)
            events.append(dict(tick=tick, core=core, line=line, event=event, before=before, after=after))

    if pending or len(demands) != len(markers) or tick_hz <= 0:
        raise ValueError(error)
    states = [["I"] * cores for _ in range(lines)]
    position = invalidations = 0
    for step, tick in markers:
        phase = step % (2 * cores)
        core = phase % cores
        operation = "read" if phase < cores else ("write" if core == 0 else "reread")
        line = 0 if shared else core
        start = position
        while position < len(events) and events[position]["tick"] <= tick:
            e = events[position]
            cache = states[e["line"]]
            if cache[e["core"]] != e["before"]:
                raise ValueError(error)
            cache[e["core"]] = e["after"]
            if e["before"] == "M" and e["after"] == "I" and e["event"] in ("Fwd_GETX", "Inv"):
                invalidations += 1
            position += 1
        segment = events[start:position]
        demand = "Store" if operation == "write" else "Load"
        if (not any(e["core"] == core and e["line"] == line and e["event"] == demand for e in segment)
                or states[line][core] != "M" or states[line].count("M") != 1):
            raise ValueError(error)
        key, begin, done, request = demands[step]
        previous_tick = markers[step-1][1] if step else 0
        if (key != (core,line) or not previous_tick <= begin <= done <= tick
                or request != ("ST" if operation == "write" else "LD")):
            raise ValueError(error)
        round_index = step // (2 * cores)
        word = (round_index + int(operation != "read")) if (shared or core == 0) else 0
        steps.append(dict(round=1+round_index, core=core, op=operation, line=line,
                          tick=tick, word=word, begin_tick=begin, done_tick=done,
                          access_ns=(done-begin)*1e9/tick_hz,
                          states=[list(cache) for cache in states], events=segment))
    return dict(protocol="MI_example", line_bytes=LINE_BYTES, addresses=[hex(a) for a in addresses],
                steps=steps, invalidations=invalidations)
