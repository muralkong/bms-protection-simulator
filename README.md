# BMS 보호·복구 로직 시뮬레이터

<!-- generated-demo-preview -->
![실행 결과 미리보기](docs/preview.svg)

**실행 결과:** [예제 보고서](examples/demo/report.html) · **실행/EXE 빌드:** [BUILDING.md](BUILDING.md)

보고서는 저장소를 내려받은 뒤 브라우저로 열면 됩니다. 그림은 포함된 합성 데이터 또는 설계 예제의 실제 계산 결과입니다.
<!-- end-generated-demo-preview -->

독립적으로 유지되는 7개 보호 채널과 충전·방전 허용 상태를 검증하는 실행 가능한 포트폴리오입니다. Python 기준 모델과 C 핵심 로직을 함께 제공합니다. 데모는 **합성 데이터의 고장 주입 시험**이며 실제 BMS 보드나 전력회로를 제어하지 않습니다.

## 빠른 실행

Python 3.10 이상, 외부 패키지 불필요.

```bash
python app.py --demo --output output
python -m unittest discover -s tests -v
```

`output/report.html`을 브라우저로 열면 셀 전압·전류·온도·출력 허용 파형과 고장 발생/해제 이력을 볼 수 있습니다. `states.csv`, `samples.csv`, `results.json`도 생성합니다.

```bash
python app.py --input sample_data/scenario.csv --config sample_data/config.json --output custom_output
```

## 설계와 보호 정책

| 채널 / 비트 | 발생 조건 예시 | 복귀 조건 예시 | 차단 방향 |
|---|---|---|---|
| 과전압 / 0 | 최고 셀 전압 ≥ 4.20 V | ≤ 4.10 V | 충전 |
| 저전압 / 1 | 최저 셀 전압 ≤ 2.80 V | ≥ 3.00 V | 방전 |
| 충전 과전류 / 2 | 전류 ≥ +10 A | ≤ +8 A | 충전 |
| 방전 과전류 / 3 | 전류 ≤ −20 A | ≥ −16 A | 방전 |
| 과온 / 4 | 온도 ≥ 55 °C | ≤ 50 °C | 양방향 |
| 통신 단절 / 5 | 마지막 heartbeat 이후 ≥ 1.0 s | heartbeat 경과 ≤ 0.3 s | 양방향 |
| 입력 오류 / 6 | 비유한 전기량, 최저 전압 ≤ 0, min > max | 정상 수치 복구 | 양방향 |

전기적 임계 초과는 0.2 s 연속 관찰 후 활성화됩니다. 통신 단절과 입력 오류는 조건 충족 시 즉시 활성화됩니다. 모든 채널은 복귀 조건이 0.5 s 연속 관찰된 후 자동 해제됩니다. 고장마다 별도 발생·복귀 타이머가 있어 한 고장의 해제가 다른 고장을 지우지 않습니다.

시간은 **샘플 시각 기준**입니다. 샘플 사이에서 실제 신호가 어떻게 변했는지 추정하지 않으며 감지 시점의 해상도는 입력 주기에 제한됩니다. 첫 샘플은 통신 타이머의 시작 시점입니다. 유효하지 않은 측정치는 이미 유지된 전기적 고장을 해제하지 않고 양방향 출력도 차단합니다. 임계값은 셀/팩 설계 권장값이 아닌 논리 검증용 예시입니다.

## 입력 CSV

`time_s,max_cell_v,min_cell_v,current_a,temp_c,heartbeat`

- 시각: 0 이상, 유한, 엄격한 증가. 중복/역행 시각은 입력 오류로 종료합니다.
- 전류: **양수 충전, 음수 방전**.
- heartbeat: `1` 수신, `0` 미수신.
- 수치 오류와 통신 오류는 별도 채널로 취급합니다.
- 설정은 `sample_data/config.json`에서 변경합니다. 잘못된 히스테리시스나 음의 지연값은 거부합니다.

## C 구현 검증

`firmware/bms_core.c`는 동적 할당이 없는 C99 핵심 로직이고 `host_main.c`는 PC에서 검증하는 입력 어댑터입니다.

```bash
gcc -std=c99 -Wall -Wextra -Werror -O2 firmware/bms_core.c firmware/host_main.c -lm -o bms_native
```

unittest는 GCC가 있는 환경에서 자동으로 C 코드를 컴파일하고, 동일한 161개 입력에 대한 비트마스크와 양방향 허용 상태를 Python 모델과 비교합니다. GCC가 없는 환경에서는 해당 한 항목만 `skipped`로 표시합니다. 나머지 검증에는 외부 도구가 필요 없습니다.

## 포함된 검증

짧은 펄스 억제, 지연 경계, 히스테리시스 유지, 복귀 중 재발, 동시 고장, 방향별 차단, 통신 타임아웃, 입력 오류 시 차단, 잘못된 설정/시각 거부, C/Python 일치.

## 구현 범위

셀 밸런싱·온도센서 다중화·충방전 FET 드라이버·하드웨어 단락 보호·watchdog·절연·EMC는 포함하지 않습니다. 제품용 BMS는 별도의 회로와 시스템 수준 검증이 필요합니다. 이 저장소에서 입증하는 범위는 명시한 보호 정책의 소프트웨어 동작입니다.

## 자동 검증과 Windows 실행 파일

`main`에 push하면 [Linux 시험·데모](https://github.com/muralkong/bms-protection-simulator/actions/workflows/test.yml)와 [Windows EXE 빌드](https://github.com/muralkong/bms-protection-simulator/actions/workflows/windows-exe.yml)가 실행됩니다. Windows 워크플로는 단위시험 → EXE 빌드 → EXE 명령줄 데모 실행을 거칩니다. 실제 성공 여부는 해당 Actions 실행 결과에서 확인합니다.

성공한 Windows 실행의 **Artifacts**에서 `bms-protection-simulator-windows` ZIP을 내려받아 전체를 압축 해제하고 `dist/run_demo_windows.bat`을 실행합니다. 결과물 보관 기간은 14일이며, 소스 실행과 직접 재빌드 방법은 [BUILDING.md](BUILDING.md)에 있습니다.
