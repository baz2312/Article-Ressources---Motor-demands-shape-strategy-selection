import pygame
import sys
import random
import os
import csv 
import tkinter as tk
from tkinter import simpledialog

# Initialize Pygame
pygame.init()

# Window dimensions
WIDTH, HEIGHT = 1200, 580
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Platform Jumper")

# Colors
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
BLUE = (0, 0, 255)

# Player variables
player_size = 20
player_x = 100
player_y = HEIGHT - 70  # Start on the platform line
player_vel_y = 0
player_vel_x = 0.5  # Increase player speed to improve pacing
gravity = 0.5
is_jumping = False

was_in_air = False  # Tracks if the player was previously in the air
success_counter_a = 0  # Tracks successful "a" landings
success_counter_p = 0  # Tracks successful "p" landings

# Global counters for A and P key presses
global_a_presses = 0
global_p_presses = 0

global_time = 0 

global_policy_switch_counter = 0  # Tracks global switches between "a" and "p"

# Global variables for distances
distance_to_edge = 0  # Distance to the edge of the platform during the jump
jump_start_x = 0  # Player's x-position at the start of the jump
jump_distance = 0  # Distance covered during the jump

# Base jump power
jump_power = 10  # Base jump power for "a" and initial value for "p"

# Platform variables
platform_height = 20
platforms = []  # List of platforms (x, width)
platform_speed = player_vel_x * 8 # Match platform speed to player velocity

random_enabled_a = True  # Random enabled for "a" by default
random_enabled_p = True  # Random enabled for "p" by default
paused = False  # Tracks whether the game is paused

paused_time_accumulator = 0  # Total time spent paused
pause_start_time = None  # Time when the game was 
global_start_time = None  # Global start time for the entire session
global_elapsed_time = 0   # Global elapsed time since the start

# Use tkinter to get input from the user
def get_csv_name():
    root = tk.Tk()
    root.withdraw()  # Hide the main tkinter window
    csv_name = simpledialog.askstring("Input", "Numéro du Participant:")
    root.destroy()
    return csv_name if csv_name else "default"

# Get the CSV name from the user
csv_name = get_csv_name()

# Define the export directory
export_directory = r"C:\Users\basil\Documents\Fac\These\Expé Psycho\Expé 3 (gauche)"

# Ensure the directory exists
if not os.path.exists(export_directory):
    os.makedirs(export_directory)

# Define the full path for the CSV file
csv_file = os.path.join(export_directory, f"jump_log_{csv_name}.csv")

log_exists = os.path.isfile(csv_file)
with open(csv_file, mode="a", newline="") as file:
    writer = csv.writer(file, delimiter=';')  # Use semicolon as the delimiter
    if not log_exists:
        writer.writerow([
            "Touch Pressed", "Jump Value", "Score", "Success A", "Success P",
            "Jump Difference", "Result", "Time", "Total Presses", "Policy Switches",
            "Global Policy Switches", "Distance to Edge", "Distance to Next Platform"
        ])


# Variable to keep track of last jump log
last_log_position = None

def log_jump(
    touch, jump_value, score, success_a, success_p, jump_diff, result, time, 
    total_presses, policy_switches, global_policy_switch, distance_to_edge, 
    distance_to_next_platform_start
):
    """Log the jump data to a CSV file."""
    global last_log_position

    # Prepare the row data
    row = [
        touch, jump_value, score, success_a, success_p, jump_diff, result, time,
        total_presses, policy_switches, global_policy_switch, distance_to_edge,
        distance_to_next_platform_start
    ]

    with open(csv_file, mode="r+", newline="") as file:
        writer = csv.writer(file, delimiter=';')  # Use semicolon as the delimiter
        file.seek(0, os.SEEK_END)  # Go to the end of the file

        if result == "Echec" and last_log_position is not None:
            # Update the last row with "Echec" status
            file.seek(last_log_position)
            lines = file.readlines()
            if lines:  # Ensure there are lines to update
                file.seek(last_log_position)
                updated_line = row  # Replace the entire row with updated values
                file.truncate()  # Remove any content after this line
                writer.writerow(updated_line)  # Write the updated line
        else:
            # Write a new line and store the position
            last_log_position = file.tell()
            writer.writerow(row)

