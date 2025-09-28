from ursina import *
import random

# ---------------- CONFIG ----------------
ROW_COUNT = 12
ROW_SPACING = 10
LANE_X_MIN = -8
LANE_X_MAX = 8
GAP_WIDTH_LANES = 3
WALL_HEIGHT_MIN = 2.0
WALL_HEIGHT_MAX = 6.0
WALL_THICKNESS_Z = 1.2
WALL_THICKNESS_X = 0.9
WALL_COLOR = color.gray
WALL_SPEED = 12.0
PLANE_SPEED_SIDE = 12.0
PLANE_MAX_X = 7.0
PLANE_Y_FIXED = 0
RECYCLER_Z = -20
FORWARD_Z_START = 60
SCORE_PER_TARGET = 5
GAP_MOVE_MAX = 1
PROJECTILE_SPEED = 25
PROJECTILE_SIZE = 0.45
TARGET_SIZE = 0.9
TARGET_COLOR = color.red
TARGET_FIXED = True
PLANE_SCALE = 1.8

# ---------------- GLOBAL ----------------
app = Ursina()

# Split lanes for each player
lane_x_positions_p1 = [x for x in range(int(LANE_X_MIN), 0)]  # left/top player
lane_x_positions_p2 = [x for x in range(1, int(LANE_X_MAX)+1)]  # right/bottom player

def clamp(v, a, b): return max(a, min(b, v))

def make_wall_column(x, height, z):
    return Entity(model='cube',
                  color=WALL_COLOR,
                  scale=(WALL_THICKNESS_X, height, WALL_THICKNESS_Z),
                  position=(x, PLANE_Y_FIXED + height / 2.0, z),
                  collider='box')

