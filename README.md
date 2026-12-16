# [WIP] WoT Telemetry

World of Tanks 전투 데이터를 로컬에서 기록하고 브라우저에서 확인하는 실험용 프로젝트입니다.

- 약 5 Hz로 내 전차와 클라이언트에서 관측되는 차량의 위치, 자세, 내구도, 속도를 기록합니다.
- 전장 경계와 차량 위치를 2D 및 3D로 표시합니다. 관측 고도는 차량 위치를 이용한 추정값입니다.
- 전투마다 JSONL 파일을 생성합니다. MCP 표준 입출력 서버는 읽기 전용 get_status를 제공합니다.

## 설치

Windows에서 Python 2.7과 Python 3.11 이상이 필요합니다. 외부 Python 패키지는 사용하지 않습니다.
저장소 루트에서 다음 명령을 실행합니다.

```powershell
py -2.7 build.py
py -3 -IB tools/wot-mcp/dashboard.py
```

1. 게임을 종료하고 dist/local.telemetry_0.4.0.wotmod를 게임의 mods/<현재 버전>/ 폴더에 복사합니다. 기존 local.telemetry 버전은 중복 설치하지 마세요.
2. [상황판](http://127.0.0.1:8765/)을 열고 게임을 시작합니다. [데모](http://127.0.0.1:8765/demo)는 모의 데이터를 사용합니다.
3. 기록하려면 서버를 실행한 상태로 유지하세요. Ctrl+C로 종료합니다.

빌드 결과에 이 저장소의 로컬 저장 경로가 들어갑니다. 폴더를 옮기면 다시 빌드하고 설치하세요. 빌드 파일은 공유하지 마세요.

## 데이터

- tools/.wot-local/telemetry/latest.json — 최신 상태
- tools/.wot-local/telemetry/battles/ — 전투별 로그. 자동 삭제되지 않습니다.
- 높이맵은 같은 이름의 JSON 메타데이터와 float32 BIN 파일을 함께 선택합니다. JSON 필드는 map, cols, rows, step, originX, originZ입니다. 행은 Z, 열은 X 순서입니다.

서버는 127.0.0.1에서만 수신합니다. 게임 파일과 실제 전투 기록은 포함하지 않습니다. 클라이언트 버전에 따라 일부 값이 누락되거나 부정확할 수 있습니다.

## 검증

빌드 후 PYTHON3 환경 변수를 Python 3 실행 파일 경로로 설정하고 다음 명령을 실행합니다.

```powershell
py -2.7 -B tools/wot-mcp/test_bridge.py
```
