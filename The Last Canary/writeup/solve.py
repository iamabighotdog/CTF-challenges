#!/usr/bin/env python3
"""Blind solver for specimen.exe + relay.pcapng. Uses only these two files."""
import hashlib
import json
import struct
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARTIFACTS = HERE.parent / 'original'


def parse_pcapng(path):
    data = path.read_bytes()
    off, endian, dlt, packets = 0, '<', [], []
    while off < len(data):
        typ = struct.unpack_from(endian + 'I', data, off)[0]
        if typ == 0x0A0D0D0A:
            bom = data[off + 8:off + 12]
            endian = '<' if bom == b'\x4d\x3c\x2b\x1a' else '>'
        size = struct.unpack_from(endian + 'I', data, off + 4)[0]
        block = data[off:off + size]
        if typ == 1:
            dlt.append(struct.unpack_from(endian + 'H', block, 8)[0])
        elif typ == 6:
            iid, _, _, caplen, _ = struct.unpack_from(endian + 'IIIII', block, 8)
            packets.append((dlt[iid], block[28:28 + caplen]))
        off += size
    return packets


def tcp_stream(packets, src_port, dst_port):
    chunks = []
    for dlt, frame in packets:
        if dlt != 1 or len(frame) < 14 or struct.unpack_from('!H', frame, 12)[0] != 0x0800:
            continue
        ip = frame[14:]
        ihl = (ip[0] & 15) * 4
        if ip[9] != 6:
            continue
        tcp = ip[ihl:]
        sp, dp, seq = struct.unpack_from('!HHI', tcp)
        if (sp, dp) != (src_port, dst_port):
            continue
        thl = (tcp[12] >> 4) * 4
        payload = tcp[thl:]
        if payload:
            chunks.append((seq, payload))
    if not chunks:
        raise ValueError('TCP stream not found')
    base = min(seq for seq, _ in chunks)
    end = max(seq - base + len(chunk) for seq, chunk in chunks)
    result = bytearray(end)
    seen = bytearray(end)
    for seq, chunk in chunks:
        at = seq - base
        for i, byte in enumerate(chunk):
            if not seen[at + i]:
                result[at + i] = byte
                seen[at + i] = 1
    if not all(seen):
        raise ValueError('TCP stream has a gap')
    return bytes(result)


def http_posts(stream):
    posts, pos = [], 0
    while pos < len(stream):
        end = stream.find(b'\r\n\r\n', pos)
        if end < 0:
            break
        header = stream[pos:end]
        headers = header.split(b'\r\n')
        length = int(next(row.split(b':', 1)[1] for row in headers if row.lower().startswith(b'content-length:')))
        start = end + 4
        body = stream[start:start + length]
        if len(body) != length:
            raise ValueError('truncated HTTP body')
        posts.append((headers[0].decode('ascii'), body))
        pos = start + length
    return posts


def pe_image(path):
    pe = path.read_bytes()
    peoff = struct.unpack_from('<I', pe, 0x3c)[0]
    nsec = struct.unpack_from('<H', pe, peoff + 6)[0]
    opt = peoff + 24
    headers_size = struct.unpack_from('<I', pe, opt + 60)[0]
    image = bytearray(0x14000)
    image[:headers_size] = pe[:headers_size]
    sec_off = opt + struct.unpack_from('<H', pe, peoff + 20)[0]
    for i in range(nsec):
        s = sec_off + i * 40
        virtual_size, va, raw_size, raw_off = struct.unpack_from('<IIII', pe, s + 8)
        image[va:va + raw_size] = pe[raw_off:raw_off + raw_size]
    return bytes(image)


def rol(v, n):
    return ((v << n) & 0xffffffff) | (v >> (32 - n))


def chacha_block(key, nonce, counter):
    state = list(struct.unpack('<4I', b'expand 32-byte k'))
    state += list(struct.unpack('<8I', key))
    state += [counter]
    state += list(struct.unpack('<3I', nonce))
    x = state.copy()
    def quarter(a, b, c, d):
        x[a] = (x[a] + x[b]) & 0xffffffff; x[d] = rol(x[d] ^ x[a], 16)
        x[c] = (x[c] + x[d]) & 0xffffffff; x[b] = rol(x[b] ^ x[c], 12)
        x[a] = (x[a] + x[b]) & 0xffffffff; x[d] = rol(x[d] ^ x[a], 8)
        x[c] = (x[c] + x[d]) & 0xffffffff; x[b] = rol(x[b] ^ x[c], 7)
    for _ in range(10):
        quarter(0,4,8,12); quarter(1,5,9,13); quarter(2,6,10,14); quarter(3,7,11,15)
        quarter(0,5,10,15); quarter(1,6,11,12); quarter(2,7,8,13); quarter(3,4,9,14)
    return struct.pack('<16I', *((a + b) & 0xffffffff for a, b in zip(x, state)))