def draw_intro_screen():
    """Display an intro screen with a custom message."""
    font = pygame.font.Font(None, 26)  # Set font size to 20

    while True:
        screen.fill(WHITE)
        
        # Split the message into multiple lines
        messages = [
            "L'objectif de cette expérience est de faire avancer un carré de plateforme en plateforme afin de marquer un maximum", 
            "de points. Votre objectif sera d'atteindre 3000 points au cours d'un laps de temps limité (10min). Durant ce laps de", 
            "temps, vous aurez un nombre d'essai illimité pour atteindre cet objectif. Si vous y parvenez, vous obtiendrez une",
            "récompense. Pour déplacer le carré, vous devez le faire sauter en appuyant sur le clavier situé sur votre gauche. ", 
            "Pour le faire sauter, vous devez utliser votre main droite exclusivement (si vous êtes droitier). Notez que la force ou", 
            "la durée avec laquelle vous appuyez sur les touches n'influence pas la hauteur du saut. Il est donc inutile d'appuyer", 
            "trop fort pour éviter d'endommager le clavier ! Il vous est aussi demandé de ne pas déplacer le calvier relié à",
            "l'ordinateur, ou bien de déplacer la chaise.",
            "Enfin, les sauts fonctionnent mieux en appuyant au centre des touches avec plusieurs doigts !",
            " "
        ]
        
        # Render the message
        y_offset = HEIGHT // 2 - len(messages) * 40 // 2
        for i, line in enumerate(messages):
            message = font.render(line, True, BLACK)
            screen.blit(message, (WIDTH // 2 - message.get_width() // 2, y_offset + i * 40))

        # Instruction text
        instruction = font.render("Appuyez deux fois sur ESPACE pour commencer", True, BLACK)
        screen.blit(instruction, (WIDTH // 2 - instruction.get_width() // 2, HEIGHT - 80))

        pygame.display.flip()
        
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE:
                pygame.event.clear()  # Clear the event queue to prevent residual spacebar presses
                return pygame.time.get_ticks()  # Return the start time

def draw_victory_screen():
    """Display a victory screen when the player reaches 3000 points."""
    while True:
        screen.fill(WHITE)
        victory_message = font.render("FÉLICITATIONS !", True, BLACK)
        victory_details = font.render("Vous avez atteint 3000 points !", True, BLACK)
        exit_message = font.render("Appuyez sur n'importe quelle touche pour quitter", True, BLACK)
        
        screen.blit(victory_message, (WIDTH // 2 - victory_message.get_width() // 2, HEIGHT // 2 - 60))
        screen.blit(victory_details, (WIDTH // 2 - victory_details.get_width() // 2, HEIGHT // 2 - 20))
        screen.blit(exit_message, (WIDTH // 2 - exit_message.get_width() // 2, HEIGHT // 2 + 40))

        pygame.display.flip()

        # Check for any key or mouse click
        for event in pygame.event.get():
            if event.type in [pygame.QUIT, pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN]:
                pygame.quit()
                sys.exit()

def draw_buttons(random_enabled_a, random_enabled_p):
    # Button dimensions and positions
    button_width = 150
    button_height = 50
    padding = 30  # Space between buttons

    # Calculate button positions (top-center)
    a_rect = pygame.Rect(WIDTH // 1.7 - button_width - padding // 2, 50, button_width, button_height)
    p_rect = pygame.Rect(WIDTH // 1.7 + padding // 2, 50, button_width, button_height)

    # Shadow effect
    shadow_offset = 5

    # Draw "a" button with shadow
    pygame.draw.rect(screen, (100, 100, 100), a_rect.move(shadow_offset, shadow_offset), border_radius=10)  # Shadow
    pygame.draw.rect(screen, (255, 0, 0), a_rect, border_radius=10)  # Button
    a_text = font.render("Random A", True, (255, 255, 255))
    screen.blit(a_text, (a_rect.centerx - a_text.get_width() // 2, a_rect.centery - a_text.get_height() // 2))

    # Feedback for "a"
    a_feedback = font.render("Enabled" if random_enabled_a else "Disabled", True, (0, 200, 0) if random_enabled_a else (200, 0, 0))
    screen.blit(a_feedback, (a_rect.centerx - a_feedback.get_width() // 2, a_rect.bottom + 10))

    # Draw "p" button with shadow
    pygame.draw.rect(screen, (100, 100, 100), p_rect.move(shadow_offset, shadow_offset), border_radius=10)  # Shadow
    pygame.draw.rect(screen, (255, 0, 0), p_rect, border_radius=10)  # Button
    p_text = font.render("Random P", True, (255, 255, 255))
    screen.blit(p_text, (p_rect.centerx - p_text.get_width() // 2, p_rect.centery - p_text.get_height() // 2))

    # Feedback for "p"
    p_feedback = font.render("Enabled" if random_enabled_p else "Disabled", True, (0, 200, 0) if random_enabled_p else (200, 0, 0))
    screen.blit(p_feedback, (p_rect.centerx - p_feedback.get_width() // 2, p_rect.bottom + 10))

    return a_rect, p_rect

# Clock for frame rate
clock = pygame.time.Clock()
fps = 60

# Font for text
font = pygame.font.SysFont(None, 40)

def generate_platforms():
    global platforms
    platforms = []
    x = 0

    # Add a long starting platform
    long_starting_platform = 500  # Width of the starting platform
    platforms.append((x, long_starting_platform))
    x += long_starting_platform

    # Generate enough platforms to fill the screen
    while x < WIDTH * 2:  # Generate platforms for two screen lengths initially
        # 1/50 chance of having a gap exactly equal to jump_width
        if random.random() < 1/ 90000000000:
            gap = int(150)
        else:
            gap = random.randint(70, 75)  # Normal gap generation

        platform_width = random.randint(150, 200)  # Set minimum width to 150
        platforms.append((x + gap, platform_width))
        x += gap + platform_width

def is_on_platform():
    """Check if the square is onF a platform."""
    for x, w in platforms:
        if x <= player_x <= x + w and HEIGHT - platform_height - player_size <= player_y <= HEIGHT - platform_height:
            return True
    return False

def compute_distance_to_next_platform(player_x):
    """Calcule la distance entre le joueur et la prochaine plateforme à droite."""
    for x, w in platforms:
        if x > player_x:
            return x - player_x
    return 0  # Si aucune plateforme à droite

def landed_successfully():
    """Check if the player's bottom is touching a platform after jumping."""
    for x, w in platforms:
        if x <= player_x <= x + w:  # Player's x-position overlaps platform
            if HEIGHT - platform_height - player_size <= player_y <= HEIGHT - platform_height:
                return True  # Successful landing on platform
    return False

def time_expired_screen():
    """Display a game over screen when 10 minutes have passed."""
    while True:
        screen.fill(WHITE)
        game_over_text = font.render("Expérience terminée, vous pouvez sortir pour retrouver l'expérimentateur", True, BLACK)
        exit_message = font.render("Appuyez sur n'importe quelle touche pour quitter", True, BLACK)
        
        screen.blit(game_over_text, (WIDTH // 2 - game_over_text.get_width() // 2, HEIGHT // 2 - 20))
        screen.blit(exit_message, (WIDTH // 2 - exit_message.get_width() // 2, HEIGHT // 2 + 40))

        pygame.display.flip()

        # Check for any key or mouse click
        for event in pygame.event.get():
            if event.type in [pygame.QUIT, pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN]:
                pygame.quit()
                sys.exit()

# Initialize variables
distance_traveled = 0  # Tracks total horizontal distance traveled

def main():
    global player_x, player_y, player_vel_y, is_jumping, platforms
    global success_counter_a, success_counter_p, paused, global_time, global_start_time, global_policy_switch_counter

    if global_start_time is None:
        global_start_time = draw_intro_screen()  # Start time after intro screen

    # Show the intro screen only on the first launch
    if not hasattr(main, "intro_shown"):
        draw_intro_screen()
        main.intro_shown = True

    while True:  # Main game loop to allow restarting
        # Reset variables for a new game
        success_counter_a = 0
        success_counter_p = 0
        last_key_pressed = None
        random_enabled_a = True
        random_enabled_p = True
        generate_platforms()
        player_x = 100
        player_y = HEIGHT - 70
        player_vel_y = 0
        is_jumping = False
        was_in_air = False  # Tracks if the player was previously in the air
        has_jumped = False  # Tracks if the player has jumped after landing on a platform
        paused_time_accumulator = 0
        pause_start_time = None
        frozen_score = 0
        start_time = pygame.time.get_ticks()
        paused = False
        running = True
        last_jump_value = 0  # Stores the last calculated jump value
        total_a_presses = 0
        total_p_presses = 0
        policy_switch_counter = 0
        # Global variables for distances

        jump_start_frame = None
        jump_end_frame = None
        distance_to_edge = 0
        distance_to_next_platform_start = None

        while running:  # Game loop for the current game session
            screen.fill(WHITE)

            # Handle events
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()

                # Handle key events
                if event.type == pygame.KEYDOWN:

                    jump_value = 0  # Default jump value
                    if event.key == pygame.K_SPACE:
                        if paused:
                            paused_time_accumulator += pygame.time.get_ticks() - pause_start_time
                        else:
                            pause_start_time = pygame.time.get_ticks()
                        paused = not paused

                    if event.key == pygame.K_q:
                        random_enabled_a = not random_enabled_a
                    if event.key == pygame.K_m:
                        random_enabled_p = not random_enabled_p

                    if not paused and event.key in [pygame.K_a, pygame.K_p] and is_on_platform():
                        jump_start_frame = pygame.time.get_ticks()  # Start tracking air time

                        # Calculate the distance to the right edge of the current platform
                        for x, w in platforms:
                            if x <= player_x <= x + w:
                                distance_to_edge = x + w - player_x  # Distance to the right edge
                                break

                        # Calculate the distance to the start of the next platform
                        distance_to_next_platform_start = None  # Default value if no next platform exists
                        for i in range(len(platforms) - 1):
                            if platforms[i][0] <= player_x <= platforms[i][0] + platforms[i][1]:  # Current platform
                                next_platform_x = platforms[i + 1][0]  # Start of the next platform
                                distance_to_next_platform_start = next_platform_x - player_x
                                break

                    if event.key == pygame.K_a:
                        global global_a_presses  # Déclarez ici les variables globales
                        if is_on_platform():
                            jump_value = (
                                -random.randint(int(jump_power - success_counter_a / 1), int(jump_power + success_counter_a / 1)) # up Facteur = Up incertitude 
                                if random_enabled_a
                                else -jump_power
                            )
                            jump_diff = abs(jump_value) - abs(jump_power)
                            player_vel_y = jump_value
                            last_jump_value = jump_value
                            has_jumped = True  # Player jumped
                            if last_key_pressed == "p":  # Detect switch from "p" to "a"
                                policy_switch_counter += 1
                                global_policy_switch_counter += 1  # Increment global counter
                            last_key_pressed = "a"
                            total_a_presses += 1
                            global_a_presses += 1  # Increment global counter for A presses

                    elif event.key == pygame.K_p:
                        global global_p_presses  # Déclarez ici les variables globales
                        if is_on_platform():
                            jump_value = (
                                -random.randint(int(jump_power - success_counter_p / 1), int(jump_power + success_counter_p / 1))
                                if random_enabled_p
                                else -jump_power
                            )
                            jump_diff = abs(jump_value) - abs(jump_power)
                            player_vel_y = jump_value
                            last_jump_value = jump_value
                            has_jumped = True  # Player jumped
                            if last_key_pressed == "a":  # Detect switch from "a" to "p"
                                policy_switch_counter += 1
                                global_policy_switch_counter += 1  # Increment global counter
                            last_key_pressed = "p"
                            total_p_presses += 1
                            global_p_presses += 1  # Increment global counter for P presses

                                        # Before calling log_jump
                    if distance_to_next_platform_start is None:
                        distance_to_next_platform_start = 0  # Or another default value

                    # Log the data after every jump
                    result = "Reussite" if landed_successfully() else "Echec"
                    log_jump(
                        last_key_pressed,              # Last key pressed
                        jump_value,                    # Jump value
                        int(elapsed_time * 100),       # Current score
                        success_counter_a,             # Success count for "a"
                        success_counter_p,             # Success count for "p"
                        abs(jump_value) - jump_power,  # Jump difference
                        result,                        # Result (success or failure)
                        global_time,                   # Global time
                        global_a_presses + global_p_presses,  # Total key presses
                        policy_switch_counter,
                        global_policy_switch_counter,
                        distance_to_edge,              # Distance to the right edge of the current platform
                        distance_to_next_platform_start  # Distance to the start of the next platform
                    )

                    # Reset the game
                    if event.key == pygame.K_c:
                        running = False

                # Handle button clicks
                if event.type == pygame.MOUSEBUTTONDOWN:
                    mouse_x, mouse_y = event.pos
                    a_rect, p_rect = draw_buttons(random_enabled_a, random_enabled_p)
                    if a_rect.collidepoint(mouse_x, mouse_y):
                        random_enabled_a = not random_enabled_a
                    if p_rect.collidepoint(mouse_x, mouse_y):
                        random_enabled_p = not random_enabled_p

                        # Skip updates if paused
            if paused:
                pause_text = font.render("PAUSED", True, (200, 0, 0))
                screen.blit(pause_text, (WIDTH // 2 - pause_text.get_width() // 2, HEIGHT // 2))

            else:
                # Apply gravity
                player_vel_y += gravity
                player_y += player_vel_y

                if is_on_platform():
                    # Adjust player's position to the platform
                    player_y = HEIGHT - platform_height - player_size
                    is_jumping = False
                    player_vel_y = 0

                    if was_in_air:  # End of a jump
                        jump_end_frame = pygame.time.get_ticks()

                        # Update success counters based on the last key pressed
                        if last_key_pressed == "a":
                            success_counter_a += 1
                            success_counter_p = max(0, success_counter_p - 1)
                        elif last_key_pressed == "p":
                            success_counter_p += 1
                            success_counter_a = max(0, success_counter_a - 1)

                        # Reset for the next jump
                        jump_start_frame = None
                        jump_end_frame = None
                        was_in_air = False  # Reset the air state

                else:
                    if not was_in_air:  # Start of a jump
                        jump_start_frame = pygame.time.get_ticks()
                        was_in_air = True

                # Keep player fixed on the left
                player_x = 100

                # Move platforms to the left
                platforms = [(x - platform_speed, w) for x, w in platforms]

                # Remove platforms that have moved out of the screen
                if platforms and platforms[0][0] + platforms[0][1] < 0:
                    platforms.pop(0)

                # Generate new platforms if necessary
                while len(platforms) < 10:
                    gap = random.randint(70, 75)
                    platform_width = random.randint(150, 200)
                    platforms.append((platforms[-1][0] + platforms[-1][1] + gap, platform_width))

                if player_y > HEIGHT:  # Falling below the screen (Game Over)
                    distance_to_next_platform_start = compute_distance_to_next_platform(player_x)

                    if not has_jumped:  # If the player didn't jump after landing
                        log_jump(
                            last_key_pressed,
                            0,
                            int(elapsed_time * 100),
                            success_counter_a,
                            success_counter_p,
                            0,
                            "Tombe sans sauter",
                            global_time,
                            global_a_presses + global_p_presses,
                            policy_switch_counter,
                            global_policy_switch_counter,
                            0,
                            distance_to_next_platform_start
                        )
                    else:  # If the player jumped but still fell
                        jump_diff = abs(player_vel_y) - jump_power
                        log_jump(
                            last_key_pressed,
                            player_vel_y,
                            int(elapsed_time * 100),
                            success_counter_a,
                            success_counter_p,
                            jump_diff,
                            "Echec",
                            global_time,
                            global_a_presses + global_p_presses,
                            policy_switch_counter,
                            global_policy_switch_counter,
                            distance_to_edge,
                            distance_to_next_platform_start
                        )

                    game_over_screen((pygame.time.get_ticks() - start_time) / 1000)

            global_time = (pygame.time.get_ticks() - global_start_time - paused_time_accumulator) / 1000

            elapsed_time = (pygame.time.get_ticks() - start_time - paused_time_accumulator) / 1000
            score_to_display = frozen_score if paused else elapsed_time * 100

            # Check for victory condition
            if score_to_display >= 3000:
                log_jump(
                    last_key_pressed if last_key_pressed else "None", 
                    jump_value, 
                    3000,
                    success_counter_a, 
                    success_counter_p, 
                    jump_diff, 
                    "Reussite", 
                    global_time, 
                    global_a_presses + global_p_presses, 
                    policy_switch_counter, 
                    global_policy_switch_counter,
                    0, 
                    0
                )
                draw_victory_screen()
                return  # Exit the game loop

            # Check for time expiration
            global_elapsed_time = (pygame.time.get_ticks() - global_start_time - paused_time_accumulator) / 1000
            if global_elapsed_time >= 600:  # 10 minutes
                log_jump(
                    last_key_pressed,
                    jump_value,
                    int(elapsed_time * 100),
                    success_counter_a,
                    success_counter_p,
                    0,
                    "Echec",
                    global_time,
                    global_a_presses + global_p_presses,
                    policy_switch_counter,
                    global_policy_switch_counter,
                    0,
                    0,
                )
                time_expired_screen()
                return

            for x, w in platforms:
                pygame.draw.rect(screen, BLACK, (x, HEIGHT - platform_height, w, platform_height))

            pygame.draw.rect(screen, BLUE, (player_x, player_y, player_size, player_size))

            score_text = font.render(f" Score : {score_to_display:.0f} ", True, BLACK)
            #success_text_a = font.render(f"Success A: {success_counter_a}", True, BLACK)
            #success_text_p = font.render(f"Success P: {success_counter_p}", True, BLACK)
            #last_jump_text = font.render(f"Last Jump Value: {last_jump_value:.1f}", True, BLACK)
            #global_a_text = font.render(f"Global A Presses: {global_a_presses}", True, BLACK)
            #global_p_text = font.render(f"Global P Presses: {global_p_presses}", True, BLACK)

            screen.blit(score_text, (10, 10))
            #screen.blit(success_text_a, (10, 40))
            #screen.blit(success_text_p, (10, 70))
            #screen.blit(last_jump_text, (10, 100))
            #screen.blit(global_a_text, (10, 130))
            #screen.blit(global_p_text, (10, 160))

            #draw_buttons(random_enabled_a, random_enabled_p)

            pygame.display.flip()
            clock.tick(fps)

# Game over screen
def game_over_screen(score):
    while True:
        screen.fill(WHITE)
        
        # Render the texts
        game_over_text = font.render("Game Over :(", True, BLACK)
        score_text = font.render(f" Score : {score * 100:.0f} ", True, BLACK)
        restart_text = font.render("Appuyez sur la touche -C- pour recommencer", True, BLACK)

        # Calculate positions to center the texts
        game_over_x = WIDTH // 2 - game_over_text.get_width() // 2
        game_over_y = HEIGHT // 2 - 100  # Offset above center

        score_x = WIDTH // 2 - score_text.get_width() // 2
        score_y = HEIGHT // 2 - 40  # Offset closer to center

        restart_x = WIDTH // 2 - restart_text.get_width() // 2
        restart_y = HEIGHT // 2 + 20  # Slightly below center

        # Draw the texts on the screen
        screen.blit(game_over_text, (game_over_x, game_over_y))
        screen.blit(score_text, (score_x, score_y))
        screen.blit(restart_text, (restart_x, restart_y))

        pygame.display.flip()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN and event.key == pygame.K_c:
                main()

if __name__ == "__main__":
    main()

