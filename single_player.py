from ursina import *
import random
from math import sin, cos, radians

# ---------------- CONFIG ----------------
ROW_COUNT         = 12
ROW_SPACING       = 10
LANE_X_MIN        = -8
LANE_X_MAX        = 8
LANE_X_STEP       = 1.0
GAP_WIDTH_LANES   = 4
WALL_HEIGHT_MIN   = 2.0
WALL_HEIGHT_MAX   = 8.0
WALL_THICKNESS_Z  = 1.2
WALL_THICKNESS_X  = LANE_X_STEP * 0.9
WALL_SPEED        = 12.0
PLANE_MAX_X       = 7.0
PLANE_Y_FIXED     = 0
RECYCLER_Z        = -20
FORWARD_Z_START   = 60
SCORE_PER_ROW     = 1
SCORE_PER_TARGET  = 5
GAP_MOVE_MAX      = 2

PROJECTILE_SPEED  = 25
PROJECTILE_SIZE   = 0.3
TARGET_SIZE       = 0.8
TARGET_COLOR      = color.red
TARGET_FIXED      = True

ENEMY_SPEED       = 6.0

PLANE_SPEED_SIDE_INITIAL = 12.0
PLANE_SPEED_SIDE = PLANE_SPEED_SIDE_INITIAL
PLANE_SPEED_INCREMENT = 15.0

# Water settings
WATER_Y = PLANE_Y_FIXED - 1.5
WATER_COLOR = color.rgb(0, 120, 255)
WATER_WIDTH = 30
WATER_LENGTH = ROW_COUNT * ROW_SPACING * 2

# ---------------- GLOBAL VARIABLES ----------------
app = Ursina()
rows, targets, projectiles, crash_particles, enemy_planes = [], [], [], [], []
lane_x_positions = [x for x in range(int(LANE_X_MIN), int(LANE_X_MAX)+1)]
last_gap_center = len(lane_x_positions)//2
score = 0
time_elapsed = 0
game_over = False
paused = False
cam_angle_x, cam_angle_y = 180, 25
cam_distance = 20
kcc_spawned = False

road, water = None, None
road_color = color.dark_gray
level = 1

selected_color = color.azure
plane = None  # Will be created after menu

# ---------------- PLANE ----------------
class PlaneModel(Entity):
    def __init__(self, color=color.white, position=(0,0,0), scale=1, rotation=(0,180,0), **kwargs):
        safe_kwargs = {k: v for k, v in kwargs.items() if k not in ("color", "position", "scale", "rotation")}
        super().__init__(
            model='./assets/plane.obj',
            texture=None,
            color=color,
            position=position,
            scale=scale,
            rotation=rotation,
            collider='box',
            **safe_kwargs
        )

# ---------------- ENEMY PLANE ----------------
class EnemyPlane(Entity):
    SAFE_DISTANCE_X = 2.5

    def __init__(self, **kwargs):
        super().__init__(
            model='./assets/plane.obj',
            color=color.red,
            scale=2,
            collider='box',  # collider enlarged for proper hits
            **kwargs
        )
        self.z = FORWARD_Z_START + 50
        self.y = PLANE_Y_FIXED + 1
        while True:
            self.x = random.uniform(LANE_X_MIN, LANE_X_MAX)
            if plane and abs(self.x - plane.x) >= self.SAFE_DISTANCE_X:
                break

    def update(self):
        if not plane:
            return
        direction = Vec3(plane.x - self.x, 0, plane.z - self.z)
        if abs(self.x - plane.x) >= self.SAFE_DISTANCE_X and direction.length() > 0.5:
            self.position += direction.normalized() * ENEMY_SPEED * time.dt

# ---------------- CAMERA ----------------
camera.parent = None
camera.fov = 70

# ---------------- UI ----------------
score_text = Text("", position=(-0.86,0.44), scale=2)
timer_text = Text("", position=(0.4,0.44), scale=2)
info_text = Text("", position=(0,-0.48), origin=(0,0), scale=1.1, color=color.light_gray)
game_over_text = Text("", position=(0, -0.2), origin=(0,0), scale=3, color=color.red)
level_text = Text("", position=(0.7,0.44), scale=2)

# ---------------- HELPERS ----------------
def clamp(v,a,b): return max(a,min(b,v))

def frange(start, stop, step):
    x = start
    while x <= stop + 1e-6:
        yield round(x,4)
        x += step

lane_x_positions = [x for x in frange(LANE_X_MIN, LANE_X_MAX, LANE_X_STEP)]

# ---------------- WALLS ----------------
building_textures = ['./assets/building.jpg', './assets/building2.jpg']

def make_wall_column(x, height, z, is_special=False):
    global kcc_spawned
    if is_special and not kcc_spawned:
        wall = Entity(
            model='./assets/models_compressed/kcc_1.bam',
            scale=(1.5, 8, 1.5),
            position=(x, 4, z),
            collider='box'
        )
        kcc_spawned = True
    else:
        y = PLANE_Y_FIXED + height/2
        texture_choice = random.choice(building_textures)
        wall = Entity(
            model='cube',
            texture=texture_choice,
            scale=(WALL_THICKNESS_X, height, WALL_THICKNESS_Z),
            position=(x, y, z),
            collider='box'
        )
        wall.texture_scale = (1, height)
    return wall

