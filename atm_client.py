import socket
import json
import time
import os
from hashlib import sha256
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad, unpad
import hmac
import tkinter as tk
from tkinter import messagebox, simpledialog
from PIL import Image, ImageTk  # For image handling

# Pre-shared key (must match server)
PSK = b'32_byte_secure_key_for_AES_12345'  # Exactly 32 bytes

class ATMClient:
    def __init__(self, root):
        self.root = root
        self.root.title("ATM Machine")
        self.root.geometry("400x600")  # Larger window size
        self.host = 'localhost'
        self.port = 12345
        self.socket = None
        self.master_secret = None
        self.enc_key = None
        self.mac_key = None
        self.username = None
        self.current_balance = 0.0
        self.logo_image = None  # To hold the image reference
        
        # Create GUI
        self.create_login_gui()
    
    def create_login_gui(self):
        # Clear the window
        for widget in self.root.winfo_children():
            widget.destroy()
        
        # Login/Signup Frame
        frame = tk.Frame(self.root)
        frame.pack(padx=20, pady=20)
        
        # Add ATM logo/image
        try:
            img = Image.open("atm_logo.PNG")
            img = img.resize((200, 100), Image.LANCZOS)
            self.logo_image = ImageTk.PhotoImage(img)
            logo_label = tk.Label(frame, image=self.logo_image)
            logo_label.grid(row=0, column=0, columnspan=2, pady=(0, 20))
        except:
            # Fallback if image not found
            logo_label = tk.Label(frame, text="ATM Banking", font=('Helvetica', 16, 'bold'))
            logo_label.grid(row=0, column=0, columnspan=2, pady=(0, 20))
        
        tk.Label(frame, text="Username:").grid(row=1, column=0, sticky='e', pady=5)
        self.username_entry = tk.Entry(frame, font=('Helvetica', 12))
        self.username_entry.grid(row=1, column=1, pady=5)
        
        tk.Label(frame, text="Password:").grid(row=2, column=0, sticky='e', pady=5)
        self.password_entry = tk.Entry(frame, show="*", font=('Helvetica', 12))
        self.password_entry.grid(row=2, column=1, pady=5)
        
        login_btn = tk.Button(frame, text="Login", command=self.login, 
                            bg='#4CAF50', fg='white', font=('Helvetica', 12))
        login_btn.grid(row=3, column=0, pady=10, padx=5, sticky='ew')
        
        signup_btn = tk.Button(frame, text="Sign Up", command=self.signup,
                             bg='#2196F3', fg='white', font=('Helvetica', 12))
        signup_btn.grid(row=3, column=1, pady=10, padx=5, sticky='ew')
    
    def create_main_gui(self):
        # Clear the window
        for widget in self.root.winfo_children():
            widget.destroy()
        
        # Main container frame
        main_frame = tk.Frame(self.root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        
        # Header with logo and welcome message
        header_frame = tk.Frame(main_frame)
        header_frame.pack(fill=tk.X, pady=(0, 20))
        
        try:
            img = Image.open("atm_logo.png")
            img = img.resize((200, 100), Image.LANCZOS)
            self.logo_image = ImageTk.PhotoImage(img)
            logo_label = tk.Label(header_frame, image=self.logo_image)
            logo_label.pack()
        except:
            logo_label = tk.Label(header_frame, text="ATM Banking", 
                                font=('Helvetica', 16, 'bold'))
            logo_label.pack()
        
        # Welcome message below logo
        welcome_label = tk.Label(header_frame, 
                            text=f"Welcome, {self.username}!",
                            font=('Helvetica', 14))
        welcome_label.pack() 
        
        # Balance display
        balance_frame = tk.Frame(main_frame, bd=2, relief=tk.GROOVE)
        balance_frame.pack(fill=tk.X, pady=(0, 20))
        
        tk.Label(balance_frame, text="Current Balance:", 
                font=('Helvetica', 12)).pack(side=tk.LEFT, padx=5)
        
        self.balance_label = tk.Label(balance_frame, 
                                    text=f"${self.current_balance:.2f}",
                                    font=('Helvetica', 14, 'bold'),
                                    fg='green')
        self.balance_label.pack(side=tk.RIGHT, padx=5)
        
        # Transaction buttons
        button_frame = tk.Frame(main_frame)
        button_frame.pack(fill=tk.BOTH, expand=True)
        
        balance_btn = tk.Button(button_frame, text="Check Balance", 
                              command=self.check_balance,
                              bg='#2196F3', fg='white',
                              font=('Helvetica', 12))
        balance_btn.pack(fill=tk.X, pady=5, ipady=10)
        
        deposit_btn = tk.Button(button_frame, text="Deposit", 
                              command=self.deposit,
                              bg='#4CAF50', fg='white',
                              font=('Helvetica', 12))
        deposit_btn.pack(fill=tk.X, pady=5, ipady=10)
        
        withdraw_btn = tk.Button(button_frame, text="Withdraw", 
                               command=self.withdraw,
                               bg='#FF9800', fg='white',
                               font=('Helvetica', 12))
        withdraw_btn.pack(fill=tk.X, pady=5, ipady=10)
        
        logout_btn = tk.Button(button_frame, text="Logout", 
                             command=self.logout,
                             bg='#F44336', fg='white',
                             font=('Helvetica', 12))
        logout_btn.pack(fill=tk.X, pady=(100, 5), ipady=10)
    
    def update_balance_display(self, balance):
        self.current_balance = balance
        if hasattr(self, 'balance_label'):
            self.balance_label.config(text=f"${balance:.2f}")
            # Change color based on balance
            if balance < 0:
                self.balance_label.config(fg='red')
            else:
                self.balance_label.config(fg='green')
    
    def connect_to_server(self):
        try:
            if self.socket is None:
                self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                self.socket.connect((self.host, self.port))
            return True
        except Exception as e:
            messagebox.showerror("Error", f"Connection failed: {str(e)}")
            return False
    
    def authenticate(self, user):
        username = user
        
        try:
            if not self.connect_to_server():
                return
            
            # Step 1: Send authentication message
            seed = os.urandom(16).hex()
            nonce = os.urandom(16).hex()
            auth_data = {
                'username': username,
                'nonce': nonce,
                'timestamp': time.time()
            }
            
            # Encrypt with PSK
            iv = os.urandom(16)
            cipher = AES.new(PSK, AES.MODE_CBC, iv)
            encrypted = cipher.encrypt(pad(json.dumps(auth_data).encode('utf-8'), AES.block_size))
            
            self.socket.send(json.dumps({
                'iv': iv.hex(),
                'data': encrypted.hex()
            }).encode('utf-8'))
            
            # Step 2: Receive server response
            response = json.loads(self.socket.recv(1024).decode('utf-8'))
            iv = bytes.fromhex(response['iv'])
            cipher = AES.new(PSK, AES.MODE_CBC, iv)
            decrypted = json.loads(unpad(
                cipher.decrypt(bytes.fromhex(response['data'])),
                AES.block_size
            ).decode('utf-8'))
            
            # Verify nonce and timestamp
            if decrypted['atm_nonce'] != nonce:
                messagebox.showerror("Error", "Authentication failed")
                return
            
            if abs(time.time() - decrypted['timestamp']) > 5:
                messagebox.showerror("Error", "Session expired")
                return
            
            #Step 3: Send confirmation and the seed
            confirm_data = {
                'atm_nonce': nonce,
                'server_nonce': decrypted['server_nonce'],
                'seed': seed,
                'timestamp': time.time()
            }
            
            iv = os.urandom(16)
            cipher = AES.new(PSK, AES.MODE_CBC, iv)
            encrypted = cipher.encrypt(pad(json.dumps(confirm_data).encode('utf-8'), AES.block_size))
            
            self.socket.send(json.dumps({
                'iv': iv.hex(),
                'data': encrypted.hex()
            }).encode('utf-8'))
            
            # Calculate master secret
            self.master_secret = (seed + nonce + decrypted['server_nonce']).encode('utf-8')
            self.enc_key, self.mac_key = self.derive_keys(self.master_secret)
            self.username = username

            # Step 4: Send finished message
            finished_message = {
                'finished': 'finished',
                'timestamp': time.time()
            }

            # Encrypt and MAC
            finished_json = json.dumps(finished_message)
            iv = os.urandom(16)
            cipher = AES.new(self.enc_key, AES.MODE_CBC, iv)
            finish_encrypted = cipher.encrypt(pad(finished_json.encode('utf-8'), AES.block_size))
            mac = hmac.new(self.mac_key, finished_json.encode('utf-8'), sha256).digest()
            
            # Send finished message
            self.socket.send(json.dumps({
                'iv': iv.hex(),
                'data': finish_encrypted.hex(),
                'mac': mac.hex()
            }).encode('utf-8'))

            # Step 5: Receive and verify server's finished message
            response_finished = self.socket.recv(4096).decode('utf-8')
            if not response_finished:
                messagebox.showerror("Error", "No response from server")
                return None
                
            response_finish = json.loads(response_finished)
            
            # Verify MAC
            iv = bytes.fromhex(response_finish['iv'])
            cipher = AES.new(self.enc_key, AES.MODE_CBC, iv)
            finish_decrypted = unpad(cipher.decrypt(bytes.fromhex(response_finish['data'])), AES.block_size).decode('utf-8')
            computed_mac = hmac.new(self.mac_key, finish_decrypted.encode('utf-8'), sha256).digest()
            
            if not hmac.compare_digest(bytes.fromhex(response_finish['mac']), computed_mac):
                messagebox.showerror("Error", "Security verification failed")
                return None
                
            returned_data = json.loads(finish_decrypted)
            if returned_data.get('finished') != 'finished':
                messagebox.showerror("Error", "Not a Finish Message")
                return None
                
            if abs(time.time() - returned_data.get('timestamp', 0)) > 5:
                messagebox.showerror("Error", "Transaction verification failed")
                return None

            # NEW: Fetch and display balance immediately after login
            response = self.send_transaction('balance')
            if response and response.get('status') == 'success':
                self.current_balance = response['balance']
                
            # Show main interface
            self.create_main_gui()
            
        except Exception as e:
            messagebox.showerror("Error", f"Login failed: {str(e)}")
            self.close_connection()
    
    def signup(self):
        username = self.username_entry.get()
        password = self.password_entry.get()
        
        if not username or not password:
            messagebox.showerror("Error", "Please enter both username and password")
            return
        
        try:
            if not self.connect_to_server():
                return
                
            # Send registration request
            reg_data = {
                'action': 'register',
                'username': username,
                'password': password
            }
            iv = os.urandom(16)
            cipher = AES.new(PSK, AES.MODE_CBC, iv)
            encrypted = cipher.encrypt(pad(json.dumps(reg_data).encode('utf-8'), AES.block_size))
            
            self.socket.send(json.dumps({
                'iv': iv.hex(),
                'reg_data': encrypted.hex()
            }).encode('utf-8'))
            
            # Get response
            response = json.loads(self.socket.recv(1024).decode('utf-8'))
            if response.get('status') == 'success':
                messagebox.showinfo("Success", "Account created successfully! Please login.")
            else:
                messagebox.showerror("Error", response.get('message', 'Registration failed'))
            
        except Exception as e:
            messagebox.showerror("Error", f"Registration failed: {str(e)}")
        finally:
            self.close_connection()

    def login(self):
        username = self.username_entry.get()
        password = self.password_entry.get()
        
        if not username or not password:
            messagebox.showerror("Error", "Please enter both username and password")
            return
        
        try:
            if not self.connect_to_server():
                return
                
            # Send registration request
            credential_check = {
                'action': 'verify_credentials',
                'username': username,
                'password': password
            }
            iv = os.urandom(16)
            cipher = AES.new(PSK, AES.MODE_CBC, iv)
            encrypted = cipher.encrypt(pad(json.dumps(credential_check).encode('utf-8'), AES.block_size))
            
            self.socket.send(json.dumps({
                'iv': iv.hex(),
                'reg_data': encrypted.hex()
            }).encode('utf-8'))
            
            # Get response
            response = json.loads(self.socket.recv(1024).decode('utf-8'))
            if response.get('status') != 'success':
                messagebox.showerror("Error", response.get("Error", "Invalid username or password"))
        except Exception as e:
            messagebox.showerror("Error", f"Login failed: {str(e)}")
        finally:
            if response.get('status') == 'success':
                self.close_connection()
                self.authenticate(username)
            else:
                self.close_connection() 
    
    def derive_keys(self, master_secret):
        # Derive encryption key (first 16 bytes of hash)
        enc_key = sha256(master_secret + b'enc').digest()[:16]
        # Derive MAC key (last 16 bytes of hash)
        mac_key = sha256(master_secret + b'mac').digest()[-16:]
        return enc_key, mac_key
    
    def send_transaction(self, action, amount=None):
        try:
            if not self.connect_to_server():
                return None
                
            # Prepare transaction data with timestamp
            transaction = {
                'username': self.username,
                'action': action,
                'timestamp': time.time()  # Add timestamp here
            }
            if amount is not None:
                transaction['amount'] = float(amount)
            
            # Encrypt and MAC
            transaction_json = json.dumps(transaction)
            iv = os.urandom(16)
            cipher = AES.new(self.enc_key, AES.MODE_CBC, iv)
            encrypted = cipher.encrypt(pad(transaction_json.encode('utf-8'), AES.block_size))
            mac = hmac.new(self.mac_key, transaction_json.encode('utf-8'), sha256).digest()
            
            # Send transaction message
            self.socket.send(json.dumps({
                'iv': iv.hex(),
                'data': encrypted.hex(),
                'mac': mac.hex()
            }).encode('utf-8'))
            
            # Get response
            response = self.socket.recv(4096).decode('utf-8')
            if not response:
                return None
            
            response_data = json.loads(response)
            
            # Verify MAC
            iv = bytes.fromhex(response_data['iv'])
            cipher = AES.new(self.enc_key, AES.MODE_CBC, iv)
            decrypted = unpad(cipher.decrypt(bytes.fromhex(response_data['data'])), AES.block_size).decode('utf-8')
            
            computed_mac = hmac.new(self.mac_key, decrypted.encode('utf-8'), sha256).digest()
            if not hmac.compare_digest(bytes.fromhex(response_data['mac']), computed_mac):
                messagebox.showerror("Error", "Security verification failed")
                return None
            returned_data = json.loads(decrypted)
            if abs(time.time() - returned_data.get('timestamp', 0)) > 5:
                messagebox.showerror("Error", "Transaction verification failed")
                return None
            return returned_data
            
        except Exception as e:
            messagebox.showerror("Error", f"Transaction failed: {str(e)}")
            self.close_connection()
            return None

    def check_balance(self):
        response = self.send_transaction('balance')
        if response and response.get('status') == 'success':
            balance = response['balance']
            self.update_balance_display(balance)
            messagebox.showinfo("Balance", f"Your balance is: ${balance:.2f}")
        elif response:
            messagebox.showerror("Error", response.get('message', 'Balance check failed'))
    
    def deposit(self):
        amount = simpledialog.askfloat("Deposit", "Enter amount to deposit:")
        if amount is not None and amount > 0:
            response = self.send_transaction('deposit', amount)
            if response and response.get('status') == 'success':
                balance = response['balance']
                self.update_balance_display(balance)
                messagebox.showinfo("Success", f"Deposit successful. New balance: ${balance:.2f}")
            elif response:
                messagebox.showerror("Error", response.get('message', 'Deposit failed'))
    
    def withdraw(self):
        amount = simpledialog.askfloat("Withdraw", "Enter amount to withdraw:")
        if amount is not None and amount > 0:
            response = self.send_transaction('withdraw', amount)
            if response and response.get('status') == 'success':
                balance = response['balance']
                self.update_balance_display(balance)
                messagebox.showinfo("Success", f"Withdrawal successful. New balance: ${balance:.2f}")
            elif response:
                messagebox.showerror("Error", response.get('message', 'Withdrawal failed'))
    
    def close_connection(self):
        if self.socket:
            try:
                self.socket.close()
            except:
                pass
            finally:
                self.socket = None
    
    def logout(self):
        self.close_connection()
        self.master_secret = None
        self.enc_key = None
        self.mac_key = None
        self.username = None
        self.create_login_gui()

if __name__ == "__main__":
    root = tk.Tk()
    atm = ATMClient(root)
    root.mainloop()