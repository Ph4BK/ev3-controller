import socket
import json
import time
import threading
from ev3dev2.motor import Motor, SpeedRPM, OUTPUT_A, OUTPUT_B, OUTPUT_C, OUTPUT_D, MoveTank
from ev3dev2.sensor import INPUT_1, INPUT_2, INPUT_3, INPUT_4
from ev3dev2.sensor.lego import ColorSensor, InfraredSensor

HOST = "0.0.0.0"
PORT = 8128

conn = None
turning_degrees = 60

steering_motor = Motor(OUTPUT_A)
tank_drive = MoveTank(OUTPUT_B, OUTPUT_C)
color_sensor = ColorSensor(INPUT_3)
infrared_sensor = InfraredSensor(INPUT_4)

def run_until_stalled(motor, speed):
    motor.on(speed)
    last_position = motor.position
    stall_count = 0
    while True:
        time.sleep(0.1)
        current_position = motor.position
        if abs(current_position - last_position) < 2:
            stall_count += 1
        else:
            stall_count = 0
        if stall_count >= 5:
            break
        last_position = current_position
    motor.off(brake=True)
    return motor.position

def calibrate_steering_motor():
    left_limit = run_until_stalled(steering_motor, SpeedRPM(100))
    right_limit = run_until_stalled(steering_motor, SpeedRPM(-100))
    middle_position = (left_limit + right_limit) / 2
    global turning_degrees
    turning_degrees = int(0.7 * (left_limit - middle_position))

    steering_motor.run_to_abs_pos(position_sp=int(middle_position), speed_sp=200)
    steering_motor.wait_while('running')
    
    steering_motor.reset()

def red_light():
    color_sensor.mode = ColorSensor.MODE_COL_REFLECT

def blue_light():
    color_sensor.mode = ColorSensor.MODE_COL_AMBIENT

flicker_thread = None
flicker_stop_event = threading.Event()

def flicker_loop(stop_event):
    while not stop_event.is_set():
        red_light()
        time.sleep(0.1)
        if stop_event.is_set():
            break
        blue_light()
        time.sleep(0.1)

def start_flicker():
    global flicker_thread
    if flicker_thread is None or not flicker_thread.is_alive():
        flicker_stop_event.clear()
        flicker_thread = threading.Thread(target=flicker_loop, args=[flicker_stop_event], daemon=True)
        flicker_thread.start()

def stop_flicker():
    global flicker_thread
    if flicker_thread is not None:
        flicker_stop_event.set()
        flicker_thread.join()
        flicker_thread = None

IR_thread = None
IR_stop_event = threading.Event()
blocked = False

def detect_obstacle():
    global conn, blocked
    while not IR_stop_event.is_set():
        if infrared_sensor.proximity < 50:
            if not blocked:
                conn.sendall(('/err|/info|Obstacle detected').encode())
                blocked = True
                tank_drive.off()
        else:
            blocked = False
        time.sleep(0.1)

def start_IR_thread():
    global IR_thread
    if IR_thread is None or not IR_thread.is_alive():
        IR_stop_event.clear()
        IR_thread = threading.Thread(target=detect_obstacle, daemon=True)
        IR_thread.start()

def stop_IR_thread():
    global IR_thread
    if IR_thread is not None:
        IR_stop_event.set()
        IR_thread.join()
        IR_thread = None

if __name__ == "__main__":
    red_light()
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((HOST, PORT))
        s.listen()
        print("Server listening on {}:{}".format(HOST, PORT))

        calibrate_steering_motor()
        print("Steering motor initialized, turning degrees: {}".format(turning_degrees))
        prev_direction = 0

        while True:
            print("Waiting for connection...")
            conn, addr = s.accept()
            with conn:
                print("Connected by {}".format(addr))
                blocked = False
                start_IR_thread()

                while True:
                    data = conn.recv(1024)
                    if not data:
                        stop_flicker()
                        red_light()
                        stop_IR_thread()
                        tank_drive.off()
                        break
                    
                    buffer = bytearray(data)
                    obj = json.loads(buffer.decode())
                    speed = int(obj['speed'])
                    direction = float(obj['direction'])
                    
                    tank_drive.off()
                    if direction != prev_direction:
                        if direction == 0:
                            calibrate_steering_motor()
                            prev_direction = 0
                        else:
                            steering_motor.run_to_abs_pos(position_sp = -direction * turning_degrees, speed_sp=600)
                            steering_motor.wait_while('running')
                            prev_direction = direction

                    if blocked and speed > 0:
                        conn.sendall('/err|/recv|Please move backward to avoid collision'.encode())
                        speed = 0
                    else:
                        msg = "speed={} direction={}".format(speed, direction)
                        conn.sendall(('/ack|' + msg).encode())
                        if speed != 0:
                            tank_drive.on(SpeedRPM(-speed * (1 + direction / 15)), SpeedRPM(-speed * (1 - direction / 15)))

                    if speed != 0:
                        start_flicker()
                    else:
                        stop_flicker()
                        red_light()
                
                print("Client disconnected")
