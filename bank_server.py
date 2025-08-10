import socket
import threading
import json
import time
from hashlib import sha256
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad, unpad
from Crypto.Util import Padding
from Crypto.Random import get_random_bytes
import hmac
import os
from datetime import datetime
import signal
import sys
import tkinter as tk
from tkinter import ttk, scrolledtext

# Pre-shared key (must be 16, 24, or 32 bytes)
PSK = b'32_byte_secure_key_for_AES_12345'  # Exactly 32 bytes

class BankServerGUI:
    def __init__(self, bank_server):
        self.bank_server = bank_server
        self.connected_users = []
        
        # Save original print function FIRST
        self.original_print = __builtins__.print
        
        # Create main window
        self.root = tk.Tk()
        self.root.title("Bank Server Control Panel")
        self.root.geometry("800x600")
        
        # Configure grid layout
        self.root.columnconfigure(0, weight=1)
        self.root.columnconfigure(1, weight=1)
        self.root.rowconfigure(0, weight=1)
        self.root.rowconfigure(1, weight=1)
        
        # Create frames
        self.create_connected_users_frame()
        self.create_server_log_frame()
        self.create_control_buttons_frame()
        
        # Redirect print to our log AFTER frames are created
        __builtins__.print = self.log_message
        
        # Start server in a separate thread
        self.server_thread = threading.Thread(target=self.bank_server.start, daemon=True)
        self.server_thread.start()
        
        # Start GUI update loop
        self.update_gui()
    
    def create_connected_users_frame(self):
        frame = ttk.LabelFrame(self.root, text="Connected Users", padding=10)
        frame.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)
        
        self.users_tree = ttk.Treeview(frame, columns=('username', 'ip'), show='headings')
        self.users_tree.heading('username', text='Username')
        self.users_tree.heading('ip', text='IP Address')
        self.users_tree.column('username', width=150)
        self.users_tree.column('ip', width=150)
        
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=self.users_tree.yview)
        self.users_tree.configure(yscrollcommand=scrollbar.set)
        
        self.users_tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
    
    def create_server_log_frame(self):
        frame = ttk.LabelFrame(self.root, text="Server Log", padding=10)
        frame.grid(row=0, column=1, rowspan=2, sticky="nsew", padx=5, pady=5)
        
        self.log_text = scrolledtext.ScrolledText(frame, wrap=tk.WORD, width=60, height=25)
        self.log_text.pack(fill="both", expand=True)
        
        # Add initial log message
        self.log_message("Server started and listening on {}:{}".format(
            self.bank_server.host, self.bank_server.port))
    
    def create_control_buttons_frame(self):
        frame = ttk.Frame(self.root, padding=10)
        frame.grid(row=1, column=0, sticky="nsew", padx=5, pady=5)
        
        # Server status
        self.status_label = ttk.Label(frame, text="Server Status: RUNNING")
        self.status_label.pack(pady=5)
        
        # Accounts button
        accounts_btn = ttk.Button(frame, text="View All Accounts", command=self.show_accounts)
        accounts_btn.pack(fill="x", pady=5)
        
        # Shutdown button
        shutdown_btn = ttk.Button(frame, text="Shutdown Server", command=self.shutdown_server)
        shutdown_btn.pack(fill="x", pady=5)
    
    def log_message(self, message, *args, **kwargs):
        #Redirect print output to our log text widget
        msg = str(message)
        if args:
            msg += " " + " ".join(map(str, args))
        self.log_text.insert(tk.END, msg + "\n")
        self.log_text.see(tk.END)
        # Call original print function
        self.original_print(msg, **kwargs)
    
    def update_gui(self):
        #Periodically update the GUI elements
        # Update connected users list
        self.update_connected_users()
        
        # Schedule the next update
        self.root.after(1000, self.update_gui)
    
    def update_connected_users(self):
        #Update the connected users treeview
        # Clear current items
        for item in self.users_tree.get_children():
            self.users_tree.delete(item)
        
        # Add current connected users
        for user_info in self.connected_users:
            self.users_tree.insert('', 'end', values=(user_info['username'], user_info['ip']))
    
    def add_connected_user(self, username, ip_address):
        #Add a new connected user to the list
        self.connected_users.append({
            'username': username,
            'ip': ip_address
        })
        self.log_message(f"Client {username} has connected from {ip_address}")
    
    def remove_connected_user(self, username):
        #Remove a disconnected user from the list
        self.connected_users = [user for user in self.connected_users if user['username'] != username]
        self.log_message(f"Client {username} has disconnected")
    
    def log_transaction(self, username, action, amount=None):
        #Log a transaction from a user
        if action == 'balance':
            self.log_message(f"{username} checked their balance")
        elif action == 'deposit':
            self.log_message(f"{username} deposited ${amount:.2f}")
        elif action == 'withdraw':
            self.log_message(f"{username} withdrew ${amount:.2f}")
    
    def show_accounts(self):
        #Show all accounts in a new window
        accounts_window = tk.Toplevel(self.root)
        accounts_window.title("All Bank Accounts")
        
        tree = ttk.Treeview(accounts_window, columns=('username', 'balance'), show='headings')
        tree.heading('username', text='Username')
        tree.heading('balance', text='Balance')
        tree.column('username', width=150)
        tree.column('balance', width=100)
        
        scrollbar = ttk.Scrollbar(accounts_window, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scrollbar.set)
        
        tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # Add all accounts
        for username, data in self.bank_server.accounts.items():
            tree.insert('', 'end', values=(username, f"${data['balance']:.2f}"))
    
    def shutdown_server(self):
        self.log_message("Shutting down server...")
        self.status_label.config(text="Server Status: SHUTTING DOWN")
        self.bank_server.running = False
        self.bank_server.server_socket.close()
        # Restore original print function
        __builtins__.print = self.original_print
        self.root.after(1000, self.root.destroy)
    
    def run(self):
        #Start the GUI main loop
        self.root.mainloop()

