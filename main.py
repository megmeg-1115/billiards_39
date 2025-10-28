# billiards_39/main.py
import math
import random
import sys
import pygame

# ------------ 基本設定 ------------
WIDTH, HEIGHT = 960, 520
FPS = 60
TABLE_MARGIN = 40
BALL_R = 12

# 速度減衰（止まりを早める）
FRICTION = 0.988      # 通常減衰
STOP_EPS = 0.04       # この速さ未満は停止扱い
SLOW_DAMP = 0.96      # 低速域の追加減衰

MAX_SHOT = 22.0
POCKET_R = 24

# 色
CLOTH_D1 = (22, 142, 98)    # 布:上
CLOTH_D2 = (18, 120, 78)    # 布:下
RAIL_WOOD = (90, 60, 35)    # 木
RAIL_WOOD2 = (120, 85, 55)
WHITE = (245, 245, 245)
BLACK = (8, 8, 8)
TEXT = (245, 245, 245)
POCKET_LIP = (35, 35, 35)

pygame.init()
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Simple Billiards")
clock = pygame.time.Clock()

def jp_font(size):
    path = pygame.font.match_font('meiryo,ms gothic,arial unicode ms')
    return pygame.font.Font(path, size)

font = jp_font(18)        # 小さめに
small_font = jp_font(14)  # 数字など

# ------------ 補助 ------------
def length(vx, vy):
    return math.hypot(vx, vy)

def normalize(vx, vy):
    l = length(vx, vy)
    if l == 0:
        return 0.0, 0.0
    return vx / l, vy / l

def draw_vertical_gradient(surf, rect, top_color, bottom_color):
    x, y, w, h = rect
    for i in range(h):
        t = i / max(1, h - 1)
        r = int(top_color[0] * (1 - t) + bottom_color[0] * t)
        g = int(top_color[1] * (1 - t) + bottom_color[1] * t)
        b = int(top_color[2] * (1 - t) + bottom_color[2] * t)
        pygame.draw.line(surf, (r, g, b), (x, y + i), (x + w - 1, y + i))

def draw_dotted_line(surf, color, a, b, gap=10, radius=2):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    dist = math.hypot(dx, dy)
    if dist == 0:
        return
    nx, ny = dx / dist, dy / dist
    t = 0
    while t <= dist:
        cx = int(ax + nx * t)
        cy = int(ay + ny * t)
        pygame.draw.circle(surf, color, (cx, cy), radius)
        t += gap

