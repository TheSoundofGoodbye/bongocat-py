# 🐱 Bongo Cat Overlay

Python으로 재구현한 Bongo Cat osu! 오버레이.  
OBS 윈도우 캡처 + 크로마키로 방송 오버레이로 사용 가능합니다.

![Python](https://img.shields.io/badge/Python-3.10+-blue)
![pygame-ce](https://img.shields.io/badge/pygame--ce-2.5+-green)
![Platform](https://img.shields.io/badge/Platform-Windows-lightgrey)

## ✨ 기능

- **모든 키보드 키 대응** — QWERTY 자판 물리 위치 기반 좌/우 발 분리
- **마우스 추적** — 베지에 곡선 팔 애니메이션 + 마우스 디바이스 스프라이트
- **키 히스토리** — 누른 키가 좌하단에 스크롤로 쌓이며 표시 (2.5초 후 페이드아웃)
- **크로마키 배경** — OBS 색상 키 필터로 투명 배경 지원
- **글로벌 입력 감지** — 포커스 무관 전역 키보드/마우스 감지 (Windows API)

## 🎮 조작

| 키 | 기능 |
|---|---|
| 아무 키 | 좌/우 발 애니메이션 |
| 마우스 이동 | 팔/마우스 추적 |
| F1 | UI 표시/숨김 토글 |
| ESC | 종료 |

## 🚀 실행

### 빌드된 exe 실행
```
dist/BongoCat.exe
```

### 소스에서 실행
```bash
pip install -r requirements.txt
python main.py
```

### 직접 빌드
```bash
pip install pyinstaller
pyinstaller --onefile --windowed --name "BongoCat" --icon "icon.ico" --add-data "img;img" main.py
```

## 📺 OBS 설정

1. `BongoCat.exe` 실행
2. OBS → 소스 추가 → **윈도우 캡처** → "Bongo Cat ♪" 선택
3. 해당 소스 우클릭 → **필터** → **+** → **색상 키(Color Key)**
4. 키 색상 유형: **녹색** → 유사도/부드러움 조절

## 🔧 키보드 좌/우 매핑

| 왼쪽 발 | 오른쪽 발 |
|---|---|
| Q W E R T | Y U I O P |
| A S D F G | H J K L ; ' |
| Z X C V B | N M , . / |
| 1 2 3 4 5 ` | 6 7 8 9 0 - = |
| Esc F1-F5 | F6-F12 |
| Tab Caps LShift LCtrl LAlt Space | RShift RCtrl RAlt Enter BS |

## 📝 크레딧

원본: [bongocat-osu](https://github.com/kuroni/bongocat-osu) (C++/SFML)  
Python 재구현: pygame-ce + ctypes/user32
