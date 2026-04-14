"""
Bongo Cat — Python/Pygame Reimplementation
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
원본 bongocat-osu (C++/SFML) 프로젝트를 Python으로 포팅.

• QWERTY 자판 물리 위치 기반 좌/우 발 분리
• 마우스 추적으로 팔/디바이스 애니메이션
• OBS Window Capture로 오버레이 사용 가능

기술: pygame (렌더링) + ctypes/user32 (글로벌 키보드/마우스)
"""

import pygame
import sys
import math
import os
import ctypes
from ctypes import wintypes


# ═══════════════════════════════════════════════════════════════
#  Windows API — 글로벌 입력 감지
#  원본 C++ 코드의 GetAsyncKeyState / GetCursorPos와 동일
# ═══════════════════════════════════════════════════════════════

user32 = ctypes.windll.user32


def get_screen_size():
    """주 모니터 해상도 반환."""
    return user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)


def get_cursor_pos():
    """현재 마우스 커서의 글로벌 좌표."""
    pt = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


# ─── QWERTY 물리 키 위치 기반 좌/우 분류 ───

# 좌측 키: qwertasdfgzxcvb, 12345, Tab, CapsLock, LShift, LCtrl, LAlt, Space, Esc, F1-F5
LEFT_VKS = frozenset({
    # 문자 (좌측 절반)
    81, 87, 69, 82, 84,         # Q, W, E, R, T
    65, 83, 68, 70, 71,         # A, S, D, F, G
    90, 88, 67, 86, 66,         # Z, X, C, V, B
    # 숫자 행
    49, 50, 51, 52, 53,         # 1, 2, 3, 4, 5
    192,                        # ` (backtick, 1 왼쪽)
    # 기능키
    112, 113, 114, 115, 116,    # F1, F2, F3, F4, F5
    # 특수키
    27,                         # Escape
    9,                          # Tab
    20,                         # CapsLock
    160,                        # LShift (VK_LSHIFT)
    162,                        # LCtrl  (VK_LCONTROL)
    164,                        # LAlt   (VK_LMENU)
    91,                         # LWin   (VK_LWIN)
    32,                         # Space
})

# ─── Mania 모드: 103키 6존 매핑 (물리 열 기준) ───
# Zone 0-2: 왼손 (left0=왼쪽끝, left1=중간, left2=중앙쪽)
# Zone 3-5: 오른손 (right0=중앙쪽, right1=중간, right2=오른쪽끝)
VK_ZONE = {}

# Zone 0 (왼쪽 끝): Esc, `, 1, Tab, Q, Caps, A, LShift, Z, LCtrl, LWin, F1, F2
for _vk in [27, 192, 49, 9, 81, 20, 65, 160, 90, 162, 91, 112, 113]:
    VK_ZONE[_vk] = 0

# Zone 1 (왼쪽 중간): 2, 3, W, E, S, D, X, C, LAlt, F3, F4
for _vk in [50, 51, 87, 69, 83, 68, 88, 67, 164, 114, 115]:
    VK_ZONE[_vk] = 1

# Zone 2 (왼쪽 안쪽): 4, 5, R, T, F, G, V, B, Space, F5, F6
for _vk in [52, 53, 82, 84, 70, 71, 86, 66, 32, 116, 117]:
    VK_ZONE[_vk] = 2

# Zone 3 (오른쪽 안쪽): 6, 7, Y, U, H, J, N, M, F7, F8
for _vk in [54, 55, 89, 85, 72, 74, 78, 77, 118, 119]:
    VK_ZONE[_vk] = 3

# Zone 4 (오른쪽 중간): 8, 9, I, O, K, L, comma, period, F9, F10
for _vk in [56, 57, 73, 79, 75, 76, 188, 190, 120, 121]:
    VK_ZONE[_vk] = 4

