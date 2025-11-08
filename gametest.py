import pygame
import sys
import random

pygame.init()
clock = pygame.time.Clock()
FPS = 20

# --- Окно ---
screen = pygame.display.set_mode((1200, 800))
pygame.display.set_caption("MAFIA 2D")

# --- Фон ---
bg = pygame.image.load("fon/fon1.png")
bg = pygame.transform.scale(bg, (1200, 800))
camera_x = 0

# --- game over ---
gameover = pygame.image.load("fon/gameover.png")
gameover = pygame.transform.scale(gameover, (1200, 800))

# --- Музыка ---
pygame.mixer.music.load("fon/fonmusic/fonmusic.mp3")
pygame.mixer.music.play(-1)

# --- Звуки ---
punch_sound = pygame.mixer.Sound("sounds/hit.mp3")
shoot_sound = pygame.mixer.Sound("sounds/shot.mp3")

# --- Пуля ---
bullet_img = pygame.image.load("gameplayer/bullets/bullet.png")
bullet_img = pygame.transform.scale(bullet_img, (25, 10))

# --- Кадры персонажа ---
gperson_idle = [pygame.image.load(f"gameplayer/gperson/idle/{i}.png") for i in range(7)]
gperson_walk = [pygame.image.load(f"gameplayer/gperson/walk/{i}.png") for i in range(8)]
gperson_run = [pygame.image.load(f"gameplayer/gperson/run/{i}.png") for i in range(8)]
gperson_atack = [pygame.image.load(f"gameplayer/gperson/atack/{i}.png") for i in range(5)]
gperson_shot = [pygame.image.load(f"gameplayer/gperson/shot/{i}.png") for i in range(8)]
gperson_jump = [pygame.image.load(f"gameplayer/gperson/jump/{i}.png") for i in range(8)]
gperson_recharge = [pygame.image.load(f"gameplayer/gperson/recharge/{i}.png") for i in range(6)]
gperson_hurt = [pygame.image.load(f"gameplayer/gperson/hurt/{i}.png") for i in range(4)]
gperson_dead = [pygame.image.load(f"gameplayer/gperson/dead/{i}.png") for i in range(5)]

animation_speed = 0.5

# --- Параметры игрока ---
gperson_x, gperson_y = 100, 590
gperson_speed = 3
gperson_jump_count = 10
gperson_is_jumping = False
gperson_is_walking = False
gperson_facing_right = True
current_animation = gperson_idle
frame_index = 0

# --- Здоровье игрока ---
player_health = 120
player_max_health = 120

# Урон персонажа
player_melee_damage = 25
player_bullet_damage = 40

# --- Стрельба/перезарядка ---
gperson_ammo = 7
max_ammo = 7
total_ammo = 21
gperson_is_reloading = False
reload_time = 60
gperson_reload_count = 0
gperson_fire = []

attack_mode = 1  # 1 - кулаки, 2 - пистолет

# --- Изображения дропа ---
health_img = pygame.image.load("items/medkit.png")
ammo_img = pygame.image.load("items/ammo.png")
drops = []

# --- Класс дропа с гравитацией ---
class Drop:
    def __init__(self, x, y, dtype):
        self.x = x
        self.y = y
        self.type = dtype  # "health" или "ammo"
        self.rect = pygame.Rect(x, y, 40, 40)
        self.image = health_img if dtype == "health" else ammo_img
        self.fall_speed = 0
        self.ground_y = 680 # координата "земли", на которой должен остановиться дроп

    def update(self):
        # Простейшая гравитация
        if self.y < self.ground_y:
            self.fall_speed += 1  # ускорение падения
            self.y += self.fall_speed
            if self.y > self.ground_y:
                self.y = self.ground_y
        self.rect.topleft = (self.x, self.y)

    def draw(self, surface, camera_x):
        surface.blit(self.image, (self.x - camera_x, self.y))

def spawn_drop(x, y):
    if random.random() < 0.24:  # шанс 30%
        dtype = random.choice(["health", "ammo"])
        drops.append(Drop(x, y, dtype))

