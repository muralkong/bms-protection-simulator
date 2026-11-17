"""Run a reproducible BMS protection demonstration; no hardware is commanded."""
import argparse, csv, json
from dataclasses import asdict
from pathlib import Path
from protection import Config, Sample, Protection, NAMES
from reporting import report, chart, table

def demo_samples():
    rows=[]
    for i in range(161):
        t=round(i*.1,3); maxv=3.65;minv=3.55;current=3.;temp=30.;heartbeat=True
        if 1.0<=t<1.1: maxv=4.25  # pulse shorter than debounce
        if 2.0<=t<3.0: maxv=4.25
        if 3.0<=t<3.5: maxv=4.15  # hysteresis band, remains latched
        if 4.0<=t<5.0: minv=2.7
        if 6.0<=t<6.6: current=12.
        if 7.0<=t<7.6: current=-25.
        if 8.0<=t<9.0: temp=58.;maxv=4.25  # independent concurrent faults
        if 10.0<=t<12.0: heartbeat=False
        if 13.0<=t<13.4: minv=-1.  # invalid telemetry; immediate both-direction block
        rows.append(Sample(t,maxv,minv,current,temp,heartbeat))
    return rows

def read_samples(path):
    samples=[]
    with Path(path).open(encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f)
        expected=set(Sample.__dataclass_fields__)
        if not reader.fieldnames or not expected.issubset(reader.fieldnames): raise ValueError('Required CSV columns: '+','.join(sorted(expected)))
        for line,row in enumerate(reader,2):
            try:
                if row['heartbeat'] not in ('0','1'): raise ValueError('heartbeat must be 0/1')
                samples.append(Sample(*(float(row[n]) for n in ('time_s','max_cell_v','min_cell_v','current_a','temp_c')),row['heartbeat']=='1'))
            except (ValueError,TypeError) as e: raise ValueError(f'CSV line {line}: {e}') from e
    if not samples: raise ValueError('CSV is empty')
    return samples

def run(samples, config, output, source):
    output=Path(output); output.mkdir(parents=True,exist_ok=True)
    model=Protection(config);results=[model.step(s) for s in samples]
    events=[];previous=0
    for r in results:
        if r['mask']!=previous:
            added=[n for i,n in enumerate(NAMES) if (r['mask'] & ~previous)&(1<<i)]
            cleared=[n for i,n in enumerate(NAMES) if (previous & ~r['mask'])&(1<<i)]
            events.append({'time_s':r['time_s'],'asserted':added,'cleared':cleared,'mask':r['mask']})
        previous=r['mask']
    with (output/'samples.csv').open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(Sample.__dataclass_fields__));writer.writeheader()
        for s in samples:
            row=asdict(s);row['heartbeat']=int(s.heartbeat);writer.writerow(row)
    with (output/'states.csv').open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(results[0]));writer.writeheader()
        for r in results: writer.writerow({**r,'faults':'|'.join(r['faults'])})
    summary={'data_source':source,'samples':len(samples),'events':events,'configuration':asdict(config),'final_state':results[-1],
             'verification_scope':'Python logic simulation; C parity tested separately. Not a hardware safety certification.'}
    (output/'results.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False),encoding='utf-8')
    x=[s.time_s for s in samples]
    content='<section><h2>보호 정책</h2><p>각 고장은 독립적으로 유지됩니다. 과전압·충전 과전류는 충전만, 저전압·방전 과전류는 방전만 차단합니다. 과온·통신 단절·입력 오류는 양방향을 차단합니다.</p><div class="note">데모의 임계값은 동작 검증용 예시입니다. 실제 셀·FET·팩에 적용할 설계값이 아닙니다. 하드웨어 연결과 출력 제어는 수행하지 않습니다.</div></section>'
    content+=chart({'maximum cell':[s.max_cell_v for s in samples],'minimum cell':[s.min_cell_v for s in samples]},x,'셀 전압','V')
    content+=chart({'pack current':[s.current_a for s in samples]},x,'팩 전류 / 양수 충전','A')
    content+=chart({'temperature':[s.temp_c for s in samples]},x,'온도','°C')
    content+=chart({'charge enable':[int(r['charge_enabled']) for r in results],'discharge enable':[int(r['discharge_enabled']) for r in results]},x,'출력 허용 상태','0=차단 / 1=허용')
    content+='<section><h2>상태 변경 이력</h2>'+table(['시간 / s','새 고장','해제된 고장','비트마스크'],[(e['time_s'],', '.join(e['asserted']) or '—',', '.join(e['cleared']) or '—',e['mask']) for e in events])+'</section>'
    report(output/'report.html','BMS 보호·복구 로직 시뮬레이터',source,{'입력 샘플':len(samples),'상태 변경':len(events),'독립 보호 채널':len(NAMES),'검증 범위':'Logic simulation'},content)
    return summary

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--demo',action='store_true',help='Use deterministic synthetic fault-injection data (default)')
    parser.add_argument('--input',type=Path,help='Input CSV following sample_data/scenario.csv')
    parser.add_argument('--config',type=Path,help='JSON values overriding Config defaults')
    parser.add_argument('--output',type=Path,default=Path('output'))
    args=parser.parse_args()
    try:
        cfg=Config(**json.loads(args.config.read_text(encoding='utf-8'))) if args.config else Config()
        cfg.validate();samples=read_samples(args.input) if args.input else demo_samples()
        result=run(samples,cfg,args.output,'사용자 입력 CSV: '+args.input.name if args.input else '합성 데이터 / 0.1 s 주기 / 고장 주입·복구 시나리오')
    except (ValueError,TypeError,OSError,json.JSONDecodeError) as e: parser.error(str(e))
    print(f"Report: {(args.output/'report.html').resolve()}")
    print(f"Samples: {result['samples']}; state transitions: {len(result['events'])}")

if __name__=='__main__': main()