# Zone 5 (오른쪽 끝): 0,-,=,BS, P,[,],\, ;,',Enter, /,RShift, F11,F12,
#                      RAlt,RWin,Menu,RCtrl, PrtSc,ScrLk,Pause,
#                      Ins,Home,PgUp, Del,End,PgDn, 방향키, 한/영,한자
for _vk in [48, 189, 187, 8, 80, 219, 221, 220, 186, 222, 13, 191,
            161, 165, 92, 93, 163, 122, 123,
            44, 145, 19, 45, 36, 33, 46, 35, 34,
            37, 38, 39, 40, 21, 25]:
    VK_ZONE[_vk] = 5

# 일반 Shift/Ctrl/Alt (16,17,18)는 스킵 — 좌/우 구별 불가
# VK 229 (IME Process), VK 255 (OEM_CLEAR 팬텀) 도 스킵
_SKIP_VKS = frozenset({16, 17, 18, 229, 255})


def scan_keys_with_side():
    """
    모든 키보드 키를 스캔하여 좌측/우측 입력 상태 및 눌린 VK 집합 반환.
    Returns: (left_pressed, right_pressed, pressed_vks)
    """
    left_pressed = False
    right_pressed = False
    pressed_vks = set()

    for vk in range(8, 256):
        if vk in _SKIP_VKS:
            continue
        if user32.GetAsyncKeyState(vk) & 0x8000:
            pressed_vks.add(vk)
            if vk in LEFT_VKS:
                left_pressed = True
            else:
                right_pressed = True

    return left_pressed, right_pressed, pressed_vks


# 가상키코드 → 표시 이름 매핑
_VK_NAMES = {
    8: "BS", 9: "Tab", 13: "Enter", 16: "Shift", 17: "Ctrl", 18: "Alt",
    19: "Pause", 20: "Caps", 21: "한/영", 25: "한자", 27: "Esc", 32: "Space",
    33: "PgUp", 34: "PgDn", 35: "End", 36: "Home",
    37: "←", 38: "↑", 39: "→", 40: "↓",
    45: "Ins", 46: "Del", 91: "Win", 92: "Win", 93: "Menu",
    144: "NumLk", 145: "ScrLk", 160: "LShift", 161: "RShift",
    162: "LCtrl", 163: "RCtrl", 164: "LAlt", 165: "RAlt",
    186: ";", 187: "=", 188: ",", 189: "-", 190: ".",
    191: "/", 192: "`", 219: "[", 220: "\\", 221: "]", 222: "'",
}


def _vk_name(vk):
    """가상키코드를 사람이 읽을 수 있는 이름으로 변환."""
    if vk in _VK_NAMES:
        return _VK_NAMES[vk]
    if 48 <= vk <= 57:
        return chr(vk)
    if 65 <= vk <= 90:
        return chr(vk)
    if 96 <= vk <= 105:
        return f"Num{vk - 96}"
    if 112 <= vk <= 123:
        return f"F{vk - 111}"
    return f"VK{vk}"


# ═══════════════════════════════════════════════════════════════
#  Bezier 곡선 — 원본 input.cpp::bezier() 포팅
# ═══════════════════════════════════════════════════════════════

def bezier(ratio, points):
    """
    N차 베지에 곡선의 ratio 지점을 평가.
    points: [(x0,y0), (x1,y1), ...] 제어점 리스트
    ratio: 0.0 ~ 1.0 파라미터
    """
    n = len(points) - 1
    x, y = 0.0, 0.0
    for i in range(n + 1):
        c = math.comb(n, i) * (ratio ** i) * ((1.0 - ratio) ** (n - i))
        x += points[i][0] * c
        y += points[i][1] * c
    return x, y


# ═══════════════════════════════════════════════════════════════
#  마우스 좌표 → 내부 좌표 변환
#  원본 input.cpp::get_xy()와 동일한 공식
# ═══════════════════════════════════════════════════════════════