# ---------------- PLAYER CLASS ----------------
class Player:
    def __init__(self, plane_color, start_x, key_left, key_right, key_shoot, restart_key, score_pos_y, lane_x_positions):
        self.score = 0
        self.game_over = False
        self.lane_x_positions = lane_x_positions
        self.last_gap_center = len(self.lane_x_positions)//2
        self.restart_key = restart_key

        # Plane
        try:
            self.plane = Entity(model='./assets/plane.obj', color=plane_color, scale=PLANE_SCALE,
                                position=(start_x, PLANE_Y_FIXED, -10), collider='box')
        except Exception:
            self.plane = Entity(model='./assets/cube', color=plane_color, scale=(2.5, 0.7, 2.5),
                                position=(start_x, PLANE_Y_FIXED, -10), collider='box')

        self.projectiles = []
        self.targets = []
        self.rows = []

        self.key_left = key_left
        self.key_right = key_right
        self.key_shoot = key_shoot

        # Score & game over UI
        self.score_text = Text(f"Score: 0", position=(-0.8, score_pos_y), scale=2, color=color.white)
        self.game_over_text = Text("", origin=(0,0), scale=2.5, color=color.red,
                                   position=(0, score_pos_y - 0.08))

        self.reset_rows()

    def create_row(self, z_offset):
        move = random.randint(-GAP_MOVE_MAX, GAP_MOVE_MAX)
        new_gap_center = clamp(self.last_gap_center + move,
                               GAP_WIDTH_LANES//2,
                               len(self.lane_x_positions)-1 - GAP_WIDTH_LANES//2)
        skip_indices = set()
        half = GAP_WIDTH_LANES // 2
        for i in range(new_gap_center-half, new_gap_center+half+(GAP_WIDTH_LANES%2)):
            if 0 <= i < len(self.lane_x_positions):
                skip_indices.add(i)
        self.last_gap_center = new_gap_center

        row = []
        for i, x in enumerate(self.lane_x_positions):
            if i in skip_indices: continue
            height = random.uniform(WALL_HEIGHT_MIN, WALL_HEIGHT_MAX)
            wall = make_wall_column(x, height, z_offset)
            row.append(wall)

        if TARGET_FIXED:
            gap_x = self.lane_x_positions[new_gap_center]
            target = Entity(model='sphere', scale=TARGET_SIZE, color=TARGET_COLOR,
                            position=(gap_x, PLANE_Y_FIXED + 0.5, z_offset), collider='box')
            self.targets.append(target)
        return row

    def reset_rows(self):
        for row in self.rows:
            for w in row: destroy(w)
        for t in self.targets: destroy(t)
        self.rows = []
        self.targets = []
        self.last_gap_center = len(self.lane_x_positions)//2
        for i in range(ROW_COUNT):
            z = FORWARD_Z_START + i*ROW_SPACING
            self.rows.append(self.create_row(z))

    def update(self):
        if self.game_over: return
        dt = time.dt

        # Movement
        if held_keys.get(self.key_left, False): self.plane.x -= PLANE_SPEED_SIDE * dt
        if held_keys.get(self.key_right, False): self.plane.x += PLANE_SPEED_SIDE * dt
        self.plane.x = clamp(self.plane.x, min(self.lane_x_positions), max(self.lane_x_positions))
        self.plane.rotation = lerp(self.plane.rotation, Vec3(0,0,-18*(self.plane.x/max(abs(LANE_X_MIN), LANE_X_MAX))), dt*6)

        # Move walls
        for row in self.rows:
            for w in row: w.z -= WALL_SPEED * dt

        # Move projectiles
        for p in self.projectiles[:]:
            p.z += PROJECTILE_SPEED * dt
            if p.z > FORWARD_Z_START + 50:
                destroy(p)
                self.projectiles.remove(p)

        # Projectile-target collisions
        for p in self.projectiles[:]:
            for t in self.targets[:]:
                if p.intersects(t).hit:
                    self.score += SCORE_PER_TARGET
                    self.score_text.text = f"Score: {self.score}"
                    destroy(p)
                    destroy(t)
                    if p in self.projectiles: self.projectiles.remove(p)
                    if t in self.targets: self.targets.remove(t)
                    break

        # Recycle rows
        new_rows = []
        for row in self.rows:
            if row:
                min_z = min([w.z for w in row])
                if min_z < self.plane.z + RECYCLER_Z:
                    all_z = [w.z for r in self.rows for w in r] if self.rows else [FORWARD_Z_START]
                    max_z = max(all_z) if all_z else FORWARD_Z_START
                    new_row = self.create_row(max_z + ROW_SPACING)
                    for w in row: destroy(w)
                    row = new_row
            new_rows.append(row)
        self.rows[:] = new_rows

        # Collision with walls
        for row in self.rows:
            for w in row:
                if self.plane.intersects(w).hit:
                    self.game_over = True
                    self.game_over_text.text = f"GAME OVER! Press {self.restart_key.upper()}"
                    return

    def shoot(self):
        proj = Entity(model='cube', scale=PROJECTILE_SIZE, color=color.yellow,
                      position=self.plane.world_position + Vec3(0,0,4), collider='box')
        self.projectiles.append(proj)

    def restart(self):
        self.score = 0
        self.game_over = False
        self.plane.position = (self.plane.x, PLANE_Y_FIXED, -10)
        self.plane.rotation = (0,0,0)
        self.reset_rows()
        self.score_text.text = f"Score: {self.score}"
        self.game_over_text.text = ""

# ---------------- PLAYERS ----------------
player1 = Player(color.azure, -3, 'a', 'd', 'w', 'r', 0.42, lane_x_positions_p1)
player2 = Player(color.orange, 3, 'left arrow', 'right arrow', 'up arrow', 't', -0.42, lane_x_positions_p2)

# Vertical divider line
Entity(model='quad', scale=(0.12, 40), color=color.white, position=(0, 0, 0), always_on_top=True)

# ---------------- INPUT ----------------
def input(key):
    if key == player1.key_shoot: player1.shoot()
    if key == player2.key_shoot: player2.shoot()
    if key == player1.restart_key and player1.game_over: player1.restart()
    if key == player2.restart_key and player2.game_over: player2.restart()

# ---------------- UPDATE ----------------
def update():
    player1.update()
    player2.update()

    # Camera focuses to keep both planes visible
    mid_x = (player1.plane.x + player2.plane.x) / 2
    mid_y = PLANE_Y_FIXED + 10
    mid_z = (player1.plane.z + player2.plane.z) / 2

    horizontal_distance = abs(player1.plane.x - player2.plane.x)
    cam_z = -50 - horizontal_distance
    camera.position = lerp(camera.position, Vec3(mid_x, mid_y, cam_z), time.dt * 3)
    camera.look_at(Vec3(mid_x, PLANE_Y_FIXED, mid_z + 60))

# ---------------- WINDOW ----------------
window.title = "3D Plane Runner Multiplayer - Fixed Camera"
window.color = color.black

app.run()
