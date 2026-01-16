import base64
import hashlib
import time
import json
from typing import Any, Generator
import threading
import uuid

BLOCK_SIZE = 300
MAX_CHARECTER_PER_BLOCK = 269
ECHO_SERVER = "https://x.xx/"
HEADER = """{ECHO_SERVER}?p={payload}"""




class content_block:
    __slots__ = ["_next_block_hash", "_content", "_previous_block_hash", "_block_timestamp", "_block_hash"]
    HASH_LENGTH = 5
    def __init__(self, content: str = ""):
        self._next_block_hash = None
        self._content = ""
        self._previous_block_hash = None
        self._block_hash = None
        self.rehash()

    @property
    def block_hash(self):
        return self._block_hash

    @property
    def previous_block_hash(self):
        return self._previous_block_hash
        
    @property
    def next_block_hash(self):
        return self._next_block_hash

    @property
    def content(self):
        return self._content

    def rehash(self):
        self._block_timestamp = time.time()
        prev_hash = self._previous_block_hash if self._previous_block_hash is not None else ""
        # Only depend on previous hash to avoid circular hash updates.
        self._block_hash = hashlib.sha256(prev_hash.encode() + self._content.encode()).hexdigest()[:self.HASH_LENGTH]
    
    def __setattr__(self, name: str, value: Any, /) -> None:
        # Allow setting private attributes (those starting with _)
        if name.startswith("_"):
            super().__setattr__(name, value)
            return
        if name == "next_block_hash":
            if value is not None and not isinstance(value, str):
                raise TypeError("next_block_hash must be a string")
            if value is not None and len(value) != self.HASH_LENGTH:
                raise ValueError(f"next_block_hash must be {self.HASH_LENGTH} characters long")
            self._next_block_hash = value
            self.rehash()
        elif name == "content":
            if not isinstance(value, str):
                raise TypeError("content must be a string")
            if len(value) > MAX_CHARECTER_PER_BLOCK:
                raise ValueError(f"content must be less than {MAX_CHARECTER_PER_BLOCK} characters")
            self._content = value
            self.rehash()
        elif name == "previous_block_hash":
            if value is not None and not isinstance(value, str):
                raise TypeError("previous_block_hash must be a string")
            if value is not None and len(value) != self.HASH_LENGTH:
                raise ValueError(f"previous_block_hash must be {self.HASH_LENGTH} characters long")
            self._previous_block_hash = value
            self.rehash()
        elif name == "block_hash":
            self._block_hash = value
        else:
            raise AttributeError(f"Invalid attribute: {name}")
        
    def __repr__(self):
        return f"content_system(previous_block_hash={self._previous_block_hash}, content={self._content[:10].replace('\n', '\\n') + '...' if len(self._content) > 10 else self._content.replace('\n', '\\n')}, next_block_hash={self._next_block_hash}, block_hash={self._block_hash})"
        
    def create_message(self):
        prev = self._previous_block_hash if self._previous_block_hash is not None else "0" * self.HASH_LENGTH
        next = self._next_block_hash if self._next_block_hash is not None else "0" * self.HASH_LENGTH
        return prev+self._block_hash+next+self._content

class file_block:
    content_blocks = {}
    lock = threading.Lock()
    FILE_INODE_SIZE = 5
    
    def __init__(self, file_content: str = None):
        self.file_inode = uuid.uuid4().hex[:self.FILE_INODE_SIZE]
        if file_content is not None:
            self.write_file(file_content)
        
    def _read_block(self, block: content_block) -> Generator:
        yield block.content
        next_block_hash = block.next_block_hash
        while next_block_hash is not None:
            next_block = self.content_blocks.get(next_block_hash, None)
            if next_block is None:
                break
            yield next_block.content
            next_block_hash = next_block.next_block_hash
        return

    def read_file(self, start_block_hash_id: str) -> str:
        """Read a file from the file system and return the content

        Args:
            start_block_hash_id (str): The starting block hash of the file

        Raises:
            ValueError: If the starting block hash of the file is not found

        Returns:
            str: The content of the file
        """
        with self.lock:
            block = self.content_blocks.get(start_block_hash_id, None)
            if block is None:
                raise ValueError(f"Block {start_block_hash_id} not found")
            return "".join(self._read_block(block))
        
    def read_file_blocks(self, start_block_hash_id: str) -> Generator:
        """Read a file from the file system and return the content blocks
        Args:
            start_block_hash_id (str): The starting block hash of the file

        Returns:
            Generator: The content blocks of the file
        """
        with self.lock:
            block = self.content_blocks.get(start_block_hash_id, None)
            if block is None:
                raise ValueError(f"Block {start_block_hash_id} not found")
            yield block
            while block.next_block_hash is not None:
                block = self.content_blocks.get(block.next_block_hash, None)
                if block is None:
                    break
                yield block
            return
    
    def write_file(self, content: str, split_size: int = MAX_CHARECTER_PER_BLOCK) -> str:
        """Write a file to the file system and return the starting block hash
        Args:
            content (str): The content of the file to write
            split_size (int, optional): The size of the blocks to split the content into. Defaults to MAX_CHARECTER_PER_BLOCK.

        Returns:
            str: The starting block hash of the file
        """
        with self.lock:
            blocks_list = []
            
            # Split content into blocks
            while len(content) > 0:
                block = content_block()
                block.content = content[:split_size]
                blocks_list.append(block)
                content = content[split_size:]
            
            if not blocks_list:
                return None
            
            # Link blocks together
            for i in range(1, len(blocks_list)):
                blocks_list[i].previous_block_hash = blocks_list[i - 1].block_hash
                blocks_list[i - 1].next_block_hash = blocks_list[i].block_hash
            
            # Store blocks
            for block in blocks_list:
                if self.content_blocks.get(block.block_hash, None) is None:
                    self.content_blocks[block.block_hash] = block
            
            # Return the starting block hash
            return blocks_list[0].block_hash

    def write_file_encrypted(self, content: str, key: str, split_size: int = MAX_CHARECTER_PER_BLOCK):
        encrypted = encrypt_text(content, key)
        return self.write_file(encrypted, split_size)

    def read_file_encrypted(self, start_block_hash_id: str, key: str) -> str:
        encrypted = self.read_file(start_block_hash_id)
        return decrypt_text(encrypted, key)

    def get_block(self, hash_id: str):
        return self.content_blocks.get(hash_id, None)
    
    def total_blocks(self, start_block_hash_id: str = None):
        if start_block_hash_id is None:
            return len(self.content_blocks)
        current_block = self.content_blocks.get(start_block_hash_id, None)
        if current_block is None:
            raise ValueError(f"Block {start_block_hash_id} not found")
        block_count = 1
        while current_block.next_block_hash is not None:
            current_block = self.content_blocks.get(current_block.next_block_hash, None)
            block_count += 1
        return block_count
    
    def statistics(self, start_block_hash_id: str = None) -> dict:
        if start_block_hash_id is None:
            minimal = min(len(block.content) for block in self.content_blocks.values())
            maximal = max(len(block.content) for block in self.content_blocks.values())
            average = sum(len(block.content) for block in self.content_blocks.values()) / len(self.content_blocks)
            total = sum(len(block.content) for block in self.content_blocks.values())
            counts = len(self.content_blocks)
            return {
                "minimal": minimal,
                "maximal": maximal,
                "average": average,
                "total": total,
                "counts": counts,
            }
        current_block = self.content_blocks.get(start_block_hash_id, None)
        if current_block is None:
            raise ValueError(f"Block {start_block_hash_id} not found")
        minimal = len(current_block.content)
        maximal = len(current_block.content)
        average = len(current_block.content)
        total = len(current_block.content)
        counts  = 1
        while current_block.next_block_hash is not None:
            current_block = self.content_blocks.get(current_block.next_block_hash, None)
            counts += 1
            total += len(current_block.content)
            minimal = min(minimal, len(current_block.content))
            maximal = max(maximal, len(current_block.content))
        average = total / counts
        return {
            "minimal": minimal,
            "maximal": maximal,
            "average": average,
            "total": total,
            "counts": counts,
        }
    