def get_xy(screen_w, screen_h):
    """
    화면 마우스 위치를 봉고캣 내부 좌표계로 변환.
    원본 공식: x = -97*fx + 44*fy + 184
              y = -76*fx - 40*fy + 324
    """
    cx, cy = get_cursor_pos()
    fx = max(0.0, min(1.0, cx / screen_w))
    fy = max(0.0, min(1.0, cy / screen_h))
    return -97 * fx + 44 * fy + 184, -76 * fx - 40 * fy + 324


# ═══════════════════════════════════════════════════════════════
#  팔 형태 계산 — osu.cpp::draw()의 팔 로직 완전 포팅
# ═══════════════════════════════════════════════════════════════

# 팔 시작/끝 좌표 (원본 config의 mousePaw 항목)
PAW_START = (211.0, 159.0)
PAW_END = (258.0, 228.0)

# 팔 오프셋 (원본 코드의 dx, dy 상수)
ARM_DX, ARM_DY = -38, -50


def compute_arm(x, y):
    """
    마우스 위치 (x, y)를 기반으로 팔 형태와 디바이스 위치를 계산.
    osu.cpp의 pss/pss2 계산 로직을 완전히 포팅.

    Returns:
        arm_points: 팔 외곽선 26개 점 [(x,y), ...]
        device_pos: 마우스 디바이스 스프라이트 위치 (x, y)
    """
    xs, ys = PAW_START
    xe, ye = PAW_END
    oof = 6

    # ─── 팔 외곽선 제어점 19개 구축 (pss) ───

    pss = [(xs, ys)]

    # 세그먼트 1: 몸통(pawStart) → 마우스 위치
    dist = math.hypot(xs - x, ys - y)
    cl0 = xs - 0.7237 * dist / 2
    cl1 = ys + 0.69 * dist / 2

    for i in range(1, oof):
        pss.append(bezier(i / oof, [(xs, ys), (cl0, cl1), (x, y)]))
    pss.append((x, y))

    # 확장점 (a, b) 계산 — 마우스 위치에서 법선 방향으로 60px 확장
    ar = y - cl1
    br = cl0 - x
    le = math.hypot(ar, br) or 1.0
    a = x + ar / le * 60
    b = y + br / le * 60

    # 세그먼트 2: 마우스 → 확장점
    d2 = math.hypot(xe - a, ye - b)
    cr0 = xe - 0.6 * d2 / 2
    cr1 = ye + 0.8 * d2 / 2

    s, t = x - cl0, y - cl1
    le = math.hypot(s, t) or 1.0
    s, t = s * 20 / le, t * 20 / le

    s2, t2 = a - cr0, b - cr1
    le = math.hypot(s2, t2) or 1.0
    s2, t2 = s2 * 20 / le, t2 * 20 / le

    for i in range(1, oof):
        pss.append(bezier(i / oof, [(x, y), (x + s, y + t), (a + s2, b + t2), (a, b)]))
    pss.append((a, b))

    # 세그먼트 3: pawEnd에서 확장점 방향으로 (역순)
    for i in range(oof - 1, 0, -1):
        pss.append(bezier(i / oof, [(xe, ye), (cr0, cr1), (a, b)]))
    pss.append((xe, ye))

    # ─── 고차 베지에로 스무딩 → 26개 점 (pss2) ───

    pts = [(pss[0][0] + ARM_DX, pss[0][1] + ARM_DY)]
    for i in range(1, 25):
        p = bezier(i / 25, pss)
        pts.append((p[0] + ARM_DX, p[1] + ARM_DY))
    pts.append((pss[-1][0] + ARM_DX, pss[-1][1] + ARM_DY))

    # 디바이스 위치 계산
    mpos_x = (a + x) / 2 - 52 - 15 + ARM_DX
    mpos_y = (b + y) / 2 - 34 + 5 + ARM_DY

    return pts, (mpos_x, mpos_y)


