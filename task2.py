import socket
import threading
import sys
import time
import argparse
from datetime import datetime

#Configuration & Colors 
class Color:
    GREEN = '\033[92m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    RESET = '\033[0m'

# Default Settings (can be changed via command line)
SERVER = "irc.libera.chat" 
PORT = 6667                
CHANNEL = "##test-channel"
NICK = f"py_bot_{int(time.time())%1000}" 
# Global socket to share between threads
irc_socket = None
connected = False

# The Listener Thread 
def listen_to_server():
    """
    This function runs in the background. It constantly listens for 
    data coming FROM the server (chat messages, PINGs, etc).
    """
    global connected
    buffer = ""

    while connected:
        try:
            # Receive data in chunks of 2048 bytes
            data = irc_socket.recv(2048)
            if not data:
                print(f"{Color.RED}[!] Connection closed by server.{Color.RESET}")
                connected = False
                break
            
            # Decode bytes to string (ignore errors to prevent crashes on weird characters)
            text = buffer + data.decode("utf-8", errors="ignore")
            lines = text.split("\r\n")
            
            # The last element is usually empty or incomplete, save it for the next chunk
            buffer = lines.pop()

            for line in lines:
                handle_server_message(line)

        except Exception as e:
            if connected: # Only show error if we didn't intentionally quit
                print(f"{Color.RED}[!] Error receiving data: {e}{Color.RESET}")
            break

def handle_server_message(line):

    timestamp = datetime.now().strftime("%H:%M:%S")
    
    # 1. CRITICAL: Handle PING (If we don't PONG back, we get disconnected)
    if line.startswith("PING"):
        payload = line.split(" ", 1)[1]
        send_raw(f"PONG {payload}")
        # We don't print PINGs to keep the chat clean
        return

    # 2. Parse Chat Messages 
    parts = line.split(" ")
    
    if len(parts) > 3 and parts[1] == "PRIVMSG":
        # Extract sender nickname (everything before the !)
        sender = parts[0][1:].split("!")[0]
        # Extract the actual message (everything after the second colon)
        try:
            msg_start = line.find(" :", 1) + 2
            message = line[msg_start:]
            print(f"[{timestamp}] {Color.CYAN}<{sender}>{Color.RESET} {message}")
        except:
            print(f"[{timestamp}] {line}")

    # 3. Handle Other Messages
    elif " JOIN " in line:
        print(f"[{timestamp}] {Color.GREEN}*** Someone joined the channel.{Color.RESET}")
    else:
        # Print raw server messages (Welcome text, errors, etc) in grey/dim
        # Only if it's not a PING/PONG
        print(f"[{timestamp}] {Color.YELLOW}{line}{Color.RESET}")

# 2. The Sender (Helper)
def send_raw(text):
    """Encodes and sends a string to the server ending with \r\n."""
    if connected:
        try:
            irc_socket.send(f"{text}\r\n".encode("utf-8"))
        except Exception as e:
            print(f"{Color.RED}[!] Failed to send: {e}{Color.RESET}")

#3. Main Execution
def main():
    global irc_socket, connected, CHANNEL, NICK

    # Parse Command Line Arguments (Brownie Point)
    parser = argparse.ArgumentParser(description="Minimal Python IRC Client")
    parser.add_argument("--server", default=SERVER, help="IRC Server address")
    parser.add_argument("--port", type=int, default=PORT, help="Port number")
    parser.add_argument("--nick", default=NICK, help="Your Nickname")
    parser.add_argument("--channel", default=CHANNEL, help="Channel to join")
    args = parser.parse_args()

    CHANNEL = args.channel
    NICK = args.nick

    print(f"{Color.BLUE}--- Connecting to {args.server}:{args.port} as {NICK} ---{Color.RESET}")

    # 1. Create Socket and Connect
    irc_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        irc_socket.connect((args.server, args.port))
        connected = True
    except Exception as e:
        print(f"{Color.RED}[!] Could not connect: {e}{Color.RESET}")
        return

    # 2. Start the Listener Thread
    thread = threading.Thread(target=listen_to_server, daemon=True)
    thread.start()

    # 3. Perform IRC Handshake (Login)
    send_raw(f"NICK {NICK}")
    send_raw(f"USER {NICK} 0 * :Python Bot")
    
    # 4. Join the Channel
    # We wait a split second to let the server welcome us, then join
    time.sleep(1) 
    send_raw(f"JOIN {CHANNEL}")
    print(f"{Color.BLUE}--- Joined {CHANNEL}. Type /quit to exit. ---{Color.RESET}")

    # 5. Main Input Loop
    while connected:
        try:
            msg = input() # waits for user to type
            
            # Clear the line 
            sys.stdout.write("\033[F\033[K") 

            if msg.lower() == "/quit":
                send_raw("QUIT :Bye!")
                connected = False
                irc_socket.close()
                break
            
            elif msg.lower().startswith("/join"):
                # Handle /join #newchannel
                parts = msg.split(" ")
                if len(parts) > 1:
                    new_chan = parts[1]
                    send_raw(f"JOIN {new_chan}")
                    CHANNEL = new_chan
                    print(f"{Color.BLUE}--- Joining {new_chan} ---{Color.RESET}")

            else:
                # Normal chat message
                send_raw(f"PRIVMSG {CHANNEL} :{msg}")
                
                # Print our own message locally since the server doesn't echo it back
                timestamp = datetime.now().strftime("%H:%M:%S")
                print(f"[{timestamp}] {Color.GREEN}<{NICK}>{Color.RESET} {msg}")

        except KeyboardInterrupt:
            # Handle Ctrl+C 
            send_raw("QUIT :Interrupted")
            connected = False
            break

    print("Disconnected.")

if __name__ == "__main__":
    main()