def create_row(z_offset):
    global last_gap_center, kcc_spawned
    move = random.randint(-GAP_MOVE_MAX,GAP_MOVE_MAX)
    new_gap_center = clamp(last_gap_center + move, GAP_WIDTH_LANES//2, len(lane_x_positions)-1 - GAP_WIDTH_LANES//2)
    skip_indices = set()
    half = GAP_WIDTH_LANES//2
    for i in range(new_gap_center-half, new_gap_center+half+(GAP_WIDTH_LANES%2)):
        if 0<=i<len(lane_x_positions):
            skip_indices.add(i)
    last_gap_center = new_gap_center

    row=[]
    for i,x in enumerate(lane_x_positions):
        if i in skip_indices:
            continue
        if i == len(lane_x_positions)//2 and not kcc_spawned and z_offset==FORWARD_Z_START:
            wall = make_wall_column(x, height=0, z=z_offset, is_special=True)
        else:
            height=random.uniform(WALL_HEIGHT_MIN,WALL_HEIGHT_MAX)
            wall = make_wall_column(x, height, z_offset)
        row.append(wall)

    if TARGET_FIXED:
        gap_center_x = lane_x_positions[new_gap_center]
        target = Entity(model='sphere', scale=TARGET_SIZE, color=TARGET_COLOR,
                        position=(gap_center_x,PLANE_Y_FIXED + 1,z_offset), collider='box')
        targets.append(target)
    return row

def reset_rows():
    global rows, last_gap_center, targets, kcc_spawned
    kcc_spawned = False
    for row in rows:
        for c in row:
            destroy(c)
    for t in targets:
        destroy(t)
    rows=[]
    targets=[]
    last_gap_center = len(lane_x_positions)//2
    for i in range(ROW_COUNT):
        z=FORWARD_Z_START+i*ROW_SPACING
        rows.append(create_row(z))

def create_road():
    global road
    road_width = (LANE_X_MAX - LANE_X_MIN + WALL_THICKNESS_X)*1.5
    road_length = ROW_COUNT * ROW_SPACING * 3
    if road:
        destroy(road)
    road = Entity(
        model='cube',
        color=color.dark_gray,
        scale=(road_width, 0.5, road_length),
        position=(0, WATER_Y + 0.3, FORWARD_Z_START + road_length/2)
    )

def create_water(z_start, length=WATER_LENGTH):
    return Entity(
        model='cube',
        color=WATER_COLOR,
        scale=(WATER_WIDTH, 1.0, length),
        position=(0, WATER_Y, z_start + length/2),
        alpha=0.6
    )

# ---------------- GAME LOGIC ----------------
def restart_game():
    global score,time_elapsed,game_over, paused, plane, crash_particles, enemy_planes, level, PLANE_SPEED_SIDE, water
    score=0
    time_elapsed=0
    game_over=False
    paused=False
    crash_particles.clear()
    plane.position=(0,PLANE_Y_FIXED+1,-10)
    plane.rotation=(0,0,0)
    PLANE_SPEED_SIDE = PLANE_SPEED_SIDE_INITIAL
    reset_rows()
    score_text.text=f"Score: {score}"
    timer_text.text="Time: 0"
    game_over_text.text=""
    level = 1
    level_text.text = f"Level: {level}"
    for ep in enemy_planes:
        destroy(ep)
    enemy_planes.clear()
    for i in range(level):
        enemy_planes.append(EnemyPlane())
    if water:
        destroy(water)
    water = create_water(FORWARD_Z_START, ROW_COUNT*ROW_SPACING*2)
    create_road()

def shoot():
    proj = Entity(
        model='cube',
        scale=PROJECTILE_SIZE,
        color=color.yellow,
        position=plane.world_position + Vec3(0,1,2),  # shoot from nose
        collider='box'
    )
    projectiles.append(proj)

# ---------------- MENU ----------------
menu_entities = []

def show_menu():
    global preview_plane
    preview_plane = PlaneModel(color=selected_color, position=(0,1,2), scale=2)
    menu_entities.append(preview_plane)

    btn_preview = Button(text="Preview Plane", scale=(0.25,0.07), position=(0, -0.15))
    btn_preview.on_click = lambda: preview_plane.animate_rotation_y(preview_plane.rotation_y+360, duration=1)
    menu_entities.append(btn_preview)

    btn_color = Button(text="Change Color", scale=(0.25,0.07), position=(0, -0.25))
    def change_color():
        global selected_color
        selected_color = color.rgb(random.randint(50,255), random.randint(50,255), random.randint(50,255))
        preview_plane.color = selected_color
    btn_color.on_click = change_color
    menu_entities.append(btn_color)

    btn_start = Button(text="Start Playing", scale=(0.25,0.07), position=(0, -0.35))
    def start_game():
        global plane
        for e in menu_entities: destroy(e)
        plane = PlaneModel(position=(0,PLANE_Y_FIXED+1,-10), color=selected_color)
        restart_game()
        setup_ui()
    btn_start.on_click = start_game
    menu_entities.append(btn_start)

def setup_ui():
    score_text.text = f"Score: {score}"
    timer_text.text = "Time: 0"
    info_text.text = "A/D: Move  |  Up: Speed Up  |  Space: Shoot  |  R: Restart  |  P: Pause"
    level_text.text = f"Level: {level}"

# ---------------- UPDATE ----------------
def update():
    global score, time_elapsed, game_over, paused, rows, targets, projectiles, enemy_planes, level, PLANE_SPEED_SIDE
    global cam_angle_x, cam_angle_y

    if not plane:  # in menu
        return
    if game_over:
        if held_keys['r']:
            restart_game()
        return
    if paused:
        return

    dt = time.dt
    time_elapsed += dt
    timer_text.text = f"Time: {int(time_elapsed)}"

    left = held_keys['a'] or held_keys['left arrow']
    right = held_keys['d'] or held_keys['right arrow']

    if held_keys['up arrow']:
        PLANE_SPEED_SIDE += PLANE_SPEED_INCREMENT * dt
    else:
        PLANE_SPEED_SIDE = PLANE_SPEED_SIDE_INITIAL
    PLANE_SPEED_SIDE = clamp(PLANE_SPEED_SIDE, PLANE_SPEED_SIDE_INITIAL, 30)

    if left:
        plane.x -= PLANE_SPEED_SIDE * dt
    if right:
        plane.x += PLANE_SPEED_SIDE * dt
    plane.x = clamp(plane.x, -PLANE_MAX_X, PLANE_MAX_X)
    plane.y = PLANE_Y_FIXED+1
    plane.rotation = lerp(plane.rotation, Vec3(0,0,-18*(plane.x/PLANE_MAX_X)), dt*6)

    # Move rows
    for row in rows:
        for wall in row:
            wall.z -= WALL_SPEED*dt

    # Move projectiles
    for p in projectiles:
        p.z += PROJECTILE_SPEED*dt

    # Check projectile hits
    for p in projectiles[:]:
        for ep in enemy_planes[:]:
            if p.intersects(ep).hit:
                score += SCORE_PER_TARGET
                score_text.text=f"Score: {score}"
                destroy(p)
                destroy(ep)
                projectiles.remove(p)
                enemy_planes.remove(ep)
                break

    # Handle rows recycling
    new_rows=[]
    for row in rows:
        if row:
            min_z = min([wall.z for wall in row])
            if min_z < plane.z + RECYCLER_Z:
                score += SCORE_PER_ROW
                score_text.text=f"Score: {score}"
                max_z = max([wall.z for r in rows for wall in r]) if rows else FORWARD_Z_START
                new_row = create_row(max_z + ROW_SPACING)
                for wall in row:
                    destroy(wall)
                row = new_row
        new_rows.append(row)
    rows[:] = new_rows

    # Remove far projectiles
    for p in projectiles[:]:
        if p.z > FORWARD_Z_START + 50:
            destroy(p)
            projectiles.remove(p)

    # Collision check
    for row in rows:
        for wall in row:
            if plane.intersects(wall).hit:
                if not game_over:
                    create_crash_particles(plane.position)
                game_over = True
                game_over_text.text = "GAME OVER! Press R to Restart"
                return

    for ep in enemy_planes:
        ep.update()

    if water:
        water.y = WATER_Y + 0.2 * sin(time_elapsed * 2)

    # ---- CAMERA ROTATION USING MOUSE ----
    if held_keys['right mouse']:
        mouse.locked = True
        cam_angle_x -= mouse.velocity[0] * 100 * dt
        cam_angle_y += mouse.velocity[1] * 100 * dt
        cam_angle_y = clamp(cam_angle_y, -80, 80)
    else:
        mouse.locked = False

    # Set camera position
    x = plane.x + cam_distance * cos(radians(cam_angle_y)) * sin(radians(cam_angle_x))
    y = plane.y + cam_distance * sin(radians(cam_angle_y)) + 2
    z = plane.z + cam_distance * cos(radians(cam_angle_y)) * cos(radians(cam_angle_x))
    camera.position = (x, y, z)
    camera.look_at(plane)

# ---------------- INPUT ----------------
def input(key):
    global paused
    if not plane: return
    if key=='p':
        paused = not paused
        game_over_text.text="PAUSED" if paused else ""
    if key=='r' and game_over:
        restart_game()
    if key=='space':
        shoot()

def create_crash_particles(position):
    for _ in range(5):
        e = Entity(model='sphere', scale=0.2, color=color.orange, position=position)
        e.animate_position(position+Vec3(random.uniform(-1,1),random.uniform(-1,1),random.uniform(-1,1)), duration=0.5)
        destroy(e, delay=0.5)
        crash_particles.append(e)

# ---------------- START ----------------
window.title = "3D Plane Runner with Menu"
window.color = color.black
show_menu()
app.run()