def _build_ribbon(points, start_width, taper_rate):
    """
    곡선 점들을 따라 수직 오프셋으로 리본(ribbon) 폴리곤 꼭짓점을 생성.
    원본 osu.cpp의 TriangleStrip 엣지와 동일한 방식.

    각 세그먼트에서:
      방향벡터 (dx, dy) 계산 → 수직벡터 (-dy, dx) →
      중심 ± 수직 * width/2 → 바깥/안쪽 꼭짓점
    """
    outer = []
    inner = []
    w = start_width

    for i in range(len(points)):
        # 인접 점으로부터 방향 벡터 계산
        if i < len(points) - 1:
            dx = points[i + 1][0] - points[i][0]
            dy = points[i + 1][1] - points[i][1]
        else:
            dx = points[i][0] - points[i - 1][0]
            dy = points[i][1] - points[i - 1][1]

        dist = math.hypot(dx, dy) or 1.0

        # 수직 방향 (normalized perpendicular)
        nx = -dy / dist
        ny = dx / dist

        hw = w / 2.0
        px, py = points[i]
        outer.append((px + nx * hw, py + ny * hw))
        inner.append((px - nx * hw, py - ny * hw))

        w = max(2.0, w - taper_rate)

    return outer, inner


def draw_arm(surface, pts, paw_color=(255, 255, 255), edge_color=(0, 0, 0)):
    """
    팔 형태를 렌더링 — 원본 osu.cpp의 TriangleStrip 방식 완전 포팅.

    1. quad strip으로 팔 내부 채우기 (흰색)
    2. 각 엣지를 수직 오프셋 리본 폴리곤으로 렌더링 (검정)
       → 원본과 동일한 방향 추종 + 테이퍼 효과
    """
    n = len(pts)
    if n < 4:
        return

    half = n // 2  # 13

    # 두 모서리 추출 (원본 TriangleStrip의 대각 연결과 동일)
    edge_a = [(pts[i][0], pts[i][1]) for i in range(half)]
    edge_b = [(pts[n - 1 - i][0], pts[n - 1 - i][1]) for i in range(half)]

    # ─── 1. 채우기: quad strip ───
    for i in range(len(edge_a) - 1):
        quad = [
            (int(edge_a[i][0]), int(edge_a[i][1])),
            (int(edge_a[i + 1][0]), int(edge_a[i + 1][1])),
            (int(edge_b[i + 1][0]), int(edge_b[i + 1][1])),
            (int(edge_b[i][0]), int(edge_b[i][1])),
        ]
        pygame.draw.polygon(surface, paw_color, quad)

    # ─── 2. 외곽선: 수직 오프셋 리본 폴리곤 (원본 방식) ───
    # edge_a: 시작 6px 테이퍼
    outer_a, inner_a = _build_ribbon(edge_a, start_width=6.0, taper_rate=0.33)
    ribbon_a = [(int(p[0]), int(p[1])) for p in outer_a + list(reversed(inner_a))]
    if len(ribbon_a) >= 3:
        pygame.draw.polygon(surface, edge_color, ribbon_a)

    # edge_b: 시작 4.7px 테이퍼
    outer_b, inner_b = _build_ribbon(edge_b, start_width=4.7, taper_rate=0.23)
    ribbon_b = [(int(p[0]), int(p[1])) for p in outer_b + list(reversed(inner_b))]
    if len(ribbon_b) >= 3:
        pygame.draw.polygon(surface, edge_color, ribbon_b)


# ═══════════════════════════════════════════════════════════════
#  메인 애플리케이션
# ═══════════════════════════════════════════════════════════════