# -----------------------------
# ------- ВОЛНЫ ----------------
# -----------------------------
wave_config = {
    1: {"hp_mul": 0.85, "dmg_mul": 0.7,  "goal": 10},
    2: {"hp_mul": 1.00, "dmg_mul": 1.0,  "goal": 14},
    3: {"hp_mul": 1.25, "dmg_mul": 1.3,  "goal": 18},
}
current_wave = 1
spawned_in_wave = 0
defeated_in_wave = 0

show_wave_banner = True
wave_banner_timer = FPS * 2

spawn_timer = 0
next_spawn_time = random.randint(5*FPS, 7*FPS)

# -----------------------------
# ------- БАНДИТЫ -------------
# -----------------------------
class Bandit:
    def __init__(self, btype, x, y, hp_mul=1.0, dmg_mul=1.0):
        self.type = btype
        self.x = x
        self.y = y
        self.facing_right = False
        self.speed = 2
        self.fire_list = []
        self.frame_index = 0
        self.attacking = False
        self.attack_cooldown = 0
        self.alive = True

        if btype == "2bandits":        
            base_hp = 40; base_dmg = 12
        elif btype == "3bandits":      
            base_hp = 35; base_dmg = 10
        else:                          
            base_hp = 30; base_dmg = 15

        self.max_health = int(base_hp * hp_mul)
        self.health = self.max_health
        self.damage = max(1, int(base_dmg * dmg_mul))

        self.idle = [pygame.image.load(f"bandits/{btype}/idle/{i}.png") for i in range(4)]
        self.walk = [pygame.image.load(f"bandits/{btype}/walk/{i}.png") for i in range(4)]
        self.attack = [pygame.image.load(f"bandits/{btype}/attack/{i}.png") for i in range(4)]
        self.hurt = [pygame.image.load(f"bandits/{btype}/hurt/{i}.png") for i in range(2)]
        self.current_animation = self.idle

    def take_damage(self, amount):
        global defeated_in_wave
        if not self.alive:
            return
        self.health -= amount
        if self.health <= 0:
            self.alive = False
            defeated_in_wave += 1
            spawn_drop(self.x, self.y)

    def update(self, player_x, player_y):
        if not self.alive:
            return
        self.facing_right = player_x > self.x
        dist_x = player_x - self.x
        dist_y = player_y - self.y

        if self.type in ["2bandits", "3bandits"]:
            if abs(dist_x) < 70 and abs(dist_y) < 60:
                self.attacking = True
                self.current_animation = self.attack
                if abs(dist_x) < 50:
                    global player_health
                    player_health -= self.damage
            else:
                self.attacking = False
                self.current_animation = self.walk
                self.x += self.speed if self.facing_right else -self.speed
        elif self.type == "4bandits":
            if abs(dist_x) < 280 and abs(dist_y) < 50:
                self.attacking = True
                self.current_animation = self.attack
                if self.attack_cooldown == 0:
                    fire = {"rect": pygame.Rect(self.x + 30, self.y + 25, 25, 10),
                            "speed": 15,
                            "image": bullet_img,
                            "direction": 1 if self.facing_right else -1}
                    self.fire_list.append(fire)
                    self.attack_cooldown = 50
            else:
                self.attacking = False
                self.current_animation = self.walk
                self.x += self.speed if self.facing_right else -self.speed

        if self.attack_cooldown > 0:
            self.attack_cooldown -= 1

        self.frame_index += 0.2
        if self.frame_index >= len(self.current_animation):
            self.frame_index = 0

    def draw(self, surface, camera_x):
        if not self.alive:
            return
        frame = self.current_animation[int(self.frame_index)]
        frame_to_draw = frame if not self.facing_right else pygame.transform.flip(frame, True, False)
        surface.blit(frame_to_draw, (self.x - camera_x, self.y))
        hp_w = 60
        hp_fill = max(0, hp_w * (self.health / self.max_health))
        pygame.draw.rect(surface, (255, 0, 0), (self.x - camera_x, self.y - 12, hp_w, 6))
        pygame.draw.rect(surface, (0, 255, 0), (self.x - camera_x, self.y - 12, hp_fill, 6))