# ------------ 球 ------------
class Ball:
    def __init__(self, x, y, color, is_cue=False, num=None):
        self.x = x
        self.y = y
        self.vx = 0.0
        self.vy = 0.0
        self.color = color
        self.is_cue = is_cue
        self.num = num
        self.pocketed = False

    def update(self):
        if self.pocketed:
            return

        self.x += self.vx
        self.y += self.vy

        # 通常減衰
        self.vx *= FRICTION
        self.vy *= FRICTION

        # 低速域では追加で強く減衰（ダラダラ防止）
        if abs(self.vx) + abs(self.vy) < 1.2:
            self.vx *= SLOW_DAMP
            self.vy *= SLOW_DAMP

        # 閾値以下なら停止
        if abs(self.vx) < STOP_EPS: self.vx = 0.0
        if abs(self.vy) < STOP_EPS: self.vy = 0.0

        # クッション反射
        left = TABLE_MARGIN + BALL_R
        right = WIDTH - TABLE_MARGIN - BALL_R
        top = TABLE_MARGIN + BALL_R
        bottom = HEIGHT - TABLE_MARGIN - BALL_R

        bounced = False
        if self.x < left:
            self.x = left
            self.vx = -self.vx
            bounced = True
        elif self.x > right:
            self.x = right
            self.vx = -self.vx
            bounced = True
        if self.y < top:
            self.y = top
            self.vy = -self.vy
            bounced = True
        elif self.y > bottom:
            self.y = bottom
            self.vy = -self.vy
            bounced = True
        if bounced:
            self.vx *= 0.97
            self.vy *= 0.97

    def draw(self, surf):
        if self.pocketed:
            return
        # 影
        shadow = pygame.Surface((BALL_R*4, BALL_R*2), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (0,0,0,90), (0,0,BALL_R*4,BALL_R*2))
        surf.blit(shadow, (int(self.x - BALL_R*2 + 3), int(self.y - BALL_R + 6)))

        # 本体
        pygame.draw.circle(surf, self.color, (int(self.x), int(self.y)), BALL_R)
        pygame.draw.circle(surf, BLACK, (int(self.x), int(self.y)), BALL_R, 2)

        # ハイライト
        hx = int(self.x - BALL_R * 0.35)
        hy = int(self.y - BALL_R * 0.35)
        pygame.draw.circle(surf, (255,255,255), (hx, hy), max(2, BALL_R//4))

        # 番号
        if self.num is not None and not self.is_cue:
            label = small_font.render(str(self.num), True, BLACK)
            rect = label.get_rect(center=(int(self.x), int(self.y)))
            surf.blit(label, rect)

# ------------ 衝突（インパルス法） ------------
def resolve_ball_collision(a: Ball, b: Ball):
    if a.pocketed or b.pocketed:
        return
    dx = b.x - a.x
    dy = b.y - a.y
    dist = math.hypot(dx, dy)
    min_dist = 2 * BALL_R

    if dist == 0:
        dx, dy = random.uniform(-1, 1), random.uniform(-1, 1)
        dist = math.hypot(dx, dy)

    if dist < min_dist:
        nx, ny = dx / dist, dy / dist

        # めり込み解消
        overlap = min_dist - dist
        a.x -= nx * overlap * 0.5
        a.y -= ny * overlap * 0.5
        b.x += nx * overlap * 0.5
        b.y += ny * overlap * 0.5

        # 相対速度の法線成分
        rvx = b.vx - a.vx
        rvy = b.vy - a.vy
        vn = rvx * nx + rvy * ny
        if vn < 0:
            e = 0.96  # 反発係数
            j = -(1 + e) * vn / 2.0  # 質量1同士
            a.vx -= j * nx
            a.vy -= j * ny
            b.vx += j * nx
            b.vy += j * ny

# ------------ ポケット ------------
pockets = [
    (TABLE_MARGIN + 10, TABLE_MARGIN + 10),
    (WIDTH // 2, TABLE_MARGIN + 4),
    (WIDTH - TABLE_MARGIN - 10, TABLE_MARGIN + 10),
    (TABLE_MARGIN + 10, HEIGHT - TABLE_MARGIN - 10),
    (WIDTH // 2, HEIGHT - TABLE_MARGIN - 4),
    (WIDTH - TABLE_MARGIN - 10, HEIGHT - TABLE_MARGIN - 10),
]

def rack_balls():
    balls = []
    cue = Ball(WIDTH * 0.28, HEIGHT * 0.5, WHITE, is_cue=True)
    balls.append(cue)

    palette = [
        (230, 80, 80),
        (240, 180, 60),
        (80, 140, 240),
        (220, 70, 200),
        (240, 120, 40),
        (90, 200, 160),
        (180, 120, 240),
    ]
    base_x = WIDTH * 0.66
    base_y = HEIGHT * 0.5
    layout = [
        (0, 0),
        (1, -1), (1, 1),
        (2, -2), (2, 0), (2, 2),
        (3, -1),
    ]
    i = 0
    for col, row in layout:
        if i >= len(palette):
            break
        x = base_x + col * (2 * BALL_R + 2)
        y = base_y + row * (BALL_R + 2)
        balls.append(Ball(x, y, palette[i], num=i + 1))
        i += 1
    return balls

balls = rack_balls()
score = 0
aiming = False
drag_start = None

def all_stopped():
    for b in balls:
        if not b.pocketed and (abs(b.vx) > 0 or abs(b.vy) > 0):
            return False
    return True

# ------------ テーブル描画（豪華め） ------------
def draw_table():
    # 木のレール（影付き）
    pygame.draw.rect(screen, RAIL_WOOD, (0, 0, WIDTH, HEIGHT))
    rail_shadow = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    pygame.draw.rect(rail_shadow, (0,0,0,70), (TABLE_MARGIN-8, TABLE_MARGIN-8,
                    WIDTH-2*(TABLE_MARGIN-8), HEIGHT-2*(TABLE_MARGIN-8)), border_radius=26)
    screen.blit(rail_shadow, (0,0))

    pygame.draw.rect(screen, RAIL_WOOD2, (TABLE_MARGIN-8, TABLE_MARGIN-8,
                    WIDTH-2*(TABLE_MARGIN-8), HEIGHT-2*(TABLE_MARGIN-8)), border_radius=22)

    # 布のグラデーション
    inner = (TABLE_MARGIN, TABLE_MARGIN, WIDTH - 2 * TABLE_MARGIN, HEIGHT - 2 * TABLE_MARGIN)
    draw_vertical_gradient(screen, inner, CLOTH_D1, CLOTH_D2)
    pygame.draw.rect(screen, (0,0,0), inner, 2, border_radius=18)

    # ポケットと縁
    for (px, py) in pockets:
        pygame.draw.circle(screen, BLACK, (int(px), int(py)), POCKET_R)
        pygame.draw.circle(screen, POCKET_LIP, (int(px), int(py)), POCKET_R-6, 3)

def check_pockets():
    global score
    for b in balls:
        if b.pocketed:
            continue
        for (px, py) in pockets:
            if math.hypot(b.x - px, b.y - py) <= POCKET_R:
                b.pocketed = True
                b.vx = b.vy = 0.0
                if not b.is_cue:
                    score += 1
                else:
                    # 白球は戻す
                    b.pocketed = False
                    b.x, b.y = WIDTH * 0.28, HEIGHT * 0.5
                break

def reset_game():
    global balls, score, aiming, drag_start
    balls = rack_balls()
    score = 0
    aiming = False
    drag_start = None

# ------------ メインループ ------------
def main():
    global aiming, drag_start, score

    while True:
        clock.tick(FPS)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and all_stopped():
                cue = next(b for b in balls if b.is_cue)
                mx, my = pygame.mouse.get_pos()
                if math.hypot(mx - cue.x, my - cue.y) <= 60:
                    aiming = True
                    drag_start = (mx, my)

            if event.type == pygame.MOUSEBUTTONUP and event.button == 1 and aiming:
                cue = next(b for b in balls if b.is_cue)
                mx, my = pygame.mouse.get_pos()
                dx = drag_start[0] - mx
                dy = drag_start[1] - my
                power = min(MAX_SHOT, length(dx, dy) / 8.0)
                nx, ny = normalize(dx, dy)
                cue.vx += nx * power
                cue.vy += ny * power
                aiming = False
                drag_start = None

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_SPACE and all_stopped():
                    reset_game()

        # 更新
        for b in balls:
            b.update()
        for i in range(len(balls)):
            for j in range(i + 1, len(balls)):
                resolve_ball_collision(balls[i], balls[j])
        check_pockets()

        # 描画
        draw_table()

        # 狙い線（点線）
        if aiming and drag_start is not None:
            cue = next(b for b in balls if b.is_cue)
            mx, my = pygame.mouse.get_pos()
            draw_dotted_line(screen, (255,255,255), (int(cue.x), int(cue.y)), (mx, my), gap=9, radius=2)
            d = length(drag_start[0] - mx, drag_start[1] - my)
            p = min(1.0, d / (8.0 * MAX_SHOT))
            gauge_w, gauge_h = 160, 8
            gx, gy = WIDTH // 2 - gauge_w // 2, TABLE_MARGIN // 2 - gauge_h // 2 + 6
            pygame.draw.rect(screen, (230, 230, 230), (gx, gy, gauge_w, gauge_h), border_radius=6)
            pygame.draw.rect(screen, (255, 180, 60), (gx, gy, int(gauge_w * p), gauge_h), border_radius=6)

        # 球
        for b in balls:
            b.draw(screen)

        # テキスト（小さめ）
        tip1 = font.render("左ドラッグでショット / Spaceでリセット", True, TEXT)
        tip2 = font.render(f"入れた球: {score}", True, TEXT)
        screen.blit(tip1, (TABLE_MARGIN, 8))
        screen.blit(tip2, (WIDTH - TABLE_MARGIN - 180, 8))

        pygame.display.flip()

if __name__ == "__main__":
    main()
