# Constellation Yutnori - Python Prototype v1.1

업로드된 기획 보고서의 규칙을 기반으로 만든 **2팀/3팀 윷놀이 + 컴퓨터 AI** 데스크톱 프로토타입입니다.

## 구현된 기능

- 2팀 모드: 사람 1명 vs 컴퓨터 1명
- 3팀 모드: 사람 1명 vs 컴퓨터 2명
- 팀당 크루 5명
- 29개 말판 노드와 골인 노드 30
- 우상단 대각선의 Node 21과 중앙 Node 22 사이에 Node 29 배치
- 외곽로, 우상단 대각선, 좌상단 대각선, 중앙 지름길
- Node 5, 10, 22에서 정지한 뒤 다음 전진 때 분기 선택
- 도/개/걸/윷/모/뒷도 확률 모델
- 윷·모 추가 투척
- 업기(Stack), 잡기(Capture)
- 도·개·걸·뒷도로 잡았을 때 추가 투척
- Node 1 뒷도 규칙 2종
- 경로·골인·잡기·위험도를 평가하는 컴퓨터 AI
- 우주/별자리 테마의 Tkinter UI
- Flutter 이식을 고려하여 UI와 코어 엔진을 분리

## 실행 방법

### Windows

1. 이 폴더를 압축 해제합니다.
2. `run_windows.bat`를 더블클릭합니다.
3. 실행이 안 되면 명령 프롬프트에서 다음을 실행합니다.

```bat
cd yutnori_python_v1
py main.py
```

### macOS

```bash
cd yutnori_python_v1
python3 main.py
```

### Ubuntu/Linux

Tkinter가 없으면 먼저 설치합니다.

```bash
sudo apt update
sudo apt install python3-tk
```

그 다음 실행합니다.

```bash
cd yutnori_python_v1
python3 main.py
```

## 조작 방법

1. `윷 던지기 / THROW` 버튼을 누릅니다.
2. 오른쪽의 이동 가능한 Crew 버튼 또는 말판 위의 파란 크루를 클릭합니다.
3. 분기점에서는 이동 경로 선택 창이 나타납니다.
4. 컴퓨터 차례는 자동으로 진행됩니다.
5. 크루 5명을 먼저 HOME에 보내는 팀이 승리합니다.

## 파일 구조

- `engine.py`: 순수 게임 규칙, 상태 머신, 이동·업기·잡기·승리 판정
- `ai_player.py`: 컴퓨터 플레이어의 휴리스틱 판단
- `main.py`: Tkinter 데스크톱 UI와 애니메이션 흐름
- `tests/test_engine.py`: 핵심 규칙 단위 테스트
- `flutter_port_design.md`: 다음 Flutter 단계의 이식 설계

## 테스트

프로젝트 폴더에서 다음을 실행합니다.

```bash
python -m unittest discover -s tests -v
```

## 현재 프로토타입의 규칙 선택

- 골인: 남은 칸보다 큰 수가 나와도 골인 처리
- Node 1에서 뒷도: 새 게임 설정에서 `대기소 복귀` 또는 `Node 20 이동` 선택
- Node 20에서 뒷도: 보고서 규칙대로 Node 19로 이동
- 3팀전: 첫 승자가 나오면 종료
- 같은 물리 노드에서 업힌 크루는 마지막으로 도착한 이동 그룹의 경로를 공유

이 규칙들은 `RuleConfig`로 확장할 수 있도록 설계되어 있습니다.

## v1.1 수정 사항

- 누락되었던 Node 29를 `21 → 29 → 22` 순서로 추가했습니다.
- 우상단 대각선 경로와 중앙 지름길 경로 모두 Node 29를 통과합니다.
- 말판 표시를 28 nodes에서 29 nodes로 바로잡았습니다.