class file_system:
    def __init__(self):
        self.files = {}
        self.lock = threading.Lock()
    
    def write_file(self, file_name: str, file_content: str):
        with self.lock:
            self.files[file_name] = file_block(file_content)
    
    def read_file(self, file_name: str) -> str:
        with self.lock:
            if file_name not in self.files:
                raise ValueError(f"File {file_name} not found")
            return self.files[file_name].read_file(self.files[file_name].file_inode)


# utils
def format_block(fs_block: content_block):
    return HEADER.format(ECHO_SERVER=ECHO_SERVER, payload=fs_block.create_message())


def get_block_length():
    content = ""
    block = content_block()
    block.content = content
    while len(format_block(block)) < BLOCK_SIZE:
        content += "1"
        block = content_block()
        block.content = content
    return len(content)

def _keystream(key: str, length: int) -> bytes:
    if not key:
        raise ValueError("key must be a non-empty string")
    key_bytes = key.encode("utf-8")
    out = bytearray()
    counter = 0
    while len(out) < length:
        counter_bytes = counter.to_bytes(4, "big")
        out.extend(hashlib.sha256(key_bytes + counter_bytes).digest())
        counter += 1
    return bytes(out[:length])

def encrypt_text(plaintext: str, key: str) -> str:
    data = plaintext.encode("utf-8")
    stream = _keystream(key, len(data))
    cipher_bytes = bytes(a ^ b for a, b in zip(data, stream))
    return base64.urlsafe_b64encode(cipher_bytes).decode("ascii")

def decrypt_text(ciphertext: str, key: str) -> str:
    data = base64.urlsafe_b64decode(ciphertext.encode("ascii"))
    stream = _keystream(key, len(data))
    plain_bytes = bytes(a ^ b for a, b in zip(data, stream))
    return plain_bytes.decode("utf-8")
    

if __name__ == "__main__":
    def test_file(fn):
        with open(fn, "r") as file:
            content = file.read()
        f = file_block()
        file_hash_id = f.write_file(content)
        assert f.read_file(file_hash_id) == content, "File content mismatch"
        return file_hash_id
    def test_random_content(content_length: int):
        import random
        import string
        content = "".join(random.choices(string.ascii_letters + string.digits, k=content_length))
        return content

    print(get_block_length()) # set 
    # test_file("sample.html") # real files to test, if you have the files
    # test_file("shakespeare.txt") # real files to test, if you have the files
    content = test_random_content(10000)
    f = file_block(content)
    print(len(f.content_blocks))
    
    # test encrypted
    key = uuid.uuid4().hex[:32]
    encrypted = f.write_file_encrypted(content, key)
    assert f.read_file_encrypted(encrypted, key) == content, "File content mismatch"
    print("Encrypted file statistics:")
    print("Minimal: {minimal}\t Maximal: {maximal}\t Average: {average}\t Total: {total}\t Counts: {counts}".format(**f.statistics(encrypted)))
    
    # test non-encrypted
    non_encrypted = f.write_file(content)
    assert f.read_file(non_encrypted) == content, "File content mismatch"
    print("Non-encrypted file statistics:")
    print("Minimal: {minimal}\t Maximal: {maximal}\t Average: {average}\t Total: {total}\t Counts: {counts}".format(**f.statistics()))