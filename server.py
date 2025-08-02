import socket
import time
from ev3dev2.motor import Motor, SpeedRPM, OUTPUT_A, OUTPUT_B, OUTPUT_C, OUTPUT_D, MoveTank

HOST = "0.0.0.0"
PORT = 8128

conn = None
turning_degrees = 60

steering_motor = Motor(OUTPUT_A)
tank_drive = MoveTank(OUTPUT_B, OUTPUT_C)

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

def initialize_steering_motor():
    left_limit = run_until_stalled(steering_motor, SpeedRPM(100))
    right_limit = run_until_stalled(steering_motor, SpeedRPM(-100))
    middle_position = (left_limit + right_limit) / 2
    global turning_degrees
    turning_degrees = int(0.7 * (left_limit - middle_position))

    steering_motor.run_to_abs_pos(position_sp=int(middle_position), speed_sp=200)
    steering_motor.wait_while('running')
    
    steering_motor.reset()

if __name__ == "__main__":
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((HOST, PORT))
        s.listen()
        print("Server listening on {}:{}".format(HOST, PORT))
        
        initialize_steering_motor()
        print("Steering motor initialized, turning degrees: {}".format(turning_degrees))
        
        while True:
            print("Waiting for connection...")
            conn, addr = s.accept()
            with conn:
                print("Connected by {}".format(addr))
                
                while True:
                    data = conn.recv(1)
                    if not data:
                        break

                    if data == b"\x00":
                        msg = "stopping"
                        steering_motor.off()
                        tank_drive.off()
                    elif data == b"\x01":
                        msg = "moving forward"
                        steering_motor.run_to_abs_pos(position_sp=0, speed_sp=600)
                        steering_motor.wait_while('running')
                        tank_drive.off()
                        tank_drive.on(SpeedRPM(-120), SpeedRPM(-120))
                    elif data == b"\x02":
                        msg = "turning left"
                        steering_motor.run_to_abs_pos(position_sp=turning_degrees, speed_sp=600)
                        steering_motor.wait_while('running')
                        tank_drive.off()
                        tank_drive.on(SpeedRPM(-112), SpeedRPM(-128))
                    elif data == b"\x03":
                        msg = "moving backward"
                        steering_motor.run_to_abs_pos(position_sp=0, speed_sp=600)
                        steering_motor.wait_while('running')
                        tank_drive.off()
                        tank_drive.on(SpeedRPM(120), SpeedRPM(120))
                    elif data == b"\x04":
                        msg = "turning right"
                        steering_motor.run_to_abs_pos(position_sp=-turning_degrees, speed_sp=600)
                        steering_motor.wait_while('running')
                        tank_drive.off()
                        tank_drive.on(SpeedRPM(-128), SpeedRPM(-112))
                    else:
                        msg = "invalid input"

                    conn.sendall(msg.encode())
                
                print("Client disconnected")
