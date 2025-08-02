import socket
import time
import json
from openai import OpenAI
from pynput.keyboard import Key, Listener, KeyCode

HOST = "169.254.16.161" # IP address of the EV3 brick
PORT = 8128

s = None
stat = 0

KEY_TO_STAT = {
    KeyCode.from_char('w'): 1,
    KeyCode.from_char('a'): 2, 
    KeyCode.from_char('s'): 3,
    KeyCode.from_char('d'): 4
}

def on_press(key):
    global stat, s
    if s is None or stat != 0:
        return
    if key in KEY_TO_STAT:
        stat = KEY_TO_STAT[key]
        s.sendall(stat.to_bytes(1, byteorder='big'))
        data = s.recv(1024)
        print(f"Server: {data.decode()}")

def on_release(key):
    if key == Key.esc:
        return False
    global stat, s
    if s is None:
        return
    if key in KEY_TO_STAT and KEY_TO_STAT[key] == stat:
        s.sendall(b'\x00')
        stat = 0
        data = s.recv(1024)
        print(f"Server: {data.decode()}")

def drive_for_duration(direction, duration):
    s.sendall(direction.to_bytes(1, byteorder='big'))
    data = s.recv(1024)
    print(f"Server: {data.decode()}")
    time.sleep(duration)
    s.sendall(b'\x00')
    data = s.recv(1024)
    print(f"Server: {data.decode()}")

if __name__ == "__main__":
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.connect((HOST, PORT))
        
        while True:
            control_mode = input('Enter control mode ["manual" / "auto"]: ')
            
            if control_mode == "manual":
                with Listener(on_press=on_press, on_release=on_release) as listener:
                    listener.join()
                break
                
            elif control_mode == "auto":
                client = OpenAI(
                    api_key=<API_KEY>,
                    base_url="https://openrouter.ai/api/v1"
                )

                tools = [
                    {
                        "type": "function",
                        "function": {
                            "name": "drive_for_duration",
                            "description": """
                            Steer the car in a specified direction for a given duration.
                            
                            Movement characteristics:
                            - Forward/backward: Linear movement at constant velocity
                            - Left/right turns: Moving forward at the same velocity as forward/backward movements while turning left or right at a constant angular velocity
                            - Driving in a circle: Driving in a circle takes 12 seconds when turning left or right

                            The car will automatically stop after the specified duration.
                            """,
                            "parameters": {
                                "type": "object",
                                "properties": {
                                    "direction": {
                                        "type": "integer",
                                        "description": """
                                        Select the direction to drive the car in.
                                        1: Forward
                                        2: Turn left
                                        3: Backward
                                        4: Turn right
                                        """
                                    },
                                    "duration": {
                                        "type": "number",
                                        "description": "The duration of the movement in seconds"
                                    },
                                },
                                "required": ["direction", "duration"],
                            },
                        }
                    }
                ]

                user_prompt = input("Enter the desired movement of the car: ")

                completion = client.chat.completions.create(
                    model="openai/gpt-4o",
                    messages=[
                        {"role": "user", "content": user_prompt}
                    ],
                    tools=tools,
                    tool_choice="auto",
                    reasoning_effort="high"
                )
                outcome = completion.choices[0].message.tool_calls
                
                for tool_call in outcome:
                    function_name = tool_call.function.name
                    function_args = json.loads(tool_call.function.arguments)
                    print(f"Calling {function_name} with {function_args}")

                    chosen_function = eval(function_name)
                    chosen_function(**function_args)
                break
                
            else:
                print("Invalid control mode")
