"""Run the same browser model against the Python receiver. Node is test-only."""

import json
import shutil
import subprocess
import unittest
from pathlib import Path

from orbit import game_html, parameters
from rig_physics import orifice_flow
from solver import simulate_tank


class OrbitVerification(unittest.TestCase):
    def test_offline_page(self):
        page = game_html()
        self.assertNotIn("__AIR__", page)
        self.assertNotIn("<!-- orbit_", page)
        self.assertIn('id="rig"', page)
        self.assertIn("function frame(now)", page)
        for control in ("landing", "skip", "launch", "explain", "titleAudio", "lesson"):
            self.assertIn(f'id="{control}"', page)
        self.assertNotIn("<!-- station artwork -->", page)
        self.assertIn('id="kenHelmet"', page)
        self.assertNotIn("<!-- astronaut.svg -->", page)
        self.assertIn('id="successMessage"', page)
        self.assertIn("Professor Penkova", page)
        self.assertIn("Excellent!", page)
        self.assertNotIn("__PRAISE_WAV__", page)
        self.assertIn('atob("UklGR', page)

    def test_air_reference_matches_coolprop(self):
        from CoolProp.CoolProp import PropsSI
        data = parameters()
        r = PropsSI("GAS_CONSTANT", "Air") / PropsSI("M", "Air") / 1000
        cp = PropsSI("CP0MASS", "T", 300, "P", 100000, "Air") / 1000
        self.assertAlmostEqual(data["R"], r, places=12)
        self.assertAlmostEqual(data["cp"], cp, places=12)
        self.assertAlmostEqual(data["cv"], cp-r, places=12)

    def run_model(self, test):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js is needed for the browser model tests")
        model = Path(__file__).with_name("orbit_model.js").read_text(encoding="utf-8")
        code = model.replace("__AIR__", json.dumps(parameters())) + "\n" + test
        result = subprocess.run([node], input=code, encoding="utf-8", capture_output=True, check=True)
        return json.loads(result.stdout)

    def test_receiver_parity(self):
        # Compare every integration step, including choked and unchoked flow,
        # a changing compressor setting, heat transfer and a leak.
        states = self.run_model("""
            const s=newFlight(4), samples=[];
            for(let i=0;i<500;i++){
                s.speed=i<100?100:40;
                s.thermal=-30;
                s.faults.leak=i>=250;
                step(s);
                samples.push([s.m,s.U,s.T,s.p]);
            }
            console.log(JSON.stringify(samples));
        """)
        air = parameters()
        r, cp, cv = air["R"], air["cp"], air["cv"]
        p, t = 210, 300
        for i, state in enumerate(states):
            inlet = orifice_flow(400 if i < 100 else 220, p, 300, r, cp/cv, .7)
            outlet = min(.005, orifice_flow(p, 100, t, r, cp/cv, .95))
            leak = orifice_flow(p, 0, t, r, cp/cv, .45) if i >= 250 else 0
            history = simulate_tank(p, .1, t, r, cp, cv, inlet, outlet+leak, 300, .02, .02,
                                    heat_rate=-.45+.012*(300-t))
            for expected, observed in zip(history[1:], state):
                self.assertAlmostEqual(expected[-1], observed, places=8)
            t, p = history[3][-1], history[4][-1]

    def test_mission_playability(self):
        results = self.run_model("""
            const scores=[];
            for(let index=0;index<4;index++){
                const attempts=[];
                for(const strategy of ["idle","maximum","respond"]){
                    const s=newFlight(index);
                    while(!score(s).done){
                        const f=rates(s);
                        if(strategy!=="idle" && ((f.leak && s.t>=10) || (f.cooling && s.t>=15)))
                            s.repaired=true;
                        if(strategy==="maximum")s.speed=100;
                        if(strategy==="respond"){
                            s.speed=f.rush?60:45;
                            if(index===2 && s.t<12)s.speed=55;
                            if(index===3)s.thermal=f.solar?-80:0;
                        }
                        step(s);
                    }
                    attempts.push(score(s).stars);
                }
                scores.push(attempts);
            }
            console.log(JSON.stringify(scores));
        """)
        self.assertEqual(results, [[0, 0, 3]]*4)

    def test_valve_throttling_at_fixed_pressure(self):
        samples = self.run_model("""
            const s=newFlight(0), samples=[];
            for(let opening=0;opening<=100;opening+=5){
                s.inlet=opening;
                s.outlet=opening;
                const f=rates(s);
                samples.push([f.incoming,f.outCapacity,f.out]);
            }
            console.log(JSON.stringify(samples));
        """)
        full_in, full_out, _ = samples[-1]
        self.assertGreater(full_in, 0)
        self.assertGreater(full_out, .005)
        for i, (incoming, capacity, sent) in enumerate(samples):
            self.assertAlmostEqual(incoming, full_in*i/20)
            self.assertAlmostEqual(capacity, full_out*i/20)
            self.assertAlmostEqual(sent, min(.005, capacity))

    def test_isolation_and_sandbox_blowdown(self):
        result = self.run_model("""
            const s=newFlight(4);
            s.speed=0;
            s.outlet=0;
            const m=s.m;
            for(let i=0;i<500;i++)step(s);
            const isolated=s.m===m && Math.abs(s.p-210)<1e-9;
            s.faults.leak=true;
            for(let i=0;i<20000;i++)step(s);
            console.log(JSON.stringify([isolated, s.p>0 && s.p<10, s.m>0 && s.T>0]));
        """)
        self.assertEqual(result, [True, True, True])