# --- Начальный спавн ---
bandits = []
def spawn_initial_bandits():
    global bandits, spawned_in_wave
    bandits.clear()
    conf = wave_config[current_wave]
    for i in range(5):
        btype = random.choice(["2bandits","3bandits","4bandits"])
        x = random.randint(600, 1500)
        y = 575
        bandits.append(Bandit(btype, x, y, conf["hp_mul"], conf["dmg_mul"]))
    spawned_in_wave = 5

spawn_initial_bandits()

# -----------------------------
# ---------- ЭКРАН ПОБЕДЫ -----
# -----------------------------
def show_victory_screen():
    screen.fill((0,0,0))
    font = pygame.font.SysFont("Arial", 48)
    victory_text = font.render("ВЫ ПРОШЛИ ИГРУ!", True, (255, 255, 0))
    screen.blit(victory_text, (350, 400))
    font_small = pygame.font.SysFont("Arial", 24)
    screen.blit(font_small.render("Нажмите ENTER, чтобы начать заново", True, (255, 255, 255)), (350, 500))
    screen.blit(font_small.render("Нажмите ESC, чтобы выйти", True, (255, 255, 255)), (400, 530))
    pygame.display.flip()
    waiting_for_input = True
    while waiting_for_input:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_RETURN:
                    reset_game()
                    waiting_for_input = False
                elif event.key == pygame.K_ESCAPE:
                    pygame.quit(); sys.exit()
        clock.tick(FPS)

# -----------------------------
# ---------- RESET --------------
# -----------------------------
def reset_game():
    global player_health, gperson_x, gperson_y, camera_x
    global gperson_ammo, total_ammo, gperson_is_reloading, gperson_fire
    global current_wave, spawned_in_wave, defeated_in_wave
    global spawn_timer, next_spawn_time, show_wave_banner, wave_banner_timer
    global drops

    player_health = player_max_health
    gperson_x, gperson_y = 100, 590
    camera_x = 0
    gperson_ammo = max_ammo
    total_ammo = 21
    gperson_is_reloading = False
    gperson_fire.clear()
    current_wave = 1
    spawned_in_wave = 0
    defeated_in_wave = 0
    show_wave_banner = True
    wave_banner_timer = FPS * 2
    spawn_timer = 0
    next_spawn_time = random.randint(5*FPS,7*FPS)
    drops.clear()
    spawn_initial_bandits()
