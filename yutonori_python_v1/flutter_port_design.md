# Flutter 이식 설계 메모

## 1. 그대로 옮길 핵심 모델

Python의 다음 자료형을 Dart 클래스로 1:1 대응합니다.

- `RuleConfig` -> `YutRuleConfig`
- `Team` -> `YutTeam`
- `Crew` -> `YutCrew`
- `YutResult` -> `YutThrowResult`
- `MoveOption` -> `YutMoveOption`
- `MoveOutcome` -> `YutMoveOutcome`
- `YutnoriEngine` -> `YutnoriEngine`

`engine.py`는 Tkinter를 전혀 import하지 않으므로 Dart로 번역할 때 UI 의존성을 제거하는 추가 작업이 거의 없습니다.

## 2. 권장 Flutter 폴더 구조

```text
lib/
  main.dart
  game/
    engine/
      yutnori_engine.dart
      yut_models.dart
      yut_rules.dart
      yut_ai.dart
    ui/
      game_screen.dart
      board_painter.dart
      yut_throw_widget.dart
      crew_panel.dart
      route_choice_sheet.dart
    state/
      game_controller.dart
```

## 3. UI 이식

- Tkinter Canvas 보드 -> `CustomPainter`
- Node 좌표 -> 0~1 정규화 좌표로 저장 후 화면 크기에 맞게 변환
- 크루 클릭 -> `GestureDetector` 또는 `CustomPainter.hitTest`
- 윷 투척 -> `AnimationController` + 3D rotation
- 햅틱 -> `HapticFeedback.mediumImpact()`
- AI 대기 연출 -> `Future.delayed`
- 상태 관리 -> 초기에는 `ChangeNotifier`, 온라인 대전 확장 시 Riverpod/Bloc 고려

## 4. 네트워크 대전 확장 시 중요 원칙

클라이언트가 윷 결과를 직접 확정하지 않도록 서버가 난수와 상태 전이를 검증해야 합니다.

서버 교환 데이터 예:

```json
{
  "matchId": "...",
  "turn": 17,
  "teamId": 0,
  "action": "move",
  "throw": [0, 1, 1, 0],
  "moveKey": [0, 2, [2, 4], 10, 22, 2, 12, 2, false, false]
}
```

Python 엔진의 `to_dict()` 결과는 저장·리플레이·서버 검증 포맷의 출발점으로 사용할 수 있습니다.

## 5. 다음 버전 권장 순서

1. Python v1 규칙 플레이 테스트
2. 규칙 옵션 확정
3. Dart 코어 엔진 단위 테스트
4. `CustomPainter` 보드
5. 윷 3D 애니메이션과 햅틱
6. 로컬 Pass & Play
7. 온라인 매칭 및 서버 권위형 상태 검증

## 6. v1.1 말판 경로 보정

우상단 대각선은 `5 → 21 → 29 → 22`이며, Node 29는 Node 21과 중앙 Node 22 사이에 위치합니다. Dart의 경로 상수와 `CustomPainter` 좌표에도 동일하게 반영해야 합니다.