def chacha_xor(data, key, nonce, counter):
    out = bytearray()
    for offset in range(0, len(data), 64):
        block = chacha_block(key, nonce, counter + offset // 64)
        out.extend(a ^ b for a, b in zip(data[offset:offset + 64], block))
    return bytes(out)


def xorshift_byte_stream(data, seed):
    out = bytearray()
    for byte in data:
        seed ^= (seed << 13) & 0xffffffff
        seed ^= seed >> 17
        seed ^= (seed << 5) & 0xffffffff
        seed &= 0xffffffff
        out.append(byte ^ (seed & 0xff))
    return bytes(out)


def solve():
    image = pe_image(ARTIFACTS / 'specimen.exe')
    encoded = image[0xb1a0:0xb1c0]
    constant = bytes(v ^ ((0xa3 + 0x29 * i) & 0xff) for i, v in enumerate(encoded))
    packets = parse_pcapng(ARTIFACTS / 'relay.pcapng')
    posts = http_posts(tcp_stream(packets, 51514, 80))
    assert len(posts) == 2
    assert posts[0][0].startswith('POST /gateway/v3/session') and len(posts[0][1]) == 60
    assert posts[1][0].startswith('POST /gateway/v3/collect')

    wrapped = posts[0][1]
    field = wrapped[:16]
    key1 = hashlib.sha256(b'relay-wrap-key/v2' + constant + field).digest()
    nonce1 = hashlib.sha256(b'relay-wrap-nonce/v2' + field + constant).digest()[:12]
    material = chacha_xor(wrapped[16:], key1, nonce1, 3)
    assert len(material) == 44

    report = chacha_xor(posts[1][1], material[:32], material[32:44], 0)
    assert report[:4] == b'ORC1'
    host = report[4:20].split(b'\0', 1)[0].decode('ascii').lower()
    pid = struct.unpack_from('<I', report, 20)[0]
    task = str(uuid.UUID(bytes=report[24:40])).lower()
    nonce_xor = report[40:52]
    campaign = report[52:62].split(b'\0', 1)[0].decode('ascii').lower()
    stage_key_field = report[64:96]
    stage_len = struct.unpack_from('<I', report, 96)[0]
    stage_start = 100
    stage = report[stage_start:stage_start + stage_len]
    triage_len_at = stage_start + stage_len
    triage_len = struct.unpack_from('<I', report, triage_len_at)[0]
    triage = report[triage_len_at + 4:triage_len_at + 4 + triage_len]
    assert len(stage) == 437 and report[triage_len_at + 4 + triage_len:] == b''
    json.loads(triage)

    pid8 = f'{pid:08x}'.encode()
    pidhex = f'{pid:x}'.encode()
    task_b = task.encode()
    first = hashlib.sha256(b'orchid/' + host.encode() + b'/' + pid8 + b'/' + task_b).digest()
    campaign_mask = hashlib.sha256(b'mask:' + campaign.encode()).digest()
    stage_key = bytes(a ^ b for a, b in zip(first, campaign_mask))
    assert stage_key == stage_key_field
    relay = hashlib.sha256(pidhex + b'|' + task_b).digest()
    stage_nonce = bytes(a ^ b for a, b in zip(nonce_xor, relay[:12]))
    frame = chacha_xor(stage, stage_key, stage_nonce, 7)
    assert frame[:4] == b'VM32'
    pool_len = frame[4]
    code_len = struct.unpack_from('<H', frame, 44)[0]
    assert pool_len == 39 and code_len == len(frame) - 46
    pool = frame[5:5 + pool_len]
    seed = struct.unpack_from('<I', stage_nonce)[0] ^ pid ^ 0xa17c4e29
    code = xorshift_byte_stream(frame[46:], seed)

    stack = []
    output = bytearray(128)
    pc = 0
    while pc < len(code):
        op = code[pc]
        if op == 0x7f:
            pc += 1
            break
        if pc + 1 >= len(code):
            raise ValueError('truncated VM instruction')
        arg = code[pc + 1]
        pc += 2
        if op == 0x01:  # LOAD pool[arg]
            if arg >= len(pool): raise ValueError('pool index out of range')
            stack.append(pool[arg])
        elif op == 0x12:  # rotate top byte left
            if not stack: raise ValueError('VM stack underflow')
            n = arg & 7
            v = stack[-1]
            stack[-1] = ((v << n) | (v >> ((8 - n) & 7))) & 0xff
        elif op == 0x23:  # XOR immediate
            if not stack: raise ValueError('VM stack underflow')
            stack[-1] ^= arg
        elif op == 0x34:  # add immediate
            if not stack: raise ValueError('VM stack underflow')
            stack[-1] = (stack[-1] + arg) & 0xff
        elif op == 0x45:  # STORE output[arg]
            if not stack or arg >= len(output): raise ValueError('bad STORE')
            output[arg] = stack.pop()
        else:
            raise ValueError(f'unknown VM opcode {op:#x} at {pc - 2}')
    assert pc == len(code) and not stack
    flag = bytes(output[:pool_len])
    expected = image[0xb180:0xb1a0]
    assert hashlib.sha256(flag).digest() == expected
    return flag.decode('ascii'), {
        'host': host, 'pid': pid, 'task': task, 'campaign': campaign,
        'session_material_len': len(material), 'report_len': len(report),
        'stage_len': len(stage), 'triage_len': triage_len,
        'vm_code_len': code_len, 'flag_sha256': expected.hex(),
    }

if __name__ == '__main__':
    flag, details = solve()
    print(flag)
    print(json.dumps(details, indent=2))