# -----------------------------
# ---------- ОСНОВНОЙ ЦИКЛ ----
# -----------------------------
running = True
while running:
    keys = pygame.key.get_pressed()
    
    # ---------------------------
    # --- Смерть игрока ----------
    # ---------------------------
    if player_health <= 0:
        for frame in gperson_dead:
            rel_x = -camera_x % bg.get_width()
            screen.blit(bg, (rel_x - bg.get_width(), 0))
            screen.blit(bg, (rel_x, 0))
            img = frame if gperson_facing_right else pygame.transform.flip(frame, True, False)
            screen.blit(img, (gperson_x - camera_x, gperson_y))
            pygame.display.flip()
            pygame.time.wait(200)

        screen.blit(gameover, (0, -120))
        font = pygame.font.SysFont("Arial", 24)
        screen.blit(font.render("ENTER - начать заново", True, (255,255,255)), (600,500))
        screen.blit(font.render("ESC - выйти", True, (255,255,255)), (600,530))
        pygame.display.flip()

        waiting = True
        while waiting:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit(); sys.exit()
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_RETURN:
                        reset_game(); waiting = False
                    elif event.key == pygame.K_ESCAPE:
                        pygame.quit(); sys.exit()
        continue

    # ---------------------------
    # --- Обработка событий -----
    # ---------------------------
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit(); sys.exit()
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_TAB:
                attack_mode = 2 if attack_mode==1 else 1
            elif event.key == pygame.K_SPACE and attack_mode==2 and not gperson_is_reloading and gperson_ammo>0:
                gperson_fire.append({"rect":pygame.Rect(gperson_x+40,gperson_y+30,25,10),
                                     "speed":20, "image":bullet_img,
                                     "direction":1 if gperson_facing_right else -1})
                gperson_ammo -= 1
                shoot_sound.play()
            elif event.key == pygame.K_LSHIFT:
                if not gperson_is_reloading and gperson_ammo<max_ammo and total_ammo>0:
                    gperson_is_reloading = True
                    gperson_reload_count = reload_time

    # ---------------------------
    # --- Движение игрока -------
    # ---------------------------
    gperson_is_walking = False
    speed = gperson_speed + (2 if keys[pygame.K_RSHIFT] else 0)
    if keys[pygame.K_RIGHT]:
        gperson_x += speed; gperson_facing_right=True; gperson_is_walking=True
        current_animation = gperson_run if keys[pygame.K_RSHIFT] else gperson_walk
    elif keys[pygame.K_LEFT]:
        gperson_x -= speed; gperson_facing_right=False; gperson_is_walking=True
        current_animation = gperson_run if keys[pygame.K_RSHIFT] else gperson_walk

    # Прыжок
    if not gperson_is_jumping and keys[pygame.K_UP]:
        gperson_is_jumping = True; gperson_jump_count=8
    if gperson_is_jumping:
        if gperson_jump_count>0: gperson_y -= (gperson_jump_count**2)*0.5
        else: gperson_y += ((-gperson_jump_count)**2)*0.5
        gperson_jump_count-=1
        if gperson_jump_count<-8: gperson_is_jumping=False; gperson_jump_count=8; gperson_y=590
        current_animation = gperson_jump

    # Перезарядка
    if gperson_is_reloading:
        current_animation = gperson_recharge
        gperson_reload_count-=1
        if gperson_reload_count<=0:
            ammo_needed = max_ammo - gperson_ammo
            ammo_to_reload = min(ammo_needed, total_ammo)
            gperson_ammo += ammo_to_reload
            total_ammo -= ammo_to_reload
            gperson_is_reloading = False

    # Атака игрока
    if keys[pygame.K_SPACE] and not gperson_is_jumping and not gperson_is_reloading:
        if attack_mode==1:
            current_animation = gperson_atack
            punch_sound.play()
            hit_rect = pygame.Rect(gperson_x+(40 if gperson_facing_right else -40), gperson_y, 50, 100)
            for bandit in bandits:
                if bandit.alive and hit_rect.colliderect(pygame.Rect(bandit.x,bandit.y,60,100)):
                    bandit.take_damage(player_melee_damage)
        elif attack_mode==2 and gperson_ammo>0:
            current_animation = gperson_shot

    if not gperson_is_walking and not gperson_is_jumping and not keys[pygame.K_SPACE] and not gperson_is_reloading:
        current_animation = gperson_idle

    # ---------------------------
    # --- Пули игрока -----------
    # ---------------------------
    for fire in gperson_fire[:]:
        fire["rect"].x += fire["speed"]*fire["direction"]
        for bandit in bandits:
            if bandit.alive and fire["rect"].colliderect(pygame.Rect(bandit.x,bandit.y,60,100)):
                bandit.take_damage(player_bullet_damage)
                gperson_fire.remove(fire)
                break
        if fire["rect"].x>camera_x+2000 or fire["rect"].x<camera_x-2000:
            gperson_fire.remove(fire)

    # ---------------------------
    # --- Спавн и волны ----------
    # ---------------------------
    conf = wave_config[current_wave]
    spawn_timer += 1
    if spawn_timer >= next_spawn_time and spawned_in_wave < conf["goal"]:
        spawn_timer = 0
        next_spawn_time = random.randint(5*FPS,7*FPS)
        spawn_count = min(random.randint(1,2), conf["goal"]-spawned_in_wave)
        for _ in range(spawn_count):
            btype=random.choice(["2bandits","3bandits","4bandits"])
            x=random.randint(camera_x+800,camera_x+1200)
            y=575
            bandits.append(Bandit(btype,x,y,conf["hp_mul"],conf["dmg_mul"]))
            spawned_in_wave += 1

    # ---------------------------
    # --- Обновление всех бандитов
    # ---------------------------
    for bandit in bandits:
        if bandit.alive:
            bandit.update(gperson_x, gperson_y)
            for fire in bandit.fire_list[:]:
                fire["rect"].x += fire["speed"]*fire["direction"]
                if pygame.Rect(gperson_x,gperson_y,50,110).colliderect(fire["rect"]):
                    player_health -= bandit.damage
                    bandit.fire_list.remove(fire)
                if fire["rect"].x>camera_x+2000 or fire["rect"].x<camera_x-2000:
                    bandit.fire_list.remove(fire)

    # ---------------------------
    # --- Обновление дропа -------
    # ---------------------------
    for drop in drops[:]:
        drop.update()  # <-- теперь дроп падает на землю
        player_rect = pygame.Rect(gperson_x, gperson_y, 50, 110)
        if player_rect.colliderect(drop.rect):
            if drop.type == "health":
                player_health = min(player_max_health, player_health + 40)
            elif drop.type == "ammo":
                total_ammo += 7
            drops.remove(drop)

    # ---------------------------
    # --- Переход волны / победа
    # ---------------------------
    if defeated_in_wave >= conf["goal"]:
        if current_wave<3:
            current_wave+=1
            spawned_in_wave=0
            defeated_in_wave=0
            show_wave_banner=True
            wave_banner_timer=FPS*2
            spawn_timer=0
            next_spawn_time = random.randint(5*FPS,7*FPS)
        else:
            show_victory_screen()
            continue

    # ---------------------------
    # --- Камера ----------------
    # ---------------------------
    if gperson_x>450:
        camera_x=gperson_x-450

    # ---------------------------
    # --- Отрисовка -------------
    # ---------------------------
    rel_x=-camera_x%bg.get_width()
    screen.blit(bg,(rel_x-bg.get_width(),0))
    screen.blit(bg,(rel_x,0))
    frame_index+=animation_speed
    if frame_index>=len(current_animation): frame_index=0
    frame=current_animation[int(frame_index)]
    frame_to_draw = frame if gperson_facing_right else pygame.transform.flip(frame,True,False)
    screen.blit(frame_to_draw,(gperson_x-camera_x,gperson_y))

    for fire in gperson_fire:
        img=fire["image"]
        if fire["direction"]==-1: img=pygame.transform.flip(img,True,False)
        screen.blit(img,(fire["rect"].x-camera_x,fire["rect"].y))

    for bandit in bandits:
        for fire in bandit.fire_list:
            img=fire["image"]
            if fire["direction"]==-1: img=pygame.transform.flip(img,True,False)
            screen.blit(img,(fire["rect"].x-camera_x,fire["rect"].y))

    for bandit in bandits:
        bandit.draw(screen,camera_x)

    for drop in drops:
        drop.draw(screen, camera_x)

    pygame.draw.rect(screen,(255,0,0),(20,60,200,20))
    pygame.draw.rect(screen,(0,255,0),(20,60,200*(player_health/player_max_health),20))
    font32=pygame.font.SysFont("Arial",32)
    ammo_text=font32.render(f"ПУЛИ: {gperson_ammo}/{max_ammo}   ВСЕГО: {total_ammo}",True,(255,255,255))
    screen.blit(ammo_text,(20,20))
    font24=pygame.font.SysFont("Arial",24)
    wave_text=font24.render(f"ВОЛНА: {current_wave} ({defeated_in_wave}/{conf['goal']})",True,(255,255,0))
    screen.blit(wave_text,(950,20))
    if show_wave_banner:
        banner_font=pygame.font.SysFont("Arial",48)
        banner=banner_font.render(f"WAVE {current_wave}",True,(255,215,0))
        screen.blit(banner,(520,120))
        wave_banner_timer-=1
        if wave_banner_timer<=0: show_wave_banner=False

    pygame.display.flip()
    clock.tick(FPS)