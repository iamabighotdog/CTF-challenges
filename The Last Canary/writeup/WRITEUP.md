# Writeup
## 1. Reverse specimen.exe

The PE imports BCrypt hashing routines and contains its own ChaCha20 implementation. In the unwrap call graph, BCryptCreateHash receives a null secret and the SHA-256 provider is opened without the HMAC flag, so these are plain SHA-256 hashes. The wrapper accepts a 60-byte session body, hashes two explicitly assembled byte strings, and decrypts the final 44 bytes with ChaCha20 at counter 3.

The 32-byte constant at RVA 0xb1a0 is bytewise obfuscated. Decode byte i as:

    constant[i] = specimen_byte[i] XOR ((0xa3 + 0x29*i) mod 256)

This produces:

    4b5462a8dc50871bcd799ab7e65387c4daee42366b096871a4c9f0ca0c553f7e

For the first 16 bytes field of the session body, the wrapper computes:

    wrap_key   = SHA256(ASCII("relay-wrap-key/v2") || constant || field)
    wrap_nonce = SHA256(ASCII("relay-wrap-nonce/v2") || field || constant)[0:12]
    material   = ChaCha20_XOR(body[16:60], wrap_key, wrap_nonce, counter=3)

The labels are literal ASCII bytes with no trailing NUL. The output is 44 bytes: material[0:32] is the key and material[32:44] the nonce for the collect upload.

The verify path takes host, PID, task UUID, campaign, nonce-XOR, stage-key, and stage-file arguments. It lowercases host and task UUID and uses plain SHA-256 for the three formatted metadata strings. Its stage-key and stage-nonce formulas are:

    P8 = PID formatted as exactly 8 lowercase hexadecimal digits
    P  = PID formatted as lowercase hexadecimal with no leading zeroes
    H  = lowercase canonical task UUID text
    C  = lowercase campaign text
    host_lc = lowercase host text

    A = SHA256(ASCII("orchid/" || host_lc || "/" || P8 || "/" || H))
    B = SHA256(ASCII(P || "|" || H))
    M = SHA256(ASCII("mask:" || C))

    stage_key   = A XOR M
    stage_nonce = nonce_xor[0:12] XOR B[0:12]

The stage-key value is checked against the report's 32-byte stage-key field. ChaCha20 decrypts the stage with stage_key, stage_nonce, and initial counter 7. The verifier then derives a 32-bit xorshift seed:

    seed = LE32(stage_nonce[0:4]) XOR PID XOR 0xa17c4e29

For each code byte, update the 32-bit state in this order, truncating left shifts and the state to 32 bits:

    state ^= state << 13
    state ^= state >> 17
    state ^= state << 5
    plaintext_byte = encrypted_byte XOR (state & 0xff)

This byte stream is applied only to code bytes after the 46-byte VM header and pool/length prefix.

The verifier's VM operates on opcode/operand byte pairs, with 0x7f as a one-byte terminator:

- 0x01 n: push pool byte n onto the stack.
- 0x12 n: rotate the top stack byte left by n bits.
- 0x23 n: XOR the top stack byte with n.
- 0x34 n: add n to the top stack byte modulo 256.
- 0x45 n: pop the stack and store the byte at output index n.

After execution the verifier hashes the output and compares it with the embedded digest:

    3603edb3ec30d5b305ce04bede4d427171eb78abe103b51beeb3371ad3b55056

## 2. Decode relay.pcapng

Reassemble the TCP client stream by sequence number before parsing HTTP. It contains two requests to /gateway/v3/session and /gateway/v3/collect; their POST bodies are 60 and 1,916 bytes respectively. Apply the session unwrap above to the first request body. Use the resulting 44-byte material to decrypt the complete second body with ChaCha20 counter 0:

    report = ChaCha20_XOR(collect_body, material[0:32], material[32:44], counter=0)

The plaintext starts with ORC1. Its fixed prefix is laid out as follows:

| Offset | Length | Field |
|---:|---:|---|
| 0 | 4 | Magic ORC1 |
| 4 | 16 | NUL-padded host |
| 20 | 4 | PID, little-endian |
| 24 | 16 | Task UUID bytes |
| 40 | 12 | Nonce-XOR bytes |
| 52 | 10 | NUL-padded campaign |
| 62 | 2 | Version/flags |
| 64 | 32 | Stage-key field |
| 96 | 4 | Stage length, little-endian |
| 100 | 437 | Stage ciphertext |
| 537 | 4 | Triage JSON length, little-endian |
| 541 | 1,375 | Triage JSON |

The report gives host WS-RAVEN-04, PID 4242, task UUID b13d8c50-74c2-4a91-9f03-6e7d21c0a5b8, and campaign orchid-17. The stage length is 437 bytes; the triage length is 1,375 bytes. The derived stage key equals the report's stage-key field. Decrypting the stage yields a VM32 frame: its pool length is 39, and its code length is 391 bytes at offset 46. Apply the xorshift stream only to those 391 code bytes, then execute them using the VM instructions recovered from the verifier.

The VM output is the 39-byte flag:

    flag{50m3t1m3_ch4ch420_w0uld_b3_gu355y}

Its SHA-256 equals the digest embedded in the verifier, independently validating the recovered output. solve.py performs TCP reassembly, both ChaCha decryptions, metadata derivation, VM execution, and the digest assertion using only specimen.exe and relay.pcapng.

## Run

    python3 solve.py