class BankServer:
    def __init__(self, gui=None):
        self.host = 'localhost'
        self.port = 12345
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.accounts = {}  # username: {password_hash, balance}
        self.audit_log = "audit.log"
        self.audit_demo_log = "audit_demo.log" 
        self.running = True
        self.gui = gui  # Reference to the GUI

        # Key for log encryption (separate from Master Key with ATM)
        self.log_enc_key = get_random_bytes(32)  # 256-bit key for AES

        # Create audit log file if it doesn't exist
        if not os.path.exists(self.audit_log):
            open(self.audit_log, 'w').close()
        if not os.path.exists(self.audit_demo_log):
            open(self.audit_demo_log, 'w').close()

        # Set up signal handler
        signal.signal(signal.SIGINT, self.signal_handler)
    
    def signal_handler(self, sig, frame):
        print("\nShutting down server...")
        self.running = False
        self.server_socket.close()
        if self.gui:
            self.gui.root.quit()
        sys.exit(0)
    
    def start(self):
        self.server_socket.bind((self.host, self.port))
        self.server_socket.listen(5)
        print(f"Bank server listening on {self.host}:{self.port}")
        
        while self.running:
            try:
                client_socket, addr = self.server_socket.accept()
                print(f"Connection from {addr}")
                client_thread = threading.Thread(
                    target=self.handle_client,
                    args=(client_socket,)
                )
                client_thread.start()
            except OSError:
                # Socket closed during shutdown
                break
    
    def handle_client(self, client_socket):
        client_ip = client_socket.getpeername()[0]
        username = None
        
        try:
            # Receive initial message
            initial_msg = client_socket.recv(1024).decode('utf-8').strip()
            if not initial_msg:
                return

            try:
                msg_data = json.loads(initial_msg)
                if 'iv' in msg_data and 'reg_data' in msg_data:
                    iv = bytes.fromhex(msg_data['iv'])
                    cipher = AES.new(PSK, AES.MODE_CBC, iv)
                    decrypted = unpad(cipher.decrypt(bytes.fromhex(msg_data['reg_data'])), AES.block_size).decode('utf-8')
                    initial_data = json.loads(decrypted)
                    if initial_data.get('action') == 'register':
                        # Handle registration
                        username = initial_data['username']
                        password = initial_data['password']
                        if self.register_account(username, password):
                            response = {'status': 'success', 'message': 'Account created'}
                            if self.gui:
                                self.gui.log_message(f"New account created: {username}")
                        else:
                            response = {'status': 'error', 'message': 'Username exists'}
                        client_socket.send(json.dumps(response).encode('utf-8'))
                        client_socket.close()
                        return
                    #Handle credential verification
                    elif initial_data.get('action') == 'verify_credentials':
                        username = initial_data['username']
                        password = initial_data['password']
                        if self.verify_credentials(username, password):
                            response = {'status': 'success'}
                        else:
                            response = {'status': 'error', 'message': 'Invalid credentials'}
                        client_socket.send(json.dumps(response).encode('utf-8'))
                        return
            except json.JSONDecodeError:
                #Not a registration request, proceed with authentication
                pass

            #Authentication flow
            try:
                auth_data = json.loads(initial_msg)
                if 'iv' in auth_data and 'data' in auth_data:  # Authentication message
                    master_secret = self.authenticate_client(client_socket, auth_data)
                    if not master_secret:
                        client_socket.close()
                        return

                    # Get username from auth data
                    iv = bytes.fromhex(auth_data['iv'])
                    cipher = AES.new(PSK, AES.MODE_CBC, iv)
                    decrypted = unpad(cipher.decrypt(bytes.fromhex(auth_data['data'])), AES.block_size).decode('utf-8')
                    decrypted_data = json.loads(decrypted)
                    username = decrypted_data['username']
                    
                    # Notify GUI
                    if self.gui:
                        self.gui.add_connected_user(username, client_ip)

                    enc_key, mac_key = self.derive_keys(master_secret)
                    self.process_transactions(client_socket, enc_key, mac_key, username, client_ip)
            except json.JSONDecodeError as e:
                print(f"Invalid authentication message: {e}")
                client_socket.close()

        except Exception as e:
            print(f"Error handling client: {e}")
        finally:
            if username and self.gui:
                self.gui.remove_connected_user(username)
            client_socket.close()
    
    def authenticate_client(self, client_socket, auth_data):
        try:
            # Decrypt with PSK
            iv = bytes.fromhex(auth_data['iv'])
            cipher = AES.new(PSK, AES.MODE_CBC, iv)
            decrypted = unpad(cipher.decrypt(bytes.fromhex(auth_data['data'])), AES.block_size).decode('utf-8')
            decrypted_data = json.loads(decrypted)
            
            # Verify timestamp
            if abs(time.time() - decrypted_data['timestamp']) > 5:
                print("Timestamp verification failed")
                return None
            
            # Verify user exists
            username = decrypted_data['username']
            if username not in self.accounts:
                print(f"User {username} not found")
                return None
            
            # Prepare response
            server_nonce = os.urandom(16).hex()
            response_data = {
                'atm_nonce': decrypted_data['nonce'],
                'server_nonce': server_nonce,
                'timestamp': time.time()
            }
            
            # Encrypt response
            iv = os.urandom(16)
            cipher = AES.new(PSK, AES.MODE_CBC, iv)
            encrypted = cipher.encrypt(pad(json.dumps(response_data).encode('utf-8'), AES.block_size))
            
            client_socket.send(json.dumps({
                'iv': iv.hex(),
                'data': encrypted.hex()
            }).encode('utf-8'))
            
            # Verify final confirmation and retrieve the seed for Master Secret Generation
            confirm_msg = json.loads(client_socket.recv(1024).decode('utf-8'))
            iv = bytes.fromhex(confirm_msg['iv'])
            cipher = AES.new(PSK, AES.MODE_CBC, iv)
            decrypted_confirm = json.loads(unpad(
                cipher.decrypt(bytes.fromhex(confirm_msg['data'])),
                AES.block_size
            ).decode('utf-8'))
            
            if (decrypted_confirm['atm_nonce'] != decrypted_data['nonce'] or 
                decrypted_confirm['server_nonce'] != server_nonce):
                print("Nonce verification failed")
                return None
            
            if abs(time.time() - decrypted_confirm['timestamp']) > 5:
                print("Timestamp verification failed")
                return None
            
            # Create master secret
            return (decrypted_confirm['seed'] + decrypted_data['nonce'] + server_nonce).encode('utf-8')
            
        except Exception as e:
            print(f"Authentication error: {e}")
            return None

    def derive_keys(self, master_secret):
        # Derive encryption key (first 16 bytes of hash)
        enc_key = sha256(master_secret + b'enc').digest()[:16]
        # Derive MAC key (last 16 bytes of hash)
        mac_key = sha256(master_secret + b'mac').digest()[-16:]
        return enc_key, mac_key

    def process_transactions(self, client_socket, enc_key, mac_key, username, client_ip):
        # First message after authentication should be the finished message
        try:
            # Receive finished message
            encrypted_msg = client_socket.recv(4096)
            if not encrypted_msg:
                return
                
            try:
                msg_data = json.loads(encrypted_msg.decode('utf-8'))
            except json.JSONDecodeError as e:
                print(f"Invalid message format: {e}")
                return

            # Decrypt finished message
            try:
                iv = bytes.fromhex(msg_data['iv'])
                cipher = AES.new(enc_key, AES.MODE_CBC, iv)
                decrypted = unpad(cipher.decrypt(bytes.fromhex(msg_data['data'])), AES.block_size)
                decrypted_str = decrypted.decode('utf-8')
            except ValueError as e:
                print(f"Decryption error (possible padding issue): {e}")
                return

            # Verify MAC
            try:
                received_mac = bytes.fromhex(msg_data['mac'])
                computed_mac = hmac.new(mac_key, decrypted_str.encode('utf-8'), sha256).digest()
                if not hmac.compare_digest(received_mac, computed_mac):
                    print("MAC verification failed")
                    return
            except Exception as e:
                print(f"MAC verification error: {e}")
                return

            # Verify finished message
            try:
                finished_data = json.loads(decrypted_str)
                if finished_data.get('finished') != 'finished':
                    print("Invalid finished message")
                    return
                    
                if abs(time.time() - finished_data.get('timestamp', 0)) > 5:
                    print("Finished message expired")
                    return
                    
                # Send finished acknowledgement
                ack_message = {
                    'finished': 'finished',
                    'timestamp': time.time()
                }
                
                ack_json = json.dumps(ack_message)
                iv = os.urandom(16)
                cipher = AES.new(enc_key, AES.MODE_CBC, iv)
                encrypted_ack = cipher.encrypt(pad(ack_json.encode('utf-8'), AES.block_size))
                ack_mac = hmac.new(mac_key, ack_json.encode('utf-8'), sha256).digest()
                
                client_socket.sendall(json.dumps({
                    'iv': iv.hex(),
                    'data': encrypted_ack.hex(),
                    'mac': ack_mac.hex()
                }).encode('utf-8'))
                
            except Exception as e:
                print(f"Finished message processing error: {e}")
                return
        except Exception as e:
            print(f"Error receiving finished message: {e}")
            return
    
        while self.running:
            try:
                # Receive complete message
                encrypted_msg = client_socket.recv(4096)
                if not encrypted_msg:
                    break
                
                try:
                    msg_data = json.loads(encrypted_msg.decode('utf-8'))
                except json.JSONDecodeError as e:
                    print(f"Invalid message format: {e}")
                    continue
                
                # Decrypt transaction
                try:
                    iv = bytes.fromhex(msg_data['iv'])
                    cipher = AES.new(enc_key, AES.MODE_CBC, iv)
                    decrypted = unpad(cipher.decrypt(bytes.fromhex(msg_data['data'])), AES.block_size)
                    decrypted_str = decrypted.decode('utf-8')
                except ValueError as e:
                    print(f"Decryption error (possible padding issue): {e}")
                    client_socket.sendall(json.dumps({
                        'status': 'error',
                        'message': 'Invalid transaction format'
                    }).encode('utf-8'))
                    continue
                
                # Verify MAC
                try:
                    received_mac = bytes.fromhex(msg_data['mac'])
                    computed_mac = hmac.new(mac_key, decrypted_str.encode('utf-8'), sha256).digest()
                    if not hmac.compare_digest(received_mac, computed_mac):
                        print("MAC verification failed")
                        client_socket.sendall(json.dumps({
                            'status': 'error',
                            'message': 'Security verification failed'
                        }).encode('utf-8'))
                        continue
                except Exception as e:
                    print(f"MAC verification error: {e}")
                    continue
                
                # Process transaction
                try:
                    transaction = json.loads(decrypted_str)
                    action = transaction['action']
                    # Verify timestamp (add this check)
                    if abs(time.time() - transaction['timestamp']) > 5:
                        response = {
                            'status': 'error', 
                            'message': 'Transaction expired'
                        }
                        continue
                    if username not in self.accounts:
                        response = {
                            'status': 'error',
                            'message': 'User not found',
                            'timestamp': time.time()
                        }
                    else:
                        if action == 'balance':
                            current_balance = self.accounts[username]['balance']
                            response = {
                                'status': 'success',
                                'balance': current_balance,
                                'timestamp': time.time()
                            }
                            if self.gui:
                                self.gui.log_transaction(username, 'balance')
                        elif action == 'deposit':
                            amount = float(transaction['amount'])
                            self.accounts[username]['balance'] += amount
                            response = {
                                'status': 'success',
                                'balance': self.accounts[username]['balance'],
                                'timestamp': time.time()
                            }
                            if self.gui:
                                self.gui.log_transaction(username, 'deposit', amount)
                        elif action == 'withdraw':
                            amount = float(transaction['amount'])
                            if self.accounts[username]['balance'] >= amount:
                                self.accounts[username]['balance'] -= amount
                                response = {
                                    'status': 'success',
                                    'balance': self.accounts[username]['balance'],
                                    'timestamp': time.time()
                                }
                                if self.gui:
                                    self.gui.log_transaction(username, 'withdraw', amount)
                            else:
                                response = {
                                    'status': 'error',
                                    'message': 'Insufficient funds'
                                }
                        else:
                            response = {
                                'status': 'error',
                                'message': 'Invalid action'
                            }
                    
                    # Log transaction to audit log
                    self.log_transaction(username, action, transaction.get('amount', 0))
                    
                    # Send response
                    response_json = json.dumps(response)
                    iv = os.urandom(16)
                    cipher = AES.new(enc_key, AES.MODE_CBC, iv)
                    encrypted_resp = cipher.encrypt(pad(response_json.encode('utf-8'), AES.block_size))
                    mac = hmac.new(mac_key, response_json.encode('utf-8'), sha256).digest()
                    
                    client_socket.sendall(json.dumps({
                        'iv': iv.hex(),
                        'data': encrypted_resp.hex(),
                        'mac': mac.hex()
                    }).encode('utf-8'))
                    
                except Exception as e:
                    print(f"Transaction processing error: {e}")
                    client_socket.sendall(json.dumps({
                        'status': 'error',
                        'message': 'Transaction processing failed'
                    }).encode('utf-8'))
                    
            except Exception as e:
                print(f"Connection error: {e}")
                break

    # Modify the log_transaction method to use encrypted logging
    def log_transaction(self, username, action, amount=0):
        try:
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            
            if action == 'balance':
                balance = self.accounts[username]['balance']
                log_entry = f"{username} {action} balance={balance} {timestamp}"
            else:
                log_entry = f"{username} {action} {amount} {timestamp}"
            
            # Write both encrypted and decrypted (for demo) logs
            self.write_encrypted_log(log_entry)
            
        except Exception as e:
            print(f"Error writing to audit log: {e}")

    def write_encrypted_log(self, log_entry):
        """Write encrypted log to audit.log and also create decrypted demo version"""
        encrypted_data = self.encrypt_log_entry(log_entry)
        if encrypted_data:
            # Write encrypted log
            with open(self.audit_log, 'ab') as f:  # Note 'b' for binary mode
                f.write(encrypted_data + b'\n')  # Add newline separator
            
            # For demonstration, also write decrypted version
            with open(self.audit_demo_log, 'a') as f:
                f.write(log_entry + '\n')

    def encrypt_log_entry(self, log_entry):
        """Encrypt a log entry using AES in CBC mode"""
        try:
            iv = get_random_bytes(16)
            cipher = AES.new(self.log_enc_key, AES.MODE_CBC, iv)
            padded_data = Padding.pad(log_entry.encode('utf-8'), AES.block_size)
            encrypted_data = cipher.encrypt(padded_data)
            return iv + encrypted_data  # Prepend IV to ciphertext
        except Exception as e:
            print(f"Error encrypting log entry: {e}")
            return None
        
    def decrypt_log_entry(self, encrypted_data):
        """Decrypt a log entry"""
        try:
            iv = encrypted_data[:16]  # First 16 bytes are IV
            ciphertext = encrypted_data[16:]
            cipher = AES.new(self.log_enc_key, AES.MODE_CBC, iv)
            decrypted_data = Padding.unpad(cipher.decrypt(ciphertext), AES.block_size)
            return decrypted_data.decode('utf-8')
        except Exception as e:
            print(f"Error decrypting log entry: {e}")
            return None

    def register_account(self, username, password):
        if username in self.accounts:
            return False
        password_hash = sha256(password.encode()).hexdigest()
        self.accounts[username] = {
            'password_hash': password_hash,
            'balance': 0.0
        }
        return True
    
    def verify_credentials(self, username, password):
        """Verify username and password against stored credentials"""
        if username not in self.accounts:
            return False
            
        # Get stored hash and verify against provided password
        stored_hash = self.accounts[username]['password_hash']
        provided_hash = sha256(password.encode()).hexdigest()
        return hmac.compare_digest(stored_hash, provided_hash)

if __name__ == "__main__":
    # Create bank server instance
    bank = BankServer()
        
    # Create and start GUI
    gui = BankServerGUI(bank)
    bank.gui = gui  # Give the server access to the GUI
    
    # Start the GUI main loop
    gui.run()