def main():
    pygame.init()

    # 윈도우 설정 (원본과 동일한 크기)
    W, H = 612, 352
    screen = pygame.display.set_mode((W, H))
    pygame.display.set_caption("Bongo Cat ♪")
    clock = pygame.time.Clock()

    # 화면 해상도 (마우스 좌표 정규화용)
    sw, sh = get_screen_size()

    # ─── 스프라이트 로드 ───
    # PyInstaller --onefile: 번들 내부 _MEIPASS 경로 지원
    if getattr(sys, 'frozen', False):
        base = sys._MEIPASS
    else:
        base = os.path.dirname(os.path.abspath(__file__))
    img_dir = os.path.join(base, "img", "osu")

    def load_sprite(name):
        path = os.path.join(img_dir, name)
        if os.path.exists(path):
            return pygame.image.load(path).convert_alpha()
        print(f"[WARNING] Image not found: {path}")
        return pygame.Surface((W, H), pygame.SRCALPHA)

    bg = load_sprite("mousebg.png")
    up = load_sprite("up.png")
    left_paw = load_sprite("left.png")
    right_paw = load_sprite("right.png")
    wave = load_sprite("wave.png")
    mouse_img = load_sprite("mouse.png")
    smoke_img = load_sprite("smoke.png")

    # 스프라이트 참조 배열 (인덱스로 접근)
    paw_sprites = [up, left_paw, right_paw]

    # ─── Mania 모드 스프라이트 ───
    mania_dir = os.path.join(base, "img", "mania")

    def load_mania(name):
        path = os.path.join(mania_dir, name)
        if os.path.exists(path):
            return pygame.image.load(path).convert_alpha()
        print(f"[WARNING] Mania image not found: {path}")
        return pygame.Surface((W, H), pygame.SRCALPHA)

    mania_bg = load_sprite("keyboardbg.png")  # 커스텀 키보드 배경
    mania_leftup = load_mania("leftup.png")
    mania_rightup = load_mania("rightup.png")
    mania_left = [load_mania(f"left{i}.png") for i in range(3)]
    mania_right = [load_mania(f"right{i}.png") for i in range(3)]
    mania_keys = [load_mania(f"4K/{i}.png") for i in range(4)]

    # ─── 상태 변수 ───
    paw_state = 0       # 0=idle, 1=left, 2=right
    prev_left = False   # 이전 프레임 좌측 키 상태
    prev_right = False  # 이전 프레임 우측 키 상태
    prev_vks = set()    # 이전 프레임 눌린 VK 집합
    total_keys = 0      # 총 키 입력 횟수
    current_key = ""    # 현재 눌린 키 이름
    show_ui = True      # UI 표시 토글 (F1)
    mode = "mouse"      # "mouse" 또는 "keyboard" (F2로 토글)

    # ─── 키 히스토리 (스크롤 표시용) ───
    key_history = []            # [(key_name, timestamp), ...]
    KEY_HISTORY_DURATION = 2.5  # 표시 지속 시간 (초)
    KEY_HISTORY_MAX = 8         # 최대 표시 줄 수

    # ─── 폰트 (맑은 고딕: 한글 지원) ───
    try:
        font_sm = pygame.font.SysFont("Malgun Gothic", 14)
        font_lg = pygame.font.SysFont("Malgun Gothic", 48, bold=True)
        font_hint = pygame.font.SysFont("Malgun Gothic", 11)
    except Exception:
        font_sm = pygame.font.Font(None, 16)
        font_lg = pygame.font.Font(None, 52)
        font_hint = pygame.font.Font(None, 14)

    # ─── 메인 루프 ───
    running = True
    while running:
        # 이벤트 처리
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
            elif ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_ESCAPE:
                    running = False
                elif ev.key == pygame.K_F1:
                    show_ui = not show_ui
                elif ev.key == pygame.K_F2:
                    mode = "keyboard" if mode == "mouse" else "mouse"

        # ━━━ 글로벌 키보드 입력 감지 (물리 위치 기반 좌/우 분리) ━━━
        left, right, current_vks = scan_keys_with_side()
        now = pygame.time.get_ticks() / 1000.0

        # 새로 눌린 키 감지 → 히스토리에 추가
        new_vks = current_vks - prev_vks
        for vk in sorted(new_vks):
            key_history.append((_vk_name(vk), now))
            total_keys += 1
        prev_vks = current_vks

        # 오래된 히스토리 정리
        key_history = [(k, t) for k, t in key_history if now - t < KEY_HISTORY_DURATION]

        # 현재 눌린 키 이름 (표시용)
        current_key = _vk_name(sorted(current_vks)[0]) if current_vks else ""

        # 새로운 키 눌림 감지 → 해당 쪽 발로 전환
        if left and not prev_left:
            paw_state = 1
        if right and not prev_right:
            paw_state = 2

        # 한쪽이 해제되었지만 반대쪽이 아직 눌려있으면 전환
        if not left and right and paw_state == 1:
            paw_state = 2
        if left and not right and paw_state == 2:
            paw_state = 1

        # 모든 키 해제 → idle
        if not left and not right:
            paw_state = 0

        prev_left = left
        prev_right = right

        # ━━━ 마우스 추적 ━━━
        mx, my = get_xy(sw, sh)
        arm_pts, dev_pos = compute_arm(mx, my)

        # ━━━ 렌더링 ━━━
        CHROMA_GREEN = (0, 255, 0)
        screen.fill(CHROMA_GREEN)

        if mode == "mouse":
            # ─── 마우스 모드 ───
            screen.blit(bg, (0, 0))
            screen.blit(mouse_img, (int(dev_pos[0]), int(dev_pos[1])))
            draw_arm(screen, arm_pts)
            screen.blit(paw_sprites[paw_state], (0, 0))
        else:
            # ─── Mania (키보드 양손) 모드 ───
            screen.blit(mania_bg, (0, 0))

            # 눌린 키의 존 분석
            left_zones = []
            right_zones = []
            for vk in current_vks:
                z = VK_ZONE.get(vk, -1)
                if z < 0:
                    continue
                if z <= 2:
                    left_zones.append(z)
                else:
                    right_zones.append(z - 3)

            # 왼손: 눌린 존의 평균 → 포즈 결정
            if not left_zones:
                screen.blit(mania_leftup, (0, 0))
            else:
                avg = sum(left_zones) / len(left_zones)
                if avg < 0.8:
                    screen.blit(mania_left[0], (0, 0))
                elif avg < 1.5:
                    screen.blit(mania_left[1], (0, 0))
                else:
                    screen.blit(mania_left[2], (0, 0))

            # 오른손: 눌린 존의 평균 → 포즈 결정
            if not right_zones:
                screen.blit(mania_rightup, (0, 0))
            else:
                avg = sum(right_zones) / len(right_zones)
                if avg < 0.8:
                    screen.blit(mania_right[0], (0, 0))
                elif avg < 1.5:
                    screen.blit(mania_right[1], (0, 0))
                else:
                    screen.blit(mania_right[2], (0, 0))

        # 5. UI 오버레이 (키 정보)
        if show_ui:
            # 키 카운터
            ct = font_sm.render(f"Keys: {total_keys}", True, (180, 180, 180))
            screen.blit(ct, (10, H - 20))

            # 키 히스토리 (스크롤 스택, 아래→위로 쌓임, 페이드아웃)
            base_y = H - 58
            visible = key_history[-KEY_HISTORY_MAX:]
            for i, (kname, ktime) in enumerate(reversed(visible)):
                age = now - ktime
                # 페이드아웃: 마지막 0.5초간 투명해짐
                fade_start = KEY_HISTORY_DURATION - 0.5
                if age < fade_start:
                    alpha = 255
                else:
                    alpha = max(0, int(255 * (1.0 - (age - fade_start) / 0.5)))

                y = base_y - i * 54
                if y < 10:
                    break

                txt_surf = font_lg.render(kname, True, (80, 80, 80))
                txt_surf.set_alpha(alpha)
                screen.blit(txt_surf, (10, y))

            # 도움말
            mode_label = "Mouse" if mode == "mouse" else "Keyboard"
            ht = font_hint.render(f"F1:UI  F2:Mode({mode_label})  ESC:Quit", True, (210, 210, 210))
            screen.blit(ht, (W - ht.get_width() - 8, H - 16))

        pygame.display.flip()
        clock.tick(60)

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
