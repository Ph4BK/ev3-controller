import socket
import time
import json
import webbrowser
import os
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from queue import Queue, Empty
from openai import OpenAI
from pynput.keyboard import Key, Listener, KeyCode

HOST = "169.254.204.75"
PORT = 8128

s = None
ack_event = threading.Event()
stat = 0
speed = 0
direction = 0

control_queue = Queue()
http_server = None
shutdown_event = threading.Event()

class WebpageHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        return

    def do_POST(self):
        if self.path == '/control':
            content_length = int(self.headers['Content-Length'])
            post_data = self.rfile.read(content_length)
            data = json.loads(post_data.decode())
            control_queue.put(data)
            self.send_response(204)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
        elif self.path == '/shutdown':
            self.send_response(204)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            shutdown_event.set()

def start_webpage_server():
    global http_server
    http_server = HTTPServer(('localhost', 8129), WebpageHandler)
    http_server.serve_forever()

KEY_TO_STAT = {
    KeyCode.from_char('w'): 1,
    KeyCode.from_char('a'): 2, 
    KeyCode.from_char('s'): 3,
    KeyCode.from_char('d'): 4
}

def get_msg_from_stat(stat):
    global speed, direction
    match stat:
        case 0:
            speed = 0
        case 1:
            speed = 120
            direction = 0
        case 2:
            speed = 120
            direction = -1
        case 3:
            speed = -120
            direction = 0
        case 4:
            speed = 120
            direction = 1
    return json.dumps({ 'speed': speed, 'direction': direction }).encode()

def on_press(key):
    global stat, s
    if s is None or stat != 0:
        return
    if key in KEY_TO_STAT:
        ack_event.wait()
        stat = KEY_TO_STAT[key]
        s.sendall(get_msg_from_stat(stat))
        ack_event.clear()

def on_release(key):
    if key == Key.esc:
        return False
    global stat, s
    if s is None:
        return
    if key in KEY_TO_STAT and KEY_TO_STAT[key] == stat:
        ack_event.wait()
        stat = 0
        s.sendall(get_msg_from_stat(stat))
        ack_event.clear()

def drive_for_duration(direction, duration):
    s.sendall(get_msg_from_stat(direction))
    ack_event.clear()
    ack_event.wait()
    time.sleep(duration)
    s.sendall(get_msg_from_stat(0))
    ack_event.clear()

def recv_msg():
    while True:
        try:
            data = s.recv(1024)
            if not data:
                break
            path, msg = data.decode().split('|', 1)
            if path == '/ack':
                ack_event.set()
                print(f"Server: {msg}")
            elif path == '/err':
                subpath, msg = msg.split('|', 1)
                print(f"Server: {msg}")
                if subpath == '/recv':
                    ack_event.set()
        except OSError:
            break

if __name__ == "__main__":
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.connect((HOST, PORT))
        
        ack_event.set()
        recv_thread = threading.Thread(target=recv_msg, daemon=True)
        recv_thread.start()
        
        while True:
            control_mode = input('Enter control mode ["keyboard" / "webpage" / "AI"]: ')
            
            if control_mode == "keyboard":
                with Listener(on_press=on_press, on_release=on_release) as listener:
                    listener.join()
                break
            
            elif control_mode == "webpage":
                server_thread = threading.Thread(target=start_webpage_server, daemon=True)
                server_thread.start()
                
                html_path = os.path.abspath("index.html")
                webbrowser.open(f"file://{html_path}")
                while not shutdown_event.is_set():
                    try:
                        msg = control_queue.get(timeout=0.5)
                        ack_event.wait()
                        s.sendall(json.dumps(msg).encode())
                        ack_event.clear()
                    except Empty:
                        pass
                if http_server is not None:
                    http_server.shutdown()
                server_thread.join()
                break
            
            elif control_mode == "AI":
                client = OpenAI(
                    api_key=os.environ.get("OPENROUTER_API_KEY"),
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
                    ack_event.wait()
                    function_name = tool_call.function.name
                    function_args = json.loads(tool_call.function.arguments)
                    print(f"Calling {function_name} with {function_args}")

                    chosen_function = eval(function_name)
                    chosen_function(**function_args)
                break
                
            else:
                print("Invalid control mode")

        s.shutdown(socket.SHUT_RDWR)
        recv_thread.join()
