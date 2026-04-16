# itch-dl GUI

itch-dl의 그래픽 프론트엔드. Python + CustomTkinter 기반으로 Windows, macOS, Linux에서 동작합니다.

## 시작하기

### 필수 조건
- **Python 3.10 이상** — https://www.python.org/downloads/
- **itch-dl** — uvx(권장), pipx, 또는 pip으로 설치:
  ```
  # 권장 (uv 설치 후)
  # 앱 안의 설정 탭 → "uv 설치" 버튼으로 자동 설치 가능

  # 또는 pipx
  pipx install itch-dl

  # 또는 pip
  pip install itch-dl
  ```

### 실행

**Windows:**
```
launch_windows.bat
```
(더블클릭 가능. customtkinter 자동 설치)

**macOS / Linux:**
```bash
chmod +x launch_unix.sh
./launch_unix.sh
```

**직접 실행:**
```bash
pip install customtkinter
python itch_dl_gui.py
```

## 기능

| 기능 | 설명 |
|------|------|
| URL 입력 → 바로 다운로드 | 게임잼, 컬렉션, 라이브러리, 개별 게임 |
| 비밀번호 자동 감지 | 다운로드 시도 → 비밀번호 필요 감지 → 입력창 자동 팝업 → 재시도 |
| 플랫폼 / 파일 타입 필터 | 버튼 클릭으로 선택 |
| 실시간 로그 | 다운로드 진행상황 출력, 언제든 중단 가능 |
| 프로필 저장 | 설정 세트를 이름 붙여 저장, 클릭 한 번으로 불러오기 |
| 다운로드 이력 | 최근 20개 기록, 불러오기 가능 |
| API 키 저장 | `~/.config/itch-dl-gui/config.json`에 로컬 저장 |
| uv 자동 설치 | 설정 탭에서 클릭 한 번으로 uv(uvx) 설치 |

## 비밀번호 보호 게임

별도 조작 없이 자동으로 처리됩니다:
1. 일반 URL로 다운로드 시도
2. 출력 로그에서 password/restricted/403 관련 문자열 감지
3. 비밀번호 입력 팝업 자동 표시
4. 입력한 비밀번호를 URL에 `?password=...`로 붙여 재시도

## 설정 파일 위치

- **Windows:** `C:\Users\<user>\.config\itch-dl-gui\config.json`
- **macOS/Linux:** `~/.config/itch-dl-gui/config.json`
