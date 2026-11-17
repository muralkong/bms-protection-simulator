"""Deterministic, independently latched BMS protection reference model."""
from dataclasses import dataclass, asdict
import math

NAMES = ('overvoltage','undervoltage','charge_overcurrent','discharge_overcurrent','overtemperature','communication','invalid_sample')
CHARGE_BLOCK = (1<<0)|(1<<2)|(1<<4)|(1<<5)|(1<<6)
DISCHARGE_BLOCK = (1<<1)|(1<<3)|(1<<4)|(1<<5)|(1<<6)

@dataclass(frozen=True)
class Config:
    ov_trip: float = 4.20
    ov_release: float = 4.10
    uv_trip: float = 2.80
    uv_release: float = 3.00
    charge_oc_trip: float = 10.0
    charge_oc_release: float = 8.0
    discharge_oc_trip: float = 20.0
    discharge_oc_release: float = 16.0
    ot_trip: float = 55.0
    ot_release: float = 50.0
    communication_timeout: float = 1.0
    communication_release_age: float = 0.3
    trip_delay: float = 0.2
    recovery_delay: float = 0.5

    def validate(self):
        for name,value in asdict(self).items():
            if not isinstance(value,(int,float)) or not math.isfinite(value): raise ValueError(f'{name}: finite number required')
        if not self.ov_trip > self.ov_release > self.uv_release > self.uv_trip > 0: raise ValueError('Cell thresholds must satisfy OVtrip > OVrelease > UVrelease > UVtrip > 0')
        if not self.charge_oc_trip > self.charge_oc_release >= 0 or not self.discharge_oc_trip > self.discharge_oc_release >= 0: raise ValueError('Current hysteresis must be positive')
        if self.ot_trip <= self.ot_release: raise ValueError('Temperature hysteresis must be positive')
        if not self.communication_timeout > self.communication_release_age >= 0: raise ValueError('Communication recovery age must be below timeout')
        if self.trip_delay < 0 or self.recovery_delay < 0: raise ValueError('Delays must be nonnegative')
        return self

@dataclass(frozen=True)
class Sample:
    time_s: float
    max_cell_v: float
    min_cell_v: float
    current_a: float  # positive = charging; negative = discharging
    temp_c: float
    heartbeat: bool = True

@dataclass
class Channel:
    active: bool = False
    trip_since: float | None = None
    recovery_since: float | None = None

    def update(self, trip, release, time_s, trip_delay, recovery_delay):
        if self.active:
            self.trip_since = None
            if release:
                if self.recovery_since is None: self.recovery_since = time_s
                if time_s - self.recovery_since >= recovery_delay - 1e-9:
                    self.active = False
                    self.recovery_since = None
            else: self.recovery_since = None
        else:
            self.recovery_since = None
            if trip:
                if self.trip_since is None: self.trip_since = time_s
                if time_s - self.trip_since >= trip_delay - 1e-9:
                    self.active = True
                    self.trip_since = None
            else: self.trip_since = None

class Protection:
    def __init__(self, config=None):
        self.config = (config or Config()).validate()
        self.channels = [Channel() for _ in NAMES]
        self.previous_time = None
        self.last_heartbeat = None

    def step(self, sample):
        t=sample.time_s; c=self.config
        if not math.isfinite(t) or t<0 or (self.previous_time is not None and t <= self.previous_time):
            raise ValueError('time_s must be finite, nonnegative and strictly increasing')
        self.previous_time=t
        if self.last_heartbeat is None: self.last_heartbeat=t
        if sample.heartbeat: self.last_heartbeat=t
        age=t-self.last_heartbeat
        valid = (all(math.isfinite(v) for v in (sample.max_cell_v,sample.min_cell_v,sample.current_a,sample.temp_c)) and sample.max_cell_v >= sample.min_cell_v > 0)
        trip = [valid and sample.max_cell_v >= c.ov_trip,
                valid and sample.min_cell_v <= c.uv_trip,
                valid and sample.current_a >= c.charge_oc_trip,
                valid and -sample.current_a >= c.discharge_oc_trip,
                valid and sample.temp_c >= c.ot_trip,
                age >= c.communication_timeout-1e-9, not valid]
        release = [valid and sample.max_cell_v <= c.ov_release,
                   valid and sample.min_cell_v >= c.uv_release,
                   valid and sample.current_a <= c.charge_oc_release,
                   valid and -sample.current_a <= c.discharge_oc_release,
                   valid and sample.temp_c <= c.ot_release,
                   age <= c.communication_release_age+1e-9, valid]
        for i,ch in enumerate(self.channels):
            # Invalid samples cannot clear pending or latched electrical faults.
            if not valid and i<5:
                ch.trip_since=None; ch.recovery_since=None
                continue
            ch.update(trip[i],release[i],t,0.0 if i>=5 else c.trip_delay,c.recovery_delay)
        mask=sum((1<<i) for i,ch in enumerate(self.channels) if ch.active)
        return {'time_s':t,'mask':mask,'faults':[n for i,n in enumerate(NAMES) if mask & (1<<i)],
                'charge_enabled':not bool(mask & CHARGE_BLOCK),'discharge_enabled':not bool(mask & DISCHARGE_BLOCK),'heartbeat_age_s':age}
