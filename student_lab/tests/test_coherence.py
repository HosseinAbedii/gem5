"""Verify the guest/trace contract before showing cache states to a student."""
import gzip
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from architecture import scene
from catalog import LESSONS, expand
from coherence import PAGE_PHYS, read_timeline
from runner import new_run


class RubyEvidence(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        _, cases = expand(LESSONS["coherence"]["template"])
        self.params = cases[0]
        self.markers = [(i,10*(i+1)) for i in range(4)]
        self.lines = []
        cache_states = ["I","I"]
        for i, (core, demand) in enumerate([(0,"Load"),(1,"Load"),(0,"Store"),(1,"Load")]):
            t = 10*i + 1
            self.record(t, core, "Seq Begin > ", "ST" if demand=="Store" else "LD")
            partial = "IM" if demand=="Store" else "IS"
            self.record(t+1, core, f"L1Cache {demand} I>{partial}")
            other = 1-core
            if cache_states[other]=="M":
                self.record(t+2,other,"L1Cache Fwd_GETX M>I")
                cache_states[other] = "I"
            self.record(t+5, core, "Seq Done > ", "5 cycles")
            self.record(t+5, core, f"L1Cache Data {partial}>M")
            cache_states[core] = "M"

    def record(self, tick, core, event, suffix=""):
        self.lines.append(f"{tick:15} {core:3} {event} [{PAGE_PHYS:#x}, line {PAGE_PHYS:#x}] {suffix}")

    def replay(self):
        (self.out/"run.log").write_text("".join(f"COHERENCE_STEP {i} {t}\n" for i,t in self.markers))
        with gzip.open(self.out/"protocol.trace.gz","wt") as trace:
            trace.write("\n".join(self.lines))
        return read_timeline(self.out,self.params,10**9)

    def test_native_transitions_and_guest_values(self):
        trace = self.replay()
        write, reread = trace["steps"][2:]
        self.assertEqual(trace["invalidations"],3)
        self.assertEqual(write["states"],[["M","I"]])
        self.assertEqual(reread["states"],[["I","M"]])
        self.assertEqual([write["word"],reread["word"],write["access_ns"]],[1,1,5])
        self.assertEqual([e["event"] for e in write["events"]],["Store","Fwd_GETX","Data"])

    def test_missing_invalidation_is_rejected(self):
        self.lines = [line for line in self.lines if "Fwd_GETX" not in line]
        with self.assertRaises(ValueError):
            self.replay()

    def test_incomplete_markers_and_unmatched_access_are_rejected(self):
        self.markers[2],self.markers[3] = self.markers[3],self.markers[2]
        with self.assertRaises(ValueError):
            self.replay()
        self.markers.sort()
        self.lines = [line for line in self.lines if "Seq Done" not in line]
        with self.assertRaises(ValueError):
            self.replay()

    def test_preview_and_engine_capability(self):
        pic = scene("coherence",self.params,"line_layout")
        self.assertEqual([node["key"] for node in pic["nodes"]],["core","ruby","noc","directory","dram"])
        self.assertEqual(set(pic["internals"]),{"cpu","ruby","ram"})
        with self.assertRaisesRegex(ValueError,"ProtocolTrace"):
            new_run(self.out, LESSONS["coherence"]["template"], {"ready":True,"ruby_garnet":False})
