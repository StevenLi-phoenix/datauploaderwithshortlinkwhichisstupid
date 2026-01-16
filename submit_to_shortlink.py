import requests
import json
import os
from dotenv import load_dotenv
load_dotenv()

COOKIE = os.getenv("COOKIE")
API_ENDPOINT = "https://2x.nz/api/create"
# PAYLOAD = "{expired_at: {TIMESTAMP}, pathname: {SHORTLINK_PATHNAME}, url: {SHORTLINK_URL}}"
PAYLOAD_TEMPLATE = lambda expired_at, pathname, url: json.dumps({"expired_at": expired_at, "pathname": pathname, "url": url})
HEADER = {"content-type": "application/json", 
          "cookie": COOKIE, 
          "referer": "https://2x.nz/_url",
          "user-agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36"}
def submit_to_shortlink(expired_at, pathname, url):
    payload = PAYLOAD_TEMPLATE(expired_at, pathname, url)
    response = requests.post(API_ENDPOINT, headers=HEADER, data=payload)
    try:
        return response.json()
    except:
        raise Exception(response.text)
    
import fs
import time
import uuid

def submit_file(file_path: str, dry_run: bool = True):
    if os.path.exists("key.txt"):
        with open("key.txt", "r") as f:
            key = f.read()
    else:
        key = uuid.uuid4().hex[:32]
        with open("key.txt", "w") as f:
            f.write(key)
    f = fs.file_block()
    content = f.write_file_encrypted(open("data.md", "r").read(), key)
    print(f.statistics(content))
    for block in f.read_file_blocks(content):
        msg = block.create_message()
        expired_at = int(time.time()) + 60 * 60 * 24 * 3 # 3 days
        pathname = block.block_hash
        print(len("https://x.xx/?d=" + msg))
        print(f"[{len(fs.HEADER.format(ECHO_SERVER=fs.ECHO_SERVER, payload=msg))}] {fs.HEADER.format(ECHO_SERVER=fs.ECHO_SERVER, payload=msg)} {pathname} -> {msg}")
        if len("https://x.xx/?d=" + msg) > 300:
            raise Exception("Message too long")
        if not dry_run:
            print(submit_to_shortlink(expired_at, pathname, "https://x.xx/?d=" + msg))
            time.sleep(1)
    print(content)

if __name__ == "__main__":
    import time
    submit_file("sample.html")