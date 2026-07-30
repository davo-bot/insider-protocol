"""
RugCheck API Authentication - Solana Wallet Signing
Correct format: message + signature objects
"""

import json
import os
import requests
from dotenv import load_dotenv
from pathlib import Path
from mnemonic import Mnemonic
from nacl.signing import SigningKey
import base58
import time

load_dotenv()

SEED_PHRASE = os.getenv('WALLET_SEED_PHRASE')
RUGCHECK_AUTH_URL = "https://api.rugcheck.xyz/v1/auth/login/solana"
TOKEN_FILE = "rugcheck_token.json"

def derive_keypair_from_seed(seed_phrase):
    """Derive Solana keypair from BIP39 seed phrase"""
    mnemo = Mnemonic("english")
    seed = mnemo.to_seed(seed_phrase)
    signing_key = SigningKey(seed[:32])
    return signing_key

def get_pubkey(signing_key):
    """Get Solana public key from signing key"""
    verify_key = signing_key.verify_key
    return base58.b58encode(bytes(verify_key)).decode()

def sign_rugcheck_message(signing_key, pubkey):
    """Sign the RugCheck auth message with correct format"""
    message_text = "Sign-in to Rugcheck.xyz"
    timestamp = int(time.time())
    
    # Sign the message
    signature = signing_key.sign(message_text.encode())
    
    # Format as per RugCheck API spec
    return {
        "message": {
            "message": message_text,
            "publicKey": pubkey,
            "timestamp": timestamp
        },
        "signature": {
            "data": list(signature.signature),  # Convert bytes to array
            "type": "Ed25519"
        },
        "wallet": pubkey
    }

def get_rugcheck_token(seed_phrase):
    """Authenticate with RugCheck"""
    
    print("🔐 Deriving keypair from seed phrase...")
    try:
        signing_key = derive_keypair_from_seed(seed_phrase)
        wallet = get_pubkey(signing_key)
        print(f"✅ Wallet: {wallet}")
        
        print("✍️ Signing message...")
        auth_payload = sign_rugcheck_message(signing_key, wallet)
        print(f"✅ Signature ready")
        
        print("🌐 Authenticating with RugCheck...")
        response = requests.post(RUGCHECK_AUTH_URL, json=auth_payload, timeout=10)
        
        print(f"Response status: {response.status_code}")
        print(f"Response: {response.text[:200]}")
        
        if response.status_code == 200:
            token_response = response.json()
            token = token_response.get('token')
            
            if token:
                token_data = {
                    "token": token,
                    "wallet": wallet,
                    "timestamp": str(__import__('datetime').datetime.now())
                }
                
                with open(TOKEN_FILE, 'w') as f:
                    json.dump(token_data, f)
                
                print(f"✅ SUCCESS! Token saved to {TOKEN_FILE}")
                print(f"🔑 Token: {token[:50]}...")
                return token
            else:
                print(f"❌ No token in response")
                return None
        else:
            print(f"❌ Auth failed (status {response.status_code})")
            return None
    
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return None

def load_token():
    """Load saved token"""
    if Path(TOKEN_FILE).exists():
        with open(TOKEN_FILE, 'r') as f:
            data = json.load(f)
            return data.get('token')
    return None

if __name__ == "__main__":
    print("🚀 RugCheck Authentication Setup\n")
    
    existing_token = load_token()
    if existing_token:
        print(f"✅ Using existing token from {TOKEN_FILE}")
    else:
        token = get_rugcheck_token(SEED_PHRASE)
        if token:
            print("\n✅ Authentication successful!")
