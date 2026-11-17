import unittest, math, shutil, subprocess, tempfile
from pathlib import Path
from protection import Config, Sample, Protection, NAMES
from app import demo_samples

class ProtectionTests(unittest.TestCase):
    def sample(self,t,**kw):
        return Sample(time_s=t,max_cell_v=kw.get('maxv',3.6),min_cell_v=kw.get('minv',3.5),current_a=kw.get('current',0),temp_c=kw.get('temp',25),heartbeat=kw.get('heartbeat',True))

    def test_spike_rejected_and_debounce_exact(self):
        p=Protection();p.step(self.sample(0));self.assertEqual(p.step(self.sample(.1,maxv=4.3))['mask'],0)
        self.assertEqual(p.step(self.sample(.2))['mask'],0)
        self.assertEqual(p.step(self.sample(.3,maxv=4.3))['mask'],0)
        self.assertEqual(p.step(self.sample(.499,maxv=4.3))['mask'],0)
        self.assertEqual(p.step(self.sample(.5,maxv=4.3))['mask'],1)

    def test_hysteresis_and_continuous_recovery(self):
        p=Protection();p.step(self.sample(0,maxv=4.3));p.step(self.sample(.2,maxv=4.3))
        self.assertEqual(p.step(self.sample(.3,maxv=4.15))['mask'],1)
        p.step(self.sample(.4));p.step(self.sample(.8,maxv=4.15))  # interruption resets recovery timer
        p.step(self.sample(.9));self.assertEqual(p.step(self.sample(1.39))['mask'],1)
        self.assertEqual(p.step(self.sample(1.4))['mask'],0)

    def test_faults_independent_and_directional(self):
        p=Protection(Config(trip_delay=0,recovery_delay=0))
        r=p.step(self.sample(0,maxv=4.3,minv=2.7));self.assertEqual(r['mask'],3)
        self.assertFalse(r['charge_enabled']);self.assertFalse(r['discharge_enabled'])
        r=p.step(self.sample(.1,minv=2.7));self.assertEqual(r['mask'],2)
        self.assertTrue(r['charge_enabled']);self.assertFalse(r['discharge_enabled'])
        r=p.step(self.sample(.2,current=12));self.assertEqual(r['mask'],4)
        self.assertFalse(r['charge_enabled']);self.assertTrue(r['discharge_enabled'])
        r=p.step(self.sample(.3,current=-25));self.assertEqual(r['mask'],8)
        self.assertTrue(r['charge_enabled']);self.assertFalse(r['discharge_enabled'])

    def test_communication_timeout_and_recovery(self):
        p=Protection();p.step(self.sample(0));self.assertEqual(p.step(self.sample(.9,heartbeat=False))['mask'],0)
        r=p.step(self.sample(1.0,heartbeat=False));self.assertEqual(r['mask'],32)
        p.step(self.sample(1.1));p.step(self.sample(1.3));p.step(self.sample(1.5))
        self.assertEqual(p.step(self.sample(1.6))['mask'],0)

    def test_invalid_input_fail_safe_and_does_not_clear_latch(self):
        p=Protection(Config(trip_delay=0,recovery_delay=0))
        p.step(self.sample(0,maxv=4.3));r=p.step(self.sample(.1,minv=float('nan')))
        self.assertEqual(r['mask'],65);self.assertFalse(r['charge_enabled']);self.assertFalse(r['discharge_enabled'])
        self.assertEqual(p.step(self.sample(.2))['mask'],0)

    def test_repeated_timestamp_and_bad_config_rejected(self):
        p=Protection();p.step(self.sample(0))
        for t in [0,-1,float('nan')]:
            with self.assertRaises(ValueError):p.step(self.sample(t))
        with self.assertRaises(ValueError):Config(ov_release=4.3).validate()
        with self.assertRaises(ValueError):Config(trip_delay=-1).validate()
        with self.assertRaises(ValueError):Config(ot_trip=float('inf')).validate()

    @unittest.skipUnless(shutil.which('gcc'),'gcc unavailable; native parity is separately verifiable')
    def test_c_core_matches_python_all_demo_samples(self):
        base=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as temp:
            exe=Path(temp)/'bms_native'
            subprocess.run(['gcc','-std=c99','-Wall','-Wextra','-Werror','-O2',str(base/'firmware/bms_core.c'),str(base/'firmware/host_main.c'),'-lm','-o',str(exe)],check=True,capture_output=True)
            data='\n'.join(f'{s.time_s} {s.max_cell_v} {s.min_cell_v} {s.current_a} {s.temp_c} {int(s.heartbeat)}' for s in demo_samples())+'\n'
            text=subprocess.run([str(exe)],input=data,text=True,capture_output=True,check=True).stdout
            model=Protection();expected=[model.step(s) for s in demo_samples()]
            actual=[line.split(',') for line in text.splitlines()]
            self.assertEqual(len(actual),len(expected))
            for a,e in zip(actual,expected):
                self.assertEqual([int(v) for v in a[1:]],[e['mask'],int(e['charge_enabled']),int(e['discharge_enabled'])],f't={e["time_s"]}')

if __name__=='__main__':unittest.main()
